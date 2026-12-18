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
    p = argparse.ArgumentParser(description=description)
    p.add_argument("source", type=Path, help="source file or directory")
    p.add_argument("output", type=Path, help="destination folder")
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


def run():
    # Blender consumes its own options before the double dash. Plain Python passes arguments directly.
    try:
        p = configure()
        argv = sys.argv[sys.argv.index("--") + 1:] if "bpy" in sys.modules and "--" in sys.argv else sys.argv[1:]
        args = p.parse_args(argv)
        if not args.source.exists():
            raise ValueError(f"Input not found: {args.source}")
        args.name = asset_name(args.name or args.source.resolve().stem.lower())
        if hasattr(args, "mod") and args.mod and not args.mod.is_file():
            raise ValueError(f"Descriptor not found: {args.mod}")
        write_files(args, convert(args))
    except (ValueError, OSError, RuntimeError, KeyError, TypeError, OverflowError, struct.error, IndexError) as error:
        raise SystemExit(f"Conversion failed: {error}") from None
