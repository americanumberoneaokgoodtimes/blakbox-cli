# Blakbox-CLI Audit Fix List

## Critical Issues (Must Fix)

### [BUG-01] File overwrite on rotation - data loss
- **Location**: `next_filename()` function in audio_recorder.py (lines 1350-1358)
- **Issue**: Generates duplicate filenames after cleanup, causing silent overwrites
- **Fix**: Ensure `_parse_index()` finds the maximum existing index and adds 1, not just the next sequential number
- **Verification**: Test with existing files, delete some, then create new file to confirm no overwrites

### [BUG-03] Total bytes tracking incorrect in compressed mode
- **Location**: `record_compressed()` function and size tracking logic
- **Issue**: `total_bytes` counts raw PCM input, not actual output file size
- **Fix**: Use `_get_file_size(cur_file)` for size calculations instead of raw data size
- **Verification**: Record compressed audio, verify file sizes match HUD display and session summary

### [BUG-04] Clipping counter not reset on automatic file rotation
- **Location**: Auto-rotation block in `record_engine()` function (around lines 2245-2253)
- **Issue**: `st.clipping` accumulates across rotations, making counters meaningless
- **Fix**: Reset `st.clipping = 0` when starting a new file in auto-rotation
- **Verification**: Record long session with clipping, verify counter resets on rotation

### [BUG-05] Unix keyboard input non-functional
- **Location**: Terminal input handling in `set_raw_terminal()` and `_readline_echo()`
- **Issue**: Terminal not in raw mode on Unix, requiring Enter key for all controls
- **Fix**: Implement proper raw mode setup/restore using `tty.setcbreak()` and `termios.tcsetattr()`
- **Verification**: Test keyboard controls on Unix/macOS without Enter key

### [BUG-06] Double-launch of ffmpeg on N-key + auto-rotation
- **Location**: `record_engine()` function where new file handler is invoked
- **Issue**: N-key press can trigger both new file and auto-rotation, causing duplicate ffmpeg processes
- **Fix**: Ensure auto-rotation starts ffmpeg once, then continues to next loop iteration for new file
- **Verification**: Press N during rotation, confirm only one ffmpeg process runs

### [BUG-07] Timer inconsistency
- **Location**: Elapsed time calculation in `record_engine()`
- **Issue**: `t0` reset inconsistently (on N-key and rename handlers)
- **Fix**: Set `t0` once at session start and never reset it
- **Verification**: Record session, check that elapsed time shows total session duration

### [BUG-08] No ffmpeg availability check at startup
- **Location**: `record_compressed()` function
- **Issue**: Silent crash when ffmpeg not in PATH
- **Fix**: Add `check_ffmpeg()` call before any recording operations
- **Verification**: Remove ffmpeg from PATH, confirm clear error message

## High Issues (Should Fix)

### [BUG-09] Silent ffmpeg crash mid-recording
- **Location**: `record_compressed()` and compressed sink handling
- **Issue**: BrokenPipeError not caught, no HUD notification
- **Fix**: Add proper error handling with `BrokenPipeError` detection and HUD notification
- **Verification**: Kill ffmpeg process during recording, verify HUD shows error

### [BUG-10] FLAC size estimation inaccuracy
- **Location**: Size estimation logic
- **Issue**: Uses hardcoded 0.55 ratio instead of actual file size
- **Fix**: Use actual OS file size (`os.path.getsize()`) for all size calculations
- **Verification**: Record FLAC, verify size displays match actual file size

### [BUG-11] `total_bytes` over-counts on rename in compressed mode
- **Location**: Size tracking logic in compressed mode
- **Issue**: Over-counting when renaming files
- **Fix**: Use `_get_file_size(cur_file)` consistently for size calculations
- **Verification**: Rename file during recording, verify size tracking remains accurate

### [BUG-12] No keyboard shortcut to reset gain to 1.0
- **Location**: Keyboard handling in `UIState._handle_key()`
- **Issue**: Missing '0' key for gain reset
- **Fix**: Add '0' key handler to reset gain to 1.0 (0 dB)
- **Verification**: Press '0' during recording, verify gain resets to 1.0

