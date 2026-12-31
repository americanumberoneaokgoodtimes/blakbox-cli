---
name: gortex-tests-1-dirs-check
description: "Work in the tests +1 dirs · _check area — 27 symbols across 3 files (68% cohesion)"
---

# tests +1 dirs · _check

27 symbols | 3 files | 68% cohesion

## When to Use

Use this skill when working on files in:
- ``
- `tests/test_audio_recorder.py`
- `tests/test_pipeline_integrity.py`

## Key Files

| File | Symbols |
|------|---------|
| `` | mkdtemp, subprocess, run, rmtree |
| `tests/test_audio_recorder.py` | setUp, setUp, tearDown, setUp, tearDown, ... |
| `tests/test_pipeline_integrity.py` | ch, bd, test_flac, path, test_wav_all_bit_depths, ... |

## Entry Points

- `tests/test_pipeline_integrity.py::TestLossyPipelines.test_duration_preserved_across_rotations`

## Connected Communities

- **. +1 dirs · numpy** (4 cross-edges)
- **. +1 dirs · patch** (2 cross-edges)
- **. +1 dirs · _readline_echo** (1 cross-edges)

## How to Explore

```
analyze(operation:"communities", id:"community-44")
explore(operation:"context", task:"understand tests +1 dirs · _check", format:"gcx")
relations(operation:"usages", target:{symbol:"tests/test_pipeline_integrity.py::TestLossyPipelines.test_duration_preserved_across_rotations"}, format:"gcx")
```

_`format: "gcx"` returns the [GCX1 compact wire format](../../docs/wire-format.md) — round-trippable, ~27% fewer tokens than JSON. Drop it for JSON output; agents using `@gortex/wire` or the Go `github.com/gortexhq/gcx-go` package decode either._
