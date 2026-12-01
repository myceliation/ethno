"""Stop a publish if any API key appears in a file that would be uploaded.

Reads the key values from tools/keys.json and Documents/Claude/api-keys.json, then scans
every file in the repository except those two and anything git ignores. Exit code 1 and
a list of files if a key is found. push_to_github.bat runs this before every commit.
"""
import json, os, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCES = [os.path.join(ROOT, "tools", "keys.json"),
           os.path.join(os.path.expanduser("~"), "Documents", "Claude", "api-keys.json")]

def main():
    vals = set()
    for f in SOURCES:
        try:
            for k, v in json.load(open(f, encoding="utf-8")).items():
                if isinstance(v, str) and len(v) >= 12 and not k.startswith("_") and "@" not in v:
                    vals.add(v)
        except Exception:
            pass
    if not vals:
        print("[OK] No keys on file to check against."); return 0
    try:  # files git would upload (tracked or new, not ignored)
        files = subprocess.run(["git", "ls-files", "-co", "--exclude-standard"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split("\n")
    except Exception:
        files = [os.path.relpath(os.path.join(d, x), ROOT) for d, _, fs in os.walk(ROOT) if ".git" not in d for x in fs]
    bad = []
    for rel in filter(None, files):
        p = os.path.join(ROOT, rel)
        if os.path.abspath(p) in map(os.path.abspath, SOURCES) or not os.path.isfile(p) or os.path.getsize(p) > 50_000_000:
            continue
        try:
            data = open(p, "rb").read().decode("utf-8", "ignore")
        except Exception:
            continue
        if any(v in data for v in vals):
            bad.append(rel)
    if bad:
        print("[X] An API key was found in these files. Remove it before publishing:")
        for b in bad:
            print("   ", b)
        return 1
    print(f"[OK] No API keys in {len([f for f in files if f])} files to be published.")
    return 0

if __name__ == "__main__":
    sys.exit(main())