### [BUG-13] Output file path not shown after recording ends
- **Location**: Session summary printing
- **Issue**: Files created but path details not shown
- **Fix**: Include detailed file path information in session summary
- **Verification**: Record session, verify file paths shown in summary

## Medium Issues (Nice to Fix)

### [BUG-14] `blakbox1.0.py` untracked legacy file
- **Location**: Repository root
- **Issue**: Legacy file not in `.gitignore`, should be ignored
- **Fix**: Add `blakbox1.0.py` to `.gitignore` file

### [BUG-15] Transcription/translation `.txt` files not gitignored
- **Location**: `.gitignore` file
- **Issue**: Pattern matching for transcribed/translated files missing
- **Fix**: Add glob patterns for `* (transcribed on *.txt)` and `* (translated on *.txt)` to `.gitignore`

### [BUG-16] `_readline_echo` redundant `import sys`
- **Location**: `_readline_echo()` function
- **Issue**: Unnecessary `import sys` inside function
- **Fix**: Remove internal `import sys`, rely on module-level import

### [BUG-17] No `--version` flag
- **Location**: `parse_args()` function
- **Issue**: Missing version flag
- **Fix**: Add `--version` argument with version string
- **Verification**: Run with `--version`, verify output

### [BUG-18] Default `--output-dir` is current working directory
- **Location**: Startup screen display
- **Issue**: Users unaware of output location
- **Fix**: Show absolute output directory path and base name in startup screen
- **Verification**: Record session, verify clear output location display

### [BUG-19] Boss Mode controls not clearly documented
- **Location**: Keyboard controls section
- **Issue**: Boss Mode key hints unclear
- **Fix**: Add clear documentation for Boss Mode (`Shift+B`/`b`) in HUD
- **Verification**: Test Boss Mode, verify clear key hints shown

### [BUG-20] Disk space bar shows free space (filled = good), no warning color
- **Location**: Disk space bar rendering
- **Issue**: Shows free space instead of used space, no color warning
- **Fix**: Show used space (fills as disk fills), color-code red when < 30% free
- **Verification**: Fill disk space, verify red warning appears

### [BUG-21] Size progress bar normalization bug
- **Location**: `pbar()` function usage
- **Issue**: Passes 0-100 value instead of 0.0-1.0 fraction
- **Fix**: Use `pbar(size_frac)` where `size_frac` is 0.0-1.0
- **Verification**: Record small file, verify progress bar shows partial fill

## Feature Requests (To Implement)

### [FEAT-01] Configuration persistence
- **Location**: Config loading/saving functions
- **Issue**: No config file support
- **Fix**: Implement `~/.blakboxrc` or `blakebox.toml` configuration file
- **Verification**: Set defaults in config, verify CLI flags override properly

### [FEAT-03] Pre-flight device test on startup screen
- **Location**: `draw_startup()` function
- **Issue**: No device verification before recording starts
- **Fix**: Add device test that verifies input device is accessible
- **Verification**: Run without valid device, confirm clear error message

### [FEAT-04] README note on WASAPI loopback / Stereo Mix
- **Location**: README.md
- **Issue**: Missing documentation for system audio capture
- **Fix**: Add note about enabling Stereo Mix or virtual audio drivers
- **Verification**: Verify documentation exists and is accurate

### [FEAT-05] Post-recording summary
- **Location**: `_print_session_summary()` function
- **Issue**: Summary not comprehensive enough
- **Fix**: Include detailed file list with sizes and removal status
- **Verification**: Record session, verify comprehensive summary shown

## Configuration Defaults Changes (Required)

Change config defaults for:
- `bit_depth`: from 16 to 24 (use device default if 0)
- `sample_rate`: from 44100 to 48000 (use device default if 0) 
- `channels`: from 2 to 2 (keep same, but validate against device max)

If parameter values are set to 0, take values from the input device parameters for the corresponding device's default metric.

## Testing Requirements

1. All unit tests must pass (66 tests currently)
2. Manual testing of all new functionality
3. Verify all keyboard controls work without Enter key on Unix
4. Verify file rotation works without overwrites
5. Verify compressed mode size tracking is accurate
6. Verify HUD displays correct information throughout recording