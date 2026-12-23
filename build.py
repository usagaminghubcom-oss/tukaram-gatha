#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""तुकाराम महाराज गाथा — static site builder.

Reads Tukaram Maharaj's abhangs from the public-domain Marathi Wikisource
dataset (cltk/marathi_text_wikisource, gatha 1-4500) and fills any numbers that
are missing (or 4501+) from the current Marathi Wikisource pages for the same
gatha, then writes a static site (one page per abhang, A-Z browse pages,
search index, sitemap).
"""
import argparse
import datetime
import html
import json
import os
import re
import shutil
import sys
import time
import unicodedata
import urllib.parse
import urllib.request

BASE_URL = "https://usagaminghubcom-oss.github.io/tukaram-gatha"
SITE_NAME = "तुकाराम महाराज गाथा"
MAKER = "रोहन ठाकरे"

CLTK_BASE = "https://raw.githubusercontent.com/cltk/marathi_text_wikisource/master/datasets/tukaramgatha/"
CLTK_RANGES = [(1, 300), (301, 600), (601, 900), (901, 1200), (1201, 1500),
               (1501, 1800), (1801, 2100), (2101, 2400), (2401, 2700),
               (2701, 3000), (3001, 3300), (3301, 3600), (3601, 3900),
               (3901, 4200), (4201, 4500)]
WS_PAGES = [
    "गाथा १ ते ३००", "गाथा ३०१ ते ६००", "गाथा ६०१ ते ९००",
    "गाथा ९०१ ते १२००", "गाथा १२०१ ते १५००", "गाथा १५०१ ते १८००",
    "गाथा १८०१ ते २१००", "गाथा २१०१ ते २४००", "गाथा २४०१ ते २७००",
    "गाथा २७०१ ते ३०००", "गाथा ३००१ ते ३३००", "गाथा ३३०१ ते ३६००",
    "गाथा ३६०१ ते ३९००", "गाथा ३९०१ ते ४२००", "गाथा ४२०१ ते ४५८३",
]

DEV = "०१२३४५६७८९"
NUM_LAT = re.compile(r"^[0-9]+$")
NUM_ANY = re.compile(r"^[०-९0-9]+$")
DANDA_RE = re.compile(r"[।!?]")

UA = {"User-Agent": "tukaram-gatha-site-builder/1.0 (static site; github.com/usagaminghubcom-oss)"}


def fetch(url, tries=3):
    last = None
    for k in range(tries):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=90) as r:
                return r.read().decode("utf-8", errors="replace")
        except Exception as e:
            last = e
            time.sleep(2 * (k + 1))
    raise last


def dev_to_int(s):
    return int("".join(str(DEV.index(c)) if c in DEV else c for c in s))


def to_dev(n):
    return "".join(DEV[int(c)] for c in str(n))


# ---------------------------------------------------------------- cleaning

MOJI_RE = re.compile(r"[\u0080-\u00ff]{2,}")


def fix_mojibake(s):
    """Repair UTF-8 text that was wrongly decoded as latin-1 (e.g. à¤¸à¤®)."""
    if "à¤" not in s and "à¥" not in s and "\u0080" not in s and "Ã" not in s:
        return s

    def rep(m):
        run = m.group(0)
        try:
            return run.encode("latin-1").decode("utf-8")
        except Exception:
            return run

    return MOJI_RE.sub(rep, s)


def clean_text(s):
    s = fix_mojibake(s)
    s = s.replace("\u200c", "").replace("\u200d", "").replace("\ufeff", "")
    s = s.replace("\u00a0", " ").replace("\t", " ")
    s = re.sub(r"[ ]{2,}", " ", s)
    return s.strip()


def ocr_clean(s):
    """Small fixes for common OCR slips on the Wikisource pages."""
    s = re.sub(r"([\u0915-\u0939])िH", r"\1Hि", s)
    s = s.replace("Y", "ज्ञ").replace("H", "क्त")
    s = s.replace("ज्ञाा", "ज्ञा").replace("ह्म", "म्ह")
    return s


# ---------------------------------------------------------------- parsing

def is_section_line(line):
    return bool(re.search(r"[-–—]\s*अभंग", line)) or line in ("अभंग", "अभंगे")


def put(out, num, lines):
    lines = [l for l in lines if l.strip()]
    if not lines:
        return
    if num in out:
        if len(" ".join(lines)) <= len(" ".join(out[num])):
            return
    out[num] = lines


def parse_dataset_text(text, ocr=False):
    """Parse a cltk/wikisource text dump into {number: [lines]}."""
    out = {}
    cur = None
    buf = []
    for raw in text.replace("\r", "").split("\n"):
        ln = clean_text(raw)
        if not ln:
            continue
        if is_section_line(ln):
            continue
        if re.fullmatch(r"॥\s*[०-९0-9]+\s*॥", ln):
            continue
        if NUM_ANY.match(ln) and len(ln) <= 4:
            if cur is not None:
                put(out, cur, buf)
            cur = dev_to_int(ln)
            buf = []
            continue
        if cur is None:
            continue
        if ocr:
            ln = ocr_clean(ln)
        buf.append(ln)
    if cur is not None:
        put(out, cur, buf)
    return out


def parse_wikisource_wikitext(wikitext):
    i = wikitext.find("<poem>")
    j = wikitext.rfind("</poem>")
    body = wikitext[i + 6:j] if i != -1 and j != -1 else wikitext
    out = {}
    cur = None
    buf = []
    for raw in body.split("\n"):
        ln = raw.strip()
        if not ln:
            continue
        if ln.startswith("{{") or ln.startswith("[[") or ln.startswith("}}") or ln.startswith("|"):
            continue
        ln = clean_text(ln)
        if not ln:
            continue
        if is_section_line(ln) or re.fullmatch(r"॥\s*[०-९0-9]+\s*॥", ln):
            continue
        if NUM_LAT.match(ln) and len(ln) <= 4:
            if cur is not None:
                put(out, cur, buf)
            cur = int(ln)
            buf = []
            continue
        if cur is None:
            continue
        buf.append(ocr_clean(ln))
    if cur is not None:
        put(out, cur, buf)
    return out


def ws_wikitext(page_title, ws_json=None):
    if ws_json:
        try:
            d0 = json.loads(open(ws_json, encoding="utf-8").read())
            t0 = d0.get("parse", {}).get("title", "")
            if t0.endswith(page_title):
                return d0["parse"]["wikitext"]
        except Exception:
            pass
    url = ("https://mr.wikisource.org/w/api.php?action=parse&page="
           + urllib.parse.quote("तुकाराम गाथा/" + page_title)
           + "&prop=wikitext&format=json&formatversion=2")
    return json.loads(fetch(url))["parse"]["wikitext"]


# ---------------------------------------------------------------- slugs

CONS = {
    "क": "k", "ख": "kh", "ग": "g", "घ": "gh", "ङ": "ng",
    "च": "ch", "छ": "chh", "ज": "j", "झ": "jh", "ञ": "ny",
    "ट": "t", "ठ": "th", "ड": "d", "ढ": "dh", "ण": "n",
    "त": "t", "थ": "th", "द": "d", "ध": "dh", "न": "n",
    "प": "p", "फ": "ph", "ब": "b", "भ": "bh", "म": "m",
    "य": "y", "र": "r", "ल": "l", "व": "v", "श": "sh", "ष": "sh",
    "स": "s", "ह": "h", "ळ": "l",
}
VOW = {"अ": "a", "आ": "aa", "इ": "i", "ई": "ee", "उ": "u", "ऊ": "oo",
       "ऋ": "ri", "ए": "e", "ऐ": "ai", "ओ": "o", "औ": "au", "ॐ": "om"}
MATRA = {"ा": "aa", "ि": "i", "ी": "ee", "ु": "u", "ू": "oo", "ृ": "ri",
         "े": "e", "ै": "ai", "ो": "o", "ौ": "au", "ॅ": "e", "ॉ": "o"}
VIRAMA = "\u094d"
NUKTA = "\u093c"
ANUSVARA = "ं"
VISARGA = "ः"


def translit(text):
    out = []
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if text.startswith("क्ष", i):
            out.append("ksh"); i += 3; continue
        if text.startswith("ज्ञ", i):
            out.append("dny"); i += 3; continue
        if ch in CONS:
            out.append(CONS[ch])
            nxt = text[i + 1] if i + 1 < n else ""
            if nxt == VIRAMA:
                i += 2
                continue
            if nxt in MATRA:
                out.append(MATRA[nxt]); i += 2
                continue
            if nxt == NUKTA:
                i += 2
                continue
            out.append("a"); i += 1
            continue
        if ch in VOW:
            out.append(VOW[ch]); i += 1; continue
        if ch in MATRA:
            out.append(MATRA[ch]); i += 1; continue
        if ch == ANUSVARA:
            out.append("n"); i += 1; continue
        if ch == VISARGA:
            out.append("h"); i += 1; continue
        if ch in (VIRAMA, NUKTA):
            i += 1; continue
        if ch.isalnum() and ord(ch) < 128:
            out.append(ch.lower()); i += 1; continue
        if ch.isspace():
            out.append(" "); i += 1; continue
        i += 1
    s = "".join(out).lower()
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return s


def make_slug(num, title):
    t = translit(title)
    if not t:
        t = "abhang"
    words = t.split("-")
    keep = []
    total = 0
    for w in words:
        if not w:
            continue
        if total + len(w) + 1 > 56 and keep:
            break
        keep.append(w); total += len(w) + 1
    t = "-".join(keep) if keep else "abh"
    return f"{num}-{t}"


# ---------------------------------------------------------------- titles, akshara

def make_title(lines, num):
    first = lines[0].strip()
    first = re.sub(r"^[०-९0-9]+\s*[.)]\s*", "", first)
    parts = DANDA_RE.split(first)
    t = parts[0].strip() if parts else first
    t = t.replace("॥", "").replace("|", "").strip(" -–—:,")
    if not t:
        t = first.replace("॥", "").strip()
    if len(t) > 90:
        t = t[:90].rsplit(" ", 1)[0]
    return t or f"अभंग क्र. {to_dev(num)}"


VARGA = [
    ("svara", "स्वर (अ–औ)", ["अ", "आ", "इ", "ई", "उ", "ऊ", "ऋ", "ए", "ऐ", "ओ", "औ"]),
    ("ka", "क वर्ग", ["क", "ख", "ग", "घ", "ङ"]),
    ("cha", "च वर्ग", ["च", "छ", "ज", "झ", "ञ"]),
    ("tta", "ट वर्ग", ["ट", "ठ", "ड", "ढ", "ण"]),
    ("ta", "त वर्ग", ["त", "थ", "द", "ध", "न"]),
    ("pa", "प वर्ग", ["प", "फ", "ब", "भ", "म"]),
    ("ya", "य वर्ग", ["य", "र", "ल", "व"]),
    ("sha", "श वर्ग", ["श", "ष", "स", "ह", "ळ"]),
    ("ksha", "क्ष, ज्ञ", ["क्ष", "ज्ञ"]),
]
LETTER_TO_GROUP = {}
for key, label, letters in VARGA:
    for l in letters:
        LETTER_TO_GROUP[l] = key


def first_letter(title):
    t = title.strip()
    if t.startswith("क्ष"):
        return "क्ष"
    if t.startswith("ज्ञ"):
        return "ज्ञ"
    for ch in t[:4]:
        if ch in VOW or ch in CONS:
            return ch
    return "अ"


# ---------------------------------------------------------------- HTML

CSS = """/* तुकाराम महाराज गाथा */
:root{
  --bg:#fbf5ea; --card:#fffdf7; --ink:#2a1a10; --muted:#7d6654;
  --accent:#9a3412; --accent-2:#b45309; --line:#e7d8c3; --soft:#f4e8d4;
  --shadow:0 1px 2px rgba(80,40,10,.08);
}
@media (prefers-color-scheme: dark){
  :root{ --bg:#15100c; --card:#1f1712; --ink:#f3e9db; --muted:#b39b86;
    --accent:#f59e0b; --accent-2:#fbbf24; --line:#3a2c20; --soft:#2a1f17;
    --shadow:0 1px 2px rgba(0,0,0,.4); }
}
*{box-sizing:border-box}
html{-webkit-text-size-adjust:100%}
body{margin:0;background:var(--bg);color:var(--ink);
  font-family:"Mukta","Noto Sans Devanagari","Nirmala UI",system-ui,-apple-system,"Segoe UI",sans-serif;
  font-size:18px;line-height:1.65}
