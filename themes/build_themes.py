#!/usr/bin/env python3
"""Generate the HUD theme overlays for EDOMH.

The application loads ``~/.config/odyssey-materials-helper/style.css`` (if it
exists) after its own stylesheets.  Every theme produced here is such an
overlay: it never replaces the stock CSS, it only repaints it.

How an overlay is built
-----------------------
1. ``main.css`` is compiled from the SASS sources of this repository
   (``application/src/main/resources/sass/default``) with libsass, the same
   compiler family the upstream Gradle build uses.  JMetro's dark theme (the
   control skin the app uses) is read from the pinned JMetro jar.
2. Paint layer: every declaration that paints something (colours, fills,
   strokes, effects) is re-emitted, in the original order, with its colours
   remapped to the theme palette.  Re-emitting *all* paint declarations (not
   only the changed ones) keeps the cascade intact: a later rule of the stock
   CSS still wins over an earlier one, exactly as before.  Neutral greys are
   mapped through a tinted ramp, the semantic colours (relevant/irrelevant,
   good/bad, power play...) through the palette; every other colour (faction,
   commodity and icon colours) is kept.
3. Font layer: every ``-fx-font-family`` of the stock CSS is re-emitted with
   the theme font (icon fonts are left alone).
4. Structural layer: a small hand-written template (tabs, headers, inputs,
   scroll bars...) filled with the theme tokens.  Drop shadows and other
   effects are switched off: the themes are cheaper to render than the stock
   look.

Each overlay starts with the licence notices of JMetro (BSD-3-Clause) and of
EDOMH (MIT), copied verbatim from the sources, as both licences require.

Usage:  python3 themes/build_themes.py            (writes themes/dist/*.css)
Needs:  pip install libsass   (only to regenerate; dist/ is committed)
"""
from __future__ import annotations

import hashlib
import io
import json
import re
import sys
import urllib.request
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
SASS_ENTRY = REPO / "application/src/main/resources/sass/default/main.scss"
DIST = HERE / "dist"
CACHE = HERE / ".cache"

JMETRO_URL = "https://repo1.maven.org/maven2/org/jfxtras/jmetro/11.6.16/jmetro-11.6.16.jar"
JMETRO_SHA256 = "5fabfe9399142d2c42cdea5d89f749d27d5ef0dd35ebdf25e0b63092ca59def1"
JMETRO_SHEETS = ["base.css", "dark_theme.css"]

FONT_PLACEHOLDER = "@FONTDIR@"

