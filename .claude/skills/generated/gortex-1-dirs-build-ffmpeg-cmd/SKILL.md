---
name: gortex-1-dirs-build-ffmpeg-cmd
description: "Work in the . +1 dirs · build_ffmpeg_cmd area — 21 symbols across 3 files (91% cohesion)"
---

# . +1 dirs · build_ffmpeg_cmd

21 symbols | 3 files | 91% cohesion

## When to Use

Use this skill when working on files in:
- ``
- `audio_recorder.py`
- `tests/test_audio_recorder.py`

## Key Files

| File | Symbols |
|------|---------|
| `` | index |
| `audio_recorder.py` | build_ffmpeg_cmd, sr, bd, br, ch, ... |
| `tests/test_audio_recorder.py` | test_mp3_uses_high_quality_compression_level, _cmd, TestBuildFfmpegCmd, test_flac_uses_flac_codec, test_mp3_cmd_resamples_unsupported_rate_and_downmixes, ... |

## Connected Communities

- **. +1 dirs · get_ffmpeg_fmt** (1 cross-edges)

## How to Explore

```
analyze(operation:"communities", id:"community-33")
explore(operation:"context", task:"understand . +1 dirs · build_ffmpeg_cmd", format:"gcx")
```

_`format: "gcx"` returns the [GCX1 compact wire format](../../docs/wire-format.md) — round-trippable, ~27% fewer tokens than JSON. Drop it for JSON output; agents using `@gortex/wire` or the Go `github.com/gortexhq/gcx-go` package decode either._
