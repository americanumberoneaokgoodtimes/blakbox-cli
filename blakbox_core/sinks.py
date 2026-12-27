"""Audio recording sink abstractions (WAV and ffmpeg-compressed) for blakbox-cli."""

import os
import subprocess
import sys
import tempfile
import time
import wave

from blakbox_core.constants import FFMPEG_FINALIZE_TIMEOUT_S, WAV_HEADER_BYTES
from blakbox_core.dsp import build_ffmpeg_cmd, pack_pcm_bytes, write_wav_frames


def _get_file_size(path):
    try:
        return os.path.getsize(path)
    except OSError:
        return 0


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
        if not self.cur_path:
            return 0
        ar_mod = sys.modules.get('audio_recorder')
        size_fn = getattr(ar_mod, '_get_file_size', _get_file_size) if ar_mod else _get_file_size
        return size_fn(self.cur_path)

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
