# Changelog

## [Unreleased]

### Refactoring & Architecture
- Extracted `blakbox_core` package ([constants.py](blakbox_core/constants.py), [dsp.py](blakbox_core/dsp.py), [storage.py](blakbox_core/storage.py), [sinks.py](blakbox_core/sinks.py)) while preserving `audio_recorder` re-exports and PyInstaller single-file compatibility.
- Decomposed `record_engine` into `RecordingSession` with dedicated methods for rotation, sink failure recovery, monitor syncing, paused/active ticks, auto-gain/metrics, and cleanup.
- Decomposed `parse_args` into `_apply_config_and_validate`, `_print_input_devices_and_exit`, and `_resolve_input_device_settings`.
- Unified `prompt_select_device` and `prompt_select_output_device` via `_prompt_select_audio_device`.
- Simplified `prompt_settings` (`_render_settings_menu`, `_save_settings_changes`, `_edit_setting_entry`), `draw_hud` (`_resolve_hud_device_label`, `_build_hud_lines`), and `parse_size_str` (`_SIZE_SUFFIXES`).
- Replaced recursive retry in `draw_startup` with an iterative `while` loop.
- Deduplicated `_touch` helpers in [tests/test_audio_recorder.py](tests/test_audio_recorder.py) via `_touch_file`.

### Fixes & Hygiene
- Fixed [.github/workflows/build.yml](.github/workflows/build.yml) tag version check to read `VERSION` from `blakbox_core/constants.py`.
- Added unit tests for `prompt_settings` and grouped HUD controls in [tests/test_audio_recorder.py](tests/test_audio_recorder.py).
- Grouped HUD controls (`Session`, `Audio`, `System`), clarified `[Shift+B] Boss` hint, and returned session edits on `Enter` in `prompt_settings`.
- Fixed transcription/translation glob patterns in [.gitignore](.gitignore) (`* (transcribed on *).txt`, `* (translated on *).txt`).
- Removed duplicate `numpy` entry in [requirements.txt](requirements.txt).
- Updated [README.md](README.md) defaults, keyboard controls (`S`), auto-gain flags, and XDG config path; added [STATE.md](STATE.md) and [SPECS.md](SPECS.md).
