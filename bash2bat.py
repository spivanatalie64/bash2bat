#!/usr/bin/env python3
"""
bash2bat - Converts Bash scripts into Windows Batch (.bat) scripts.

Usage:
    bash2bat.py [options] input_script.sh [output_script.bat]
    cat input_script.sh | bash2bat.py

Options:
    -h, --help      Show this help message and exit
    -o FILE         Specify output file
"""

import sys
import re
import os
import argparse

def translate_line(line: str) -> str:
    original_line = line
    stripped = line.strip()

    # Empty line
    if not stripped:
        return line

    # Shebang
    if stripped.startswith("#!"):
        return "@echo off"

    # Comments
    if stripped.startswith("#"):
        comment = stripped[1:].strip()
        indent = line[:len(line) - len(line.lstrip())]
        return f"{indent}REM {comment}"

    # Preserve indentation
    indent = line[:len(line) - len(line.lstrip())]

    # Handle inline comments (simple split if not quoted)
    comment_part = ""
    if " #" in line and not ('"' in line or "'" in line):
        parts = line.split(" #", 1)
        line = parts[0]
        comment_part = f" REM {parts[1].strip()}"

    line_content = line.strip()

    # 1. Common command translation
    # echo
    if re.match(r'^echo\s+', line_content):
        text = line_content[5:].strip()
        # Remove quotes surrounding echo text if present
        if (text.startswith('"') and text.endswith('"')) or (text.startswith("'") and text.endswith("'")):
            text = text[1:-1]
        line_content = f"echo {text}"

    # rm -> del / rmdir
    elif line_content.startswith("rm "):
        args = line_content[3:].strip()
        if "-rf" in args or "-r" in args:
            target = args.replace("-rf", "").replace("-r", "").strip()
            line_content = f"if exist {target} rmdir /s /q {target}"
        elif "-f" in args:
            target = args.replace("-f", "").strip()
            line_content = f"if exist {target} del /f /q {target}"
        else:
            line_content = f"del /q {args}"

    # mkdir -> mkdir (ensure -p flag removed or converted)
    elif line_content.startswith("mkdir "):
        args = line_content[6:].strip()
        args = args.replace("-p ", "").replace("-p", "").strip()
        line_content = f"if not exist {args} mkdir {args}"

    # cp -> copy / xcopy
    elif line_content.startswith("cp "):
        args = line_content[3:].strip()
        if "-r" in args or "-R" in args:
            src_dst = args.replace("-r", "").replace("-R", "").strip()
            line_content = f"xcopy /E /I /Y {src_dst}"
        else:
            line_content = f"copy /Y {args}"

    # mv -> move
    elif line_content.startswith("mv "):
        args = line_content[3:].strip()
        line_content = f"move /Y {args}"

    # touch -> type nul > file
    elif line_content.startswith("touch "):
        target = line_content[6:].strip()
        line_content = f"type nul > {target}"

    # cat -> type
    elif line_content.startswith("cat "):
        target = line_content[4:].strip()
        line_content = f"type {target}"

    # ls -> dir
    elif line_content.startswith("ls"):
        args = line_content[2:].strip()
        args = args.replace("-la", "/a").replace("-l", "").replace("-a", "/a").strip()
        line_content = f"dir {args}".strip()

    # pwd -> cd
    elif line_content == "pwd":
        line_content = "cd"

    # clear -> cls
    elif line_content == "clear":
        line_content = "cls"

    # export VAR=VAL -> set VAR=VAL
    elif line_content.startswith("export "):
        assign = line_content[7:].strip()
        line_content = f"set {assign}"

    # exit [code]
    elif line_content.startswith("exit"):
        args = line_content[4:].strip()
        if args:
            line_content = f"exit /b {args}"
        else:
            line_content = "exit /b %errorlevel%"

    # 2. Variable assignments (VAR=VAL)
    elif re.match(r'^[A-Za-z_][A-Za-z0-9_]*=', line_content):
        line_content = f"set {line_content}"

    # 3. Control structures
    # if [ ... ]; then / if [[ ... ]]; then
    elif line_content.startswith("if ") or line_content.startswith("elif "):
        is_elif = line_content.startswith("elif ")
        prefix = "elif " if is_elif else "if "
        cond_part = line_content[len(prefix):].removesuffix("; then").removesuffix("then").strip()
        
        # Unwrap [ ] or [[ ]]
        if cond_part.startswith("[[") and cond_part.endswith("]]"):
            cond_part = cond_part[2:-2].strip()
        elif cond_part.startswith("[") and cond_part.endswith("]"):
            cond_part = cond_part[1:-1].strip()

        # Parse condition inside
        bat_cond = convert_condition(cond_part)
        if is_elif:
            line_content = f") else if {bat_cond} ("
        else:
            line_content = f"if {bat_cond} ("

    elif line_content in ("then", "{"):
        return "" # handled by parenthesis in if line

    elif line_content == "else":
        line_content = ") else ("

    elif line_content in ("fi", "done", "}"):
        line_content = ")"

    # 4. Variable conversions in line: $VAR -> %VAR%, ${VAR} -> %VAR%, $1 -> %1, etc.
    line_content = convert_variables(line_content)

    return f"{indent}{line_content}{comment_part}"


