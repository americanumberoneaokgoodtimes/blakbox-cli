---
name: gortex-record-engine
description: "Work in the . · record_engine area — 37 symbols across 2 files (62% cohesion)"
---

# . · record_engine

37 symbols | 2 files | 62% cohesion

## When to Use

Use this skill when working on files in:
- ``
- `audio_recorder.py`

## Key Files

| File | Symbols |
|------|---------|
| `` | time |
| `audio_recorder.py` | open_next_file, error_msg, data, halt, resume, ... |

## Connected Communities

- **. +1 dirs · _readline_echo** (13 cross-edges)
- **. +1 dirs · numpy** (12 cross-edges)
- **. · read_key** (5 cross-edges)
- **. +1 dirs · draw_hud** (4 cross-edges)
- **. +1 dirs · parse_args** (3 cross-edges)
- **. +1 dirs · cleanup_oldest** (3 cross-edges)
- **. +1 dirs · get_audio_dtype** (2 cross-edges)
- **. +1 dirs · _get_file_size** (2 cross-edges)
- **. · close** (2 cross-edges)
- **. · open · .** (1 cross-edges)
- **. +1 dirs · _touch** (1 cross-edges)
- **. +1 dirs · patch** (1 cross-edges)
- **. · build** (1 cross-edges)
- **. · AudioOutputStream** (1 cross-edges)

## How to Explore

```
analyze(operation:"communities", id:"community-8")
explore(operation:"context", task:"understand . · record_engine", format:"gcx")
```

_`format: "gcx"` returns the [GCX1 compact wire format](../../docs/wire-format.md) — round-trippable, ~27% fewer tokens than JSON. Drop it for JSON output; agents using `@gortex/wire` or the Go `github.com/gortexhq/gcx-go` package decode either._
