import argparse
import json
import math
import os
from pathlib import Path
import re
import struct
import sys
import tempfile
# ---
def _option_label(action):
    if not action.option_strings:
        return action.dest
    flags = ", ".join(action.option_strings)
    if action.nargs == 0:
        return flags
    if action.metavar:
        meta = action.metavar
    elif action.choices is not None:
        items = list(action.choices)
        meta = "|".join(map(str, items)) if len(items) <= 5 else f"{items[0]}..{items[-1]}"
    else:
        meta = action.dest.upper()
    return f"{flags} {meta}"


def render_help(p):
    """Format a structured console guide with uses, examples and aligned options."""
    prog = Path(p.prog or sys.argv[0]).name
    lines = [f"{prog} - {p.description}"]
    inputs, writes, examples = getattr(p, "_guide", ("", "", ()))
    if inputs or writes:
        lines.append("\nUses")
        if inputs:
            lines.append(f"  Input    {inputs}")
        if writes:
            lines.append(f"  Writes   {writes}")
    pos = " ".join(f"[{a.dest}]" if a.nargs == "?" else f"<{a.dest}>"
                   for a in p._actions if not a.option_strings)
    lines.extend(["\nUsage", "  " + f"py {prog} {pos} [options]".replace("  ", " "), f"  py {prog} help"])
    if examples:
        lines.append("\nExamples")
        lines.extend(f"  {ex}" for ex in examples)
    rows = []
    for action in p._actions:
        if "-h" in action.option_strings:
            continue
        note = action.help or ""
        if note[:1].islower():
            note = note[:1].upper() + note[1:]
        if action.default not in (None, False, [], ()) and action.option_strings and "default" not in note.lower():
            note = f"{note} (default: {action.default})".strip()
        rows.append((_option_label(action), note))
    rows.append(("-h, --help, help", "Show this help guide and exit"))
    width = max(22, max(len(label) for label, _ in rows) + 3)
    lines.append("\nOptions")
    lines.extend(f"  {label:<{width}}{note}".rstrip() for label, note in rows)
    return "\n".join(lines) + "\n"


def describe(p, inputs, writes, *examples):
    p._guide = (inputs, writes, examples)
    return p


def arguments(description, *, destination="mod root or staging folder"):
    p = argparse.ArgumentParser(description=description, allow_abbrev=False)
    p.add_argument("source", type=Path, help="source file or directory")
    p.add_argument("output", type=Path, nargs="?", default=Path("out"), help=f"{destination} (default: out)")
    p.add_argument("--name", help="relative asset name without extension, defaults to source stem")
    p.add_argument("--force", action="store_true", help="replace existing output files")
    p.add_argument("--dry-run", action="store_true", help="preview all paths and conflicts without writing")
    p.format_help = lambda: render_help(p)
    return p


def asset_name(value):
    # Validate each component before using the same name as a file path and a decl reference.
    parts = value.split("/")
    for part in parts:
        if not re.fullmatch(r"[a-z0-9_-]+", part) or re.fullmatch(r"(con|prn|aux|nul|com\d|lpt\d)", part):
            raise ValueError(f"Use lowercase letters, numbers, underscores, hyphens and / in asset names. Check {value!r} or pass --name.")
    return value


def positive(x):
    number = float(x)
    if not math.isfinite(number) or number <= 0:
        raise ValueError("Expected a finite positive number")
    return number


def write_files(args, files):
    # Stage every file beside its destination. Only start replacing files after all writes succeed.
    root = args.output.resolve()
    targets = []
    conflicts = []
    for rel, contents in files.items():
        file = root / rel
        if file.resolve() != file or not file.is_relative_to(root):
            raise ValueError(f"Choose a destination without redirected subfolders: {file}")
        if file == args.source.resolve() or file.is_dir():
            raise ValueError(f"Choose a different output path: {file}")
        exists = file.exists()
        if exists:
            conflicts.append(file)
        if args.dry_run:
            print(f"{'Would replace' if exists else 'Would write'} {file}")
        targets.append((file, contents))
    if args.dry_run:
        if targets:
            print(f"Dry run: {len(targets)} outputs, {len(conflicts)} existing. No files written.")
        return
    if conflicts and not args.force:
        raise ValueError(f"File already exists: {conflicts[0]}. Use --dry-run to review all paths, "
                         "then choose another name or --force for outputs.")
    staged = []
    try:
        for file, contents in targets:
            file.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(dir=file.parent, delete=False) as tmp:
                staged.append((Path(tmp.name), file))
                tmp.write(contents.encode("utf-8") if isinstance(contents, str) else contents)
        for tmp, file in staged:
            os.replace(tmp, file)
            print(f"Wrote {file} ({file.stat().st_size:,} bytes)")
    finally:
        for tmp, _ in staged:
            tmp.unlink(missing_ok=True)


def normalized_name(stem):
    # Preserve explicit names. Normalize ordinary filenames such as "Door Panel 01.png".
    name = re.sub(r"[^a-z0-9_-]+", "_", stem.lower()) or "asset"
    if name != stem:
        print(f"Using asset name {name!r}. Change it with --name.")
    return asset_name(name)


def run():
    try:
        p = configure()
        if not sys.argv[1:] or sys.argv[1].lower() in ("help", "-h", "--help", "/?"):
            p.print_help()
            return
        argv = sys.argv[1:]
        if getattr(p, "compile_mode", False) and argv[0] == "compile":
            argv = argv[1:]
        args = p.parse_args(argv)
        if getattr(args, "out", None):
            if args.output != Path("out"):
                raise ValueError("Use either a destination folder or --out")
            args.output = args.out
        if not args.source.exists():
            raise ValueError(f"Input not found: {args.source}")
        stem = args.source.resolve().stem
        if hasattr(args, "prepare"):
            stem = args.prepare(args) or stem
        args.name = asset_name(args.name) if args.name is not None else normalized_name(stem)
        if args.output.exists() and not args.output.is_dir():
            raise ValueError("The output must be a folder. Omit it to use the out folder.")
        files = convert(args)
        write_files(args, files)
        if files and not args.dry_run and getattr(args, "next_step", None):
            print(args.next_step)
    except json.JSONDecodeError as error:
        raise SystemExit(f"Invalid JSON at line {error.lineno}, column {error.colno}: {error.msg}") from None
    except (ValueError, OSError, RuntimeError, KeyError, TypeError, ArithmeticError, struct.error, IndexError) as error:
        raise SystemExit(f"Conversion failed: {error}") from None
