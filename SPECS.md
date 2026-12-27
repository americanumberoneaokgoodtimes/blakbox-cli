# Technical Specifications: `blakbox-cli`

## Architecture Overview

| Component | Path | Responsibilities |
|-----------|------|------------------|
| **CLI & Session Controller** | [audio_recorder.py](audio_recorder.py) | CLI parsing (`parse_args`, `_apply_config_and_validate`, `_resolve_input_device_settings`), terminal raw/cooked mode, PortAudio streams (`AudioInputStream`, `AudioOutputStream`), `UIState`, HUD/prompts (`draw_hud`, `draw_startup`, `prompt_settings`, `_prompt_select_audio_device`), `RecordingSession`, `record_engine`, `main`. |
| **Constants** | [blakbox_core/constants.py](blakbox_core/constants.py) | `VERSION`, `ANSI`, `SUPPORTED_FORMATS`, `DEFAULT_*`, `WAV_MAX_FILE_BYTES`, `MP3_SAMPLE_RATES`, `_SIZE_SUFFIXES`, `_INVALID_NAME_CHARS`. |
| **DSP & Encoding** | [blakbox_core/dsp.py](blakbox_core/dsp.py) | `pack_int24`, `pack_pcm_bytes`, `write_wav_frames`, `apply_gain`, `rms_db`, `get_audio_dtype`, `get_ffmpeg_fmt`, `build_ffmpeg_cmd`. |
| **Storage & Formatting** | [blakbox_core/storage.py](blakbox_core/storage.py) | `fmt_size`, `fmt_time`, `pbar`, `lvl_bar`, `sparkline`, `_parse_index`, `_indexed_files`, `cleanup_oldest`, `next_filename`. |
| **Audio Sinks** | [blakbox_core/sinks.py](blakbox_core/sinks.py) | `AudioSink` (ABC), `WavSink`, `CompressedSink`. |
| **Build Script** | [build.py](build.py) | Cross-platform PyInstaller `--onefile` bundler (`dist/blakbox-<platform-tag>`). |
| **Test Suite** | [tests/test_audio_recorder.py](tests/test_audio_recorder.py), [tests/test_pipeline_integrity.py](tests/test_pipeline_integrity.py) | Unit tests (mocked PortAudio/ffmpeg) and end-to-end pipeline integrity tests. |

## Audio & Storage Parameters
- **Supported Formats**: `wav`, `mp3` (`libmp3lame`), `flac`, `ogg` (`libvorbis`).
- **Bit Depths**: `8`, `16`, `24` (default), `32`.
- **Sample Rate**: `48000` Hz default (`0` = device default; MP3 resamples to nearest rate in `MP3_SAMPLE_RATES`).
- **Channels**: `2` default (`0` = device max capped at 2).
- **Chunk Duration**: `0.5s` (`CHUNK_DURATION = 0.5`), bounded input queue of `240` chunks (`~120s`).
- **Auto-Gain**: Target `-40.0` dBFS (`[-80.0, 0.0]`), deadband `2.0` dB (`[0.5, 20.0]`), gain clamped to `[-30.0, +30.0]` dB with hard-clip backoff (`-3.0` dB).
- **Rotation & Safety**: Monotonic `{base}_{NNNN}.{fmt}` naming, `4` max recordings default, `4_000_000_000` bytes default size limit (WAV clamped to `4_294_967_295 - 64 MiB`), emergency halt below `50 MiB` free disk space, circuit breaker at `3` sink failures within `60.0s`.

## Configuration Schema
Stored as TOML at `$XDG_CONFIG_HOME/blakbox/config.toml` (fallback `~/.config/blakbox/config.toml`; auto-migrates `~/.blakboxrc`). Keys: `format`, `size`, `max_recordings`, `bit_rate`, `bit_depth`, `sample_rate`, `channels`, `length`, `auto_gain_target`, `auto_gain_deadband`, `output_dir`, `device`, `monitor_device`.

## Build & Test Commands
```bash
# Run full test suite
python -m pytest tests/ -v

# Build standalone executable
python build.py
```
