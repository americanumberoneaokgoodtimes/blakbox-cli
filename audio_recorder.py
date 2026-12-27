#!/usr/bin/env python3
"""
blakbox-cli - Interactive terminal audio recorder with file rotation.

Streams recorded audio to rotating files (WAV, MP3, FLAC, OGG).
Live HUD: progress bars, disk space, microphone level graph, gain control.
"""

VERSION = '1.4.0'

import argparse
import atexit
import errno
import glob
import os
import queue
import signal
import sys
import time
import wave
import subprocess
import shutil
import tempfile
from datetime import datetime

import numpy as np
import sounddevice as sd

try:
    import msvcrt
    HAS_MSVCRT = True
except ImportError:
    HAS_MSVCRT = False

try:
    import tty
    import termios as _termios
    HAS_TERMIOS = True
except ImportError:
    HAS_TERMIOS = False

try:
    import select as _select_mod
    HAS_SELECT = True
except ImportError:
    HAS_SELECT = False

try:
    import tomllib
except ImportError:
    try:
        import tomli as tomllib
    except ImportError:
        tomllib = None

_orig_termios_state = None


def set_raw_terminal():
    """Put Unix terminal in cbreak mode: immediate single-char input, signals still work."""
    global _orig_termios_state
    register_cleanup_and_signals()
    if HAS_MSVCRT or not HAS_TERMIOS:
        return
    try:
        fd = sys.stdin.fileno()
        _orig_termios_state = _termios.tcgetattr(fd)
        tty.setcbreak(fd)
    except Exception:
        _orig_termios_state = None


def restore_terminal():
    """Restore terminal to cooked mode and ensure cursor is visible."""
    global _orig_termios_state
    try:
        sys.stdout.write(ANSI['show_cursor'])
        sys.stdout.flush()
    except Exception:
        pass
    if HAS_MSVCRT or not HAS_TERMIOS or _orig_termios_state is None:
        return
    try:
        _termios.tcsetattr(sys.stdin.fileno(), _termios.TCSADRAIN, _orig_termios_state)
        _orig_termios_state = None
    except Exception:
        pass


def _signal_handler(sig, frame):
    restore_terminal()
    sys.exit(0)


def register_cleanup_and_signals():
    """Register exit handlers and termination signals to guarantee terminal restoration."""
    atexit.register(restore_terminal)
    for sig_name in ('SIGTERM', 'SIGHUP', 'SIGBREAK'):
        sig = getattr(signal, sig_name, None)
        if sig is not None:
            try:
                signal.signal(sig, _signal_handler)
            except Exception:
                pass



def enable_windows_ansi():
    if sys.platform != 'win32':
        return
    try:
        import ctypes
        kernel32 = ctypes.windll.kernel32
        mode = ctypes.c_ulong()
        handle = kernel32.GetStdHandle(-11)
        kernel32.GetConsoleMode(handle, ctypes.byref(mode))
        mode.value |= 4
        kernel32.SetConsoleMode(handle, mode)
    except Exception:
        pass


SUPPORTED_FORMATS = ['wav', 'mp3', 'flac', 'ogg']
DEFAULT_SIZE_LIMIT = 4000000000
DEFAULT_MAX_RECORDINGS = 4
DEFAULT_BIT_DEPTH = 24
DEFAULT_BIT_RATE = 320
DEFAULT_SAMPLE_RATE = 48000
DEFAULT_CHANNELS = 2
DEFAULT_LENGTH = 999999
DEFAULT_AUTO_GAIN_TARGET = -40.0   # center target level in dBFS
DEFAULT_AUTO_GAIN_DEADBAND = 2.0   # deadband width in dB (±N around target)
CHUNK_DURATION = 0.5
WAV_HEADER_BYTES = 44
# The RIFF/WAVE container stores sizes as 32-bit values; leave headroom for one chunk.
WAV_MAX_FILE_BYTES = 4_294_967_295 - 64 * 1024 * 1024
# Bounded input queue (chunks). ~2 minutes of audio; beyond that chunks are dropped and counted.
MAX_INPUT_QUEUE_CHUNKS = 240
# libmp3lame only supports these sample rates.
MP3_SAMPLE_RATES = (8000, 11025, 12000, 16000, 22050, 24000, 32000, 44100, 48000)
# Sink failure circuit-breaker: this many failures inside the window halts recording.
SINK_FAILURE_LIMIT = 3
SINK_FAILURE_WINDOW_S = 60.0
ERROR_DISPLAY_SECONDS = 5.0
FFMPEG_FINALIZE_TIMEOUT_S = 30

ANSI = {
    'reset': '\033[0m',
    'bold': '\033[1m',
    'dim': '\033[2m',
    'red': '\033[91m',
    'green': '\033[92m',
    'yellow': '\033[93m',
    'blue': '\033[94m',
    'magenta': '\033[95m',
    'cyan': '\033[96m',
    'white': '\033[97m',
    'hide_cursor': '\033[?25l',
    'show_cursor': '\033[?25h',
    'clear': '\033[2J',
    'home': '\033[H',
    'up': '\033[A',
    'clear_line': '\033[K',
    'clear_to_end': '\033[J',
}


def _get_config_path():
    """Get config file path following XDG Base Directory Specification."""
    xdg_config = os.environ.get('XDG_CONFIG_HOME')
    if xdg_config:
        config_dir = os.path.join(xdg_config, 'blakbox')
    else:
        config_dir = os.path.join(os.path.expanduser('~'), '.config', 'blakbox')
    os.makedirs(config_dir, exist_ok=True)
    return os.path.join(config_dir, 'config.toml')


def _migrate_old_config():
    """Migrate config from old location (~/.blakboxrc) to new XDG location."""
    old_path = os.path.expanduser('~/.blakboxrc')
    new_path = CONFIG_PATH
    if os.path.exists(old_path) and not os.path.exists(new_path):
        try:
            shutil.move(old_path, new_path)
            print(f'{ANSI["green"]}Migrated config to {new_path}{ANSI["reset"]}')
        except Exception:
            pass


CONFIG_PATH = _get_config_path()
_migrate_old_config()

_INVALID_NAME_CHARS = set('<>:"/\\|?*')


def validate_base_name(name):
    """Validate a recording base name. Returns (ok, message).

    Rejects empty names, path separators, characters illegal on Windows, control
    characters and names that would escape the output directory.
    """
    if name is None or not str(name).strip():
        return False, 'name is empty'
    name = str(name)
    if name in ('.', '..') or name.endswith(('.', ' ')):
        return False, 'name must not be "." / ".." or end with a dot or space'
    bad = sorted({c for c in name if c in _INVALID_NAME_CHARS or ord(c) < 32})
    if bad:
        shown = ' '.join(repr(c) for c in bad)
        return False, f'illegal character(s): {shown}'
    return True, None


def _hostapi_tag(dev):
    """Return ' [Host API]' for a device dict, or '' if unavailable."""
    try:
        idx = dev.get('hostapi')
        if idx is None:
            return ''
        return f' [{sd.query_hostapis(idx)["name"]}]'
    except Exception:
        return ''


def load_config():
    """Load configuration from config file (TOML format). Returns dict or empty dict."""
    if not os.path.exists(CONFIG_PATH):
        return {}
    if tomllib is None:
        print(f'{ANSI["yellow"]}Warning: tomli not installed, cannot parse {CONFIG_PATH}{ANSI["reset"]}', file=sys.stderr)
        return {}
    try:
        with open(CONFIG_PATH, 'rb') as f:
            return tomllib.load(f)
    except Exception as e:
        print(f'{ANSI["yellow"]}Warning: failed to parse {CONFIG_PATH}: {e}{ANSI["reset"]}', file=sys.stderr)
        return {}


def save_config(config_dict):
    """Save configuration to config file (TOML format)."""
    try:
        import tomli_w
    except ImportError:
        try:
            import tomllib as tomli_w  # Python 3.11+ has tomllib but no writer
        except ImportError:
            print(f'{ANSI["yellow"]}Warning: tomli_w not installed, cannot save config{ANSI["reset"]}', file=sys.stderr)
            return False
    try:
        with open(CONFIG_PATH, 'wb') as f:
            tomli_w.dump(config_dict, f)
        return True
    except Exception as e:
        print(f'{ANSI["yellow"]}Warning: failed to save config: {e}{ANSI["reset"]}', file=sys.stderr)
        return False


def check_ffmpeg():
    """Verify ffmpeg is in PATH; exit with a clear error if not."""
    if shutil.which('ffmpeg') is None:
        print(f'{ANSI["red"]}Error: ffmpeg not found in PATH.{ANSI["reset"]}', file=sys.stderr)
        print('Install ffmpeg (https://ffmpeg.org/download.html) and add it to PATH.',
              file=sys.stderr)
        sys.exit(1)


def parse_size_str(val):
    """Parse size string with optional unit suffix (e.g. '4GB', '500MB', '100K') to bytes."""
    if val is None:
        return DEFAULT_SIZE_LIMIT
    if isinstance(val, (int, float)):
        return int(val)
    if isinstance(val, str):
        v = val.strip().upper()
        multiplier = 1
        if v.endswith('GIB'):
            multiplier = 1024 ** 3
            v = v[:-3]
        elif v.endswith('GB'):
            multiplier = 1_000_000_000
            v = v[:-2]
        elif v.endswith('G'):
            multiplier = 1_000_000_000
            v = v[:-1]
        elif v.endswith('MIB'):
            multiplier = 1024 ** 2
            v = v[:-3]
        elif v.endswith('MB'):
            multiplier = 1_000_000
            v = v[:-2]
        elif v.endswith('M'):
            multiplier = 1_000_000
            v = v[:-1]
        elif v.endswith('KIB'):
            multiplier = 1024
            v = v[:-3]
        elif v.endswith('KB'):
            multiplier = 1_000
            v = v[:-2]
        elif v.endswith('K'):
            multiplier = 1_000
            v = v[:-1]
        elif v.endswith('B'):
            v = v[:-1]
        try:
            return int(float(v) * multiplier)
        except ValueError:
            pass
    return int(val)


