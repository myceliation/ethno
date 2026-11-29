"""Save a list of web pages to a folder for later parsing.

Usage: python3 fetch_pages.py URLS.txt OUT_FOLDER
URLS.txt has one address per line; lines starting with # are ignored.
Pages already saved are skipped. If a site answers 403 or 429, the rest of that
site's pages are skipped for this run: save them from your browser instead
(for example with the SingleFile extension) and put the files in the same folder.
"""
import hashlib, os, re, sys, urllib.error, urllib.parse
from polite import fetch, Refused

def main(lst, out):
    os.makedirs(out, exist_ok=True)
    urls = [u.strip() for u in open(lst, encoding="utf-8") if u.strip() and not u.startswith("#")]
    stopped, saved = set(), 0
    for u in urls:
        host = urllib.parse.urlsplit(u).netloc
        if host in stopped:
            continue
        name = re.sub(r"[^A-Za-z0-9._-]+", "_", host + urllib.parse.urlsplit(u).path)[:120] + "-" + hashlib.md5(u.encode()).hexdigest()[:6] + ".html"
        path = os.path.join(out, name)
        if os.path.exists(path):
            continue
        try:
            html = fetch(u, timeout=60)
        except Refused as e:
            print(f"REFUSED: {e}"); stopped.add(host); continue
        except urllib.error.HTTPError as e:
            print(f"{host}: HTTP {e.code}; skipping the rest of this site"); stopped.add(host); continue
        except Exception as e:
            print(f"{u}: {e}"); continue
        with open(path, "wb") as f:
            f.write(b"<!-- saved-from: " + u.encode() + b" -->\n" + html)
        saved += 1
    print(f"{saved} pages saved to {out}")

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
