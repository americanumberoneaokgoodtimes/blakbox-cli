---
name: gortex-audiooutputstream
description: "Work in the . · AudioOutputStream area — 9 symbols across 1 files (87% cohesion)"
---

# . · AudioOutputStream

9 symbols | 1 files | 87% cohesion

## When to Use

Use this skill when working on files in:
- `audio_recorder.py`

## Key Files

| File | Symbols |
|------|---------|
| `audio_recorder.py` | start, __enter__, __exit__, close, AudioOutputStream, ... |

## How to Explore

```
analyze(operation:"communities", id:"community-1")
explore(operation:"context", task:"understand . · AudioOutputStream", format:"gcx")
```

_`format: "gcx"` returns the [GCX1 compact wire format](../../docs/wire-format.md) — round-trippable, ~27% fewer tokens than JSON. Drop it for JSON output; agents using `@gortex/wire` or the Go `github.com/gortexhq/gcx-go` package decode either._