def _apply_config_and_validate(args, cli_provided):
    """Merge config defaults, sanitize values, and persist CLI-provided overrides."""
    config = load_config()
    defaults = {
        'file_format': 'wav',
        'size': DEFAULT_SIZE_LIMIT,
        'max_recordings': DEFAULT_MAX_RECORDINGS,
        'bit_rate': DEFAULT_BIT_RATE,
        'bit_depth': DEFAULT_BIT_DEPTH,
        'sample_rate': DEFAULT_SAMPLE_RATE,
        'channels': DEFAULT_CHANNELS,
        'length': DEFAULT_LENGTH,
        'auto_gain_target': DEFAULT_AUTO_GAIN_TARGET,
        'auto_gain_deadband': DEFAULT_AUTO_GAIN_DEADBAND,
        'output_dir': '.',
        'device': None,
        'monitor_device': None,
    }
    config_key_map = {
        'file_format': 'format',
        'max_recordings': 'max_recordings',
        'bit_rate': 'bit_rate',
        'bit_depth': 'bit_depth',
        'sample_rate': 'sample_rate',
        'auto_gain_target': 'auto_gain_target',
        'auto_gain_deadband': 'auto_gain_deadband',
        'output_dir': 'output_dir',
        'monitor_device': 'monitor_device',
    }
    for key, default_val in defaults.items():
        if not hasattr(args, key):
            config_key = config_key_map.get(key, key)
            if config_key in config:
                val = config[config_key]
                if config_key in ('device', 'monitor_device') and val == '':
                    val = None
                setattr(args, key, val)
            else:
                setattr(args, key, default_val)

    # Strict configuration schema validation and sanitization
    if args.file_format not in SUPPORTED_FORMATS:
        print(f'{ANSI["yellow"]}Warning: unsupported format "{args.file_format}", defaulting to "wav"{ANSI["reset"]}', file=sys.stderr)
        args.file_format = 'wav'

    try:
        args.bit_depth = int(args.bit_depth)
        if args.bit_depth not in (8, 16, 24, 32):
            print(f'{ANSI["yellow"]}Warning: invalid bit depth {args.bit_depth}, defaulting to 16{ANSI["reset"]}', file=sys.stderr)
            args.bit_depth = 16
    except (ValueError, TypeError):
        args.bit_depth = 16

    for attr, fallback, label in (
        ('sample_rate', 48000, 'sample rate'),
        ('channels', 2, 'channels'),
        ('bit_rate', 320, 'bit rate'),
        ('max_recordings', 4, 'max_recordings'),
    ):
        try:
            val = int(getattr(args, attr))
            if val <= 0:
                print(f'{ANSI["yellow"]}Warning: invalid {label} {val}, defaulting to {fallback}{ANSI["reset"]}', file=sys.stderr)
                val = fallback
            setattr(args, attr, val)
        except (ValueError, TypeError):
            setattr(args, attr, fallback)

    try:
        args.size = parse_size_str(args.size)
        if args.size <= 0:
            args.size = DEFAULT_SIZE_LIMIT
    except (ValueError, TypeError):
        args.size = DEFAULT_SIZE_LIMIT

    try:
        args.length = int(args.length)
        if args.length < 0:
            args.length = 0
    except (ValueError, TypeError):
        args.length = DEFAULT_LENGTH

    try:
        args.auto_gain_target = float(args.auto_gain_target)
        if not -80.0 <= args.auto_gain_target <= 0.0:
            print(f'{ANSI["yellow"]}Warning: auto_gain_target must be between -80 and 0 dBFS, defaulting to {DEFAULT_AUTO_GAIN_TARGET}{ANSI["reset"]}', file=sys.stderr)
            args.auto_gain_target = DEFAULT_AUTO_GAIN_TARGET
    except (ValueError, TypeError):
        args.auto_gain_target = DEFAULT_AUTO_GAIN_TARGET

    try:
        args.auto_gain_deadband = float(args.auto_gain_deadband)
        if not 0.5 <= args.auto_gain_deadband <= 20.0:
            print(f'{ANSI["yellow"]}Warning: auto_gain_deadband must be between 0.5 and 20 dB, defaulting to {DEFAULT_AUTO_GAIN_DEADBAND}{ANSI["reset"]}', file=sys.stderr)
            args.auto_gain_deadband = DEFAULT_AUTO_GAIN_DEADBAND
    except (ValueError, TypeError):
        args.auto_gain_deadband = DEFAULT_AUTO_GAIN_DEADBAND

    # Save CLI-provided args to config (they become new defaults)
    if cli_provided:
        config_to_save = {}
        save_key_map = {
            'file_format': 'format',
            'max_recordings': 'max_recordings',
            'bit_rate': 'bit_rate',
            'bit_depth': 'bit_depth',
            'sample_rate': 'sample_rate',
            'channels': 'channels',
            'length': 'length',
            'auto_gain_target': 'auto_gain_target',
            'auto_gain_deadband': 'auto_gain_deadband',
            'output_dir': 'output_dir',
            'device': 'device',
            'monitor_device': 'monitor_device',
        }
        for cli_key, config_key in save_key_map.items():
            if cli_key in cli_provided and hasattr(args, cli_key):
                val = getattr(args, cli_key)
                if cli_key in ('device', 'monitor_device') and val is None:
                    val = ''
                config_to_save[config_key] = val
        if config_to_save:
            existing_config = load_config()
            existing_config.update(config_to_save)
            save_config(existing_config)


def _print_input_devices_and_exit():
    """Print available audio input devices and exit."""
    print(f'{ANSI["bold"]}Available audio input devices:{ANSI["reset"]}')
    def_in = -1
    try:
        def_in = sd.default.device[0]
    except Exception:
        pass
    for i, dev in enumerate(sd.query_devices()):
        if dev['max_input_channels'] > 0:
            marker = f'{ANSI["green"]}*{ANSI["reset"]}' if i == def_in else ' '
            print(f'  {marker} [{i}] {dev["name"]}'
                  f' ({dev["max_input_channels"]} ch, {int(dev["default_samplerate"])} Hz){_hostapi_tag(dev)}')
    sys.exit(0)


def _resolve_input_device_settings(args):
    """Resolve input device index/name and adapt zero/unsupported audio parameters."""
    if args.device is None:
        try:
            def_in = sd.default.device[0]
            if def_in == -1:
                for i, d in enumerate(sd.query_devices()):
                    if d['max_input_channels'] > 0:
                        args.device = i
                        break
        except Exception:
            pass

    if args.device is None:
        return

    if isinstance(args.device, str):
        try:
            args.device = int(args.device)
        except (ValueError, TypeError):
            pass

    dev_info = None
    try:
        dev_info = sd.query_devices(args.device, 'input')
    except Exception:
        if isinstance(args.device, str):
            try:
                for i, d in enumerate(sd.query_devices()):
                    if d['max_input_channels'] > 0 and args.device.lower() in d['name'].lower():
                        args.device = i
                        dev_info = d
                        break
            except Exception:
                pass

    if dev_info is None:
        return

    if args.bit_depth == 0:
        args.bit_depth = 24
    if args.sample_rate == 0:
        args.sample_rate = int(dev_info.get('default_samplerate', 48000))
    if args.channels == 0:
        args.channels = min(dev_info.get('max_input_channels', 2), 2)

    if dev_info['max_input_channels'] < args.channels:
        args.channels = max(1, dev_info['max_input_channels'])
        print(f'Notice: adjusted channels to {args.channels} for "{dev_info["name"]}"', file=sys.stderr)
    default_sr = int(dev_info.get('default_samplerate', args.sample_rate))
    if args.sample_rate != default_sr:
        try:
            sd.check_input_settings(device=args.device, channels=args.channels, samplerate=args.sample_rate)
        except Exception:
            args.sample_rate = default_sr


def parse_args():
    class CF(argparse.RawDescriptionHelpFormatter):
        C = ANSI

        def _format_action_invocation(self, action):
            if not action.option_strings:
                return super()._format_action_invocation(action)
            parts = [f'{self.C["cyan"]}{o}{self.C["reset"]}' for o in action.option_strings]
            if action.nargs != 0:
                m = self._get_default_metavar_for_optional(action)
                parts.append(f'{self.C["yellow"]}{m}{self.C["reset"]}')
            return ', '.join(parts)

        def _get_default_metavar(self, action):
            r = super()._get_default_metavar(action)
            return f'{self.C["yellow"]}{r}{self.C["reset"]}' if r else r

        def start_section(self, h):
            super().start_section(f'{self.C["bold"]}{h}{self.C["reset"]}')

    parser = argparse.ArgumentParser(
        description='Record audio from default input with file rotation.',
        formatter_class=CF,
        epilog=f'\n{ANSI["bold"]}Examples:{ANSI["reset"]}\n'
               f'  {ANSI["cyan"]}python audio_recorder.py{ANSI["reset"]}\n'
               f'  {ANSI["cyan"]}python audio_recorder.py -f mp3 -b 192 -l 600{ANSI["reset"]}',
    )
    parser.add_argument('--version', action='version', version=f'blakbox-cli {VERSION}')
    parser.add_argument('-o', '--output', default=None,
                        help='Output filename base (default: {datetime})')
    parser.add_argument('-f', '--file-format', dest='file_format', default=argparse.SUPPRESS,
                        choices=SUPPORTED_FORMATS,
                        help='Output format: wav, mp3, flac, ogg (default: wav)')
    parser.add_argument('-s', '--size', type=parse_size_str, default=argparse.SUPPRESS,
                        help='Max file size in bytes, or with unit like 4GB, 500MB (default: 4000000000)')
    parser.add_argument('-m', '--max-recordings', type=int, default=argparse.SUPPRESS,
                        help='Max number of recording files to keep (default: 4)')
    parser.add_argument('-b', '--bit-rate', type=int, default=argparse.SUPPRESS,
                        help='Bit rate in kbps for compressed formats (default: 320)')
    parser.add_argument('-d', '--bit-depth', type=int, default=argparse.SUPPRESS,
                        choices=[8, 16, 24, 32],
                        help='Bit depth for recording (default: 16)')
    parser.add_argument('-r', '--sample-rate', type=int, default=argparse.SUPPRESS,
                        help='Sample rate in Hz (default: 48000)')
    parser.add_argument('-c', '--channels', type=int, default=argparse.SUPPRESS,
                        help='Number of audio channels (default: 2)')
    parser.add_argument('-l', '--length', type=int, default=argparse.SUPPRESS,
                        help='Max recording length in seconds (0=unlimited, default: 999999)')
    parser.add_argument('--output-dir', default=argparse.SUPPRESS,
                        help='Directory for output files (default: current)')
    parser.add_argument('--device', default=argparse.SUPPRESS,
                        help='Audio input device name or index (default: system default)')
    parser.add_argument('--monitor-device', default=argparse.SUPPRESS,
                        help='Audio output device name or index for monitoring (default: system default output)')
    parser.add_argument('--auto-gain-target', type=float, default=argparse.SUPPRESS,
                        help='Auto-gain target level in dBFS (default: -40.0)')
    parser.add_argument('--auto-gain-deadband', type=float, default=argparse.SUPPRESS,
                        help='Auto-gain deadband width in dB (default: 2.0)')
    parser.add_argument('--list-devices', '--list-device', action='store_true', dest='list_devices',
                        help='List available audio input devices and exit')
    args = parser.parse_args()

    # Track which args were explicitly provided via CLI (before config/defaults)
    cli_provided = set(vars(args).keys())
    _apply_config_and_validate(args, cli_provided)

    if args.list_devices:
        _print_input_devices_and_exit()

    _resolve_input_device_settings(args)

    if args.output is None:
        args.output = datetime.now().strftime('%Y-%m-%d_%H-%M-%S')

    for fmt in SUPPORTED_FORMATS:
        if args.output.lower().endswith(f'.{fmt}'):
            args.output = args.output[:-(len(fmt) + 1)]
            break

    ok, msg = validate_base_name(args.output)
    if not ok:
        print(f'Error: invalid output name "{args.output}": {msg}', file=sys.stderr)
        sys.exit(2)

    out_dir = os.path.abspath(os.path.expanduser(args.output_dir))
    if not os.path.isdir(out_dir):
        print(f'Error: output directory does not exist: {out_dir}', file=sys.stderr)
        sys.exit(1)
    args.output_dir = out_dir

    if args.file_format == 'wav' and args.size > WAV_MAX_FILE_BYTES:
        print(f'{ANSI["yellow"]}Warning: WAV files are limited to 4 GiB; size limit reduced to '
              f'{WAV_MAX_FILE_BYTES} bytes{ANSI["reset"]}', file=sys.stderr)
        args.size = WAV_MAX_FILE_BYTES

    return args


# ---------------------------------------------------------------------------
# Formatting helpers
# ---------------------------------------------------------------------------

def fmt_size(b):
    if b >= 1024 ** 3:
        return f'{b / 1024 ** 3:.2f} GB'
    elif b >= 1024 ** 2:
        return f'{b / 1024 ** 2:.2f} MB'
    elif b >= 1024:
        return f'{b / 1024:.2f} KB'
    return f'{b} B'


def fmt_time(s):
    h = int(s) // 3600
    m = (int(s) % 3600) // 60
    s = int(s) % 60
    return f'{h:02d}:{m:02d}:{s:02d}'


# ---------------------------------------------------------------------------
# Rename prompt (cross-platform line input)
# ---------------------------------------------------------------------------

