"""Build the source registry from the Calibre keyword-hit export.

Input lines: "id | title | author | formats". Output: data/sources_library.json.
Each record gets topic tags and a provisional reliability tier.
"""
import json, re, sys

TOPICS = {
    "foraging-plants": r"forag|edible wild|wild food|edible plant|weeds|useful plant|wild edible|thayer|kallas|elias|medsger|angier|brill|naha-koretzky|meredith",
    "ethnobotany": r"ethnobot|moerman|native american|indian|ainu|inuit|yup.ik|hawaiian ethno|naukan|florentine",
    "ethnomycology": r"ethnomyc|mushroom|fung|myco|lichen|termitomyces|truffle|mukhomor|fly agaric|polypore",
    "entheogens": r"entheo|psychedel|hallucin|psilocyb|shaman|pharmacotheon|solanaceae|schultes|ott\b",
    "edible-insects": r"insect|entomophag",
    "primitive-tech": r"primitive|bushcraft|trapping|ancestral|knap|cordage",
    "minerals": r"mineral|lapidar|gem|crystal|geolog|rock art",
    "folklore-myth": r"folklore|myth|yokai|cryptozo|saga",
    "toxicology": r"poison|toxic",
    "gardening-cultivation": r"garden|grow|cultivat|farming|perma",
    "medicinal": r"medicin|herbal|drug",
}
# Tier 1 = peer-reviewed/scholarly press; 2 = compiled scholarly reference;
# 3 = practitioner field guide; 0 = not yet assessed.
TIER1 = r"mycologia|springer|cabi|cambridge|oxford|journal|doi:|ethnomycology of|ethnobotany of|review|fao|advances in|mycota|elsevier|frontiers"
TIER2 = r"moerman|dictionary of the fungi|lim, t|schultes|duke|turner|ethnobiology|kindscher|porsild"
TIER3 = r"forag|field guide|edible|thayer|kallas|elpel|brill|angier|meredith|harvest|bushcraft|wild food"
SKIP = r"security|polyaenus|film music|linguistic|schizophren|rethinking universals"

def clean(t):
    t = re.sub(r"\s*\((z-lib\.org|libgen[^)]*)\)", "", t)
    t = re.sub(r"--annas-archive.*|-annas-archive.*", "", t)
    return t.strip(" .")

recs, seen = [], set()
for line in open(sys.argv[1], encoding="utf-8", errors="replace"):
    parts = [p.strip() for p in line.split("|")]
    if len(parts) < 3 or not parts[0].isdigit():
        continue
    cid, title, author = parts[0], clean(parts[1]), parts[2]
    fmt = parts[3] if len(parts) > 3 else ""
    blob = f"{title} {author}".lower()
    if re.search(SKIP, blob):
        continue
    topics = [k for k, rx in TOPICS.items() if re.search(rx, blob)]
    if not topics:
        continue
    key = re.sub(r"[^a-z0-9]", "", title.lower())[:40]
    if key in seen:
        continue
    seen.add(key)
    tier = 1 if re.search(TIER1, blob) else 2 if re.search(TIER2, blob) else 3 if re.search(TIER3, blob) else 0
    recs.append({"id": f"cal:{cid}", "title": title, "author": None if author in ("Unknown", "") else author,
                 "formats": fmt, "topics": topics, "tier": tier, "location": "local Calibre library"})
json.dump(recs, open("data/sources_library.json", "w"), indent=1, ensure_ascii=False)
from collections import Counter
print(len(recs), Counter(t for r in recs for t in r["topics"]), Counter(r["tier"] for r in recs))
