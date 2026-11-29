"""Build the offline downloads from docs/.

Outputs in dist/:
  ethno-offline.html          one file with the whole app and data; open it in any browser, no internet needed
  ethno-offline-windows.zip   that file plus a README, for Windows
  ethno-offline.tar.gz        the same, for Linux and macOS
  SHA256SUMS                  checksums of every file in dist/
The GitHub release workflow also builds an Android APK and a macOS DMG from the same HTML,
adds build attestations, and signs SHA256SUMS with PGP if a key is configured.

Usage: python tools/build_offline.py
"""
import hashlib, json, os, re, tarfile, zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS, DIST = os.path.join(ROOT, "docs"), os.path.join(ROOT, "dist")

def rd(rel, mode="r"):
    with open(os.path.join(DOCS, rel), mode, **({} if "b" in mode else {"encoding": "utf-8"})) as f:
        return f.read()

def safe_js(s):
    return s.replace("</script", "<\\/script")

def build_html():
    html = rd("index.html")
    files, packed = {}, {}
    for sub in ("data", "wiki", "themes/hyphae", "themes/styles"):
        for dp, _, names in os.walk(os.path.join(DOCS, sub)):
            for name in sorted(names):
                rel = os.path.relpath(os.path.join(dp, name), DOCS).replace(os.sep, "/")
                (packed if sub == "data" else files)[rel] = rd(rel)
    # The data files are gzip-compressed and base64-encoded inside the page (about 4x smaller),
    # then unpacked in the browser with DecompressionStream on first use.
    import base64, gzip
    gz = base64.b64encode(gzip.compress(json.dumps(packed, ensure_ascii=False, separators=(",", ":")).encode("utf-8"), 9)).decode("ascii")
    shim = """<script>
window.ETHNO_FILES = %s;
window.ETHNO_GZ = "%s";
(function () {
  let unpacked = null;
  function unpack() {
    if (!unpacked) unpacked = (async () => {
      const bin = Uint8Array.from(atob(window.ETHNO_GZ), (c) => c.charCodeAt(0));
      const text = await new Response(new Blob([bin]).stream().pipeThrough(new DecompressionStream("gzip"))).text();
      return JSON.parse(text);
    })();
    return unpacked;
  }
  const real = window.fetch ? window.fetch.bind(window) : null;
  window.fetch = function (url, opts) {
    const key = String(url).replace(/^\\.\\//, "");
    if (Object.prototype.hasOwnProperty.call(window.ETHNO_FILES, key))
      return Promise.resolve(new Response(window.ETHNO_FILES[key], { status: 200 }));
    if (key.startsWith("data/"))
      return unpack().then((d) => d[key] !== undefined ? new Response(d[key], { status: 200 }) : (real ? real(url, opts) : Promise.reject(new Error("offline"))));
    return real ? real(url, opts) : Promise.reject(new Error("offline"));
  };
})();
</script>""" % (safe_js(json.dumps(files, ensure_ascii=False, separators=(",", ":"))), gz)
    html = html.replace('<link rel="manifest" href="manifest.json">', "")
    html = re.sub(r'<link rel="(?:icon|apple-touch-icon)"[^>]*>', "", html)
    html = html.replace('<link rel="stylesheet" href="vendor/leaflet/leaflet.css">', "<style>" + rd("vendor/leaflet/leaflet.css") + "</style>")
    html = html.replace('<link rel="stylesheet" href="style.css">', "<style>" + rd("style.css") + "</style>")
    html = html.replace('<script src="vendor/leaflet/leaflet.js"></script>', shim + "\n<script>" + safe_js(rd("vendor/leaflet/leaflet.js")) + "</script>")
    html = html.replace('<script src="app.js"></script>', "<script>window.ETHNO_OFFLINE = true;</script>\n<script>" + safe_js(rd("app.js")) + "</script>")
    html = html.replace('<script src="themes.js"></script>', "<script>" + safe_js(rd("themes.js")) + "</script>")
    html = html.replace('<script src="relief.js"></script>', "<script>" + safe_js(rd("relief.js")) + "</script>")
    html = html.replace('<script src="explore.js"></script>', "<script>" + safe_js(rd("explore.js")) + "</script>")
    return html

README = """Ethno offline
=============

Open ethno-offline.html in any web browser (Firefox, Chrome, Edge, Safari).
Everything in the database works without internet. These parts need a connection:
map backgrounds, iNaturalist photos, live specimen counts and OpenStreetMap places.

Check the download before you open it:
  Windows PowerShell:  Get-FileHash ethno-offline.html -Algorithm SHA256
  macOS / Linux:       shasum -a 256 ethno-offline.html
Compare the result with SHA256SUMS on the release page:
  https://github.com/myceliation/ethno/releases/latest

Source code: https://github.com/myceliation/ethno
"""

def main():
    os.makedirs(DIST, exist_ok=True)
    html = build_html()
    hp = os.path.join(DIST, "ethno-offline.html")
    open(hp, "w", encoding="utf-8").write(html)
    with zipfile.ZipFile(os.path.join(DIST, "ethno-offline-windows.zip"), "w", zipfile.ZIP_DEFLATED) as z:
        z.write(hp, "Ethno/ethno-offline.html")
        z.writestr("Ethno/README.txt", README.replace("\n", "\r\n"))
    with tarfile.open(os.path.join(DIST, "ethno-offline.tar.gz"), "w:gz") as t:
        t.add(hp, "ethno/ethno-offline.html")
        rp = os.path.join(DIST, "README.txt"); open(rp, "w").write(README)
        t.add(rp, "ethno/README.txt"); os.remove(rp)
    write_sums()
    print("built:", ", ".join(sorted(os.listdir(DIST))))

def write_sums():
    lines = []
    for name in sorted(os.listdir(DIST)):
        if name.startswith("SHA256SUMS"):
            continue
        h = hashlib.sha256(open(os.path.join(DIST, name), "rb").read()).hexdigest()
        lines.append(f"{h}  {name}")
    open(os.path.join(DIST, "SHA256SUMS"), "w").write("\n".join(lines) + "\n")

if __name__ == "__main__":
    import sys
    write_sums() if "--sums-only" in sys.argv else main()