def _readline_echo(prompt):
    """Read a line with character echo. On Unix, temporarily restores cooked mode."""
    sys.stdout.write(prompt)
    sys.stdout.flush()
    if HAS_MSVCRT and sys.stdin.isatty():
        chars = []
        while True:
            ch = msvcrt.getwch()
            if ch in ('\x00', '\xe0'):
                msvcrt.getwch()  # swallow the scan-code half of arrow/function keys
                continue
            if ch in ('\x03', '\x1b'):  # Ctrl+C / Esc cancel the prompt
                sys.stdout.write('\n')
                sys.stdout.flush()
                return ''
            if ch in ('\r', '\n'):
                sys.stdout.write('\n')
                sys.stdout.flush()
                break
            elif ch == '\x08':  # backspace
                if chars:
                    chars.pop()
                    sys.stdout.write('\b \b')
                    sys.stdout.flush()
            elif ch >= ' ':
                chars.append(ch)
                sys.stdout.write(ch)
                sys.stdout.flush()
        return ''.join(chars)
    else:
        # Piped stdin or Unix:
        if not HAS_MSVCRT and sys.stdin.isatty():
            restore_terminal()
        try:
            line = sys.stdin.readline().rstrip('\r\n')
        finally:
            if not HAS_MSVCRT and sys.stdin.isatty():
                set_raw_terminal()
        return line


def prompt_rename(cur_file):
    """Prompt the user to rename the current recording base name."""
    base = os.path.basename(cur_file)
    for fmt in SUPPORTED_FORMATS:
        if base.lower().endswith(f'.{fmt}'):
            base = base[:-(len(fmt) + 1)]
            break
    print(f'{ANSI["show_cursor"]}', end='')
    print(f'{ANSI["clear"]}{ANSI["home"]}', end='')
    print(f'{ANSI["cyan"]}{"=" * 54}{ANSI["reset"]}')
    print(f'{ANSI["cyan"]}|{ANSI["reset"]}  {ANSI["bold"]}RENAME FILE'
          f'{ANSI["reset"]}{" " * 39}{ANSI["cyan"]}|{ANSI["reset"]}')
    print(f'{ANSI["cyan"]}+{"=" * 52}+{ANSI["reset"]}')
    print()
    print(f'  Current: {ANSI["yellow"]}{base}{ANSI["reset"]}')
    print()
    new_base = _readline_echo(f'  New name: {ANSI["cyan"]}')
    print(f'{ANSI["reset"]}', end='')
    print(f'{ANSI["hide_cursor"]}', end='')
    if not new_base.strip():
        return None  # cancelled
    new_base = new_base.strip()
    for fmt in SUPPORTED_FORMATS:
        if new_base.lower().endswith(f'.{fmt}'):
            new_base = new_base[:-(len(fmt) + 1)]
            break
    return new_base


def _prompt_select_audio_device(
    current_device,
    *,
    title,
    empty_label,
    channel_key,
    default_idx_pos,
    cancel_val,
    empty_returns_default=False,
    allow_cancel_c=False,
):
    """Shared paginated interactive device selector for input and output devices."""
    def _print_header(page_tag=''):
        print(f'{ANSI["show_cursor"]}', end='')
        print(f'{ANSI["clear"]}{ANSI["home"]}', end='')
        print(f'{ANSI["cyan"]}{"=" * 54}{ANSI["reset"]}')
        pad = max(0, 52 - 2 - len(title) - len(page_tag))
        print(f'{ANSI["cyan"]}|{ANSI["reset"]}  {ANSI["bold"]}{title}{page_tag}'
              f'{ANSI["reset"]}{" " * pad}{ANSI["cyan"]}|{ANSI["reset"]}')
        print(f'{ANSI["cyan"]}+{"=" * 52}+{ANSI["reset"]}')
        print()

    _print_header()
    devices = []
    try:
        all_devs = sd.query_devices()
        for i, dev in enumerate(all_devs):
            if dev[channel_key] > 0:
                devices.append((i, dev))
    except Exception as exc:
        print(f'  {ANSI["red"]}Error querying devices: {exc}{ANSI["reset"]}')
        _readline_echo('  Press Enter to continue: ')
        print(f'{ANSI["hide_cursor"]}', end='')
        return cancel_val

    if not devices:
        print(f'  {ANSI["red"]}No {empty_label} devices found.{ANSI["reset"]}')
        _readline_echo('  Press Enter to continue: ')
        print(f'{ANSI["hide_cursor"]}', end='')
        return cancel_val

    curr_idx = None
    if current_device is not None:
        try:
            curr_idx = int(current_device)
        except (ValueError, TypeError):
            for i, dev in devices:
                if str(current_device).lower() in dev['name'].lower():
                    curr_idx = i
                    break
    if curr_idx is None:
        try:
            curr_idx = sd.default.device[default_idx_pos]
        except Exception:
            curr_idx = None

    valid_indices = {i for i, _ in devices}
    if empty_returns_default and (curr_idx is None or curr_idx not in valid_indices):
        curr_idx = devices[0][0]

    PAGE_SIZE = 10
    total_devs = len(devices)
    total_pages = (total_devs + PAGE_SIZE - 1) // PAGE_SIZE
    page = 0

    while True:
        page_tag = f' [Page {page + 1}/{total_pages}]' if total_pages > 1 else ''
        _print_header(page_tag)

        start_i = page * PAGE_SIZE
        end_i = min(total_devs, start_i + PAGE_SIZE)
        print(f'  {ANSI["bold"]}Available audio {empty_label} devices:{ANSI["reset"]}')
        for idx, dev in devices[start_i:end_i]:
            marker = f'{ANSI["green"]}*{ANSI["reset"]}' if idx == curr_idx else ' '
            print(f'  {marker} [{idx}] {dev["name"]}'
                  f' ({dev[channel_key]} ch, {int(dev["default_samplerate"])} Hz){_hostapi_tag(dev)}')
        print()

        if empty_returns_default:
            prompt_txt = (
                f'  Select #, [N]ext/[P]rev page, Enter for default, "c" to cancel: {ANSI["cyan"]}'
                if total_pages > 1 else
                f'  Select output device number [Enter for default, "c" to cancel]: {ANSI["cyan"]}'
            )
        else:
            prompt_txt = (
                f'  Select #, [N]ext/[P]rev page, or Enter to cancel: {ANSI["cyan"]}'
                if total_pages > 1 else
                f'  Select device number [Enter to cancel]: {ANSI["cyan"]}'
            )

        resp = _readline_echo(prompt_txt)
        print(f'{ANSI["reset"]}', end='')
        print(f'{ANSI["hide_cursor"]}', end='')
        resp = resp.strip()
        if allow_cancel_c and resp.lower() in ('c', 'cancel'):
            return cancel_val
        if not resp:
            return curr_idx if empty_returns_default else cancel_val
        if total_pages > 1 and resp.lower() in ('n', 'next'):
            page = (page + 1) % total_pages
            continue
        if total_pages > 1 and resp.lower() in ('p', 'prev', 'previous'):
            page = (page - 1) % total_pages
            continue
        try:
            chosen = int(resp)
            return chosen if chosen in valid_indices else -1
        except ValueError:
            matches = [i for i, dev in devices if resp.lower() in dev['name'].lower()]
            return matches[0] if len(matches) == 1 else -1


def prompt_select_device(current_device=None):
    """Prompt the user to select an input device from available input devices.
    Returns:
        int: Selected device index
        None: Cancelled (keep current device)
        -1: Invalid input
    """
    return _prompt_select_audio_device(
        current_device,
        title='INPUT DEVICE LIST',
        empty_label='input',
        channel_key='max_input_channels',
        default_idx_pos=0,
        cancel_val=None,
    )


def prompt_monitor_warning():
    """Prompt the user with headphone warning before enabling monitor mode."""
    print(f'{ANSI["show_cursor"]}', end='')
    print(f'{ANSI["clear"]}{ANSI["home"]}', end='')
    print(f'{ANSI["cyan"]}{"=" * 54}{ANSI["reset"]}')
    print(f'{ANSI["cyan"]}|{ANSI["reset"]}  {ANSI["bold"]}AUDIO MONITORING WARNING'
          f'{ANSI["reset"]}{" " * 26}{ANSI["cyan"]}|{ANSI["reset"]}')
    print(f'{ANSI["cyan"]}+{"=" * 52}+{ANSI["reset"]}')
    print()
    warning_text = 'Make sure you have headphones on, audio will feedback (noise) loop (echo) if the input (mic) receives (hears) the output (spkr) signal (sound)'
    print(f'  {ANSI["yellow"]}{warning_text}{ANSI["reset"]}')
    print()
    resp = _readline_echo(f'  Enable monitor mode? [y/N]: {ANSI["cyan"]}')
    print(f'{ANSI["reset"]}', end='')
    print(f'{ANSI["hide_cursor"]}', end='')
    return resp.strip().lower() in ('y', 'yes')


def prompt_select_output_device(current_output_device=None):
    """Prompt the user to select an output device from available output devices.
    Returns:
        int: Selected device index
        False: Cancelled (do not enable monitoring)
        -1: Invalid input
    """
    return _prompt_select_audio_device(
        current_output_device,
        title='OUTPUT DEVICE LIST (MONITOR)',
        empty_label='output',
        channel_key='max_output_channels',
        default_idx_pos=1,
        cancel_val=False,
        empty_returns_default=True,
        allow_cancel_c=True,
    )


