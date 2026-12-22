#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""तुकाराम महाराज गाथा — launcher for build.py.

Same build as `python build.py`, with a Wikimedia-friendly fetcher: one
request at a time, a short pause before each mr.wikisource.org call, and a
wait-and-retry when Wikimedia answers "429 Too Many Requests". It also turns
Devanagari numeral abhang-number lines (for example "३०१") into Latin digits
so the Wikisource page parser sees them.
"""
import re
import sys
import time
import urllib.error
import urllib.request

import build

_UA = build.UA


def polite_fetch(url, tries=6):
    if "wikisource.org" in url:
        time.sleep(1.5)
    last = None
    for k in range(tries):
        try:
            req = urllib.request.Request(url, headers=_UA)
            with urllib.request.urlopen(req, timeout=90) as r:
                return r.read().decode("utf-8", errors="replace")
        except urllib.error.HTTPError as e:
            last = e
            if e.code == 429:
                wait = int(e.headers.get("Retry-After") or 0) or (8 * (k + 1))
                print("429 from wikisource - waiting", wait, "s", file=sys.stderr)
                time.sleep(wait)
                continue
            time.sleep(2 * (k + 1))
        except Exception as e:
            last = e
            time.sleep(2 * (k + 1))
    raise last


build.fetch = polite_fetch

_DEV = build.DEV
_orig_ws = build.ws_wikitext


def _dev_num_to_latin(m):
    s = m.group(1)
    return "".join(str(_DEV.index(c)) if c in _DEV else c for c in s)


def ws_wikitext(page_title, ws_json=None):
    wt = _orig_ws(page_title, ws_json)
    return re.sub(r"(?m)^[ \t]*([०-९]{1,4})[ \t]*$", _dev_num_to_latin, wt)


build.ws_wikitext = ws_wikitext

if __name__ == "__main__":
    out = "_site"
    argv = sys.argv[1:]
    if "--out" in argv:
        out = argv[argv.index("--out") + 1]
    build.build(out)
