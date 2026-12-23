#!/usr/bin/env python3
"""Submit the site's URLs to IndexNow (Bing, Yandex, Seznam and partners).

Reads the sitemap and submits its URLs in batches. Optional env vars:
  START  first URL index to submit (default 0)
  COUNT  how many URLs to submit from START; 0 or unset = all the rest
  BATCH  URLs per IndexNow request (default 500, max 10000)
"""
import json
import os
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
UA = {"User-Agent": "tukaram-gatha-indexnow/1.0"}

START = int(os.environ.get("START", "0") or 0)
COUNT = int(os.environ.get("COUNT", "0") or 0)
BATCH = max(1, min(10000, int(os.environ.get("BATCH", "500") or 500)))


def get(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.status, r.read().decode("utf-8", errors="replace")


def post_batch(urls):
    payload = json.dumps({
        "host": "usagaminghubcom-oss.github.io",
        "key": KEY,
        "keyLocation": KEY_LOC,
        "urlList": urls,
    }).encode("utf-8")
    for attempt in range(1, 8):
        req = urllib.request.Request(
            "https://api.indexnow.org/indexnow",
            data=payload,
            method="POST",
            headers={"Content-Type": "application/json; charset=utf-8", "User-Agent": UA["User-Agent"]},
        )
        try:
            with urllib.request.urlopen(req, timeout=120) as r:
                body = r.read().decode("utf-8", errors="replace")[:500]
                print("IndexNow status:", r.status, "body:", body)
                return True
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", errors="replace")
            print("IndexNow attempt", attempt, "HTTPError:", e.code, body[:300])
            if ("SiteVerificationNotCompleted" in body or e.code in (429, 503)) and attempt < 7:
                time.sleep(30 * attempt)
                continue
            return False
        except Exception as e:
            print("IndexNow attempt", attempt, "error:", e)
            if attempt < 7:
                time.sleep(20 * attempt)
                continue
            return False
    return False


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
    total = len(locs)
    end = total if COUNT <= 0 else min(total, START + COUNT)
    urllist = locs[START:end]
    if SITEMAP not in urllist:
        urllist.append(SITEMAP)

    print(f"sitemap status: {st} urls in sitemap: {total} submitting range: {START}..{end} ({len(urllist)} urls) batch: {BATCH}")

    ok_batches = 0
    bad_batches = 0
    for i in range(0, len(urllist), BATCH):
        chunk = urllist[i:i + BATCH]
        print(f"batch {i // BATCH + 1}: {len(chunk)} urls, first: {chunk[0]} last: {chunk[-1]}")
        if post_batch(chunk):
            ok_batches += 1
        else:
            bad_batches += 1
        time.sleep(2)

    print(f"done: {ok_batches} batches ok, {bad_batches} failed, submitted urls: {len(urllist)}")
    if bad_batches:
        sys.exit(1)


if __name__ == "__main__":
    main()
