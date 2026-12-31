---
name: gortex-open
description: "Work in the . · open · . area — 25 symbols across 2 files (77% cohesion)"
---

# . · open · .

25 symbols | 2 files | 77% cohesion

## When to Use

Use this skill when working on files in:
- ``
- `audio_recorder.py`

## Key Files

| File | Symbols |
|------|---------|
| `` | Popen, TemporaryFile |
| `audio_recorder.py` | st, on_rotate, st, write, br, ... |

## Entry Points

- `audio_recorder.py::CompressedSink.open`

## Connected Communities

- **. +1 dirs · numpy** (2 cross-edges)
- **. +1 dirs · _readline_echo** (2 cross-edges)
- **. +1 dirs · build_ffmpeg_cmd** (1 cross-edges)
- **. +1 dirs · parse_args** (1 cross-edges)
- **. +1 dirs · _get_file_size** (1 cross-edges)

## How to Explore

```
analyze(operation:"communities", id:"community-4")
explore(operation:"context", task:"understand . · open · .", format:"gcx")
relations(operation:"usages", target:{symbol:"audio_recorder.py::CompressedSink.open"}, format:"gcx")
```

_`format: "gcx"` returns the [GCX1 compact wire format](../../docs/wire-format.md) — round-trippable, ~27% fewer tokens than JSON. Drop it for JSON output; agents using `@gortex/wire` or the Go `github.com/gortexhq/gcx-go` package decode either._
