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
def arguments(description):
    p = argparse.ArgumentParser(description=description, allow_abbrev=False)
    p.add_argument("source", type=Path, help="source file or directory")
    p.add_argument("output", type=Path, nargs="?", default=Path("out"), help="destination folder (default: out)")
    p.add_argument("--name", help="relative asset name without extension, defaults to source stem")
    p.add_argument("--force", action="store_true", help="replace existing output files")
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
    staged = []
    try:
        for rel, contents in files.items():
            file = root / rel
            if file.resolve() != file or not file.resolve().is_relative_to(root):
                raise ValueError(f"Choose a destination without redirected subfolders: {file}")
            if file == args.source.resolve() or (file.exists() and not args.force):
                raise ValueError(f"File already exists: {file}. Use another name or --force for outputs.")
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
        if not sys.argv[1:]:
            p.print_help()
            return
        args = p.parse_args()
        if not args.source.exists():
            raise ValueError(f"Input not found: {args.source}")
        stem = args.source.resolve().stem
        if hasattr(args, "prepare"):
            stem = args.prepare(args) or stem
        args.name = asset_name(args.name) if args.name is not None else normalized_name(stem)
        if args.output.exists() and not args.output.is_dir():
            raise ValueError("The output must be a folder. Omit it to use the out folder.")
        write_files(args, convert(args))
    except json.JSONDecodeError as error:
        raise SystemExit(f"Invalid JSON at line {error.lineno}, column {error.colno}: {error.msg}") from None
    except (ValueError, OSError, RuntimeError, KeyError, TypeError, ArithmeticError, struct.error, IndexError) as error:
        raise SystemExit(f"Conversion failed: {error}") from None
