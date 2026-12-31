---
name: gortex-audiosink
description: "Work in the . · AudioSink area — 11 symbols across 1 files (81% cohesion)"
---

# . · AudioSink

11 symbols | 1 files | 81% cohesion

## When to Use

Use this skill when working on files in:
- `audio_recorder.py`

## Key Files

| File | Symbols |
|------|---------|
| `audio_recorder.py` | AudioSink, cur_size, get_current_size, on_rotate, close, ... |

## How to Explore

```
analyze(operation:"communities", id:"community-2")
explore(operation:"context", task:"understand . · AudioSink", format:"gcx")
```

_`format: "gcx"` returns the [GCX1 compact wire format](../../docs/wire-format.md) — round-trippable, ~27% fewer tokens than JSON. Drop it for JSON output; agents using `@gortex/wire` or the Go `github.com/gortexhq/gcx-go` package decode either._
