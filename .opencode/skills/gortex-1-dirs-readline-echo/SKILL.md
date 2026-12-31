---
name: gortex-1-dirs-readline-echo
description: "Work in the . +1 dirs · _readline_echo area — 59 symbols across 6 files (77% cohesion)"
---

# . +1 dirs · _readline_echo

59 symbols | 6 files | 77% cohesion

## When to Use

Use this skill when working on files in:
- ``
- `audio_recorder.py`
- `external-call::stdlib:termios`
- `external-call::stdlib:tty`
- `tests/test_audio_recorder.py`
- `tests/test_pipeline_integrity.py`

## Key Files

| File | Symbols |
|------|---------|
| `` | strip, fileno, update, time, join, ... |
| `audio_recorder.py` | prompt_settings, prompt_select_output_device, _format_action_invocation, args, restore_terminal, ... |
| `external-call::stdlib:termios` | termios |
| `external-call::stdlib:tty` | tty |
| `tests/test_audio_recorder.py` | write, k, __init__, MockStream, test_validate_base_name, ... |
| `tests/test_pipeline_integrity.py` | k, factory, a |

## Entry Points

- `tests/test_audio_recorder.py::TestParseSizeStr.test_parse_size_str_units`
- `audio_recorder.py::prompt_settings`
- `audio_recorder.py::prompt_rename`

## Connected Communities

- **. +1 dirs · parse_args** (10 cross-edges)
- **. +1 dirs · draw_hud** (3 cross-edges)
- **. · read_key** (2 cross-edges)
- **. +1 dirs · _touch** (1 cross-edges)
- **. · open · audio_recorder** (1 cross-edges)
- **. +1 dirs · register_cleanup_and_signals** (1 cross-edges)
- **. +1 dirs · cleanup_oldest** (1 cross-edges)

## How to Explore

```
analyze(operation:"communities", id:"community-23")
explore(operation:"context", task:"understand . +1 dirs · _readline_echo", format:"gcx")
relations(operation:"usages", target:{symbol:"tests/test_audio_recorder.py::TestParseSizeStr.test_parse_size_str_units"}, format:"gcx")
```

_`format: "gcx"` returns the [GCX1 compact wire format](../../docs/wire-format.md) — round-trippable, ~27% fewer tokens than JSON. Drop it for JSON output; agents using `@gortex/wire` or the Go `github.com/gortexhq/gcx-go` package decode either._