a{color:var(--accent);text-decoration:none}
a:hover{text-decoration:underline}
.wrap{max-width:720px;margin:0 auto;padding:0 18px}
header.site{border-bottom:1px solid var(--line);background:var(--bg);position:sticky;top:0;z-index:5}
header.site .wrap{display:flex;align-items:center;gap:12px;padding:10px 18px}
.brand{display:flex;align-items:center;gap:10px;color:var(--ink)}
.brand:hover{text-decoration:none}
.brand img{width:36px;height:36px;flex:none;display:block;object-fit:contain}
.brand b{font-family:"Tiro Devanagari Marathi","Mukta",serif;font-weight:400;font-size:1.15rem;letter-spacing:.01em}
header.site nav{margin-left:auto;display:flex;gap:14px;font-size:.92rem}
header.site nav a{color:var(--muted)}
header.site nav a:hover{color:var(--accent)}
main{padding:26px 0 40px}
h1,h2,h3{font-family:"Tiro Devanagari Marathi","Mukta",serif;font-weight:400;line-height:1.35;margin:0 0 .4em}
h1{font-size:1.9rem}
h2{font-size:1.35rem}
.hero{padding:26px 0 8px;text-align:center}
.hero .mark{width:min(72vw,280px);height:auto;display:block;margin:0 auto 8px;filter:drop-shadow(0 2px 6px rgba(80,40,10,.15))}
.hero h1{font-size:2.1rem;margin:.35em 0 .15em}
.hero p{color:var(--muted);margin:.2em 0 .8em}
.stats{display:inline-block;background:var(--soft);border:1px solid var(--line);border-radius:999px;
  padding:4px 14px;font-size:.9rem;color:var(--muted)}
