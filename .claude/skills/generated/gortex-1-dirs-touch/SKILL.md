---
name: gortex-1-dirs-touch
description: "Work in the . +1 dirs · _touch area — 24 symbols across 3 files (88% cohesion)"
---

# . +1 dirs · _touch

24 symbols | 3 files | 88% cohesion

## When to Use

Use this skill when working on files in:
- ``
- `audio_recorder.py`
- `tests/test_audio_recorder.py`

## Key Files

| File | Symbols |
|------|---------|
| `` | splitext, startswith, basename |
| `audio_recorder.py` | out_dir, next_filename, base, path, base, ... |
| `tests/test_audio_recorder.py` | test_no_overwrite_after_cleanup, test_parse_index_invalid, test_different_formats, test_ignores_wrong_extension, test_monotonic_after_gap, ... |

## Entry Points

- `tests/test_audio_recorder.py::TestNextFilename.test_no_overwrite_after_cleanup`

## Connected Communities

- **. · _get_config_path** (3 cross-edges)
- **. · _indexed_files** (1 cross-edges)
- **tests · open** (1 cross-edges)

## How to Explore

```
analyze(operation:"communities", id:"community-39")
explore(operation:"context", task:"understand . +1 dirs · _touch", format:"gcx")
relations(operation:"usages", target:{symbol:"tests/test_audio_recorder.py::TestNextFilename.test_no_overwrite_after_cleanup"}, format:"gcx")
```

_`format: "gcx"` returns the [GCX1 compact wire format](../../docs/wire-format.md) — round-trippable, ~27% fewer tokens than JSON. Drop it for JSON output; agents using `@gortex/wire` or the Go `github.com/gortexhq/gcx-go` package decode either._