# --------------------------------------------------------------------------
# Palettes
# --------------------------------------------------------------------------
# ramp: stock grey level (0-255) -> theme colour, interpolated linearly.
# The stock UI uses: 0 black borders, 15 #0f0f0f content, 17 #111 headers,
# 31 #1f1f1f, 37 #252525 JMetro background, 46 #2e2e2e tab pane, 51 #333
# buttons, 128 grey text, 192 silver, 255 white text.
THEMES: dict[str, dict] = {
    "cockpit": {
        "title": "Cockpit HUD",
        "font": "Play",
        "font_files": ["Play/Play-Regular.ttf", "Play/Play-Bold.ttf"],
        "ramp": [(0, "#030201"), (15, "#0b0705"), (17, "#0d0906"), (31, "#150e08"),
                 (37, "#1a110a"), (46, "#22170c"), (51, "#2a1b0d"), (80, "#4a2e14"),
                 (128, "#a07a52"), (192, "#dcb68a"), (255, "#ffe8cc")],
        "accent": "#ff7100", "accent_hi": "#ff9640", "accent_lo": "#5c2a05", "on_accent": "#0b0602",
        "line": "#4a2a10",
        "info": "#58b6ff", "info_hi": "#86caff",
        "good": "#9ad36a", "good_hi": "#b8e292",
        "bad": "#ff5c47", "bad_hi": "#ff8a7a", "bad_strong": "#ff2b14",
        "warn": "#ffd23f", "pp": "#ffbe3d",
        "radius": "0", "tab_style": "fill", "frame": "#c85a06", "heading": "#ff9640", "bar_line": "#ff7100",
    },
    "odyssey": {
        "title": "Odyssey Concourse",
        "font": "Titillium Web",
        "font_files": ["TitilliumWeb/TitilliumWeb-Regular.ttf",
                       "TitilliumWeb/TitilliumWeb-Bold.ttf"],
        "ramp": [(0, "#06080b"), (15, "#0d1116"), (17, "#0f1419"), (31, "#151c24"),
                 (37, "#19212a"), (46, "#1f2833"), (51, "#243040"), (80, "#334255"),
                 (128, "#8596aa"), (192, "#bcc7d4"), (255, "#eef3f8")],
        "accent": "#ff8c2b", "accent_hi": "#ffab66", "accent_lo": "#5a2e0c", "on_accent": "#140900",
        "line": "#2a3644",
        "info": "#5ec2ff", "info_hi": "#8ad3ff",
        "good": "#6fdc8c", "good_hi": "#98e8ad",
        "bad": "#ff6b6b", "bad_hi": "#ff9a9a", "bad_strong": "#ff3b3b",
        "warn": "#ffd166", "pp": "#ffb020",
        "radius": "4", "tab_style": "bar", "frame": "#7d8da1", "heading": "#ffffff", "bar_line": "#2a3644",
    },
    "galmap": {
        "title": "Galaxy Map",
        "font": "Chakra Petch",
        "font_files": ["ChakraPetch/ChakraPetch-Regular.ttf",
                       "ChakraPetch/ChakraPetch-Bold.ttf"],
        "ramp": [(0, "#010409"), (15, "#050c16"), (17, "#061019"), (31, "#091626"),
                 (37, "#0b1a2d"), (46, "#0f2238"), (51, "#122842"), (80, "#1c3d63"),
                 (128, "#6a93b3"), (192, "#a9d4ec"), (255, "#e2f6ff")],
        "accent": "#3ccfff", "accent_hi": "#8ae3ff", "accent_lo": "#0b3b52", "on_accent": "#01111a",
        "line": "#17395c",
        "info": "#7fa8cf", "info_hi": "#a8c8e6",
        "good": "#4fe3a6", "good_hi": "#86efc4",
        "bad": "#ff6b7d", "bad_hi": "#ff9aa6", "bad_strong": "#ff3358",
        "warn": "#ffd56b", "pp": "#ff9d2e",
        "radius": "2", "tab_style": "outline", "frame": "#2a9ccc", "heading": "#8ae3ff", "bar_line": "#17395c",
    },
    "silent": {
        "title": "Silent Running",
        "font": "Rajdhani",
        "font_files": ["Rajdhani/Rajdhani-Regular.ttf",
                       "Rajdhani/Rajdhani-Bold.ttf"],
        "ramp": [(0, "#070809"), (15, "#0f1012"), (17, "#111214"), (31, "#16181b"),
                 (37, "#1a1c20"), (46, "#202327"), (51, "#25292e"), (80, "#363b42"),
                 (128, "#80868f"), (192, "#b6bbc2"), (255, "#e6e8eb")],
        "accent": "#e0782f", "accent_hi": "#f0975a", "accent_lo": "#4a2810", "on_accent": "#140a03",
        "line": "#2a2e33",
        "info": "#6ea9d9", "info_hi": "#93bfe4",
        "good": "#80c98f", "good_hi": "#a5d9b0",
        "bad": "#e57373", "bad_hi": "#ee9a9a", "bad_strong": "#ef4444",
        "warn": "#d9b44a", "pp": "#e3a43c",
        "radius": "3", "tab_style": "bar", "frame": "#565c65", "heading": "#e6e8eb", "bar_line": "#2a2e33",
    },
}

