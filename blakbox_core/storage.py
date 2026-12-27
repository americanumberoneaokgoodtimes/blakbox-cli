"""Formatting and monotonic file-rotation storage helpers for blakbox-cli."""

import glob
import os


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
