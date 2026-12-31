---
name: gortex-enable-windows-ansi
description: "Work in the . · enable_windows_ansi area — 11 symbols across 2 files (73% cohesion)"
---

# . · enable_windows_ansi

11 symbols | 2 files | 73% cohesion

## When to Use

Use this skill when working on files in:
- ``
- `audio_recorder.py`

## Key Files

| File | Symbols |
|------|---------|
| `` | which, c_ulong, ctypes, byref |
| `audio_recorder.py` | check_ffmpeg, record_compressed, args, record_wav, main, ... |

## Connected Communities

- **. +1 dirs · parse_args** (2 cross-edges)
- **. · record_engine** (2 cross-edges)
- **. +1 dirs · register_cleanup_and_signals** (1 cross-edges)

## How to Explore

```
analyze(operation:"communities", id:"community-16")
explore(operation:"context", task:"understand . · enable_windows_ansi", format:"gcx")
```

_`format: "gcx"` returns the [GCX1 compact wire format](../../docs/wire-format.md) — round-trippable, ~27% fewer tokens than JSON. Drop it for JSON output; agents using `@gortex/wire` or the Go `github.com/gortexhq/gcx-go` package decode either._