# Stock semantic colours (compiled from sass/default/_variables.scss and
# JMetro) -> palette token.
SEMANTIC = {
    (46, 146, 223): "info",        # $blue: irrelevant materials, links, icons
    (90, 169, 230): "info_hi",     # lighten($blue, 10%)
    (137, 208, 127): "good",       # $green
    (171, 222, 164): "good_hi",    # lighten($green, 10%)
    (255, 124, 124): "bad",        # $red
    (255, 175, 175): "bad_hi",     # lighten($red, 10%)
    (255, 0, 0): "bad_strong",     # $dark-red
    (220, 192, 48): "warn",        # $yellow
    (255, 165, 0): "pp",           # $powerplay
    (0, 120, 215): "accent",       # JMetro accent_color
}

NAMED = {
    "white": (255, 255, 255), "black": (0, 0, 0), "silver": (192, 192, 192),
    "gray": (128, 128, 128), "grey": (128, 128, 128), "red": (255, 0, 0),
    "orange": (255, 165, 0),
}

COLOR_RE = re.compile(
    r"#[0-9a-fA-F]{8}\b|#[0-9a-fA-F]{6}\b|#[0-9a-fA-F]{3}\b"
    r"|rgba?\(\s*[\d.]+\s*,\s*[\d.]+\s*,\s*[\d.]+\s*(?:,\s*[\d.]+\s*)?\)"
    r"|\b(?:white|black|silver|gray|grey|red|orange)\b")

# A declaration belongs to the paint layer when its property paints.
PAINT_PROP_RE = re.compile(
    r"(color|fill|stroke|-fx-effect$|^-fx-background$|^-fx-base$|^-fx-accent$)")
ICON_FONTS = ("FontAwesome", "Segoe MDL2", "Material", "Ikonli", "icomoon")


def hex_to_rgb(value: str) -> tuple[int, int, int]:
    value = value.lstrip("#")
    if len(value) == 3:
        value = "".join(ch * 2 for ch in value)
    return int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16)


def rgb_to_hex(rgb) -> str:
    return "#%02x%02x%02x" % tuple(max(0, min(255, round(c))) for c in rgb)


def parse_color(token: str):
    """Return ((r, g, b), alpha or None) for a colour token."""
    t = token.strip().lower()
    if t in NAMED:
        return NAMED[t], None
    if t.startswith("#"):
        if len(t) == 9:
            return hex_to_rgb(t[:7]), int(t[7:9], 16) / 255
        return hex_to_rgb(t), None
    nums = [float(n) for n in re.findall(r"[\d.]+", t)]
    return (nums[0], nums[1], nums[2]), (nums[3] if len(nums) > 3 else None)


def ramp_color(level: float, ramp) -> tuple[float, float, float]:
    stops = [(lvl, hex_to_rgb(col)) for lvl, col in ramp]
    if level <= stops[0][0]:
        return stops[0][1]
    for (l0, c0), (l1, c1) in zip(stops, stops[1:]):
        if level <= l1:
            f = (level - l0) / (l1 - l0)
            return tuple(a + (b - a) * f for a, b in zip(c0, c1))
    return stops[-1][1]


FRAME_PROPS = ("-fx-stroke", "-fx-border-color")


def map_rgb(rgb, theme, prop: str = "") -> tuple[float, float, float] | None:
    key = tuple(int(round(c)) for c in rgb)
    if key == (255, 255, 255) and prop in FRAME_PROPS:
        return hex_to_rgb(theme["frame"])  # white outlines/separators -> frame colour
    if key in SEMANTIC:
        return hex_to_rgb(theme[SEMANTIC[key]])
    if max(key) - min(key) <= 6:  # neutral grey
        return ramp_color(sum(key) / 3, theme["ramp"])
    return None  # faction / commodity / icon colours stay as they are


