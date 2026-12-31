---
name: gortex-tests-open
description: "Work in the tests · open area — 18 symbols across 1 files (63% cohesion)"
---

# tests · open

18 symbols | 1 files | 63% cohesion

## When to Use

Use this skill when working on files in:
- `tests/test_audio_recorder.py`

## Key Files

| File | Symbols |
|------|---------|
| `tests/test_audio_recorder.py` | close, write, get_total_bytes, br, open, ... |

## Entry Points

- `tests/test_audio_recorder.py::TestAudioSinkClasses.test_wav_sink_lifecycle`
- `tests/test_audio_recorder.py::TestAudioSinkClasses.test_compressed_sink_lifecycle`

## Connected Communities

- **. +1 dirs · patch** (5 cross-edges)
- **. +1 dirs · numpy** (2 cross-edges)
- **tests +1 dirs · _check** (2 cross-edges)
- **. · open · .** (1 cross-edges)
- **. · _get_config_path** (1 cross-edges)

## How to Explore

```
analyze(operation:"communities", id:"community-30")
explore(operation:"context", task:"understand tests · open", format:"gcx")
relations(operation:"usages", target:{symbol:"tests/test_audio_recorder.py::TestAudioSinkClasses.test_wav_sink_lifecycle"}, format:"gcx")
```

_`format: "gcx"` returns the [GCX1 compact wire format](../../docs/wire-format.md) — round-trippable, ~27% fewer tokens than JSON. Drop it for JSON output; agents using `@gortex/wire` or the Go `github.com/gortexhq/gcx-go` package decode either._
