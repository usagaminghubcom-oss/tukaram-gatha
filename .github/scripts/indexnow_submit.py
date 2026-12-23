#!/usr/bin/env python3
"""Submit the site's URLs to IndexNow (Bing, Yandex, Seznam and partners)."""
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

BASE = "https://usagaminghubcom-oss.github.io/tukaram-gatha"
KEY = "d48a33a1832f4b4e24d0128a2b24e70f"
KEY_LOC = f"{BASE}/{KEY}.txt"
SITEMAP = f"{BASE}/sitemap.xml"
MAX_URLS = 400
UA = {"User-Agent": "tukaram-gatha-indexnow/1.0"}


def get(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.status, r.read().decode("utf-8", errors="replace")


def main():
    live = False
    for attempt in range(36):
        try:
            st, body = get(KEY_LOC)
            if st == 200 and body.strip() == KEY:
                print("key file live:", KEY_LOC)
                live = True
                break
            print("key file not ready yet, status", st)
        except Exception as e:
            print("key file check attempt", attempt + 1, "failed:", e)
        time.sleep(10)
    if not live:
        raise SystemExit("key file never became live: " + KEY_LOC)

    st, xml = get(SITEMAP)
    locs = re.findall(r"<loc>(.*?)</loc>", xml)
    print("sitemap status:", st, "urls in sitemap:", len(locs))
    urllist = locs[:MAX_URLS]
    if SITEMAP not in urllist:
        urllist.append(SITEMAP)

    payload = json.dumps({
        "host": "usagaminghubcom-oss.github.io",
        "key": KEY,
        "keyLocation": KEY_LOC,
        "urlList": urllist,
    }).encode("utf-8")

    ok = False
    for attempt in range(1, 13):
        req = urllib.request.Request(
            "https://api.indexnow.org/indexnow",
            data=payload,
            method="POST",
            headers={"Content-Type": "application/json; charset=utf-8", "User-Agent": UA["User-Agent"]},
        )
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                print("IndexNow status:", r.status)
                print("IndexNow body:", r.read().decode("utf-8", errors="replace")[:2000])
                ok = True
                break
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", errors="replace")
            print("IndexNow attempt", attempt, "HTTPError:", e.code, body[:500])
            if "SiteVerificationNotCompleted" in body and attempt < 12:
                time.sleep(30)
                continue
            if e.code == 429 and attempt < 12:
                time.sleep(60)
                continue
            break
        except Exception as e:
            print("IndexNow attempt", attempt, "error:", e)
            if attempt < 12:
                time.sleep(30)
                continue
            break

    print("submitted urls:", len(urllist), "first:", urllist[0], "last:", urllist[-1], "IndexNow ok:", ok)

    quoted = urllib.parse.quote(SITEMAP, safe="")
    for ping in [
        f"https://www.bing.com/webmaster/ping.aspx?sitemap={quoted}",
        f"https://www.bing.com/ping?sitemap={quoted}",
    ]:
        try:
            st, body = get(ping)
            print("Bing ping", ping.split("?")[0], "->", st, body[:200].replace("\n", " "))
        except urllib.error.HTTPError as e:
            print("Bing ping", ping.split("?")[0], "-> HTTP", e.code)
        except Exception as e:
            print("Bing ping", ping.split("?")[0], "error:", e)

    if not ok:
        sys.exit(1)


if __name__ == "__main__":
    main()