def remap_value(value: str, theme, prop: str = "") -> str:
    def repl(m: re.Match) -> str:
        token = m.group(0)
        rgb, alpha = parse_color(token)
        mapped = map_rgb(rgb, theme, prop)
        if mapped is None:
            return token
        if alpha is None:
            return rgb_to_hex(mapped)
        return "rgba(%d, %d, %d, %s)" % (*(round(c) for c in mapped), ("%.3f" % alpha).rstrip("0").rstrip("."))
    return COLOR_RE.sub(repl, value)


# --------------------------------------------------------------------------
# A tiny CSS reader, enough for compiled SASS and JMetro (no nested blocks).
# --------------------------------------------------------------------------
def split_declarations(body: str):
    decls, depth, quote, start = [], 0, None, 0
    for i, ch in enumerate(body):
        if quote:
            if ch == quote:
                quote = None
        elif ch in "'\"":
            quote = ch
        elif ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        elif ch == ";" and depth == 0:
            decls.append(body[start:i])
            start = i + 1
    decls.append(body[start:])
    out = []
    for d in decls:
        if ":" not in d:
            continue
        prop, value = d.split(":", 1)
        prop, value = prop.strip(), " ".join(value.split())
        if prop and value:
            out.append((prop, value))
    return out


def parse_css(css: str):
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    css = re.sub(r"@import[^;]*;", "", css)
    rules = []
    for m in re.finditer(r"([^{}]+)\{([^{}]*)\}", css):
        selector = " ".join(m.group(1).split())
        if selector.startswith("@"):
            continue
        rules.append((selector, split_declarations(m.group(2))))
    return rules


def paint_layer(rules, theme):
    out = []
    for selector, decls in rules:
        keep = []
        for prop, value in decls:
            if PAINT_PROP_RE.search(prop) or COLOR_RE.search(value):
                if prop == "-fx-effect":
                    # cheaper rendering: no shadows, no glows
                    value = "null !important" if value.endswith("!important") else "null"
                else:
                    value = remap_value(value, theme, prop)
                keep.append((prop, value))
        if keep:
            out.append((selector, keep))
    return out


def font_layer(rules, theme):
    out = []
    for selector, decls in rules:
        for prop, value in decls:
            if prop == "-fx-font-family" and not any(f in value for f in ICON_FONTS):
                out.append((selector, [(prop, '"%s"' % theme["font"])]))
    return out


def emit(rules) -> str:
    return "\n".join("%s{%s}" % (sel, ";".join("%s:%s" % d for d in decls)) for sel, decls in rules)


# --------------------------------------------------------------------------
# Inputs
# --------------------------------------------------------------------------
def compile_stock_css() -> str:
    try:
        import sass  # type: ignore
    except ImportError:
        sys.exit("libsass is missing: pip install libsass")
    return sass.compile(filename=str(SASS_ENTRY), output_style="expanded", precision=8)


def jmetro_sheets() -> list[str]:
    CACHE.mkdir(exist_ok=True)
    jar = CACHE / Path(JMETRO_URL).name
    if not jar.exists():
        with urllib.request.urlopen(JMETRO_URL, timeout=60) as resp:
            jar.write_bytes(resp.read())
    digest = hashlib.sha256(jar.read_bytes()).hexdigest()
    if JMETRO_SHA256 and digest != JMETRO_SHA256:
        sys.exit("JMetro jar checksum mismatch: %s" % digest)
    with zipfile.ZipFile(io.BytesIO(jar.read_bytes())) as zf:
        return [zf.read("jfxtras/styles/jmetro/" + name).decode("utf-8") for name in JMETRO_SHEETS]


