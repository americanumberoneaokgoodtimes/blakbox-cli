---
name: gortex-1-dirs-parse-args
description: "Work in the . +1 dirs · parse_args area — 36 symbols across 6 files (69% cohesion)"
---

# . +1 dirs · parse_args

36 symbols | 6 files | 69% cohesion

## When to Use

Use this skill when working on files in:
- ``
- `audio_recorder.py`
- `external-call::stdlib:sounddevice`
- `external-call::stdlib:tomli`
- `tests/test_audio_recorder.py`
- `tests/test_pipeline_integrity.py`

## Key Files

| File | Symbols |
|------|---------|
| `` | datetime.datetime, ArgumentParser, get, abspath, keys, ... |
| `audio_recorder.py` | start, _hostapi_tag, timeout, load_config, st, ... |
| `external-call::stdlib:sounddevice` | sounddevice |
| `external-call::stdlib:tomli` | tomli |
| `tests/test_audio_recorder.py` | test_list_device_alias_flag, TestDeviceCommandLineAndResolution, test_list_devices_plural_flag |
| `tests/test_pipeline_integrity.py` | key |

## Connected Communities

- **. +1 dirs · _readline_echo** (7 cross-edges)
- **. +1 dirs · patch** (2 cross-edges)
- **. · open · audio_recorder** (2 cross-edges)
- **. +1 dirs · get_audio_dtype** (1 cross-edges)
- **. · build** (1 cross-edges)
- **. · _get_config_path** (1 cross-edges)

## How to Explore

```
analyze(operation:"communities", id:"community-9")
explore(operation:"context", task:"understand . +1 dirs · parse_args", format:"gcx")
```

_`format: "gcx"` returns the [GCX1 compact wire format](../../docs/wire-format.md) — round-trippable, ~27% fewer tokens than JSON. Drop it for JSON output; agents using `@gortex/wire` or the Go `github.com/gortexhq/gcx-go` package decode either._
