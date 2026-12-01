"""Tags from Wikipedia list articles, such as "List of poisonous plants".

For each list, every linked article is looked up for its Wikidata item; compile.py then
matches those items to species already in a region. Wikipedia lists are tertiary sources
(tier 3): they show that a claim is widely repeated, not that it is right.

Usage: python3 harvest_wplists.py
Writes data/wplists.json. Wikipedia limits anonymous API traffic per address; if this
workspace is refused (HTTP 429), run the script on your own PC. It waits and retries.
"""
import json, os, re, sys, time, urllib.error, urllib.parse, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "wplists.json")
API = "https://en.wikipedia.org/w/api.php?"
UA = {"User-Agent": "EthnoHarvester/0.2 (https://myceliation.github.io/ethno)"}
# list title -> (tag, apply to the species of a linked genus too?)
# Genus links count only for warning lists, where over-including is the safer error.
LISTS = {
    "List of poisonous plants": ("hazard/toxic-part", True),
    "List of poisonous mushroom species": ("hazard/toxic-part", True),
    "List of deadly mushroom species": ("hazard/deadly", False),
    "List of poisonous animals": ("hazard/toxic-part", True),
    "List of venomous animals": ("hazard/caution", True),
    "List of plants poisonous to equines": ("hazard/toxic-part", False),
    "List of plants used in herbalism": ("use/medicine-ethnographic", False),
    "List of medicinal plants of the American West": ("use/medicine-ethnographic", False),
    "List of psychoactive plants": ("use/psychoactive", False),
    "List of psychoactive plants, fungi, and animals": ("use/psychoactive", False),
    "List of psilocybin mushroom species": ("use/psychoactive", False),
    "List of substances used in rituals": ("use/ritual-myth", False),
    "List of edible seeds": ("use/food/nuts-seeds", False),
    "List of culinary nuts": ("use/food/nuts-seeds", False),
    "List of culinary herbs and spices": ("use/food/spice-flavoring", False),
    "List of leaf vegetables": ("use/food/greens", False),
    "Root vegetable": ("use/food/roots-tubers", False),
    "List of edible flowers": ("use/food/flowers", False),
    "List of culinary fruits": ("use/food/fruit", False),
    "List of vegetable oils": ("use/food/oil-fat", False),
    "List of edible cacti": ("use/food", False),
    "Herbal tea": ("use/food/beverage-tea", False),
    "Edible lichen": ("use/food", False),
    "List of vegetables": ("use/food", False),
    "List of honey plants": ("use/ecological", False),
    "List of woods": ("use/material/wood", False),
}

def api(params):
    params = dict(params, format="json", formatversion="2", maxlag="5")
    url = API + urllib.parse.urlencode(params)
    for attempt in range(8):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            wait = int(e.headers.get("Retry-After") or 0) or 10 * (attempt + 1)
            print(f"HTTP {e.code}; waiting {wait} s", flush=True)
            time.sleep(wait)
        except Exception as e:
            print("retry:", e, flush=True)
            time.sleep(5 * (attempt + 1))
    sys.exit("Wikipedia kept refusing; try again later or from another network.")

STOP = re.compile(r"^==+\s*(See also|References|Notes|Further reading|External links|Bibliography|Sources|Citations)\s*==+", re.I)
LINK = re.compile(r"\[\[([^\]|#]+)(?:#[^\]|]*)?(?:\|[^\]]*)?\]\]")

def entries(wikitext):
    """Titles of the things a list lists: the first link in each bullet line and in the
    first cell of each table row. Links in prose, notes and lookalike columns are skipped,
    and so is everything after "See also" or "References"."""
    out, row_start = [], False
    for line in wikitext.splitlines():
        if STOP.match(line.strip()):
            break
        t = line.strip()
        take = False
        if t.startswith("|-"):
            row_start = True
            continue
        if t[:1] in "*#;":
            take = True
        elif row_start and t[:1] in "|!" and not t.startswith("|}"):
            take, row_start = True, False
        if take:
            m = LINK.search(t)
            if m and not re.match(r"(File|Image|Category|wikt|Wiktionary|Template|Help):", m.group(1), re.I):
                out.append(m.group(1).strip().replace("_", " "))
    return out

def linked_items(title):
    """[Wikidata item, article title] for each listed thing. Titles let compile.py
    recognise genus articles (one capitalised word, such as "Amanita")."""
    d = api({"action": "parse", "page": title, "redirects": 1, "prop": "wikitext|revid"})["parse"]
    names = list(dict.fromkeys(entries(d["wikitext"])))
    items = set()
    for i in range(0, len(names), 50):
        q = api({"action": "query", "titles": "|".join(names[i:i + 50]), "redirects": 1, "prop": "pageprops", "ppprop": "wikibase_item"})
        for p in q.get("query", {}).get("pages", []):
            w = p.get("pageprops", {}).get("wikibase_item")
            if w:
                items.add((w, p["title"]))
        time.sleep(1)
    return sorted(map(list, items)), d.get("revid"), None, d.get("title", title)

def main():
    out = json.load(open(OUT, encoding="utf-8")) if os.path.exists(OUT) else {}
    out = {k: v for k, v in out.items() if v.get("method") == "list-items"}  # redo files made by older versions
    for title, (tag, genus_ok) in LISTS.items():
        if title in out:
            continue
        items, revid, ts, real = linked_items(title)
        out[title] = {"tag": tag, "genus": genus_ok, "method": "list-items", "items": items, "revid": revid, "retrieved": time.strftime("%Y-%m-%d"),
                      "url": "https://en.wikipedia.org/w/index.php?" + urllib.parse.urlencode({"title": real, "oldid": revid})}
        json.dump(out, open(OUT, "w", encoding="utf-8"), indent=0)
        print(f"{title}: {len(items)} linked items", flush=True)
        time.sleep(1)

if __name__ == "__main__":
    main()
