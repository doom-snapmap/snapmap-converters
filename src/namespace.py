# ---
def namespace(args):
    if not args.mod:
        return ""
    # Text declarations use author paths. Cooked binaries must store the final engine paths.
    doc = json.loads(args.mod.read_text(encoding="utf-8-sig"))
    block = doc.get("snapmap-plus") if isinstance(doc, dict) else None
    salt = block.get("salt") if isinstance(block, dict) else None
    if not isinstance(salt, str) or not re.fullmatch("[a-z][a-z0-9]{7}", salt) or salt == "zzstock0":
        raise ValueError("Expected snapmap-plus.salt in mod.json. Refresh the mod in Snapmap+ first.")
    return f"mods/{salt}/"