def licence_notices(jmetro_base: str) -> str:
    """JMetro's BSD-3-Clause and EDOMH's MIT notices, verbatim: both licences
    require them in every copy of the recoloured stylesheets."""
    head = re.match(r"\s*(/\*.*?\*/)", jmetro_base.replace("\r\n", "\n"), re.S)
    if not head or "JFXtras" not in head.group(1):
        sys.exit("JMetro licence header not found in base.css")
    mit = (REPO / "LICENSE").read_text(encoding="utf-8").strip()
    if "*/" in mit:
        sys.exit("LICENSE contains '*/': it cannot go in a CSS comment")
    return "\n".join([
        "/* JMetro licence, from jfxtras/styles/jmetro/base.css: */",
        head.group(1),
        "/* EDOMH licence, from LICENSE:",
        *((" * " + line).rstrip() for line in mit.splitlines()),
        " */",
    ])


def font_faces(theme) -> str:
    return "\n".join(
        "@font-face{font-family:\"%s\";src:url(\"%s/%s\");}" % (theme["font"], FONT_PLACEHOLDER, f)
        for f in theme["font_files"])


def structural_layer(theme) -> str:
    template = (HERE / "src" / "structure.css.in").read_text(encoding="utf-8")
    tokens = dict(theme)
    lvl = {"void": 0, "base": 15, "header": 17, "raised": 31, "raised2": 46, "button": 51,
           "muted": 128, "dim": 192, "text": 255}
    for name, level in lvl.items():
        tokens[name] = rgb_to_hex(ramp_color(level, theme["ramp"]))
    r, g, b = hex_to_rgb(theme["accent"])
    for pct in (10, 18, 30, 45):
        tokens["accent_a%d" % pct] = "rgba(%d, %d, %d, %.2f)" % (r, g, b, pct / 100)

    def sub(m: re.Match) -> str:
        key = m.group(1)
        if key not in tokens:
            raise KeyError("unknown token {{%s}} in structure.css.in" % key)
        return str(tokens[key])

    text = re.sub(r"\{\{(\w+)\}\}", sub, template)
    # tab variants: keep only the block of this theme's tab style
    style = theme["tab_style"]
    text = re.sub(r"/\*<tab:(\w+)>\*/(.*?)/\*</tab>\*/",
                  lambda m: m.group(2) if m.group(1) == style else "", text, flags=re.S)
    return text


def main() -> None:
    stock = parse_css(compile_stock_css())
    jm_css = jmetro_sheets()
    jm = [parse_css(s) for s in jm_css]
    notices = licence_notices(jm_css[JMETRO_SHEETS.index("base.css")])
    DIST.mkdir(exist_ok=True)
    report = {}
    for name, theme in THEMES.items():
        parts = [
            "/* EDOMH HUD theme: %s. Generated by themes/build_themes.py: do not edit. */" % theme["title"],
            "/* managed-by: edomh-hud-themes theme=%s */" % name,
            "/* Recoloured from JMetro %s (JFXtras, BSD-3-Clause) and EDOMH's stylesheets (MIT). Font: %s (SIL OFL 1.1). */"
            % (JMETRO_URL.rsplit("/", 2)[-2], theme["font"]),
            notices,
            font_faces(theme),  # JavaFX only accepts @font-face before the first rule
        ]
        for sheet in jm:
            parts.append(emit(paint_layer(sheet, theme)))
            parts.append(emit(font_layer(sheet, theme)))
        parts.append(emit(paint_layer(stock, theme)))
        parts.append(emit(font_layer(stock, theme)))
        parts.append(structural_layer(theme))
        css = "\n".join(p for p in parts if p) + "\n"
        (DIST / ("%s.css" % name)).write_text(css, encoding="utf-8")
        report[name] = len(css.encode("utf-8"))
    (DIST / "themes.json").write_text(json.dumps(
        {n: {"title": t["title"], "font": t["font"], "font_files": t["font_files"], "accent": t["accent"]}
         for n, t in THEMES.items()}, indent=2) + "\n", encoding="utf-8")
    for name, size in report.items():
        print("%-8s %7.1f KiB" % (name, size / 1024))


if __name__ == "__main__":
    main()
