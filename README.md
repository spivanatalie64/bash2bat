# bash2bat

`bash2bat` is a fast lightweight converter script written in Python that translates Bash shell scripts (`.sh`) into Windows Batch scripts (`.bat`).

## Features

- **Variable Conversions**: Translates `$VAR`, `${VAR}`, `$1`..`$9`, `$@`, `$*`, `$?` to Batch syntax (`%VAR%`, `%1`, `%*`, `%errorlevel%`).
- **Command Mappings**:
  - `echo` -> `echo`
  - `rm -rf` / `rm` -> `rmdir /s /q` / `del /q`
  - `mkdir -p` -> `mkdir`
  - `cp -r` / `cp` -> `xcopy` / `copy`
  - `mv` -> `move`
  - `touch` -> `type nul >`
  - `cat` -> `type`
  - `ls` -> `dir`
  - `pwd` -> `cd`
  - `clear` -> `cls`
  - `export` -> `set`
  - `exit [code]` -> `exit /b [code]`
- **Environment Variable Translations**: Automatically maps `$USER`, `$HOME`, `$TMPDIR` to Windows equivalents (`%USERNAME%`, `%USERPROFILE%`, `%TEMP%`).
- **Control Structures**: Translates `if [ ... ]; then`, `else`, `elif`, and `fi` blocks, supporting file existence checks (`-f`, `-d`, `-e`) and comparison operators (`-eq`, `-ne`, `-gt`, `-ge`, `-lt`, `-le`, `==`, `!=`).

## Quick Start

### Basic Usage

```bash
# Convert a script file and output to terminal
python3 bash2bat.py script.sh

# Convert and save to an output .bat file
python3 bash2bat.py input.sh -o output.bat

# Read from stdin
cat input.sh | python3 bash2bat.py > output.bat
```

## License

MIT

