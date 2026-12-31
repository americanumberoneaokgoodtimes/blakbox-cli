---
name: gortex-build
description: "Work in the . · build area — 11 symbols across 3 files (74% cohesion)"
---

# . · build

11 symbols | 3 files | 74% cohesion

## When to Use

Use this skill when working on files in:
- ``
- `audio_recorder.py`
- `build.py`

## Key Files

| File | Symbols |
|------|---------|
| `` | pathlib.Path, machine, system, exists, platform, ... |
| `audio_recorder.py` | _migrate_old_config |
| `build.py` | get_platform_tag, build |

## Connected Communities

- **tests +1 dirs · _check** (2 cross-edges)
- **. · _get_config_path** (1 cross-edges)

## How to Explore

```
analyze(operation:"communities", id:"community-20")
explore(operation:"context", task:"understand . · build", format:"gcx")
```

_`format: "gcx"` returns the [GCX1 compact wire format](../../docs/wire-format.md) — round-trippable, ~27% fewer tokens than JSON. Drop it for JSON output; agents using `@gortex/wire` or the Go `github.com/gortexhq/gcx-go` package decode either._
