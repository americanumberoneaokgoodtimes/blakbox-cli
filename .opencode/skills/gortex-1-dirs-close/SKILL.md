---
name: gortex-1-dirs-close
description: "Work in the . +1 dirs · close area — 11 symbols across 3 files (69% cohesion)"
---

# . +1 dirs · close

11 symbols | 3 files | 69% cohesion

## When to Use

Use this skill when working on files in:
- `audio_recorder.py`
- `external-call::stdlib:wave`
- `tests/test_audio_recorder.py`

## Key Files

| File | Symbols |
|------|---------|
| `audio_recorder.py` | path, ch, sr, br, open, ... |
| `external-call::stdlib:wave` | wave |
| `tests/test_audio_recorder.py` | test_wav_header_is_valid_while_recording |

## Entry Points

- `tests/test_audio_recorder.py::TestRemediationFixes.test_wav_header_is_valid_while_recording`
- `audio_recorder.py::WavSink.open`

## Connected Communities

- **. · open · audio_recorder** (1 cross-edges)
- **. +1 dirs · patch** (1 cross-edges)
- **. +1 dirs · numpy** (1 cross-edges)
- **. · _get_config_path** (1 cross-edges)
- **tests · open** (1 cross-edges)

## How to Explore

```
analyze(operation:"communities", id:"community-5")
explore(operation:"context", task:"understand . +1 dirs · close", format:"gcx")
relations(operation:"usages", target:{symbol:"tests/test_audio_recorder.py::TestRemediationFixes.test_wav_header_is_valid_while_recording"}, format:"gcx")
```

_`format: "gcx"` returns the [GCX1 compact wire format](../../docs/wire-format.md) — round-trippable, ~27% fewer tokens than JSON. Drop it for JSON output; agents using `@gortex/wire` or the Go `github.com/gortexhq/gcx-go` package decode either._
