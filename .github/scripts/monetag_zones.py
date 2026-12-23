#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Add Monetag ad zone scripts to the shared <head> template in build.py.

Zones on site usagaminghubcom-oss.github.io (ID 3636773, verified 23.12.2026):
- 12550667 Bottom of the Page (In-Page Push)
- 12550671 Top of the Page (Vignette full-screen)

Idempotent: runs on every deploy, changes nothing once the scripts are there.
The braces inside the scripts are doubled because they live inside an f-string.
"""
import sys

P = "build.py"
ZONES = (
    "<script>(function(s){{s.dataset.zone='12550667',s.src='https://nap5k.com/tag.min.js'}})"
    "([document.documentElement, document.body].filter(Boolean).pop().appendChild(document.createElement('script')))</script>\n"
    "<script>(function(s){{s.dataset.zone='12550671',s.src='https://n6wxm.com/vignette.min.js'}})"
    "([document.documentElement, document.body].filter(Boolean).pop().appendChild(document.createElement('script')))</script>\n"
)
ANCHOR = "{head_extra}{ld}</head>"

s = open(P, encoding="utf-8").read()
if "12550667" in s and "12550671" in s:
    print("Monetag zone scripts already in build.py")
else:
    if ANCHOR not in s:
        sys.exit("head anchor not found in build.py")
    s = s.replace(ANCHOR, "{head_extra}{ld}" + ZONES + "</head>", 1)
    open(P, "w", encoding="utf-8").write(s)
    print("added Monetag zone scripts to build.py")
try:
    compile(s, P, "exec")
except SyntaxError as e:
    sys.exit("build.py does not compile after Monetag zone patch: %s" % e)
