"""DSP, PCM serialization, and ffmpeg command builders for blakbox-cli."""

import numpy as np

from blakbox_core.constants import MP3_SAMPLE_RATES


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
