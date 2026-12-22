#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Apply the Tukaram Gatha logo layout to build.py before the site build.

Adds the site logo (assets/logo.webp) to the header and homepage hero, the
maker's brand mark (assets/brand.png) to the footer, the favicon / apple-touch
/ og:image tags, and icon generation from assets/logo.webp. Idempotent: once
build.py is patched the script does nothing.
"""
import re
import sys

P = "build.py"
s = open(P, encoding="utf-8").read()

if "make_icons(assets)" in s:
    print("build.py already patched")
    sys.exit(0)


def rep(a, b):
    global s
    if a not in s:
        raise SystemExit("anchor not found: " + a[:70])
    s = s.replace(a, b, 1)


ICONS = '''def make_icons(assets_dir):
    """Favicon, touch icon, 192 icon and og:image, built from assets/logo.webp (needs Pillow)."""
    try:
        from PIL import Image, ImageDraw
    except Exception as e:
        print("Pillow not available, extra icons skipped:", e, file=sys.stderr)
        return
    lp = os.path.join(assets_dir, "logo.webp")
    if not os.path.exists(lp):
        return
    g = Image.open(lp).convert("RGBA")
    cream = (251, 245, 234, 255)

    def badge(size, rounded=True, pad_frac=0.06):
        bg = Image.new("RGBA", (size, size), cream)
        if rounded:
            mask = Image.new("L", (size, size), 0)
            ImageDraw.Draw(mask).rounded_rectangle(
                [0, 0, size - 1, size - 1], radius=max(1, int(size * 0.22)), fill=255)
            bg.putalpha(mask)
        inner = max(1, int(size * (1 - 2 * pad_frac)))
        gg = g.resize((inner, inner), Image.LANCZOS)
        bg.alpha_composite(gg, ((size - inner) // 2, (size - inner) // 2))
        return bg

    badge(32).save(os.path.join(assets_dir, "favicon-32.png"))
    badge(192).save(os.path.join(assets_dir, "logo-192.png"))
    badge(180, rounded=False, pad_frac=0.04).save(os.path.join(assets_dir, "apple-touch-icon.png"))
    badge(48).save(os.path.join(assets_dir, "favicon.ico"), format="ICO", sizes=[(16, 16), (32, 32), (48, 48)])
    og = Image.new("RGB", (1200, 630), (251, 245, 234))
    logo_og = g.resize((470, 470), Image.LANCZOS)
    og.paste(logo_og, ((1200 - 470) // 2, (630 - 470) // 2), logo_og)
    og.save(os.path.join(assets_dir, "og-image.jpg"), quality=88)


'''

rep(".brand svg{width:34px;height:34px;color:var(--accent);flex:none}",
    ".brand img{width:36px;height:36px;flex:none;display:block;object-fit:contain}")
rep(".hero .mark{width:74px;height:74px;color:var(--accent)}",
    ".hero .mark{width:min(72vw,280px);height:auto;display:block;margin:0 auto 8px;"
    "filter:drop-shadow(0 2px 6px rgba(80,40,10,.15))}")
rep("footer.site p{margin:4px 0}",
    "footer.site p{margin:4px 0}\n"
    "footer.site .brand-mark{display:block;width:44px;height:44px;margin:8px 0 0;opacity:.85}\n"
    "@media (prefers-color-scheme: dark){ footer.site .brand-mark{filter:invert(1)} }")
rep('<meta property="og:locale" content="mr_IN">',
    '<meta property="og:locale" content="mr_IN">\n'
    '<meta property="og:image" content="{BASE_URL}/assets/og-image.jpg">\n'
    '<meta property="og:image:width" content="1200">\n'
    '<meta property="og:image:height" content="630">\n'
    '<meta property="og:image:alt" content="{esc(SITE_NAME)}">')
rep('<link rel="icon" href="{root}assets/logo.svg" type="image/svg+xml">',
    '<link rel="icon" href="{root}assets/favicon.ico" sizes="any">\n'
    '<link rel="icon" type="image/png" sizes="32x32" href="{root}assets/favicon-32.png">\n'
    '<link rel="icon" type="image/png" sizes="192x192" href="{root}assets/logo-192.png">\n'
    '<link rel="apple-touch-icon" href="{root}assets/apple-touch-icon.png">')
rep('<a class="brand" href="{root}"><svg viewBox="0 0 100 100" aria-hidden="true">'
    '<g fill="currentColor">{logo_petals()}</g></svg><b>{esc(SITE_NAME)}</b></a>',
    '<a class="brand" href="{root}"><img src="{root}assets/logo.webp" alt="{esc(SITE_NAME)}" '
    'width="36" height="36"><b>{esc(SITE_NAME)}</b></a>')

s, n = re.subn(
    r"<p>[^<]*\{esc\(MAKER\)\}</p>",
    '<p>Made by {esc(MAKER)}</p>\n'
    '<img class="brand-mark" src="{root}assets/brand.png" alt="{esc(MAKER)}" width="44" height="44">',
    s, count=1)
if n != 1:
    raise SystemExit("maker footer anchor not found")

rep('<svg class="mark" viewBox="0 0 100 100" aria-hidden="true">'
    '<g fill="currentColor">{logo_petals()}</g></svg>',
    '<img class="mark" src="assets/logo.webp" alt="{esc(SITE_NAME)}" width="300" height="300">')

rep("def esc(s):\n    return html.escape(s, quote=True)",
    ICONS + "def esc(s):\n    return html.escape(s, quote=True)")

rep('''    with open(os.path.join(assets, "logo.svg"), "w", encoding="utf-8") as f:
        f.write(favicon_svg())
    src_assets = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")
    src_js = os.path.join(src_assets, "app.js")
    if os.path.exists(src_js):
        shutil.copyfile(src_js, os.path.join(assets, "app.js"))''',
'''    src_assets = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")
    if os.path.isdir(src_assets):
        for fn in sorted(os.listdir(src_assets)):
            sp = os.path.join(src_assets, fn)
            if os.path.isfile(sp) and fn != "style.css":
                shutil.copyfile(sp, os.path.join(assets, fn))
    make_icons(assets)''')

open(P, "w", encoding="utf-8").write(s)
print("build.py patched")