def prompt_settings(args):
    """Interactive settings menu for runtime-configurable options.
    Returns dict of changed settings, or None if cancelled."""
    print(f'{ANSI["show_cursor"]}', end='')
    print(f'{ANSI["clear"]}{ANSI["home"]}', end='')
    print(f'{ANSI["cyan"]}{"=" * 54}{ANSI["reset"]}')
    print(f'{ANSI["cyan"]}|{ANSI["reset"]}  {ANSI["bold"]}SETTINGS'
          f'{ANSI["reset"]}{" " * 42}{ANSI["cyan"]}|{ANSI["reset"]}')
    print(f'{ANSI["cyan"]}+{"=" * 52}+{ANSI["reset"]}')
    print()

    # Settings that can be changed at runtime
    settings = [
        ('auto_gain_target', 'Auto-gain target (dBFS)', args.auto_gain_target,
         'Target level for auto-gain. Range: -80 to 0', -80.0, 0.0),
        ('auto_gain_deadband', 'Auto-gain deadband (dB)', args.auto_gain_deadband,
         'Deadband width around target. Range: 0.5 to 20', 0.5, 20.0),
        ('bit_rate', 'Bit rate (kbps)', args.bit_rate,
         'Compressed formats only. Applies to next file. Range: 32-500', 32, 500),
        ('size', 'Max file size', fmt_size(args.size),
         'Applies to next file. e.g. 500MB, 2GB, 1GiB. Range: >0', None, None),
        ('max_recordings', 'Max files to keep', args.max_recordings,
         'Applies immediately. Range: 1-100', 1, 100),
    ]

    for i, (key, label, current, help_text, min_val, max_val) in enumerate(settings):
        print(f'  {ANSI["yellow"]}[{i+1}]{ANSI["reset"]} {ANSI["white"]}{label}{ANSI["reset"]}: '
              f'{ANSI["cyan"]}{current}{ANSI["reset"]}  {ANSI["dim"]}({help_text}){ANSI["reset"]}')

    print()
    print(f'  {ANSI["dim"]}Enter number to edit, [S]ave to config, [Enter] to cancel{ANSI["reset"]}')

    changes = {}
    while True:
        resp = _readline_echo(f'  Choice: {ANSI["cyan"]}')
        print(f'{ANSI["reset"]}', end='')
        resp = resp.strip().lower()

        if not resp or resp in ('c', 'cancel'):
            print(f'{ANSI["hide_cursor"]}', end='')
            return None

        if resp in ('s', 'save'):
            if changes:
                # Save to config file
                config_to_save = {}
                key_map = {
                    'auto_gain_target': 'auto_gain_target',
                    'auto_gain_deadband': 'auto_gain_deadband',
                    'bit_rate': 'bit_rate',
                    'size': 'size',
                    'max_recordings': 'max_recordings',
                }
                for k, v in changes.items():
                    if k in key_map:
                        config_to_save[key_map[k]] = v
                if config_to_save:
                    existing_config = load_config()
                    existing_config.update(config_to_save)
                    save_config(existing_config)
                    print(f'  {ANSI["green"]}Settings saved to config file.{ANSI["reset"]}')
                    time.sleep(0.5)
            print(f'{ANSI["hide_cursor"]}', end='')
            return changes

        try:
            idx = int(resp) - 1
            if 0 <= idx < len(settings):
                key, label, current, help_text, min_val, max_val = settings[idx]
                if key == 'size':
                    # Special handling for size with units
                    val_str = _readline_echo(f'  New {label} [{current}]: {ANSI["cyan"]}')
                    print(f'{ANSI["reset"]}', end='')
                    val_str = val_str.strip()
                    if val_str:
                        try:
                            new_val = parse_size_str(val_str)
                            if new_val > 0:
                                changes[key] = new_val
                                # Update args for immediate display
                                if key == 'size':
                                    args.size = new_val
                                settings[idx] = (key, label, fmt_size(new_val), help_text, min_val, max_val)
                                print(f'  {ANSI["green"]}Updated.{ANSI["reset"]}')
                            else:
                                print(f'  {ANSI["red"]}Value must be > 0.{ANSI["reset"]}')
                        except Exception:
                            print(f'  {ANSI["red"]}Invalid size format. Use e.g. 500MB, 2GB, 1GiB.{ANSI["reset"]}')
                else:
                    val_str = _readline_echo(f'  New {label} [{current}]: {ANSI["cyan"]}')
                    print(f'{ANSI["reset"]}', end='')
                    val_str = val_str.strip()
                    if val_str:
                        try:
                            if key in ('auto_gain_target', 'auto_gain_deadband', 'bit_rate'):
                                new_val = float(val_str) if key in ('auto_gain_target', 'auto_gain_deadband') else int(val_str)
                            else:
                                new_val = int(val_str)

                            # Validate range
                            if min_val is not None and new_val < min_val:
                                print(f'  {ANSI["red"]}Value must be >= {min_val}.{ANSI["reset"]}')
                                continue
                            if max_val is not None and new_val > max_val:
                                print(f'  {ANSI["red"]}Value must be <= {max_val}.{ANSI["reset"]}')
                                continue

                            changes[key] = new_val
                            # Update args for immediate display
                            setattr(args, key, new_val)
                            settings[idx] = (key, label, str(new_val), help_text, min_val, max_val)
                            print(f'  {ANSI["green"]}Updated.{ANSI["reset"]}')
                        except ValueError:
                            print(f'  {ANSI["red"]}Invalid number.{ANSI["reset"]}')
            else:
                print(f'  {ANSI["red"]}Invalid choice. Enter 1-{len(settings)}.{ANSI["reset"]}')
        except ValueError:
            print(f'  {ANSI["red"]}Invalid input.{ANSI["reset"]}')

        # Redraw menu
        print(f'{ANSI["clear"]}{ANSI["home"]}', end='')
        print(f'{ANSI["cyan"]}{"=" * 54}{ANSI["reset"]}')
        print(f'{ANSI["cyan"]}|{ANSI["reset"]}  {ANSI["bold"]}SETTINGS'
              f'{ANSI["reset"]}{" " * 42}{ANSI["cyan"]}|{ANSI["reset"]}')
        print(f'{ANSI["cyan"]}+{"=" * 52}+{ANSI["reset"]}')
        print()
        for i, (key, label, current, help_text, min_val, max_val) in enumerate(settings):
            print(f'  {ANSI["yellow"]}[{i+1}]{ANSI["reset"]} {ANSI["white"]}{label}{ANSI["reset"]}: '
                  f'{ANSI["cyan"]}{current}{ANSI["reset"]}  {ANSI["dim"]}({help_text}){ANSI["reset"]}')
        print()
        print(f'  {ANSI["dim"]}Enter number to edit, [S]ave to config, [Enter] to cancel{ANSI["reset"]}')


class AudioOutputStream:
    """Audio output stream using PortAudio callback and thread-safe queue.
    Prevents blocking the main recording loop and works with all host APIs (e.g. WDM-KS).
    """
    def __init__(self, samplerate, channels, dtype, device=None, max_queue=10):
        self.samplerate = samplerate
        self.channels = channels
        self.dtype = dtype
        if isinstance(device, str):
            try:
                device = int(device)
            except (ValueError, TypeError):
                pass
        self.device = device
        self._queue = queue.Queue(maxsize=max_queue)
        self._underflow = False
        self._remainder = np.empty((0, channels), dtype=dtype)

        def _callback(outdata, frames, time_info, status):
            if status:
                self._underflow = True
            written = 0
            if len(self._remainder) > 0:
                take = min(frames, len(self._remainder))
                outdata[:take] = self._remainder[:take]
                self._remainder = self._remainder[take:]
                written += take

            while written < frames:
                try:
                    chunk = self._queue.get_nowait()
                    need = frames - written
                    if len(chunk) <= need:
                        outdata[written:written + len(chunk)] = chunk
                        written += len(chunk)
                    else:
                        outdata[written:frames] = chunk[:need]
                        self._remainder = chunk[need:]
                        written = frames
                except queue.Empty:
                    outdata[written:] = 0
                    break

        self._stream = sd.OutputStream(
            samplerate=samplerate,
            channels=channels,
            dtype=dtype,
            device=device,
            callback=_callback
        )

    def write(self, data):
        """Non-blocking write: enqueue audio data; drop frame if queue is full."""
        try:
            self._queue.put_nowait(data.copy())
        except queue.Full:
            pass

    def start(self):
        self._stream.start()

    def stop(self):
        self._stream.stop()

    def close(self):
        self._stream.close()

    def __enter__(self):
        self.start()
        return self

    def __exit__(self, *args):
        self.stop()
        self.close()


def open_monitor_stream(sr, ch, dt, device=None):
    """Open an AudioOutputStream on the default or specified output device for real-time monitoring.
    Returns (stream, out_channels).
    """
    for test_ch in (ch, 2, 1):
        try:
            stream = AudioOutputStream(samplerate=sr, channels=test_ch, dtype=dt, device=device)
            stream.start()
            return stream, test_ch
        except Exception:
            continue
    raise RuntimeError('Could not open output audio device for monitoring')


def write_monitor_audio(monitor_stream, monitor_channels, data, bit_depth=16):
    """Write audio data to monitor stream, adjusting channel layout and bit-depth if needed."""
    if monitor_stream is None:
        return
    # If 24-bit audio in int32 container, shift left to full 32-bit for PortAudio output
    if bit_depth == 24 and data.dtype == np.int32:
        mdata = (data.astype(np.int64) << 8).clip(-2147483648, 2147483647).astype(np.int32)
    else:
        mdata = data
    if mdata.ndim == 1:
        if monitor_channels == 2:
            mdata = np.column_stack([mdata, mdata])
        else:
            mdata = mdata
    else:
        if monitor_channels == 2 and mdata.shape[1] == 1:
            mdata = np.repeat(mdata, 2, axis=1)
        elif monitor_channels == 1 and mdata.shape[1] > 1:
            # Average channels cleanly rather than dropping right channel
            mdata = np.rint(np.mean(mdata.astype(np.float64), axis=1, keepdims=True)).astype(mdata.dtype)
        else:
            mdata = mdata
    if mdata.ndim == 2 and mdata.shape[1] > monitor_channels:
        mdata = mdata[:, :monitor_channels]
    monitor_stream.write(mdata)


class AudioInputStream:
    """Audio input stream using a PortAudio callback and thread-safe queue.
    Provides identical API to sd.InputStream (read, start, stop, close, context manager)
    while working on all host APIs including Windows WDM-KS (where blocking read() fails).
    """
    def __init__(self, samplerate, channels, dtype, blocksize, device=None, bit_depth=16):
        self.samplerate = samplerate
        self.channels = channels
        self.dtype = dtype
        self.blocksize = blocksize
        self.bit_depth = bit_depth
        if isinstance(device, str):
            try:
                device = int(device)
            except (ValueError, TypeError):
                pass
        self.device = device
        self._queue = queue.Queue(maxsize=MAX_INPUT_QUEUE_CHUNKS)
        self._overflow = False
        self._paused = False
        self._drops = 0

        def _callback(indata, frames, time_info, status):
            if status:
                self._overflow = True
                self._drops += 1
            if not self._paused:
                chunk = indata.copy()
                if self.bit_depth == 24 and chunk.dtype == np.int32:
                    chunk = (chunk >> 8).astype(np.int32)
                try:
                    self._queue.put_nowait(chunk)
                except queue.Full:
                    # Consumer stalled: drop (and report) rather than grow without bound.
                    self._overflow = True
                    self._drops += 1

        self._stream = sd.InputStream(
            samplerate=samplerate,
            channels=channels,
            dtype=dtype,
            blocksize=blocksize,
            device=device,
            callback=_callback
        )

    def pause(self):
        self._paused = True
        while not self._queue.empty():
            try:
                self._queue.get_nowait()
            except queue.Empty:
                break

    def resume(self):
        while not self._queue.empty():
            try:
                self._queue.get_nowait()
            except queue.Empty:
                break
        self._paused = False

    def start(self):
        self._stream.start()

    def stop(self):
        self._stream.stop()

    def close(self):
        self._stream.close()

    def __enter__(self):
        self.start()
        return self

    def __exit__(self, *args):
        self.stop()
        self.close()

    def drain(self):
        """Remove and return every chunk currently queued (call after stop())."""
        chunks = []
        while True:
            try:
                chunks.append(self._queue.get_nowait())
            except queue.Empty:
                return chunks

    def wait_for_data(self, timeout=3.0):
        """Block until one chunk arrives (and discard it). False if none arrived."""
        try:
            self._queue.get(timeout=timeout)
            return True
        except queue.Empty:
            return False

    def read(self, blocksize):
        try:
            data = self._queue.get(timeout=2.0)
            ov = self._overflow
            self._overflow = False
            return data, ov
        except queue.Empty:
            self._drops += 1
            return np.zeros((blocksize, self.channels), dtype=self.dtype), True


def handle_device_switch(st, args, current_stream, sr, ch, dt, bs, before_switch=None):
    """Handle device selection prompt and stream restart if requested.
    Always triggers a New File upon successful device switch to cleanly handle
    mismatched sample rates, channel layouts, and stream continuity.

    If `before_switch(old_stream)` is given it is called once the target device
    is validated, after the old stream has been stopped but before it is closed.
    The recorder uses it to flush the audio still queued from the old device into
    the current file and finalize that file (container footer / ffmpeg trailer),
    exactly like [N]ew. A new file is then always started, whatever the outcome.
    """
    if not st.select_device:
        return current_stream
    st.select_device = False
    new_dev = prompt_select_device(args.device)
    st._drawn = False
    if new_dev is None:
        return current_stream
    if new_dev == -1:
        st.error_msg = 'Invalid device selection'
        return current_stream

    curr_int = None
    if args.device is not None:
        try:
            curr_int = int(args.device)
        except (ValueError, TypeError):
            pass
    if new_dev == args.device or (curr_int is not None and new_dev == curr_int):
        return current_stream

    try:
        dev_info = sd.query_devices(new_dev, 'input')
        max_in = dev_info.get('max_input_channels', 0)
        if max_in <= 0:
            st.error_msg = 'Device has no input channels'
            return current_stream
    except Exception as exc:
        st.error_msg = f'Invalid device: {exc}'
        return current_stream

    orig_ch = getattr(args, '_orig_channels', args.channels)
    target_ch = min(orig_ch, dev_info['max_input_channels'])
    default_sr = int(dev_info.get('default_samplerate', args.sample_rate))
    target_sr = args.sample_rate
    try:
        sd.check_input_settings(device=new_dev, channels=target_ch, samplerate=target_sr)
    except Exception:
        target_sr = default_sr
        try:
            sd.check_input_settings(device=new_dev, channels=target_ch, samplerate=target_sr)
        except Exception as exc:
            st.error_msg = f'Device settings unsupported: {exc}'
            return current_stream

    target_bs = int(target_sr * CHUNK_DURATION)

    if current_stream is not None:
        try:
            current_stream.stop()
        except Exception:
            pass
        if before_switch is not None:
            try:
                before_switch(current_stream)
            except Exception as exc:
                st.error_msg = f'Could not finalize file before switch: {exc}'
        try:
            current_stream.close()
        except Exception:
            pass

    try:
        new_stream = AudioInputStream(samplerate=target_sr, channels=target_ch, dtype=dt,
                                      blocksize=target_bs, device=new_dev, bit_depth=args.bit_depth)
        new_stream.start()
        args.device = new_dev
        args.channels = target_ch
        args.sample_rate = target_sr
        st._cached_dev_str = None
        st.error_msg = None
        # Always trigger New File on device switch
        st.new_file = True
        return new_stream
    except Exception as exc:
        st.error_msg = f'Failed to switch device: {exc}'
        if before_switch is not None:
            st.new_file = True  # the previous file was already finalized
        try:
            restored_stream = AudioInputStream(samplerate=sr, channels=ch, dtype=dt,
                                                blocksize=bs, device=args.device, bit_depth=args.bit_depth)
            restored_stream.start()
            return restored_stream
        except Exception:
            return None


