---
name: gortex-init
description: "Work in the . · __init__ area — 20 symbols across 2 files (86% cohesion)"
---

# . · __init__

20 symbols | 2 files | 86% cohesion

## When to Use

Use this skill when working on files in:
- ``
- `audio_recorder.py`

## Key Files

| File | Symbols |
|------|---------|
| `` | Queue, queue |
| `audio_recorder.py` | channels, time_info, __init__, status, samplerate, ... |

## Connected Communities

- **. +1 dirs · parse_args** (2 cross-edges)
- **. +1 dirs · numpy** (1 cross-edges)

## How to Explore

```
analyze(operation:"communities", id:"community-21")
explore(operation:"context", task:"understand . · __init__", format:"gcx")
```

_`format: "gcx"` returns the [GCX1 compact wire format](../../docs/wire-format.md) — round-trippable, ~27% fewer tokens than JSON. Drop it for JSON output; agents using `@gortex/wire` or the Go `github.com/gortexhq/gcx-go` package decode either._
