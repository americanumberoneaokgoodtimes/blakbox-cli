---
name: gortex-1-dirs-cleanup-oldest
description: "Work in the . +1 dirs · cleanup_oldest area — 17 symbols across 3 files (70% cohesion)"
---

# . +1 dirs · cleanup_oldest

17 symbols | 3 files | 70% cohesion

## When to Use

Use this skill when working on files in:
- ``
- `audio_recorder.py`
- `tests/test_audio_recorder.py`

## Key Files

| File | Symbols |
|------|---------|
| `` | listdir, remove, pop |
| `audio_recorder.py` | cleanup_oldest, fmt, out_dir, max_r, base |
| `tests/test_audio_recorder.py` | factory, TestCleanupOldest, k, a, test_removes_oldest_when_at_limit, ... |

## Entry Points

- `tests/test_audio_recorder.py::TestCleanupOldest.test_removes_oldest_when_at_limit`
- `tests/test_audio_recorder.py::TestCleanupOldest.test_no_removal_below_limit`
- `tests/test_audio_recorder.py::TestCleanupOldest.test_removes_multiple_when_over_limit`

## Connected Communities

- **. · _indexed_files** (1 cross-edges)
- **. · _get_config_path** (1 cross-edges)
- **tests · open** (1 cross-edges)

## How to Explore

```
analyze(operation:"communities", id:"community-34")
explore(operation:"context", task:"understand . +1 dirs · cleanup_oldest", format:"gcx")
relations(operation:"usages", target:{symbol:"tests/test_audio_recorder.py::TestCleanupOldest.test_removes_oldest_when_at_limit"}, format:"gcx")
```

_`format: "gcx"` returns the [GCX1 compact wire format](../../docs/wire-format.md) — round-trippable, ~27% fewer tokens than JSON. Drop it for JSON output; agents using `@gortex/wire` or the Go `github.com/gortexhq/gcx-go` package decode either._