def handle_monitor_toggle(st, monitor_stream, sr, ch, dt):
    """Handle monitor toggle and prompt. Returns (monitor_stream, monitor_channels)."""
    if not st.toggle_monitor:
        out_ch = getattr(monitor_stream, 'channels', ch)
        return monitor_stream, out_ch
    st.toggle_monitor = False
    if st.monitor:
        st.monitor = False
        if monitor_stream is not None:
            try:
                monitor_stream.stop()
                monitor_stream.close()
            except Exception:
                pass
            monitor_stream = None
        st._drawn = False
        return None, ch
    else:
        confirmed = prompt_monitor_warning()
        st._drawn = False
        if not confirmed:
            st.monitor = False
            return None, ch

        chosen_out = prompt_select_output_device(st.monitor_device)
        st._drawn = False
        if chosen_out is False:
            st.monitor = False
            return None, ch
        if chosen_out == -1:
            st.monitor = False
            st.error_msg = 'Invalid output device selection'
            return None, ch

        st.monitor_device = chosen_out
        try:
            stream, out_ch = open_monitor_stream(sr, ch, dt, device=st.monitor_device)
            st.monitor = True
            st.error_msg = None
            return stream, out_ch
        except Exception as exc:
            st.monitor = False
            st.error_msg = f'Monitor error: {exc}'
            return None, ch


# ---------------------------------------------------------------------------
# Disk / filesystem helpers
# ---------------------------------------------------------------------------

def get_disk_info(path='.'):
    total, used, free = shutil.disk_usage(path)
    return total, used, free


def _get_file_size(path):
    """Return file size in bytes, 0 on any error."""
    try:
        return os.path.getsize(path) if os.path.exists(path) else 0
    except OSError:
        return 0


# ---------------------------------------------------------------------------
# Progress / level bar renderers
# ---------------------------------------------------------------------------

def pbar(frac, width=26):
    """Render a progress bar. frac is 0.0–1.0."""
    f = int(width * min(1.0, max(0.0, frac)))
    return '#' * f + '-' * (width - f)


def lvl_bar(db, width=20):
    n = 0 if db < -60 else 1 if db > 0 else (db + 60) / 60
    f = int(width * n)
    return '#' * f + '-' * (width - f)


def sparkline(levels, width=28):
    if not levels:
        return ' ' * width
    chars = '._-+=*^#'
    mn, mx = min(levels), max(levels)
    rng = mx - mn if mx != mn else 1
    return ''.join(chars[int((l - mn) / rng * (len(chars) - 1))]
                   for l in levels[-width:])


# ---------------------------------------------------------------------------
# File rotation helpers  (BUG-01 fix: monotonic index to avoid overwrites)
# ---------------------------------------------------------------------------

def _parse_index(path, base, fmt):
    """Extract the numeric suffix from a rotated filename, or None."""
    name = os.path.splitext(os.path.basename(path))[0]
    prefix = f'{base}_'
    if not name.startswith(prefix):
        return None
    suffix = name[len(prefix):]
    if not suffix.isdigit():
        return None
    return int(suffix)


def _indexed_files(base, fmt, out_dir):
    """Return [(index, path)] of files named exactly '{base}_{NNNN}.{fmt}', sorted by index.

    The glob pattern is escaped, and files whose suffix is not a pure number
    (e.g. 'rec_backup.wav' when base is 'rec') are never returned.
    """
    pattern = os.path.join(glob.escape(out_dir), f'{glob.escape(base)}_*.{glob.escape(fmt)}')
    found = []
    for f in glob.glob(pattern):
        idx = _parse_index(f, base, fmt)
        if idx is not None:
            found.append((idx, f))
    found.sort()
    return found


def cleanup_oldest(base, fmt, out_dir, max_r):
    files = [f for _, f in _indexed_files(base, fmt, out_dir)]
    while len(files) >= max_r:
        try:
            os.remove(files[0])
        except OSError:
            pass
        files.pop(0)


def next_filename(base, fmt, out_dir):
    """Return the next output path using a monotonic index.

    Finds the highest existing index and adds 1, so rotation after cleanup
    never collides with a file that was just kept (fixes BUG-01 data-loss).
    """
    existing = _indexed_files(base, fmt, out_dir)
    max_idx = existing[-1][0] if existing else 0
    return os.path.join(out_dir, f'{base}_{max_idx + 1:04d}.{fmt}')


# ---------------------------------------------------------------------------
# Audio processing
# ---------------------------------------------------------------------------

def pack_int24(data):
    """Convert int32 array (24-bit signed values) to 24-bit little-endian byte string (3 bytes/sample)."""
    d = np.clip(np.nan_to_num(np.asarray(data).reshape(-1), nan=0.0), -8388608, 8388607).astype(np.int32)
    b0 = (d & 0xFF).astype(np.uint8)
    b1 = ((d >> 8) & 0xFF).astype(np.uint8)
    b2 = ((d >> 16) & 0xFF).astype(np.uint8)
    out = np.empty(d.size * 3, dtype=np.uint8)
    out[0::3] = b0
    out[1::3] = b1
    out[2::3] = b2
    return out.tobytes()


def pack_pcm_bytes(data, bd, unsigned_8bit=False):
    """Serialize audio array into explicit little-endian PCM byte string for given bit depth."""
    if bd == 24:
        return pack_int24(data)
    elif bd == 8:
        if unsigned_8bit:
            return np.clip(data.astype(np.int16) + 128, 0, 255).astype(np.uint8).tobytes()
        return np.asarray(data, dtype=np.int8).tobytes()
    elif bd == 16:
        return np.asarray(data, dtype='<i2').tobytes()
    elif bd == 32:
        return np.asarray(data, dtype='<i4').tobytes()
    return data.tobytes()


def write_wav_frames(wf, data, bd):
    """Write audio frames to an open wave.Wave_write, handling 8-bit and 24-bit correctly."""
    wf.writeframes(pack_pcm_bytes(data, bd, unsigned_8bit=True))


def apply_gain(data, gain, bit_depth=None, prev_gain=None):
    """Apply gain with round-to-nearest-even quantization and optional smooth envelope ramping."""
    if prev_gain is None:
        prev_gain = gain
    if gain == 1.0 and prev_gain == 1.0:
        return data
    if len(data) == 0:
        return data
    if bit_depth is not None and bit_depth in (8, 16, 24, 32):
        mn = -(2 ** (bit_depth - 1))
        mx = (2 ** (bit_depth - 1)) - 1
    else:
        mn = np.iinfo(data.dtype).min
        mx = np.iinfo(data.dtype).max
    f = data.astype(np.float64)
    if prev_gain != gain:
        # Smooth linear gain ramp over initial ~21ms (up to 1024 frames) to prevent boundary clicks
        ramp_len = min(len(f), 1024)
        envelope = np.full(len(f), gain, dtype=np.float64)
        envelope[:ramp_len] = np.linspace(prev_gain, gain, ramp_len, endpoint=True)
        if f.ndim > 1:
            envelope = envelope[:, np.newaxis]
        d = np.nan_to_num(f * envelope, nan=0.0)
    else:
        d = np.nan_to_num(f * gain, nan=0.0)
    return np.clip(np.rint(d), mn, mx).astype(data.dtype)


def rms_db(data, bit_depth):
    if len(data) == 0:
        return -100.0
    mx = float(2 ** (bit_depth - 1))
    f = data.astype(np.float64) / mx
    r = np.sqrt(np.mean(f ** 2))
    return 20.0 * np.log10(r) if r > 1e-10 else -100.0


def get_audio_dtype(bd):
    """Return numpy dtype for given bit depth."""
    if bd == 8:
        return np.int8
    elif bd == 16:
        return np.int16
    elif bd in (24, 32):
        return np.int32
    return np.int16


def get_ffmpeg_fmt(bd):
    """Return ffmpeg PCM input format string for given bit depth."""
    return {8: 's8', 16: 's16le', 24: 's24le', 32: 's32le'}.get(bd, 's16le')


def build_ffmpeg_cmd(fmt, out_path, br, sr, ch, bd):
    """Build the ffmpeg command list for streaming encode from stdin."""
    infmt = get_ffmpeg_fmt(bd)
    base = ['ffmpeg', '-y', '-loglevel', 'error', '-f', infmt, '-ar', str(sr), '-ac', str(ch), '-i', '-']
    if fmt == 'mp3':
        eff_br = max(32, min(320, int(br)))
        extra = []
        if sr not in MP3_SAMPLE_RATES:
            extra += ['-ar', str(min(MP3_SAMPLE_RATES, key=lambda r: abs(r - sr)))]
        if ch > 2:
            extra += ['-ac', '2']
        return base + ['-c:a', 'libmp3lame', '-b:a', f'{eff_br}k', '-compression_level', '2'] + extra + [out_path]
    elif fmt == 'flac':
        flac_opts = ['-c:a', 'flac', '-compression_level', '5']
        if bd == 32:
            flac_opts += ['-strict', '-2']
        return base + flac_opts + [out_path]
    elif fmt == 'ogg':
        # Clamp bitrate to libvorbis supported range for channel count and sample rate
        max_br = 240 if ch == 1 else 320
        min_br = 32
        if sr <= 8000:
            max_br = 32
        elif sr <= 24000:
            max_br = 64 if ch == 1 else 160
            min_br = 48
        else:
            min_br = 48
        eff_br = max(min_br, min(max_br, int(br)))
        return base + ['-c:a', 'libvorbis', '-b:a', f'{eff_br}k', out_path]
    raise ValueError(f'Unsupported format: {fmt}')


# ---------------------------------------------------------------------------
# UI state
# ---------------------------------------------------------------------------

