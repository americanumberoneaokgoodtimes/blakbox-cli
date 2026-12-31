---
name: gortex-1-dirs-numpy
description: "Work in the . +1 dirs · numpy area — 65 symbols across 4 files (83% cohesion)"
---

# . +1 dirs · numpy

65 symbols | 4 files | 83% cohesion

## When to Use

Use this skill when working on files in:
- `audio_recorder.py`
- `external-call::stdlib:numpy`
- `tests/test_audio_recorder.py`
- `tests/test_pipeline_integrity.py`

## Key Files

| File | Symbols |
|------|---------|
| `audio_recorder.py` | prev_gain, pack_pcm_bytes, wf, bit_depth, data, ... |
| `external-call::stdlib:numpy` | numpy |
| `tests/test_audio_recorder.py` | test_pack_pcm_bytes_all_bit_depths, TestPristineAudioQualityFidelity, TestAudioOutputStream, TestAudioQualityAndGainCalibration, test_calm_ambient_gain_scaling, ... |
| `tests/test_pipeline_integrity.py` | bd, read_wav, stop, start, path, ... |

## Entry Points

- `tests/test_audio_recorder.py::TestAudioOutputStream.test_audio_output_stream_queue_and_callback`
- `tests/test_audio_recorder.py::TestAudioQualityAndGainCalibration.test_calm_ambient_gain_scaling`
- `tests/test_audio_recorder.py::TestDeviceAndMonitorFeatures.test_write_monitor_audio`
- `tests/test_audio_recorder.py::TestAudioQualityAndGainCalibration.test_24bit_calm_ambient_gain_scaling`

## Connected Communities

- **. +1 dirs · patch** (4 cross-edges)
- **. +1 dirs · close** (1 cross-edges)
- **. · AudioOutputStream** (1 cross-edges)
- **. +1 dirs · get_audio_dtype** (1 cross-edges)

## How to Explore

```
analyze(operation:"communities", id:"community-13")
explore(operation:"context", task:"understand . +1 dirs · numpy", format:"gcx")
relations(operation:"usages", target:{symbol:"tests/test_audio_recorder.py::TestAudioOutputStream.test_audio_output_stream_queue_and_callback"}, format:"gcx")
```

_`format: "gcx"` returns the [GCX1 compact wire format](../../docs/wire-format.md) — round-trippable, ~27% fewer tokens than JSON. Drop it for JSON output; agents using `@gortex/wire` or the Go `github.com/gortexhq/gcx-go` package decode either._
