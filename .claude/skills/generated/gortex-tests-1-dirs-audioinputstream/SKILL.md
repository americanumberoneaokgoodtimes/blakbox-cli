---
name: gortex-tests-1-dirs-audioinputstream
description: "Work in the tests +1 dirs · AudioInputStream area — 24 symbols across 3 files (62% cohesion)"
---

# tests +1 dirs · AudioInputStream

24 symbols | 3 files | 62% cohesion

## When to Use

Use this skill when working on files in:
- `audio_recorder.py`
- `tests/test_audio_recorder.py`
- `tests/test_pipeline_integrity.py`

## Key Files

| File | Symbols |
|------|---------|
| `audio_recorder.py` | AudioInputStream |
| `tests/test_audio_recorder.py` | test_input_queue_is_bounded_and_counts_drops, TestAudioInputStream, TestAudioInputStreamPauseResume, test_audio_input_stream_reads_queued_data, test_24bit_audio_input_stream_shift, ... |
| `tests/test_pipeline_integrity.py` | __init__, Feed, feed, read, resume, ... |

## Entry Points

- `tests/test_audio_recorder.py::TestAudioInputStreamPauseResume.test_pause_drops_frames_and_clears_queue`
- `tests/test_audio_recorder.py::TestAudioInputStream.test_audio_input_stream_reads_queued_data`
- `tests/test_audio_recorder.py::TestRemediationFixes.test_input_queue_is_bounded_and_counts_drops`
- `tests/test_audio_recorder.py::TestAudioQualityAndGainCalibration.test_24bit_audio_input_stream_shift`

## Connected Communities

- **. +1 dirs · patch** (8 cross-edges)
- **. +1 dirs · numpy** (7 cross-edges)
- **. +1 dirs · get_audio_dtype** (1 cross-edges)
- **. +1 dirs · _readline_echo** (1 cross-edges)

## How to Explore

```
analyze(operation:"communities", id:"community-32")
explore(operation:"context", task:"understand tests +1 dirs · AudioInputStream", format:"gcx")
relations(operation:"usages", target:{symbol:"tests/test_audio_recorder.py::TestAudioInputStreamPauseResume.test_pause_drops_frames_and_clears_queue"}, format:"gcx")
```

_`format: "gcx"` returns the [GCX1 compact wire format](../../docs/wire-format.md) — round-trippable, ~27% fewer tokens than JSON. Drop it for JSON output; agents using `@gortex/wire` or the Go `github.com/gortexhq/gcx-go` package decode either._