class UIState:
    def __init__(self):
        self.running = True
        self.new_file = False
        self.rename = False
        self.select_device = False
        self.toggle_monitor = False
        self.monitor = False
        self.monitor_device = None
        self.gain = 1.0
        self.auto_gain = 0        # 0=off, 1=normal, 2=fast
        self.levels = []
        self.current_db = -100.0
        self.peak_db = -100.0
        self.total_bytes = 0      # completed-file bytes; current file added on stop
        self.clipping = 0
        self.drops = 0
        self.blank = False
        self.paused = False       # pause/resume state
        self.show_settings = False  # settings menu flag
        self._error_msg = None
        self._error_time = 0.0
        self.error_msg = None     # transient error string shown in HUD
        self.fatal_msg = None     # reason recording was halted (shown in session summary)
        self.files_created = []   # all output paths opened this session
        self._drawn = False
        self._last_disk_info = None
        self._last_disk_time = 0
        self._cached_dev = -999
        self._cached_dev_str = 'Default'

    @property
    def error_msg(self):
        return self._error_msg

    @error_msg.setter
    def error_msg(self, value):
        self._error_msg = value
        self._error_time = time.time()

    def expire_error(self):
        """Clear a transient error once it has been visible long enough."""
        if self._error_msg and time.time() - self._error_time > ERROR_DISPLAY_SECONDS:
            self._error_msg = None

    def gain_db(self):
        return 20 * np.log10(self.gain) if self.gain > 0 else -100.0

    def _handle_key(self, k):
        """Apply a single key press (str, already decoded)."""
        # Boss mode hides the UI, so ignore keys that would open a visible prompt.
        if self.blank and k in ('r', 'R', 'd', 'D', 'm', 'M', 's', 'S'):
            return
        if k in ('q', 'Q'):
            self.running = False
        elif k in ('n', 'N'):
            self.new_file = True
        elif k in ('+', '='):
            new_db = min(30.0, round(self.gain_db(), 1) + 1.0)
            self.gain = 10.0 ** (new_db / 20.0)
        elif k in ('-', '_'):
            new_db = max(-30.0, round(self.gain_db(), 1) - 1.0)
            self.gain = 10.0 ** (new_db / 20.0)
        elif k == '0':
            self.gain = 1.0          # reset to unity (0 dB)
        elif k in ('a', 'A'):
            self.auto_gain = (self.auto_gain + 1) % 3
        elif k in ('r', 'R'):
            self.rename = True
        elif k in ('d', 'D'):
            self.select_device = True
        elif k in ('m', 'M'):
            self.toggle_monitor = True
        elif k in ('p', 'P'):
            self.paused = not self.paused
        elif k in ('s', 'S'):
            self.show_settings = True
        elif k == 'B':
            self.blank = True        # Shift+B -> boss mode
        elif k == 'b':
            self.blank = False       # b -> unblank
            self._drawn = False

    def read_key(self):
        """Drain all pending key presses without blocking."""
        if HAS_MSVCRT:
            while msvcrt.kbhit():
                k = msvcrt.getch()
                if k in (b'\x00', b'\xe0'):
                    # Arrow / function key: swallow the scan-code byte
                    if msvcrt.kbhit():
                        msvcrt.getch()
                    continue
                self._handle_key(k.decode('latin-1'))
        elif HAS_SELECT:
            try:
                fd = sys.stdin.fileno()
                # Read from the raw fd: select() ignores TextIOWrapper buffering.
                while _select_mod.select([fd], [], [], 0)[0]:
                    data = os.read(fd, 64)
                    if not data:
                        break
                    for ch in data.decode('utf-8', errors='ignore'):
                        self._handle_key(ch)
            except Exception:
                pass


# ---------------------------------------------------------------------------
# HUD rendering
# ---------------------------------------------------------------------------

def draw_hud(S, args, cur_file, cur_size, size_lim, elapsed, total_override=None):
    now = time.time()
    if S._last_disk_info is None or now - S._last_disk_time > 5:
        S._last_disk_info = get_disk_info(args.output_dir)
        S._last_disk_time = now
    total_disk, _, free = S._last_disk_info

    # Emergency disk space guard (< 50MB halts recording cleanly)
    MIN_DISK_FREE_BYTES = 50 * 1024 * 1024
    if free < MIN_DISK_FREE_BYTES:
        S.error_msg = f'CRITICAL: Low disk space ({fmt_size(free)} free)! Halting recording.'
        S.fatal_msg = S.error_msg
        S.running = False

    base = os.path.basename(cur_file)
    free_pct = (free / total_disk * 100) if total_disk > 0 else 100.0
    disk_used_frac = (total_disk - free) / total_disk if total_disk > 0 else 0.0
    size_frac = min(1.0, cur_size / size_lim) if size_lim > 0 else 0.0
    total_shown = total_override if total_override is not None else S.total_bytes

    if S.blank:
        print(f'{ANSI["clear"]}{ANSI["home"]}', end='', flush=True)
        pct_disp = f'{size_frac * 100:.0f}%'
        print(f'{ANSI["bold"]}{ANSI["white"]}{pct_disp}{ANSI["reset"]}'
              f'  {ANSI["dim"]}[b] unblank{ANSI["reset"]}', end='', flush=True)
        S._drawn = True
        return

    if args.device != S._cached_dev:
        S._cached_dev = args.device
        if args.device is None:
            S._cached_dev_str = 'Default'
        else:
            try:
                d_info = sd.query_devices(args.device, 'input')
                S._cached_dev_str = f"[{args.device}] {d_info['name']}"
            except Exception:
                S._cached_dev_str = str(args.device)
        if len(S._cached_dev_str) > 22:
            S._cached_dev_str = S._cached_dev_str[:19] + '...'
    dev_str = S._cached_dev_str
    mon_status = 'ON' if S.monitor else 'OFF'
    mon_color = ANSI['green'] if S.monitor else ANSI['dim']

    lb = lvl_bar(S.current_db)
    sp = sparkline(S.levels)
    gb = S.gain_db()
    gc = ANSI['red'] if abs(gb) > 24 else ANSI['yellow'] if abs(gb) > 12 else ANSI['green']
    bc = ANSI['green'] if size_frac < 0.80 else ANSI['yellow'] if size_frac < 0.95 else ANSI['red']
    lc = ANSI['green'] if S.current_db < -6 else ANSI['yellow'] if S.current_db < -3 else ANSI['red']
    pc = ANSI['green'] if S.peak_db < -3 else ANSI['yellow'] if S.peak_db < 0 else ANSI['red']
    dc = ANSI['red'] if free_pct < 10 else ANSI['yellow'] if free_pct < 30 else ANSI['blue']
    if S.auto_gain == 2:
        ac, ag_str = ANSI['red'], 'AUTO 2x'
    elif S.auto_gain == 1:
        ac, ag_str = ANSI['green'], 'AUTO'
    else:
        ac, ag_str = ANSI['dim'], 'OFF'
    cl = ANSI['red'] if S.clipping > 0 else ANSI['dim']
    rec_label = 'PAUSED' if S.paused else 'RECORDING'
    rec_color = ANSI['yellow'] if S.paused else ANSI['red']
    drop_str = f'  {ANSI["red"]}Drop: {S.drops}{ANSI["reset"]}' if S.drops > 0 else ''

    lines = [
        f'{ANSI["cyan"]}{"=" * 54}{ANSI["reset"]}',
        f'{ANSI["cyan"]}|{ANSI["reset"]}  {ANSI["bold"]}{rec_color}*{ANSI["reset"]}'
        f'  {ANSI["bold"]}{rec_label}{ANSI["reset"]}{" " * (47 - len(rec_label))}{ANSI["cyan"]}|{ANSI["reset"]}',
        f'{ANSI["cyan"]}+{"=" * 52}+{ANSI["reset"]}',
        '',
        f'  {ANSI["white"]}Format{ANSI["reset"]}: {ANSI["yellow"]}{args.file_format.upper():5s}{ANSI["reset"]}'
        f'  {ANSI["white"]}Bit{ANSI["reset"]}: {args.bit_depth}-bit'
        f'  {ANSI["white"]}Rate{ANSI["reset"]}: {args.sample_rate}Hz'
        f'  {ANSI["white"]}Ch{ANSI["reset"]}: {args.channels}',
        f'  {ANSI["white"]}File{ANSI["reset"]}: {ANSI["cyan"]}{base}{ANSI["reset"]}',
        f'  {ANSI["white"]}Dev{ANSI["reset"]}:  {ANSI["cyan"]}{dev_str}{ANSI["reset"]}'
        f'  {ANSI["white"]}Monitor{ANSI["reset"]}: {mon_color}{mon_status}{ANSI["reset"]}',
        '',
        f'  {ANSI["white"]}Size{ANSI["reset"]}  [{bc}{pbar(size_frac)}{ANSI["reset"]}]'
        f' {bc}{size_frac * 100:.1f}%{ANSI["reset"]}',
        f'         {fmt_size(cur_size)} / {fmt_size(size_lim)}',
        '',
        f'  {ANSI["white"]}Disk{ANSI["reset"]}  [{dc}{pbar(disk_used_frac)}{ANSI["reset"]}]'
        f' {dc}{fmt_size(free)}{ANSI["reset"]} free',
        f'         {fmt_size(total_disk)} total',
        '',
        f'  {ANSI["white"]}Level{ANSI["reset"]} [{lc}{lb}{ANSI["reset"]}] {lc}{S.current_db:.1f} dB{ANSI["reset"]}',
        f'  {ANSI["white"]}Peak{ANSI["reset"]}  [{pc}{lvl_bar(S.peak_db)}{ANSI["reset"]}] {pc}{S.peak_db:.1f} dB{ANSI["reset"]}',
        f'  {ANSI["white"]}Wave{ANSI["reset"]}  {ANSI["magenta"]}{sp}{ANSI["reset"]}',
        f'  {ANSI["white"]}Gain{ANSI["reset"]}  {gc}{gb:+.1f} dB{ANSI["reset"]}  (x{S.gain:.2f})'
        f'  {ac}{ag_str}{ANSI["reset"]}',
        f'  {ANSI["white"]}Clip{ANSI["reset"]}  {cl}{S.clipping}{ANSI["reset"]}{drop_str}',
        '',
        f'  {ANSI["white"]}Time{ANSI["reset"]}  {ANSI["green"]}{fmt_time(elapsed)}{ANSI["reset"]}',
        f'  {ANSI["white"]}Total{ANSI["reset"]} {fmt_size(total_shown)}',
        '',
    ]
    if S.error_msg:
        lines.append(f'  {ANSI["red"]}! {S.error_msg}{ANSI["reset"]}')
        lines.append('')
    lines += [
        f'  {ANSI["green"]}[Q]{ANSI["reset"]}uit'
        f'  {ANSI["cyan"]}[N]{ANSI["reset"]}ew'
        f'  {ANSI["yellow"]}[+]{ANSI["reset"]}/{ANSI["yellow"]}[-]{ANSI["reset"]}Gain'
        f'  {ANSI["dim"]}[0]{ANSI["reset"]}Reset'
        f'  {ANSI["magenta"]}[A]{ANSI["reset"]}uto'
        f'  {ANSI["blue"]}[R]{ANSI["reset"]}ename',
        f'  {ANSI["cyan"]}[D]{ANSI["reset"]}evice'
        f'  {ANSI["yellow"]}[M]{ANSI["reset"]}onitor'
        f'  {ANSI["dim"]}[P]{ANSI["reset"]}ause/Resume'
        f'  {ANSI["dim"]}[B]{ANSI["reset"]}lank(boss)'
        f'  {ANSI["blue"]}[S]{ANSI["reset"]}ettings'
       # f'{ANSI["cyan"]}{"-" * 54}{ANSI["reset"]}',
    ]

    print(f'{ANSI["clear"]}{ANSI["home"]}' + '\n'.join(lines), end='', flush=True)
    S._drawn = True


