"""Shared constants, defaults, and ANSI escape sequences for blakbox-cli."""

VERSION = '1.4.0'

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

_INVALID_NAME_CHARS = set('<>:"/\\|?*')

_SIZE_SUFFIXES = (
    ('GIB', 1024 ** 3),
    ('GB', 1_000_000_000),
    ('G', 1_000_000_000),
    ('MIB', 1024 ** 2),
    ('MB', 1_000_000),
    ('M', 1_000_000),
    ('KIB', 1024),
    ('KB', 1_000),
    ('K', 1_000),
    ('B', 1),
)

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
