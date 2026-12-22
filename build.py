"""Assemble standalone DOOM 2016 converter ZIPs. With no arguments build the complete suite."""
import argparse
import ast
import hashlib
import io
from pathlib import Path
import re
import subprocess
import sys
import types
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src"
COMMANDS = ROOT / "converters"
MOD_GUIDE = "docs/mod-assembly.md"
DOWNLOADS = "https://raw.githubusercontent.com/doom-snapmap/snapmap-converters/downloads/"

# Each recipe names the input helpers followed by its format modules in definition order.
# Build-time sharing keeps every ZIP independent at runtime.
MODEL = "scene namespace geometry"
RIG = "skeleton_magic skeleton joint_limit"
IMAGE = "bimage bc1_bc3"
ROOM = MODEL + " packed_basis binary room"
MESH = "units tangents bmodel bcm"
TOOLS = {
    "bmodel": (MODEL + " packed_basis", "units tangents bmodel"),
    "md6": (MODEL + " rig", f"units tangents {RIG} md6 skinning mesh md6_decl"),
    "animation": ("scene namespace rig", f"units {RIG} anim_r1 anim_frames anim_tracks framesets clip"),
    "rebind": ("namespace", "bmodel"),
    "breakable": (MODEL, "units tangents dmodel fragments"),
    "particle": (MODEL + " packed_basis", "units tangents particle quads"),
    "collision": (ROOM + " portals", MESH + " capsule"),
    "sbsp": (ROOM + " portals", MESH + " sbsp"),
    "nav": (ROOM + " portals", MESH + " aas2"),
    "module": (ROOM + " portals images mips levels cube", MESH + " sbsp aas2 ambientsh module_decl " + IMAGE),
    "texture": ("images mips levels", IMAGE + " bc7 emissive"),
    "material": ("images mips lit", IMAGE + " lit_decl"),
    "vmtr": ("images mips lit", IMAGE + " lit_decl atlas_index hdp page"),
    "cubemap": ("images mips levels cube", IMAGE),
    "decal": ("images", "bimage bc7 decalatlas emissive"),
    "icon": ("images mips", IMAGE + " gui"),
    "wem": ("", "wwise"),
}


def read(path):
    return path.read_text(encoding="utf-8")


def validate(script, filename):
    """Check the final script, including conflicts introduced by shared files."""
    tree = ast.parse(script, filename)
    compile(tree, filename, "exec")
    names = set()
    for node in tree.body:
        if isinstance(node, (ast.ClassDef, ast.FunctionDef)):
            if node.name in names:
                raise ValueError(f"{filename} defines {node.name} twice")
            names.add(node.name)
    if not {"configure", "convert", "run"} <= names:
        raise ValueError(f"Missing command functions in {filename}")
    if re.search(r"(?:^ *#.*\n){3}", script, flags=re.M):
        raise ValueError(f"Comment longer than two lines in {filename}")
    for node in ast.walk(tree):
        if isinstance(node, (ast.ClassDef, ast.FunctionDef)) and ast.get_docstring(node):
            doc = node.body[0]
            if doc.end_lineno - doc.lineno > 1:
                raise ValueError(f"Long docstring in {filename} at line {doc.lineno}")


def assemble(name):
    helpers, formats = TOOLS[name]
    folder = COMMANDS / name
    guide = read(folder / "README.md")
    header = f'''"""{guide.splitlines()[0].removeprefix("# ")}.

Start at configure() for options and convert() for the processing steps.
run() validates paths and writes results. The format routines follow convert().
See README.md for file layout, examples and limitations.
"""
from __future__ import annotations
'''
    # Move the imports above the shared code. Preserve every implementation and its comments.
    inputs = [SRC / "common.py", *(SRC / f"{key}.py" for key in helpers.split()), folder / "command.py"]
    imports, sections = [], []
    for path in inputs:
        head, separator, body = read(path).partition("# ---\n")
        if not separator:
            raise ValueError(f"Missing import separator in {path}")
        for line in head.splitlines():
            if line and line not in imports:
                imports.append(line)
        sections.append(body.strip())
    for key in formats.split():
        source = read(SRC / "formats" / f"{key}.py")
        sections.append(f"# {key.replace('_', ' ')}\n{source.strip()}")
    sections.append('if __name__ == "__main__":\n    run()')
    # Let --help and JSON clips work on a clean Python installation.
    optional = {"import numpy as np": "np = None", "from PIL import Image, ImageOps": "Image = ImageOps = None"}
    for line, fallback in optional.items():
        if line in imports:
            imports.remove(line)
            imports.append(f"try:\n    {line}\nexcept ImportError:\n    {fallback}")
    script = header + "\n".join(imports) + "\n\n\n" + "\n\n\n".join(sections) + "\n"
    validate(script, name + ".py")
    return {name + ".py": script, "README.md": guide, "LICENSE": read(ROOT / "LICENSE")}


