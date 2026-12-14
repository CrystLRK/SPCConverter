"""Author SETCOLOR fields carried in the four existing COL scalar pairs."""

COL_MAGIC = 0x434F4C
ALPHA_INHERIT = 1
ALPHA_EXPLICIT = 2
GLOW_DEFAULT = 0
GLOW_DISABLED = 1
GLOW_ENABLED = 2
MODES = {"skyarea": 0, "line": 1}


def _switch(text):
    if text in ("1", "true", "yes", "on"):
        return 1
    if text in ("0", "false", "no", "off"):
        return 0
    raise ValueError("setcolor 的 edgeGlow 和 glow 必须是 0 或 1")


def parse_style(color, arguments):
    hex_text = color.strip().removeprefix("#")
    if len(hex_text) not in (6, 8) or any(ch not in "0123456789abcdefABCDEF" for ch in hex_text):
        raise ValueError("setcolor 颜色必须是 #RRGGBB 或 #RRGGBBAA")
    alpha = ALPHA_INHERIT if len(hex_text) == 6 else ALPHA_EXPLICIT
    rgba = int(hex_text + ("FF" if alpha == ALPHA_INHERIT else ""), 16)
    arguments = [value.strip().lower() for value in arguments]
    mode = MODES[arguments.pop()] if arguments and arguments[-1] in MODES else 0
    edge, glow = 1, GLOW_DEFAULT
    seen = set()
    for index, value in enumerate(arguments):
        name, sign, operand = value.partition("=")
        if not sign and index == 0:
            name, operand = "edgeglow", name
        if name not in ("edgeglow", "glow") or name in seen:
            raise ValueError("setcolor 可选参数为 edgeGlow、glow 和末尾目标类型")
        option = _switch(operand.strip())
        seen.add(name)
        if name == "edgeglow":
            edge = option
        else:
            glow = GLOW_ENABLED if option else GLOW_DISABLED
    return rgba, mode, [[edge, 1], [glow, 1], [alpha, 1], [0, 1]]


def serialize_style(rgba, mode, pairs):
    edge, glow, alpha, _ = (int(pair[0]) for pair in pairs)
    inherited = alpha == ALPHA_INHERIT
    fields = [f"#{rgba >> 8:06X}" if inherited else f"#{rgba:08X}"]
    if alpha == 0:
        # Older COL records controlled both cloned edges and the signed flat style.
        if not edge:
            fields.extend(("edgeGlow=0", "glow=0"))
    else:
        if not edge:
            fields.append("edgeGlow=0")
        if glow != GLOW_DEFAULT:
            fields.append("glow=1" if glow == GLOW_ENABLED else "glow=0")
    if mode:
        fields.append("line")
    return ",".join(fields)


def canonical_style_pairs(fractions):
    edge, glow, alpha, _ = fractions
    if alpha == 0:
        return edge, GLOW_ENABLED if edge else GLOW_DISABLED, ALPHA_EXPLICIT, 0
    return edge, GLOW_ENABLED if glow == GLOW_DEFAULT else glow, alpha, 0


def fit_studio_sky_alpha(chart):
    for note in chart["notes"]:
        if note["type"] != 3 or note.get("flags", 0) != COL_MAGIC << 8:
            continue
        if note["fractions"][2] != [ALPHA_EXPLICIT, 1]:
            continue
        rgba = note["endMs"]
        fitted = ((rgba & 0xFF) * 22673 + 50000) // 100000
        note["endMs"] = (rgba & ~0xFF) | fitted
