#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Make sure build.py is valid source and carries the Monetag verification tag.

If build.py is not the real builder source (for example it was committed as
base64 text), restore it from the last known good commit, then insert the
Monetag meta tag into the shared <head> template. Idempotent.
"""
import subprocess
import sys

GOOD_COMMIT = "4fe9cea63e8a293c1243f981dae86988fef76977"
P = "build.py"
TAG = '<meta name="monetag" content="e39bab9ff7089f4f45d99b73a45c33e3">\n'
ANCHOR = '<meta name="viewport" content="width=device-width,initial-scale=1">\n'

s = open(P, encoding="utf-8", errors="replace").read()
ok = False
if "def page_shell" in s:
    try:
        compile(s, P, "exec")
        ok = True
    except SyntaxError:
        ok = False
if not ok:
    out = subprocess.run(["git", "show", GOOD_COMMIT + ":build.py"], capture_output=True)
    if out.returncode != 0 or not out.stdout:
        sys.exit("could not restore build.py from " + GOOD_COMMIT)
    s = out.stdout.decode("utf-8")
    compile(s, P, "exec")
    print("restored build.py from", GOOD_COMMIT)

if TAG.strip() not in s:
    if ANCHOR not in s:
        sys.exit("head anchor not found in build.py")
    s = s.replace(ANCHOR, ANCHOR + TAG, 1)
    print("added Monetag meta tag")

open(P, "w", encoding="utf-8").write(s)
print("build.py ready:", "monetag" in s)