def native_files():
    # Only ship source and the library compiled from this copy. Ignore local build products.
    files = {}
    for path in sorted((ROOT / "native").rglob("*")):
        if path.is_file() and (path.suffix in {".c", ".h"} or path.name in {"LICENSE", "build.ps1"}):
            files[path.relative_to(ROOT).as_posix()] = path.read_bytes()
    if "native/idjxr/LICENSE" not in files:
        raise ValueError("Missing JPEG XR license")
    with TemporaryDirectory(prefix="hdp-") as temp:
        for name, data in files.items():
            dest = Path(temp) / name
            dest.parent.mkdir(exist_ok=True, parents=True)
            dest.write_bytes(data)
        subprocess.run(["powershell.exe", "-NoProfile", "-File", "native/build.ps1"], check=True, cwd=temp)
        files["native/hdp.dll"] = (Path(temp) / "native/hdp.dll").read_bytes()
    return files


def archive(stem, files, compression=ZIP_DEFLATED):
    # Fixed timestamps and file modes keep archives stable across repeated builds.
    stream = io.BytesIO()
    with ZipFile(stream, "w") as output:
        for name, data in files.items():
            member = ZipInfo(f"{stem}/{name}")
            member.create_system = 3
            member.external_attr = 0o100644 << 16
            output.writestr(member, data, compress_type=compression, compresslevel=9)
    return stream.getvalue()


def bundle_readme(packages):
    """Keep the converter table in one place and make ZIP links work offline."""
    text = read(ROOT / "README.md")
    bundle_link = DOWNLOADS + "doom2016-community-converters.zip"
    if bundle_link not in text:
        raise ValueError("The README must link to the complete bundle")
    repo = "https://github.com/doom-snapmap/snapmap-converters"
    text = re.sub(r"\[[^\]]+\]\(" + re.escape(bundle_link) + r"\)", f"[Project on GitHub]({repo})", text)
    text = text.replace(DOWNLOADS, "")
    for item in [*packages, "SHA256SUMS.txt", MOD_GUIDE]:
        if f"]({item})" not in text:
            raise ValueError(f"Missing README link to {item}")
    # Source guides and licenses live on main. Only the assembly guide is a separate local file.
    source = repo + "/blob/main/"
    return re.sub(r"\]\((?=converters/|native/|docs/contributing\.md\)|LICENSE\))", "](" + source, text)


def package(out, names):
    packages = {}
    for name in names:
        files = assemble(name)
        if name == "vmtr":
            files.update(native_files())
        stem = f"doom2016-{name}"
        packages[stem + ".zip"] = archive(stem, files)
    # A partial build must never replace the complete bundle or checksums.
    if set(names) == set(TOOLS):
        checks = "".join(f"{hashlib.sha256(data).hexdigest()}  {key}\n" for key, data in packages.items())
        packages.update({"SHA256SUMS.txt": checks, "README.md": bundle_readme(packages), MOD_GUIDE: read(ROOT / MOD_GUIDE)})
        bundle = "doom2016-community-converters"
        packages[bundle + ".zip"] = archive(bundle, packages, ZIP_STORED)
    out.mkdir(exist_ok=True, parents=True)
    for name, data in packages.items():
        if "/" in name:
            (out / name).parent.mkdir(exist_ok=True, parents=True)
        (out / name).write_bytes(data.encode("utf-8") if isinstance(data, str) else data)
    print(f"Built {len(names)} converters in {out.resolve()}")


def dispatch(argv):
    """Run the same standalone code the download contains, directly from the checkout."""
    if not argv or argv[0] not in TOOLS:
        raise SystemExit("Choose a converter from " + ", ".join(TOOLS))
    name, *options = argv
    script = name + ".py"
    module = types.ModuleType("converter_" + name)
    sys.modules[module.__name__] = module
    module.__file__ = str(ROOT / script)
    sys.argv = [script, *options]
    exec(compile(assemble(name)[script], script, "exec"), module.__dict__)
    module.run()


if __name__ == "__main__":
    if sys.argv[1:2] in (["help"], ["run"]):
        dispatch(sys.argv[2:3] + ["--help"] if sys.argv[1] == "help" else sys.argv[2:])
        raise SystemExit
    parser = argparse.ArgumentParser(description=__doc__)
    parser.epilog = "Use build.py help TOOL for the console guide or build.py run TOOL ... to convert."
    parser.add_argument("tools", metavar="TOOL", nargs="*", help=", ".join(TOOLS))
    parser.add_argument("--out", type=Path, help="output directory, defaults to dist or dist/individual")
    args = parser.parse_args()
    unknown = set(args.tools) - TOOLS.keys()
    if unknown:
        parser.error(f"Unknown tools: {sorted(unknown)}. See --help for choices.")
    names = list(dict.fromkeys(args.tools or TOOLS))
    default = "dist" if len(names) == len(TOOLS) else "dist/individual"
    package(args.out or ROOT / default, names)
