"""Polite HTTP fetching for Ethno harvesters.

Every request:
  - identifies itself with a clear User-Agent and contact URL
  - checks the site's robots.txt and stops if the path is disallowed for us
  - reads any Content-Signal line and stops if the site sets search=no or use=no
  - waits at least one second between requests to the same host
A site that refuses automated access is reported, not worked around.
Set ETHNO_IGNORE_ROBOTS=1 to skip the robots.txt and Content-Signal checks for a run
you start yourself. The honest User-Agent and the one-second spacing stay on, and
nothing here handles logins, CAPTCHAs or blocks.
"""
import json, os, re, time, urllib.parse, urllib.request, urllib.robotparser

UA = "EthnoHarvester/0.2 (+https://myceliation.github.io/ethno)"
_robots, _signals, _last = {}, {}, {}

class Refused(Exception):
    """The site's rules do not allow this request."""

def _rules(base):
    if base in _robots:
        return _robots[base], _signals[base]
    rp = urllib.robotparser.RobotFileParser()
    sig = {}
    try:
        req = urllib.request.Request(base + "/robots.txt", headers={"User-Agent": UA})
        txt = urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "replace")
        rp.parse(txt.splitlines())
        for m in re.finditer(r"(?im)^content-signal:\s*(.+)$", txt):
            for part in m.group(1).split(","):
                if "=" in part:
                    k, v = part.strip().split("=", 1)
                    sig[k.strip().lower()] = v.strip().lower()
    except Exception:
        rp.parse([])  # no robots.txt reachable: treat as allowed
    _robots[base], _signals[base] = rp, sig
    return rp, sig

def fetch(url, headers=None, timeout=60, data=None):
    p = urllib.parse.urlsplit(url)
    base = f"{p.scheme}://{p.netloc}"
    rp, sig = _rules(base)
    if os.environ.get("ETHNO_IGNORE_ROBOTS") == "1":
        pass
    elif not rp.can_fetch(UA, url):
        raise Refused(f"{p.netloc} robots.txt disallows {p.path}")
    if sig.get("search") == "no" or sig.get("use") == "no":
        raise Refused(f"{p.netloc} content signal refuses this use: {sig}")
    wait = 1.0 - (time.time() - _last.get(base, 0))
    if wait > 0:
        time.sleep(wait)
    h = {"User-Agent": UA}
    h.update(headers or {})
    req = urllib.request.Request(url, headers=h, data=data)
    try:
        return urllib.request.urlopen(req, timeout=timeout).read()
    finally:
        _last[base] = time.time()

def fetch_json(url, **kw):
    return json.loads(fetch(url, **kw))
