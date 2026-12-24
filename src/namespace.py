import secrets
# ---
def module_identity(args, files):
    if args.mod:
        return namespace(args)
    alphabet = "abcdefghijklmnopqrstuvwxyz"
    salt = "zzstock0"
    while salt == "zzstock0":
        salt = secrets.choice(alphabet) + "".join(secrets.choice(alphabet+"0123456789") for _ in range(7))
    descriptor = {"name": args.title, "description": args.title, "snapmap-plus": {"format": 2, "salt": salt}}
    files["mod.json"] = json.dumps(descriptor, indent=2) + "\n"
    return f"mods/{salt}/"


def select_mod(args):
    # An existing destination can supply its own ID. A stock JSON clip names the game's rig.
    descriptor = args.output / "mod.json"
    stock = hasattr(args, "skeleton") and not args.skeleton and args.source.suffix.lower() == ".json"
    if args.mod is None and descriptor.is_file() and not stock:
        args.mod = descriptor
    if args.mod and args.mod.is_dir():
        args.mod = args.mod / "mod.json"
    if args.mod and descriptor.is_file() and descriptor.resolve() != args.mod.resolve():
        raise ValueError("Output and --mod refer to different mods. Use the destination mod or stage into out/.")
    if args.mod and not args.mod.is_file():
        raise ValueError(f"Descriptor not found: {args.mod}. Choose the mod folder containing mod.json.")


def namespace(args):
    if getattr(args, "module_namespace", None):
        return args.module_namespace
    if not args.mod:
        return ""
    # Text declarations use author paths. Cooked binaries must store the final engine paths.
    doc = json.loads(args.mod.read_text(encoding="utf-8-sig"))
    block = doc.get("snapmap-plus") if isinstance(doc, dict) else None
    salt = block.get("salt") if isinstance(block, dict) else None
    if not isinstance(salt, str) or not re.fullmatch("[a-z][a-z0-9]{7}", salt) or salt == "zzstock0":
        raise ValueError("Missing or invalid mod ID. Open Mods in Snapmap+ and press Refresh before converting.")
    return f"mods/{salt}/"