def draw_startup(args):
    while True:
        print(f'{ANSI["clear"]}{ANSI["home"]}', end='')
        title = f'BLAKBOX AUDIO RECORDER  v{VERSION}'
        pad = max(0, 50 - len(title))
        lines = [
            f'{ANSI["cyan"]}{"=" * 54}{ANSI["reset"]}',
            f'{ANSI["cyan"]}|{ANSI["reset"]}  {ANSI["bold"]}{title}{ANSI["reset"]}'
            f'{" " * pad}{ANSI["cyan"]}|{ANSI["reset"]}',
            f'{ANSI["cyan"]}+{"=" * 52}+{ANSI["reset"]}',
            '',
            f'  {ANSI["white"]}Format    {ANSI["reset"]}: {ANSI["yellow"]}{args.file_format.upper()}{ANSI["reset"]}',
            f'  {ANSI["white"]}Size limit{ANSI["reset"]}: {fmt_size(args.size)} per file',
            f'  {ANSI["white"]}Max files {ANSI["reset"]}: {args.max_recordings}',
            f'  {ANSI["white"]}Bit depth {ANSI["reset"]}: {args.bit_depth}-bit',
            f'  {ANSI["white"]}Bit rate  {ANSI["reset"]}: {args.bit_rate} kbps',
            f'  {ANSI["white"]}Sample rate{ANSI["reset"]}: {args.sample_rate} Hz',
            f'  {ANSI["white"]}Channels  {ANSI["reset"]}: {args.channels}',
            f'  {ANSI["white"]}Duration  {ANSI["reset"]}: '
            f'{"unlimited" if args.length <= 0 or args.length >= 999999 else str(args.length) + "s"}',
            f'  {ANSI["white"]}Output dir{ANSI["reset"]}: {ANSI["cyan"]}{args.output_dir}{ANSI["reset"]}',
            f'  {ANSI["white"]}Base name {ANSI["reset"]}: {ANSI["cyan"]}{args.output}{ANSI["reset"]}',
            f'  {ANSI["white"]}Auto-gain target{ANSI["reset"]}: {ANSI["yellow"]}{args.auto_gain_target:.1f} dBFS{ANSI["reset"]}',
            f'  {ANSI["white"]}Auto-gain deadband{ANSI["reset"]}: {ANSI["yellow"]}{args.auto_gain_deadband:.1f} dB{ANSI["reset"]}',
        ]
        if args.device is not None:
            lines.append(
                f'  {ANSI["white"]}Device    {ANSI["reset"]}: {ANSI["yellow"]}{args.device}{ANSI["reset"]}')

        # Pre-flight device test (FEAT-03)
        lines.append('')
        lines.append(f'  {ANSI["white"]}Testing audio device...{ANSI["reset"]}')
        print('\n'.join(lines))
        sys.stdout.flush()

        ok, err = test_audio_device(args)
        if ok:
            break
        print(f'{ANSI["yellow"]}  Device unreachable: {err}{ANSI["reset"]}')
        print(f'{ANSI["cyan"]}  Opening interactive device list...{ANSI["reset"]}')
        time.sleep(0.5)
        new_dev = prompt_select_device(args.device)
        if new_dev is not None and new_dev != -1:
            args.device = new_dev
            ok, err = test_audio_device(args)
            if ok:
                continue
        print(f'{ANSI["red"]}  Device test failed: {err}{ANSI["reset"]}')
        print(f'{ANSI["red"]}  Check device name/index with --list-devices{ANSI["reset"]}')
        sys.exit(1)

    print('\n'.join([
        f'  {ANSI["green"]}  Device OK{ANSI["reset"]}',
        '',
        f'{ANSI["cyan"]}{"-" * 54}{ANSI["reset"]}',
    ]))
    sys.stdout.flush()
    if sys.stdout.isatty():
        time.sleep(1.0)  # let the user read the configuration before the HUD takes over


def test_audio_device(args):
    """Pre-flight test: verify the audio input device can be opened with given params.
    Returns (success: bool, error_msg: str or None).
    """
    try:
        dt = get_audio_dtype(args.bit_depth)
        bs = int(args.sample_rate * CHUNK_DURATION)
        dev = args.device
        if isinstance(dev, str):
            try:
                dev = int(dev)
                args.device = dev
            except (ValueError, TypeError):
                pass

        try:
            dev_info = sd.query_devices(dev, 'input')
            if isinstance(dev_info, dict):
                max_in = int(dev_info.get('max_input_channels', args.channels))
                if max_in > 0 and args.channels > max_in:
                    args.channels = max_in
                default_sr = int(dev_info.get('default_samplerate', args.sample_rate))
                try:
                    sd.check_input_settings(device=dev, channels=args.channels, samplerate=args.sample_rate)
                except Exception:
                    try:
                        sd.check_input_settings(device=dev, channels=args.channels, samplerate=default_sr)
                        args.sample_rate = default_sr
                        bs = int(args.sample_rate * CHUNK_DURATION)
                    except Exception:
                        pass
        except Exception:
            pass

        with AudioInputStream(samplerate=args.sample_rate, channels=args.channels,
                              dtype=dt, blocksize=bs, device=args.device,
                              bit_depth=args.bit_depth) as stream:
            if not stream.wait_for_data(max(3.0, 4 * CHUNK_DURATION)):
                return False, 'device opened but delivered no audio data'
        return True, None
    except Exception as e:
        return False, str(e)


def _print_session_summary(st):
    """Print end-of-session stats and file list."""
    print(f'{ANSI["show_cursor"]}', end='')
    print(f'\n{ANSI["green"]}Recording stopped.{ANSI["reset"]}')
    fatal = getattr(st, 'fatal_msg', None)
    if fatal:
        print(f'{ANSI["red"]}Reason: {fatal}{ANSI["reset"]}')
    print(f'{ANSI["dim"]}Total: {fmt_size(st.total_bytes)}{ANSI["reset"]}')
    if st.files_created:
        print(f'{ANSI["white"]}Files created:{ANSI["reset"]}')
        for f in st.files_created:
            sz = _get_file_size(f)
            exists = os.path.exists(f)
            tag = '' if exists else f'  {ANSI["dim"]}(removed by rotation){ANSI["reset"]}'
            print(f'  {ANSI["cyan"]}{f}{ANSI["reset"]}'
                  f'  {ANSI["dim"]}{fmt_size(sz)}{ANSI["reset"]}{tag}')


# ---------------------------------------------------------------------------
# Audio Sink Abstractions (TASK-P4-01: unified loop architecture)
# ---------------------------------------------------------------------------

class AudioSink:
    """Abstract base class for audio recording sinks."""
    fmt = 'wav'

    def open(self, path, sr, ch, bd, br=None):
        raise NotImplementedError

    def write(self, data, bd):
        raise NotImplementedError

    def close(self):
        raise NotImplementedError

    def get_current_size(self):
        raise NotImplementedError

    def on_rotate(self, st):
        pass

    def get_total_bytes(self, st, cur_size):
        raise NotImplementedError


class WavSink(AudioSink):
    """Audio sink for writing uncompressed WAV audio files.

    The file handle is owned here (not by `wave`) so it can be flushed after every
    chunk; the WAV header is re-patched by `wave` on each write, so a crash loses
    at most the chunk in flight.
    """
    fmt = 'wav'

    def __init__(self):
        self.wf = None
        self._fh = None
        self.cur_file_size = WAV_HEADER_BYTES
        self.cur_path = None

    def open(self, path, sr, ch, bd, br=None):
        self.close()
        self.cur_path = path
        self._fh = open(path, 'wb')
        try:
            self.wf = wave.open(self._fh, 'wb')
            self.wf.setnchannels(ch)
            self.wf.setsampwidth(bd // 8)
            self.wf.setframerate(sr)
        except Exception:
            self.wf = None
            self._fh.close()
            self._fh = None
            raise
        self.cur_file_size = WAV_HEADER_BYTES

    def write(self, data, bd):
        if self.wf is not None:
            write_wav_frames(self.wf, data, bd)
            fb = data.size * 3 if bd == 24 else data.nbytes
            self.cur_file_size += fb
            if self._fh is not None:
                self._fh.flush()
            return fb
        return 0

    def close(self):
        if self.wf is not None:
            try:
                self.wf.close()
            except Exception:
                pass
            self.wf = None
        if self._fh is not None:
            try:
                self._fh.close()
            except Exception:
                pass
            self._fh = None

    def get_current_size(self):
        return self.cur_file_size

    def on_rotate(self, st):
        self.close()

    def get_total_bytes(self, st, cur_size):
        return st.total_bytes


class CompressedSink(AudioSink):
    """Audio sink streaming PCM audio to ffmpeg subprocess via stdin pipe."""
    def __init__(self, fmt, bit_rate):
        self.fmt = fmt
        self.bit_rate = bit_rate
        self.proc = None
        self.cur_path = None
        self.sr = None
        self.ch = None
        self.bd = None
        self._err = None
        self.last_error = None

    def _read_err(self):
        """Return the tail of ffmpeg's stderr output (empty string if unavailable)."""
        if self._err is None:
            return ''
        try:
            self._err.flush()
            self._err.seek(0)
            return self._err.read().decode(errors='replace').strip()[-300:]
        except Exception:
            return ''

    def open(self, path, sr, ch, bd, br=None):
        self.close()
        self.cur_path = path
        self.sr = sr
        self.ch = ch
        self.bd = bd
        if br is not None:
            self.bit_rate = br
        cmd = build_ffmpeg_cmd(self.fmt, path, self.bit_rate, sr, ch, bd)
        # stderr goes to a temp file: nothing needs draining, and the text is
        # available to report if ffmpeg dies.
        self._err = tempfile.TemporaryFile()
        self.proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=self._err)
        for _ in range(4):
            time.sleep(0.05)
            if self.proc.poll() is not None:
                break
        if self.proc.poll() is not None:
            err = self._read_err()
            self.close()
            raise RuntimeError(f'ffmpeg failed to start: {err}')

    def write(self, data, bd):
        if self.proc and self.proc.poll() is None:
            raw = pack_pcm_bytes(data, bd, unsigned_8bit=False)
            self.proc.stdin.write(raw)
            self.proc.stdin.flush()
            return len(raw)
        else:
            detail = self._read_err()
            raise BrokenPipeError(f'ffmpeg process died unexpectedly: {detail}' if detail
                                  else 'ffmpeg process died unexpectedly')

    def close(self):
        if self.proc is None:
            return
        try:
            self.proc.stdin.close()
        except (BrokenPipeError, OSError):
            pass
        self.last_error = None
        try:
            # Finalizing (flushing the encoder, writing the footer) can be slow on a
            # loaded machine; killing early would truncate the file.
            rc = self.proc.wait(timeout=FFMPEG_FINALIZE_TIMEOUT_S)
            if isinstance(rc, int) and rc != 0:
                self.last_error = f'ffmpeg exited with code {rc}: {self._read_err()}'
        except subprocess.TimeoutExpired:
            self.proc.kill()
            self.proc.wait()
            self.last_error = 'ffmpeg did not finish in time and was killed; file may be truncated'
        self.proc = None
        if self._err is not None:
            try:
                self._err.close()
            except Exception:
                pass
            self._err = None

    def get_current_size(self):
        return _get_file_size(self.cur_path) if self.cur_path else 0

    def on_rotate(self, st):
        if self.proc is None:
            return  # already finalized; don't count this file twice
        actual = self.get_current_size()
        self.close()
        st.total_bytes += actual
        if self.last_error:
            st.error_msg = self.last_error

    def get_total_bytes(self, st, cur_size):
        return st.total_bytes + cur_size