def convert_condition(cond: str) -> str:
    """Translates bash [ condition ] to batch condition."""
    # $? == 0 -> %errorlevel% equ 0
    cond = cond.replace("$?", "%errorlevel%")
    cond = convert_variables(cond)

    # String equality / comparison operators
    cond = re.sub(r'\s*==\s*', '==', cond)
    cond = re.sub(r'\s*!=\s*', ' NEQ ', cond)
    cond = re.sub(r'\s+-eq\s+', ' EQU ', cond)
    cond = re.sub(r'\s+-ne\s+', ' NEQ ', cond)
    cond = re.sub(r'\s+-gt\s+', ' GTR ', cond)
    cond = re.sub(r'\s+-ge\s+', ' GEQ ', cond)
    cond = re.sub(r'\s+-lt\s+', ' LSS ', cond)
    cond = re.sub(r'\s+-le\s+', ' LEQ ', cond)

    # File checks: -f file -> exist file, -d dir -> exist dir
    if cond.startswith("-f ") or cond.startswith("-e ") or cond.startswith("-d "):
        target = cond.split(" ", 1)[1].strip()
        return f"exist {target}"
    elif cond.startswith("! -f ") or cond.startswith("! -e ") or cond.startswith("! -d "):
        target = cond.split(" ", 2)[2].strip()
        return f"not exist {target}"
    elif cond.startswith("-z "):
        target = cond[3:].strip()
        return f'"{target}"==""'
    elif cond.startswith("-n "):
        target = cond[3:].strip()
        return f'not "{target}"==""'

    return cond


def convert_variables(text: str) -> str:
    """Replaces Bash variables like $VAR, ${VAR}, $1, $@, $? with Batch equivalents."""
    # Special variables
    text = text.replace("$@", "%*")
    text = text.replace("$*", "%*")
    text = text.replace("$?", "%errorlevel%")

    # Positional parameters $1 .. $9
    text = re.sub(r'\$([1-9])', r'%\1', text)

    # Curly brace variables ${VAR}
    text = re.sub(r'\$\{([A-Za-z_][A-Za-z0-9_]*)\}', r'%\1%', text)

    # Standard variables $VAR
    text = re.sub(r'\$([A-Za-z_][A-Za-z0-9_]*)', r'%\1%', text)

    # Common Unix env vars to Windows env vars
    text = text.replace("%USER%", "%USERNAME%")
    text = text.replace("%HOME%", "%USERPROFILE%")
    text = text.replace("%TMPDIR%", "%TEMP%")

    return text


def convert_bash_to_bat(bash_code: str) -> str:
    lines = bash_code.splitlines()
    converted_lines = []

    has_header = False

    for line in lines:
        translated = translate_line(line)
        if translated is not None and translated != "":
            if not has_header and not translated.startswith("@echo off") and not translated.startswith("REM"):
                converted_lines.append("@echo off")
                has_header = True
            elif translated.startswith("@echo off"):
                has_header = True
            converted_lines.append(translated)

    if not has_header:
        converted_lines.insert(0, "@echo off")

    return "\n".join(converted_lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description="Convert Bash scripts to Windows Batch (.bat) scripts.")
    parser.add_argument("input", nargs="?", type=str, help="Input bash script file (reads from stdin if omitted)")
    parser.add_argument("-o", "--output", type=str, help="Output batch script file")

    args = parser.parse_args()

    if args.input:
        if not os.path.exists(args.input):
            print(f"Error: File '{args.input}' not found.", file=sys.stderr)
            sys.exit(1)
        with open(args.input, "r", encoding="utf-8") as f:
            bash_code = f.read()
    else:
        if sys.stdin.isatty():
            parser.print_help()
            sys.exit(0)
        bash_code = sys.stdin.read()

    bat_code = convert_bash_to_bat(bash_code)

    if args.output:
        with open(args.output, "w", encoding="utf-8", newline="\r\n") as f:
            f.write(bat_code)
        print(f"Converted '{args.input or 'stdin'}' -> '{args.output}'")
    else:
        sys.stdout.write(bat_code)


if __name__ == "__main__":
    main()
