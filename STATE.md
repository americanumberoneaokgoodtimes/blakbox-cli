# Project State: `blakbox-cli`

**Version**: `1.4.0` (branch `main`, synced with `origin/main`)  
**Last Verified**: `python -m pytest tests/ -q` → **147 passed, 8 subtests passed**

## What Works Well
- **Core Recording Engine (`RecordingSession` + `AudioSink`)**: Unified event loop in [audio_recorder.py](audio_recorder.py) supporting `WavSink` (flushed per chunk, 4 GiB RIFF cap) and `CompressedSink` (streaming PCM to `ffmpeg` for MP3/FLAC/OGG with crash recovery and circuit breaker).
- **Modular Core (`blakbox_core/`)**: Constants, DSP/PCM serialization, formatting/monotonic file rotation, and audio sinks are cleanly separated in [blakbox_core/](blakbox_core/).
- **Interactive Terminal UX**: Non-blocking PortAudio `AudioInputStream` / `AudioOutputStream`, paginated input/output device pickers, runtime settings menu (`[S]`), auto-gain with fast limiter backoff, pause/resume (`[P]`), rename (`[R]`), and Boss Mode (`[B]`).
- **Config Persistence**: XDG-compliant TOML config (`~/.config/blakbox/config.toml`) with automatic migration from `~/.blakboxrc` and strict schema sanitization.
- **Test Coverage**: 147 unit and pipeline-integrity tests across [tests/test_audio_recorder.py](tests/test_audio_recorder.py) and [tests/test_pipeline_integrity.py](tests/test_pipeline_integrity.py).

## Areas for Future Improvement
- **Further UI/CLI Extraction**: `UIState`, `draw_hud`, `prompt_settings`, `_prompt_select_audio_device`, and `AudioInputStream`/`AudioOutputStream` still reside in [audio_recorder.py](audio_recorder.py) (~2,100 lines). Extracting them into `blakbox_core/ui.py` and `blakbox_core/streams.py` would further reduce module size once test patch targets are updated.
- **Architecture Layer Contracts**: Adding `.gortex.yaml` layer rules once UI/stream modules are separated.
- **Interactive Stress Testing**: Automated tests mock `sounddevice` and `termios`/`msvcrt`; live hardware/WASAPI/ALSA smoke testing remains manual.