class RecordingSession:
    """Stateful controller for a single audio recording session."""

    def __init__(self, args, sink):
        self.args = args
        self.sink = sink
        self.st = UIState()
        self.st.monitor_device = getattr(args, 'monitor_device', None)
        self.out_dir = args.output_dir
        self.rotation_base = args.output
        self.size_lim = args.size
        self.max_r = args.max_recordings
        self.bd = args.bit_depth
        self.sr = args.sample_rate
        self.ch = args.channels
        self.md = args.length
        self.fmt = sink.fmt
        self.br = getattr(args, 'bit_rate', DEFAULT_BIT_RATE)
        self.cur_file = None
        args._orig_channels = self.ch

        self.bs = 0
        self.dt = None
        self.t0 = 0.0
        self.paused_total = 0.0
        self.pause_started = None
        self.was_paused = False
        self.chunks_in_file = 0
        self.failure_times = []
        self.stream = None
        self.monitor_stream = None
        self.monitor_channels = self.ch
        self.monitor_params = None
        self.prev_gain = self.st.gain

    def elapsed(self):
        """Session time excluding paused intervals."""
        now = time.time()
        in_pause = (now - self.pause_started) if self.pause_started is not None else 0.0
        return now - self.t0 - self.paused_total - in_pause

    def halt(self, msg):
        self.st.fatal_msg = msg
        self.st.error_msg = msg
        self.st.running = False

    def open_next_file(self, prune=True):
        if prune:
            cleanup_oldest(self.rotation_base, self.fmt, self.out_dir, self.max_r)
        self.cur_file = next_filename(self.rotation_base, self.fmt, self.out_dir)
        self.st.files_created.append(self.cur_file)
        self.st.clipping = 0
        self.st._drawn = False
        self.chunks_in_file = 0
        self.sink.open(self.cur_file, self.sr, self.ch, self.bd, self.br)

    def rotate(self, apply_args=False):
        """Close the current file and open the next. False (and halt) on failure."""
        try:
            self.sink.on_rotate(self.st)
            if apply_args:
                self.ch = self.args.channels
                self.sr = self.args.sample_rate
                self.bd = self.args.bit_depth
                self.bs = int(self.sr * CHUNK_DURATION)
                self.dt = get_audio_dtype(self.bd)
            self.open_next_file()
            return True
        except Exception as exc:
            self.halt(f'Could not open new file: {exc}')
            return False

    def refresh_monitor(self):
        """Reopen the monitor stream if the input format changed."""
        if self.monitor_stream is None or self.monitor_params == (self.sr, self.ch):
            return
        try:
            self.monitor_stream.stop()
            self.monitor_stream.close()
        except Exception:
            pass
        try:
            self.monitor_stream, self.monitor_channels = open_monitor_stream(
                self.sr, self.ch, self.dt, device=self.st.monitor_device)
            self.monitor_params = (self.sr, self.ch)
        except Exception as exc:
            self.monitor_stream = None
            self.st.monitor = False
            self.monitor_params = None
            self.st.error_msg = f'Monitor error: {exc}'

    def write_chunk(self, data):
        fb = self.sink.write(data, self.bd)
        if isinstance(self.sink, WavSink):
            self.st.total_bytes += fb
        self.chunks_in_file += 1

    def recover_from_sink_failure(self, exc, data):
        """Handle a failed write. Returns True if recording can continue."""
        if getattr(exc, 'errno', None) == errno.ENOSPC:
            self.halt('Disk full - recording halted.')
            return False
        now = time.time()
        self.failure_times[:] = [t for t in self.failure_times if now - t < SINK_FAILURE_WINDOW_S]
        self.failure_times.append(now)
        if len(self.failure_times) >= SINK_FAILURE_LIMIT:
            self.halt(f'Output keeps failing, giving up: {exc}')
            return False
        self.st.error_msg = f'Output failed ({exc}); starting new file...'
        wrote_data = self.chunks_in_file > 0
        try:
            self.sink.on_rotate(self.st)
            if not wrote_data and self.cur_file and os.path.exists(self.cur_file) \
                    and _get_file_size(self.cur_file) == 0:
                try:
                    os.remove(self.cur_file)
                except OSError:
                    pass
            # Only prune old recordings if the failed file actually held audio;
            # an immediately-failing sink must never push real files out.
            self.open_next_file(prune=wrote_data)
            self.write_chunk(data)
        except Exception as exc2:
            self.halt(f'Output restart failed: {exc2}')
            return False
        return True

    def flush_old_stream(self, old_stream):
        """Write what the old device still has queued into the current file."""
        for chunk in old_stream.drain():
            try:
                chunk = apply_gain(chunk, self.st.gain, self.bd, prev_gain=self.prev_gain)
                self.prev_gain = self.st.gain
                self.write_chunk(chunk)
            except Exception:
                break

    def do_rename(self):
        self.st.rename = False
        new_base = prompt_rename(self.cur_file)
        self.st._drawn = False
        if not new_base:
            return True
        ok, msg = validate_base_name(new_base)
        if not ok:
            self.st.error_msg = f'Invalid name: {msg}'
            return True
        self.rotation_base = new_base
        return self.rotate()

    def _sync_device_and_monitor(self, pause_new_stream=False):
        old_stream = self.stream
        self.stream = handle_device_switch(
            self.st, self.args, self.stream, self.sr, self.ch, self.dt, self.bs,
            before_switch=self.flush_old_stream)
        if self.stream is None:
            self.halt('Input device lost')
            return False
        if pause_new_stream and self.stream is not old_stream:
            self.stream.pause()
        self.monitor_stream, self.monitor_channels = handle_monitor_toggle(
            self.st, self.monitor_stream, self.args.sample_rate, self.args.channels, self.dt)
        if self.monitor_stream is None:
            self.monitor_params = None
        elif self.monitor_params is None:
            self.monitor_params = (self.args.sample_rate, self.args.channels)
        return True

    def _handle_paused_tick(self, el):
        if not self.was_paused:
            self.stream.pause()
            self.was_paused = True
            self.pause_started = time.time()
        self.st.read_key()
        if not self._sync_device_and_monitor(pause_new_stream=True):
            return False
        if self.st.rename and not self.do_rename():
            return False
        if self.st.show_settings:
            self.st.show_settings = False
            if prompt_settings(self.args):
                self.st.error_msg = 'Settings updated'
            self.st._drawn = False
        if self.st.new_file:
            self.st.new_file = False
            if not self.rotate(apply_args=True):
                return False
            self.refresh_monitor()
        cur_actual = self.sink.get_current_size()
        draw_hud(self.st, self.args, self.cur_file, cur_actual, self.size_lim, el,
                 total_override=self.sink.get_total_bytes(self.st, cur_actual))
        time.sleep(0.1)
        return True

    def _apply_auto_gain_and_metrics(self, data):
        if self.bd == 24 and data.dtype == np.int32 and len(data) > 0 and (np.min(data) < -8388608 or np.max(data) > 8388607):
            data = (data >> 8).astype(np.int32)

        raw_db = rms_db(data, self.bd)
        ag_target = self.args.auto_gain_target
        ag_deadband = self.args.auto_gain_deadband
        ag_attack_thresh = ag_target + ag_deadband / 2.0
        ag_release_thresh = ag_target - ag_deadband / 2.0
        if self.st.auto_gain and raw_db > -65.0:
            cur_gain_db = self.st.gain_db()
            current_out_db = raw_db + cur_gain_db
            speed = 2.0 if self.st.auto_gain == 2 else 1.0
            if current_out_db > ag_attack_thresh:
                excess = current_out_db - ag_attack_thresh
                attack_step = min(6.0, max(0.5, excess * 0.35 * speed))
                new_gain_db = max(-30.0, cur_gain_db - attack_step)
                self.st.gain = 10.0 ** (new_gain_db / 20.0)
            elif current_out_db < ag_release_thresh:
                deficit = ag_release_thresh - current_out_db
                release_step = min(2.5, max(0.2, deficit * 0.15 * speed))
                new_gain_db = min(30.0, cur_gain_db + release_step)
                self.st.gain = 10.0 ** (new_gain_db / 20.0)

        applied_gain = self.st.gain
        data = apply_gain(data, applied_gain, self.bd, prev_gain=self.prev_gain)
        self.prev_gain = applied_gain

        mx_val = (2 ** (self.bd - 1)) - 1
        abs_data = (np.abs(data.astype(np.int64)) if len(data) > 0
                    else np.zeros(1, dtype=np.int64))
        peak = int(np.max(abs_data))
        self.st.peak_db = 20.0 * np.log10(peak / mx_val) if peak > 0 else -100.0
        clip_count = int(np.sum(abs_data >= mx_val * 0.999))
        self.st.clipping += clip_count
        if clip_count > 0 and self.st.auto_gain:
            cur_gain_db = max(-30.0, self.st.gain_db() - 3.0)
            self.st.gain = 10.0 ** (cur_gain_db / 20.0)
        return data

    def _write_to_monitor(self, data):
        if not (self.st.monitor and self.monitor_stream is not None):
            return
        try:
            write_monitor_audio(self.monitor_stream, self.monitor_channels, data, self.bd)
        except Exception as exc:
            self.st.error_msg = f'Monitor error: {exc}'
            try:
                self.monitor_stream.stop()
                self.monitor_stream.close()
            except Exception:
                pass
            self.monitor_stream = None
            self.monitor_params = None
            self.st.monitor = False

    def _process_active_tick(self, el):
        if self.was_paused:
            self.stream.resume()
            self.was_paused = False
            self.paused_total += time.time() - self.pause_started
            self.pause_started = None

        cur_actual = self.sink.get_current_size()
        if cur_actual >= self.size_lim:
            if not self.rotate():
                return False
            self.st.read_key()
            draw_hud(self.st, self.args, self.cur_file, 0, self.size_lim, el,
                     total_override=self.sink.get_total_bytes(self.st, 0))
            return True

        data, ov = self.stream.read(self.bs)
        if ov:
            self.st.drops += 1

        data = self._apply_auto_gain_and_metrics(data)
        self._write_to_monitor(data)

        db = rms_db(data, self.bd)
        self.st.current_db = db
        self.st.levels.append(db)
        if len(self.st.levels) > 40:
            self.st.levels.pop(0)

        try:
            self.write_chunk(data)
            self.st.expire_error()
        except (BrokenPipeError, OSError) as exc:
            if not self.recover_from_sink_failure(exc, data):
                return False

        self.st.read_key()
        if not self._sync_device_and_monitor(pause_new_stream=False):
            return False

        cur_actual = self.sink.get_current_size()
        draw_hud(self.st, self.args, self.cur_file, cur_actual, self.size_lim, el,
                 total_override=self.sink.get_total_bytes(self.st, cur_actual))

        if self.st.new_file:
            self.st.new_file = False
            if not self.rotate(apply_args=True):
                return False
            self.refresh_monitor()

        if self.st.rename and not self.do_rename():
            return False

        if self.st.show_settings:
            self.st.show_settings = False
            if prompt_settings(self.args):
                self.st.error_msg = 'Settings updated'
            self.st._drawn = False
        return True

    def _cleanup(self):
        if self.stream is not None:
            try:
                self.stream.stop()
            except Exception:
                pass
            if not self.was_paused and self.cur_file and not self.st.fatal_msg:
                try:
                    for chunk in self.stream.drain():
                        chunk = apply_gain(chunk, self.st.gain, self.bd, prev_gain=self.prev_gain)
                        self.prev_gain = self.st.gain
                        self.write_chunk(chunk)
                except Exception:
                    pass
            try:
                self.stream.close()
            except Exception:
                pass
        if self.monitor_stream is not None:
            try:
                self.monitor_stream.stop()
                self.monitor_stream.close()
            except Exception:
                pass
        self.sink.close()
        if isinstance(self.sink, CompressedSink) and self.cur_file:
            self.st.total_bytes += _get_file_size(self.cur_file)

    def run(self):
        set_raw_terminal()
        try:
            # Run the pre-flight device test BEFORE touching the output directory, so a
            # failed start can never delete existing recordings.
            draw_startup(self.args)
            self.sr = self.args.sample_rate
            self.ch = self.args.channels
            print(ANSI['hide_cursor'], end='')

            self.bs = int(self.sr * CHUNK_DURATION)
            self.dt = get_audio_dtype(self.bd)
            self.t0 = time.time()

            try:
                try:
                    self.open_next_file()
                    self.stream = AudioInputStream(
                        samplerate=self.sr, channels=self.ch, dtype=self.dt,
                        blocksize=self.bs, device=self.args.device, bit_depth=self.bd)
                    self.stream.start()
                except Exception as exc:
                    self.halt(f'Could not start recording: {exc}')

                while self.st.running:
                    el = self.elapsed()
                    if self.md > 0 and el >= self.md:
                        break
                    if self.st.paused:
                        if not self._handle_paused_tick(el):
                            break
                        continue
                    if not self._process_active_tick(el):
                        break
            except KeyboardInterrupt:
                pass
            finally:
                self._cleanup()
        finally:
            restore_terminal()
            _print_session_summary(self.st)


def record_engine(args, sink):
    """Unified audio recording event loop supporting all audio sinks."""
    RecordingSession(args, sink).run()


def record_wav(args):
    sink = WavSink()
    return record_engine(args, sink)


def record_compressed(args):
    check_ffmpeg()
    sink = CompressedSink(args.file_format, getattr(args, 'bit_rate', DEFAULT_BIT_RATE))
    return record_engine(args, sink)


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main():
    enable_windows_ansi()
    register_cleanup_and_signals()
    args = parse_args()
    if args.file_format == 'wav':
        record_wav(args)
    else:
        record_compressed(args)


if __name__ == '__main__':
    main()
