---
name: gortex-1-dirs-draw-hud
description: "Work in the . +1 dirs · draw_hud area — 35 symbols across 3 files (82% cohesion)"
---

# . +1 dirs · draw_hud

35 symbols | 3 files | 82% cohesion

## When to Use

Use this skill when working on files in:
- ``
- `audio_recorder.py`
- `tests/test_audio_recorder.py`

## Key Files

| File | Symbols |
|------|---------|
| `` | disk_usage, shutil |
| `audio_recorder.py` | args, b, lvl_bar, size_lim, _print_session_summary, ... |
| `tests/test_audio_recorder.py` | test_width_respected, test_half, test_bytes, test_empty, test_kilobytes, ... |

## Connected Communities

- **. +1 dirs · _readline_echo** (4 cross-edges)
- **. +1 dirs · sparkline** (1 cross-edges)
- **. +1 dirs · _touch** (1 cross-edges)
- **. · record_engine** (1 cross-edges)
- **. · build** (1 cross-edges)
- **. +1 dirs · parse_args** (1 cross-edges)
- **. +1 dirs · _get_file_size** (1 cross-edges)
- **. · read_key** (1 cross-edges)
- **. +1 dirs · fmt_time** (1 cross-edges)

## How to Explore

```
analyze(operation:"communities", id:"community-7")
explore(operation:"context", task:"understand . +1 dirs · draw_hud", format:"gcx")
```

_`format: "gcx"` returns the [GCX1 compact wire format](../../docs/wire-format.md) — round-trippable, ~27% fewer tokens than JSON. Drop it for JSON output; agents using `@gortex/wire` or the Go `github.com/gortexhq/gcx-go` package decode either._