.searchbox{margin:16px 0 8px;display:flex;gap:8px}
.searchbox input{flex:1;min-width:0;font:inherit;font-size:1.05rem;padding:12px 14px;border-radius:12px;
  border:1px solid var(--line);background:var(--card);color:var(--ink);box-shadow:var(--shadow)}
.searchbox input:focus{outline:2px solid var(--accent);outline-offset:1px}
.searchbox button{font:inherit;font-size:1.05rem;padding:12px 16px;border-radius:12px;border:0;
  background:var(--accent);color:#fff;cursor:pointer}
.hint{color:var(--muted);font-size:.88rem;margin:6px 0 0}
.results{margin:14px 0 0;padding:0;list-style:none}
.results li{padding:10px 2px;border-bottom:1px solid var(--line)}
.results li:last-child{border-bottom:0}
.results .n{color:var(--muted);font-size:.85rem;margin-right:6px}
.results .ex{display:block;color:var(--muted);font-size:.9rem;margin-top:2px}
.chips{display:flex;flex-wrap:wrap;gap:8px;margin:10px 0 0;padding:0;list-style:none}
.chips a{display:inline-flex;align-items:center;gap:6px;border:1px solid var(--line);background:var(--card);
  border-radius:999px;padding:6px 12px;font-size:.92rem;color:var(--ink);box-shadow:var(--shadow)}
.chips a:hover{border-color:var(--accent);text-decoration:none}
.chips .c{color:var(--muted);font-size:.8rem}
section.block{margin:28px 0 0}
.abhang-head .kicker{color:var(--muted);font-size:.9rem;margin:0 0 4px}
.abhang-head h1{font-size:1.7rem;margin:.1em 0 .2em}
.abhang-head .meta{color:var(--muted);font-size:.9rem;margin:0 0 14px}
.text{font-family:"Tiro Devanagari Marathi","Noto Serif Devanagari","Mukta",serif;
  font-size:1.3rem;line-height:2.05;white-space:pre-line;background:var(--card);
  border:1px solid var(--line);border-left:4px solid var(--accent-2);border-radius:12px;
  padding:20px 20px 16px;box-shadow:var(--shadow);overflow-wrap:anywhere}
.pager{display:flex;gap:10px;justify-content:space-between;margin:22px 0 0}
.pager a{flex:1;border:1px solid var(--line);border-radius:12px;padding:10px 12px;background:var(--card);
  color:var(--ink);box-shadow:var(--shadow);font-size:.92rem}
.pager a span{display:block;color:var(--muted);font-size:.78rem}
.pager a.next{text-align:right}
.pager a:hover{border-color:var(--accent);text-decoration:none}
.list{margin:10px 0 0;padding:0;list-style:none}
.list li{padding:8px 2px;border-bottom:1px solid var(--line)}
.list li:last-child{border-bottom:0}
.list .n{color:var(--muted);font-size:.85rem;margin-right:6px}
.letters{display:flex;flex-wrap:wrap;gap:6px;margin:6px 0 18px}
.letters a{font-size:1.05rem;padding:2px 8px;border-radius:8px;color:var(--muted)}
.letters a:hover{background:var(--soft);color:var(--accent);text-decoration:none}
.letter-group{margin:22px 0 0}
.letter-group h2{font-size:1.4rem;border-bottom:1px solid var(--line);padding-bottom:4px}
footer.site{margin-top:36px;border-top:1px solid var(--line);padding:18px 0 30px;color:var(--muted);font-size:.85rem}
footer.site p{margin:4px 0}
footer.site .brand-mark{display:block;width:44px;height:44px;margin:8px 0 0;opacity:.85}
@media (prefers-color-scheme: dark){ footer.site .brand-mark{filter:invert(1)} }
.note{color:var(--muted);font-size:.88rem;margin-top:8px}
.about p{margin:.6em 0}
@media (max-width:480px){ .hero h1{font-size:1.75rem} h1{font-size:1.55rem} .text{font-size:1.18rem;padding:16px 16px 12px} }
"""


def logo_petals():
    out = []
    for i in range(12):
        out.append('<path transform="rotate({a} 50 50)" d="M50 50 C54 41 63 33 75 30 C77 39 73 51 63 58 C59 60 54 55 50 50 Z"/>'.format(a=i * 30))
    return "".join(out)


def favicon_svg():
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><rect width="100" height="100" rx="22" fill="#9a3412"/>'
            '<g fill="#fff5e6" transform="translate(50 50) scale(.78) translate(-50 -50)">' + logo_petals() + '</g></svg>')


def make_icons(assets_dir):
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


def esc(s):
    return html.escape(s, quote=True)


def page_shell(*, title, desc, canonical, root, body, jsonld=None, noindex=False, head_extra=""):
    ld = ""
    if jsonld:
        ld = '<script type="application/ld+json">' + json.dumps(jsonld, ensure_ascii=False) + "</script>\n"
    robots = '<meta name="robots" content="noindex">' if noindex else '<meta name="robots" content="index,follow">'
    return f"""<!DOCTYPE html>
<html lang="mr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="monetag" content="e39bab9ff7089f4f45d99b73a45c33e3">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
{robots}
<link rel="canonical" href="{esc(canonical)}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="{esc(SITE_NAME)}">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:url" content="{esc(canonical)}">
<meta property="og:locale" content="mr_IN">
<meta property="og:image" content="{BASE_URL}/assets/og-image.jpg">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="{esc(SITE_NAME)}">
<meta name="theme-color" content="#fbf5ea">
<link rel="icon" href="{root}assets/favicon.ico" sizes="any">
<link rel="icon" type="image/png" sizes="32x32" href="{root}assets/favicon-32.png">
<link rel="icon" type="image/png" sizes="192x192" href="{root}assets/logo-192.png">
<link rel="apple-touch-icon" href="{root}assets/apple-touch-icon.png">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Mukta:wght@400;600&family=Tiro+Devanagari+Marathi&display=swap" rel="stylesheet">
<link rel="stylesheet" href="{root}assets/style.css">
{head_extra}{ld}<script>(function(s){{s.dataset.zone='12550667',s.src='https://nap5k.com/tag.min.js'}})([document.documentElement, document.body].filter(Boolean).pop().appendChild(document.createElement('script')))</script>
<script>(function(s){{s.dataset.zone='12550671',s.src='https://n6wxm.com/vignette.min.js'}})([document.documentElement, document.body].filter(Boolean).pop().appendChild(document.createElement('script')))</script>
</head>
<body>
<header class="site"><div class="wrap">
<a class="brand" href="{root}"><img src="{root}assets/logo.webp" alt="{esc(SITE_NAME)}" width="36" height="36"><b>{esc(SITE_NAME)}</b></a>
<nav><a href="{root}">मुख्यपृष्ठ</a><a href="{root}#akshar">अक्षरानुसार</a><a href="{root}#shodh">शोध</a></nav>
</div></header>
<main><div class="wrap">
{body}
</div></main>
<footer class="site"><div class="wrap">
<p>स्रोत: मराठी विकिस्रोत — तुकाराम गाथा (प्रताधिकारमुक्त साहित्य).</p>
<p>Made by {esc(MAKER)}</p>
<img class="brand-mark" src="{root}assets/brand.png" alt="{esc(MAKER)}" width="44" height="44">
</div></footer>
</body>
</html>
"""


# ---------------------------------------------------------------- build

def build(out_dir, cltk_dir=None, ws_json=None, base_url=BASE_URL, verbose=True):
    data = {}
    src_stats = []
    for a, b in CLTK_RANGES:
        name = f"gatha{a}to{b}.txt"
        if cltk_dir:
            p = os.path.join(cltk_dir, name)
            if not os.path.exists(p):
                continue
            text = open(p, encoding="utf-8").read()
        else:
            text = fetch(CLTK_BASE + name)
        part = parse_dataset_text(text)
        added = 0
        for k, v in part.items():
            if k not in data:
                data[k] = v
                added += 1
        src_stats.append((name, len(part), added))
    cltk_count = len(data)
    if verbose:
        print("cltk files:", ", ".join(f"{n}:{c}" for n, c, _ in src_stats))
        print("after cltk:", cltk_count)

    sup_added = 0
    ws_pages_ok = 0
    for page in WS_PAGES:
        try:
            wt = ws_wikitext(page, ws_json)
            sup = parse_wikisource_wikitext(wt)
            ws_pages_ok += 1
            for k, v in sup.items():
                if 1 <= k <= 4600 and k not in data:
                    data[k] = v
                    sup_added += 1
        except Exception as e:
            print("page skipped:", page, e, file=sys.stderr)

    if verbose:
        print("wikisource pages ok:", ws_pages_ok, "/", len(WS_PAGES), " filled:", sup_added)

    nums = sorted(data.keys())
    if not nums:
        raise SystemExit("no abhangs parsed")

    items = []
    for n in nums:
        lines = data[n]
        title = make_title(lines, n)
        slug = make_slug(n, title)
        items.append({"num": n, "title": title, "slug": slug, "lines": lines,
                      "text": "\n".join(lines), "letter": first_letter(title)})

    if os.path.isdir(out_dir):
        shutil.rmtree(out_dir)
    os.makedirs(out_dir)
    assets = os.path.join(out_dir, "assets")
    os.makedirs(assets)
    with open(os.path.join(assets, "style.css"), "w", encoding="utf-8") as f:
        f.write(CSS)
    src_assets = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")
    if os.path.isdir(src_assets):
        for fn in sorted(os.listdir(src_assets)):
            sp = os.path.join(src_assets, fn)
            if os.path.isfile(sp) and fn != "style.css":
                shutil.copyfile(sp, os.path.join(assets, fn))
    make_icons(assets)
    with open(os.path.join(out_dir, ".nojekyll"), "w", encoding="utf-8") as f:
        f.write("")

    today = datetime.date.today().isoformat()
    total = len(items)
    total_dev = to_dev(total)
    counts = {}
    for it in items:
        counts[it["letter"]] = counts.get(it["letter"], 0) + 1

    chips = []
    for key, label, letters in VARGA:
        c = sum(counts.get(l, 0) for l in letters)
        chips.append(f'<li><a href="akshar/{key}/">{esc(label)} <span class="c">{to_dev(c)}</span></a></li>')

    home_desc = (f"तुकाराम महाराज यांची संपूर्ण गाथा मराठीत — {total_dev} अभंग. अभंग क्रमांकाने, अक्षरानुसार "
                 f"(अ–ज्ञ) किंवा अभंगातील शब्दाने शोधा. प्रत्येक अभंगाचे स्वतंत्र पान.")
    home_body = f"""<div class="hero">
<img class="mark" src="assets/logo.webp" alt="{esc(SITE_NAME)}" width="300" height="300">
<h1>{esc(SITE_NAME)}</h1>
<p>संत तुकाराम महाराजांचे अभंग — संपूर्ण गाथा, मराठीत</p>
<span class="stats">एकूण {total_dev} अभंग</span>
</div>

<section id="shodh" class="searchbox-wrap">
<form class="searchbox" id="searchForm" action="" method="get" role="search">
<input id="q" name="q" type="search" placeholder="अभंग क्रमांक, पहिली ओळ किंवा शब्द शोधा…" autocomplete="off" aria-label="अभंग शोधा">
<button type="submit">शोधा</button>
</form>
<p class="hint" id="hint">उदा. १२३, “समचरणदृष्टि”, “पांडुरंग”, “देहू”</p>
</section>
<ul class="results" id="results"></ul>

<section class="block" id="akshar">
<h2>अक्षरानुसार (अ–ज्ञ)</h2>
<ul class="chips">{''.join(chips)}</ul>
</section>

<section class="block" id="aj">
<h2>आजचा अभंग</h2>
<p><a id="today" href="#">—</a></p>
<script>
(function(){{
  var d=new Date(); var start=new Date(d.getFullYear(),0,0);
  var doy=Math.floor((d-start)/86400000);
  fetch('data/titles.json').then(function(r){{return r.json();}}).then(function(a){{
    if(!a||!a.length) return;
    var it=a[doy%a.length]; var el=document.getElementById('today');
    if(!el) return; el.href='abhang/'+it[2]+'/'; el.textContent='अभंग '+it[0]+' — '+it[1];
  }}).catch(function(){{}});
}})();
</script>
</section>

<section class="block about" id="mahi">
<h2>तुकाराम महाराज आणि गाथा</h2>
<p>संत तुकाराम महाराज (इ.स. १६०८–१६५०) हे महाराष्ट्राच्या वारकरी परंपरेतील थोर संत व कवी. पंढरपूरच्या विठ्ठलाचे भक्त असलेल्या तुकाराम महाराजांनी आपले बहुतेक अभंग साध्या, बोलीभाषेतील शब्दांत रचले. ‘तुकाराम गाथा’ या संग्रहात त्यांचे हजारो अभंग आहेत; प्रत्येक अभंगाच्या शेवटी ‘तुका म्हणे’ असा त्यांचा सहीवजा शेवट असतो.</p>
<p>या संकेतस्थळावर गाथेतील अभंग क्रमांकाने, अक्षरानुसार आणि शब्दाने शोधता येतात. प्रत्येक अभंगाची स्वतःची पाने आहेत, त्याची पहिली ओळ शीर्षक म्हणून दिसते.</p>
</section>
"""
    home_jsonld = {
        "@context": "https://schema.org",
        "@type": "WebSite",
        "name": SITE_NAME,
        "url": base_url + "/",
        "inLanguage": "mr",
        "description": home_desc,
        "potentialAction": {
            "@type": "SearchAction",
            "target": base_url + "/?q={search_term_string}",
            "query-input": "required name=search_term_string",
        },
    }
    with open(os.path.join(out_dir, "index.html"), "w", encoding="utf-8") as f:
        f.write(page_shell(title=f"{SITE_NAME} — संपूर्ण अभंग गाथा मराठीत ({total_dev} अभंग)",
                           desc=home_desc, canonical=base_url + "/", root="",
                           body=home_body, jsonld=home_jsonld,
                           head_extra='<script src="assets/app.js" defer></script>\n'))

    by_num = {it["num"]: it for it in items}
    by_letter = {}
    for it in items:
        by_letter.setdefault(it["letter"], []).append(it)

    for key, label, letters in VARGA:
        root = "../../"
        secs = []
        for l in letters:
            lst = by_letter.get(l, [])
            if not lst:
                continue
            lis = "".join(
                f'<li><a href="../../abhang/{it["slug"]}/"><span class="n">अभंग {to_dev(it["num"])}</span>{esc(it["title"])}</a></li>'
                for it in lst)
            secs.append(f'<section class="letter-group" id="l-{esc(l)}"><h2>{esc(l)}</h2><ul class="list">{lis}</ul></section>')
        nav_letters = "".join(f'<a href="#l-{esc(l)}">{esc(l)}</a>' for l in letters if by_letter.get(l))
        cnt = sum(len(by_letter.get(l, [])) for l in letters)
        body = (f'<p class="kicker" style="color:var(--muted);font-size:.9rem"><a href="../../">मुख्यपृष्ठ</a> › अक्षरानुसार</p>'
                f'<h1>{esc(label)}</h1>'
                f'<p class="note">या वर्गातील अभंग: {to_dev(cnt)}</p>'
                f'<div class="letters">{nav_letters}</div>'
                + ("".join(secs) if secs else '<p>या वर्गात अभंग नाहीत.</p>'))
        desc = f"तुकाराम महाराज गाथा — {label} मधील अभंग, अक्षरानुसार. {to_dev(cnt)} अभंग."
        ad = os.path.join(out_dir, "akshar", key)
        os.makedirs(ad, exist_ok=True)
        with open(os.path.join(ad, "index.html"), "w", encoding="utf-8") as f:
            f.write(page_shell(title=f"{label} — अक्षरानुसार अभंग | {SITE_NAME}", desc=desc,
                               canonical=f"{base_url}/akshar/{key}/", root=root, body=body))

    for idx, it in enumerate(items):
        n = it["num"]
        root = "../../"
        prev_it = items[idx - 1] if idx > 0 else None
        next_it = items[idx + 1] if idx + 1 < len(items) else None
        vkey = LETTER_TO_GROUP.get(it["letter"], "svara")
        vlabel = next((v[1] for v in VARGA if v[0] == vkey), "")
        url = f"{base_url}/abhang/{it['slug']}/"
        title_tag = f"अभंग क्र. {to_dev(n)}: {it['title']} | {SITE_NAME}"
        desc = (f"{it['title']} — तुकाराम महाराज यांचा अभंग क्रमांक {to_dev(n)}. "
                f"तुकाराम गाथेतील हा अभंग मराठीत संपूर्ण वाचा.")
        if len(desc) > 300:
            desc = desc[:297] + "…"
        pager = ['<div class="pager">']
        if prev_it:
            pager.append(f'<a href="../{prev_it["slug"]}/"><span>‹ मागील अभंग {to_dev(prev_it["num"])}</span>{esc(prev_it["title"])}</a>')
        else:
            pager.append("<span></span>")
        if next_it:
            pager.append(f'<a class="next" href="../{next_it["slug"]}/"><span>पुढील अभंग {to_dev(next_it["num"])} ›</span>{esc(next_it["title"])}</a>')
        pager.append("</div>")
        body = f"""<article>
<div class="abhang-head">
<p class="kicker"><a href="{root}">मुख्यपृष्ठ</a> › <a href="{root}akshar/{vkey}/">{esc(vlabel)}</a></p>
<h1>{esc(it['title'])}</h1>
<p class="meta">अभंग क्रमांक {to_dev(n)} · तुकाराम महाराज</p>
</div>
<div class="text" lang="mr">{esc(it['text'])}</div>
{''.join(pager)}
</article>"""
        jsonld = {
            "@context": "https://schema.org",
            "@type": "Article",
            "headline": f"अभंग क्र. {to_dev(n)}: {it['title']}",
            "name": it["title"],
            "inLanguage": "mr",
            "url": url,
            "mainEntityOfPage": {"@type": "WebPage", "@id": url},
            "author": {"@type": "Person", "name": "तुकाराम महाराज"},
            "isPartOf": {
                "@type": "Book",
                "name": SITE_NAME,
                "author": {"@type": "Person", "name": "तुकाराम महाराज"},
                "inLanguage": "mr",
                "url": base_url + "/",
            },
            "position": n,
            "wordCount": len(" ".join(it["lines"]).split()),
        }
        d = os.path.join(out_dir, "abhang", it["slug"])
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "index.html"), "w", encoding="utf-8") as f:
            f.write(page_shell(title=title_tag, desc=desc, canonical=url, root=root,
                               body=body, jsonld=jsonld))

    os.makedirs(os.path.join(out_dir, "data"), exist_ok=True)
    titles = [[it["num"], it["title"], it["slug"]] for it in items]
    with open(os.path.join(out_dir, "data", "titles.json"), "w", encoding="utf-8") as f:
        json.dump(titles, f, ensure_ascii=False, separators=(",", ":"))
    full = [[it["num"], it["text"]] for it in items]
    with open(os.path.join(out_dir, "data", "full.json"), "w", encoding="utf-8") as f:
        json.dump(full, f, ensure_ascii=False, separators=(",", ":"))

    urls = [f"<url><loc>{base_url}/</loc><lastmod>{today}</lastmod><changefreq>weekly</changefreq><priority>1.0</priority></url>"]
    for key, _, _ in VARGA:
        urls.append(f"<url><loc>{base_url}/akshar/{key}/</loc><lastmod>{today}</lastmod></url>")
    for it in items:
        urls.append(f"<url><loc>{base_url}/abhang/{it['slug']}/</loc><lastmod>{today}</lastmod></url>")
    with open(os.path.join(out_dir, "sitemap.xml"), "w", encoding="utf-8") as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                + "\n".join(urls) + "\n</urlset>\n")
    with open(os.path.join(out_dir, "robots.txt"), "w", encoding="utf-8") as f:
        f.write(f"User-agent: *\nAllow: /\n\nSitemap: {base_url}/sitemap.xml\n")
    body404 = f'<h1>पृष्ठ सापडले नाही</h1><p>हा पत्ता चुकीचा आहे किंवा पृष्ठ हलवले आहे.</p><p><a href="{base_url}/">मुख्यपृष्ठावर जा</a></p>'
    with open(os.path.join(out_dir, "404.html"), "w", encoding="utf-8") as f:
        f.write(page_shell(title=f"पृष्ठ सापडले नाही | {SITE_NAME}", desc="पृष्ठ सापडले नाही.",
                           canonical=base_url + "/", root="", body=body404, noindex=True))

    missing = [i for i in range(1, max(nums) + 1) if i not in by_num]
    report = {
        "abhangs": total,
        "min": min(nums), "max": max(nums),
        "missing_count": len(missing), "missing_first": missing[:50],
        "cltk_abhangs": cltk_count, "ws_pages_ok": ws_pages_ok, "ws_filled": sup_added,
        "pages": total + 1 + len(VARGA) + 2,
        "built": today,
    }
    with open(os.path.join(out_dir, "build-report.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=1)
    if verbose:
        print(json.dumps(report, ensure_ascii=False))
    return report


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="_site")
    ap.add_argument("--cltk-dir")
    ap.add_argument("--ws-json")
    args = ap.parse_args()
    build(args.out, cltk_dir=args.cltk_dir, ws_json=args.ws_json)
