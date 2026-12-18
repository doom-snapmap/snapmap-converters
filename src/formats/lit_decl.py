NO_PULSE = (("pulsefreq", "{ 0.000000, 0.000000, 0.000000, 0.000000 }"),
            ("pulseinfo", "{ 0.000000, 0.000000, 0.000000, 0.000000 }"),
            ("pulseparms", "{ 0.000000, 1.000000, 5.000000, 0.000000 }"))


def vec4(v):
    v = list(v) + [1.0] * (4 - len(v))
    return "{ %s }" % ", ".join("%.6f" % x for x in v[:4])


def srgb(c):
    """Convert a linear colour to the sRGB values expected in a material declaration."""
    out = []
    for x in c:
        x = min(max(float(x), 0.0), 1.0)
        out.append(x * 12.92 if x <= 0.0031308 else 1.055 * x ** (1.0 / 2.4) - 0.055)
    return out


def standalone_weapon_material(
    maps: dict[str, str],
    *,
    surfacetype: str = "surftype_metal",
    bloommask: str | None = None,
    bloomcolor: tuple[float, float, float] | None = None,
    bloomscale: float | None = None,
    pickup: bool = False,
    arcade: bool = False,
) -> str:
    """Emit a native 2016 standalone lit weapon or static pickup material."""
    lines = [
        "{",
        f"surfacetype\t{surfacetype}",
        "ambientprogram\toutsidenonvmtr",
    ]
    if pickup or arcade:
        lines.append("shadowprogram\tshadownonvmtr")
        lines.append("zprepassprogram\tprezdraw")
    else:
        lines.append("zprepassprogram\tzprepassinvis")
    for slot, key in (("albedo", "sparediffusemap"), ("normal", "sparebumpmap"),
                      ("specular", "sparespecularmap"), ("smoothness", "sparepowermap")):
        if maps.get(slot):
            lines.append(f'{key}\t"{maps[slot]}"')
    if arcade:
        lines.append("addprogram\tbasicadd")
        lines.append("transmap\ttextures/effects/particles/electric/highlight_beams.tga")
        lines.append("smatrix\t{ 2.000000, 0.000000, 0.000000, 0.000000 }")
        lines.append("tmatrix\t{ 0.000000, 2.000000, 0.000000, 0.000000 }")
        lines.append("temp1\t0.350000")
        lines.append("smatrix.w\ttime * temp1")
        lines.append("temp5\t0.250000")
        lines.append("tmatrix.w\ttime * temp5")
        lines.append("temp2\t1.500000")
        lines.append("temp3\ttime * temp2")
        lines.append("temp4\tfiretable_02[temp3]")
        lines.append("temp6\t0.350000")
        lines.append("temp7\ttemp4 * temp6")
        lines.append("temp8\t0.650000")
        lines.append("temp9\ttemp7 + temp8")
        lines.append("color\t{ 1.000000, 1.000000, 1.000000, 1.000000 }")
        lines.append("color2\t{ 0.120000, 1.000000, 0.140000, 1.000000 }")
        lines.append("color2.xyz\ttemp9 * color2")
        lines.append("factor\t2.000000")
        if bloommask:
            lines.append(f'bloommask\t"{bloommask}"')
            if bloomcolor is not None:
                lines.append(f"bloomcolor\t{vec4(srgb(list(bloomcolor)[:3]))}")
            lines.append(f"bloommaskscale\t{min(float(bloomscale if bloomscale is not None else 1.5), 2.5):.6f}")
    else:
        lines += ["%s\t%s" % kv for kv in NO_PULSE]
        if bloommask:
            lines.append(f'bloommask\t"{bloommask}"')
            if bloomcolor is not None:
                lines.append(f"bloomcolor\t{vec4(srgb(list(bloomcolor)[:3]))}")
            lines.append(f"bloommaskscale\t{float(bloomscale if bloomscale is not None else 1.0):.6f}")
    lines += [
        "lightprojatlasscalebias\t0.000000",
        "lightfalloffatlasscalebias\t0.000000",
        "decalsatlasalbedoscalebias\t0.000000",
        "decalsatlasspecularscalebias\t0.000000",
        "decalsatlasnormalscalebias\t0.000000",
        "virtualtexturefeedbackfloat\t{ 1.000000, 2048.000000, 245760.000000, 16.000000 }",
        "physicalfilterparms\tphysicalvmtrfilterparms",
        "minlodmap\t_black",
        "pagetablemap\t_vmtrpagetable",
        "physicalmappingsmap\t_physicalvmtrmappings",
        "physicalpagesmaparray0\t_physicalvmtrpages0",
        "physicalpagesmaparray1\t_physicalvmtrpages0",
        "physicalpagesmap4\t_black",
        "physicalpagesprtmap4\t_black",
        "}",
    ]
    return "\n".join(lines) + "\n"
