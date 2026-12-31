---
name: gortex-1-dirs-patch
description: "Work in the . +1 dirs · patch area — 83 symbols across 4 files (79% cohesion)"
---

# . +1 dirs · patch

83 symbols | 4 files | 79% cohesion

## When to Use

Use this skill when working on files in:
- ``
- `audio_recorder.py`
- `tests/test_audio_recorder.py`
- `tests/test_pipeline_integrity.py`

## Key Files

| File | Symbols |
|------|---------|
| `` | MagicMock, unittest.mock.patch, patch, io, unittest.mock.MagicMock, ... |
| `audio_recorder.py` | get_current_size, UIState, get_total_bytes, WavSink, error_msg, ... |
| `tests/test_audio_recorder.py` | TestStrictConfigSchemaValidation, test_before_switch_runs_between_stop_and_close, TestDeviceAndMonitorFeatures, test_gain_db_at_unity, TestUIStateGainReset, ... |
| `tests/test_pipeline_integrity.py` | fmt, td, run_session, events, test_audio_left_in_queue_is_written_on_quit, ... |

## Entry Points

- `tests/test_audio_recorder.py::TestDeviceSwitchFinalizesFile.test_engine_flushes_queued_audio_and_closes_file_on_switch`
- `tests/test_audio_recorder.py::TestOutputDeviceSelectionAndMonitor.test_handle_monitor_toggle_flow`
- `tests/test_audio_recorder.py::TestFfmpegCrashRecovery.test_ffmpeg_crash_rotates_to_new_segment`
- `tests/test_audio_recorder.py::TestAudioQualityAndGainCalibration.test_read_key_gain_stepping`
- `tests/test_pipeline_integrity.py::TestPauseAndQuitFlush.test_audio_left_in_queue_is_written_on_quit`

## Connected Communities

- **. +1 dirs · _readline_echo** (20 cross-edges)
- **. +1 dirs · parse_args** (10 cross-edges)
- **. · record_engine** (9 cross-edges)
- **. +1 dirs · numpy** (6 cross-edges)
- **tests +1 dirs · _check** (6 cross-edges)
- **. · _get_config_path** (5 cross-edges)
- **tests · open** (4 cross-edges)
- **. +1 dirs · draw_hud** (4 cross-edges)
- **. · build** (2 cross-edges)
- **tests · _touch** (2 cross-edges)
- **. +1 dirs · cleanup_oldest** (2 cross-edges)
- **. · open · .** (2 cross-edges)
- **. +1 dirs · close** (1 cross-edges)
- **. · enable_windows_ansi** (1 cross-edges)

## How to Explore

```
analyze(operation:"communities", id:"community-45")
explore(operation:"context", task:"understand . +1 dirs · patch", format:"gcx")
relations(operation:"usages", target:{symbol:"tests/test_audio_recorder.py::TestDeviceSwitchFinalizesFile.test_engine_flushes_queued_audio_and_closes_file_on_switch"}, format:"gcx")
```

_`format: "gcx"` returns the [GCX1 compact wire format](../../docs/wire-format.md) — round-trippable, ~27% fewer tokens than JSON. Drop it for JSON output; agents using `@gortex/wire` or the Go `github.com/gortexhq/gcx-go` package decode either._
