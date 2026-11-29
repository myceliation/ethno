"""Turn the text of Moerman, Native American Ethnobotany (Timber Press, 1998)
into structured use records: species -> category -> subcategory -> number of
records, with the peoples named and the printed page.

Only facts are kept (which plant was used for what, by whom, and where the book
says so). No passages from the book are stored.

Usage: python3 parse_moerman.py BOOK.txt OUT.json
BOOK.txt: one PDF/DjVu page per form-feed-separated unit.
"""
import json, re, sys
from collections import defaultdict

CATS = ["Drug", "Food", "Fiber", "Dye", "Other"]
SUB = {
 "Food": ["Starvation Food", "Unspecified", "Staple", "Vegetable", "Fruit", "Bread & Cake", "Beverage", "Soup",
          "Porridge", "Spice", "Sweetener", "Dried Food", "Winter Use Food", "Preserves", "Sauce & Relish",
          "Snack Food", "Appetizer", "Candy", "Substitution Food", "Frozen Food", "Pie & Pudding",
          "Cooking Agent", "Dietary Aid", "Special Food", "Ice Cream", "Baby Food", "Preservative"],
 "Fiber": ["Basketry", "Building Material", "Brushes & Brooms", "Canoe Material", "Clothing", "Cordage",
           "Furniture", "Mats, Rugs & Bedding", "Sewing Material", "Snow Shoes", "Scouring Material",
           "Caulking Material", "Unspecified"],
 "Drug": ["Hallucinogen", "Narcotic", "Stimulant", "Poison", "Psychological Aid", "Sedative", "Ceremonial Medicine",
          "Witchcraft Medicine", "Love Medicine", "Hunting Medicine", "Gambling Medicine", "Sports Medicine", "Basket Medicine",
          "Abortifacient", "Contraceptive", "Gynecological Aid", "Reproductive Aid", "Breast Treatment", "Pediatric Aid",
          "Analgesic", "Anesthetic", "Anticonvulsive", "Antidiarrheal", "Antidote", "Antiemetic", "Antihemorrhagic",
          "Anthelmintic", "Antirheumatic (External)", "Antirheumatic (Internal)", "Blood Medicine", "Burn Dressing",
          "Cancer Treatment", "Carminative", "Cathartic", "Cold Remedy", "Cough Medicine", "Dermatological Aid", "Diaphoretic",
          "Dietary Aid", "Disinfectant", "Diuretic", "Ear Medicine", "Emetic", "Expectorant", "Eye Medicine", "Febrifuge",
          "Gastrointestinal Aid", "Heart Medicine", "Hemorrhoid Remedy", "Hemostat", "Herbal Steam", "Hypotensive",
          "Kidney Aid", "Laxative", "Liver Aid", "Misc. Disease Remedy", "Nose Medicine", "Oral Aid", "Orthopedic Aid",
          "Panacea", "Pulmonary Aid", "Respiratory Aid", "Snakebite Remedy", "Strengthener", "Throat Aid", "Tonic",
          "Toothache Remedy", "Tuberculosis Remedy", "Urinary Aid", "Venereal Aid", "Vertigo Medicine", "Veterinary Aid",
          "Unspecified"],
 "Other": ["Ceremonial Items", "Fuel", "Hunting & Fishing Item", "Tools", "Cooking Tools", "Smoking Tools",
           "Containers", "Toys & Games", "Weapon", "Fasteners", "Incense & Fragrance", "Insecticide", "Lighting",
           "Jewelry", "Paint", "Protection", "Smoke Plant", "Musical Instrument", "Sacred Items", "Decorations",
           "Hide Preparation", "Good Luck Charm", "Soap", "Lubricant", "Waterproofing Agent", "Tinder", "Glue",
           "Season Indicator", "Water Indicator", "Snuff", "Unspecified"],
 "Dye": ["Black", "Blue", "Brown", "Green", "Orange", "Purple", "Red", "Red-Brown", "Yellow", "Mordant", "Unspecified"],
}
# Keyword classes read from the record text (only the class is stored, never the text).
KEYS = {
 "weapon-arrow": r"arrow ?shafts?|used (?:to make|for) arrows|arrows? (?:made|were made)",
 "weapon-bow": r"\bbows?\b(?! ?drill)",
 "weapon-club-spear": r"\b(?:war ?clubs?|clubs|spears?|lances?)\b",
 "fish-poison": r"fish poison|poison(?:ed|ing)? (?:the )?fish|stupef|stun(?:ned)? (?:the )?fish",
 "arrow-poison": r"arrow poison|poison(?:ed)? arrows?|arrow ?points? (?:were )?dipped",
 "predator-poison": r"poison(?:ed)? (?:wolves|coyotes|dogs|rats|mice|bait)",
 "headwear": r"\b(?:hats?|headdress(?:es)?|headbands?|headgear|crowns?|wreaths?|garlands?|caps)\b",
 "jewelry": r"\b(?:necklaces?|beads?|bracelets?|earrings?|pendants?|rattles?)\b",
 "regalia-dance": r"\b(?:regalia|dance costume|dancers?|dance)\b",
 "body-paint": r"face paint|body paint|paint(?:ed)? (?:the )?(?:face|body)",
 "mourning": r"\bmourn",
 "divination": r"divination|foretell|predict(?:ed|ing)? the",
 "war": r"\bwarriors?\b|\bwar\b|before battle",
 "purification": r"purif|cleans(?:e|ing) ceremony|sweat ?(?:bath|lodge)",
 "protection-charm": r"charm|amulet|protect(?:ion)? (?:against|from) (?:witch|ghost|evil|spirit)",
}
import os as _os
for _f in json.load(open(_os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "..", "schema", "forms.json"))):
    KEYS["form:" + _f["group"] + "/" + _f["id"]] = _f["pattern"]
EASTERN = ["Delaware", "Iroquois", "Mohegan", "Shinnecock", "Micmac", "Malecite", "Penobscot", "Algonquin",
           "Ojibwa", "Cherokee", "Rappahannock", "Nanticoke", "Montagnais", "Abnaki", "Menominee", "Meskwaki",
           "Potawatomi", "Seminole", "Creek", "Houma", "Chippewa", "Mahuna", "Narraganset", "Pamunkey", "Mohawk",
           "Onondaga", "Seneca", "Oneida", "Cayuga", "Tuscarora", "Catawba", "Chickasaw", "Choctaw", "Natchez",
           "Koasati", "Alabama", "Ottawa", "Huron"]

HEAD = re.compile(r"^([A-Z][a-z]+ (?:x )?[a-z][a-z\-]+(?: (?:ssp|var|subsp)\. [a-z\-]+)?)\b[^,\n]{0,45},\s*([A-Z][^\n]{2,60})\s*$")
CATRX = re.compile(r"(?:^|[\s\.])(" + "|".join(CATS) + r")\s*[-—–]\s*", re.M)

def main(src, out):
    units = open(src, encoding="utf-8", errors="replace").read().split("\f")
    recs = {}
    cur = None
    buf = []
    def flush():
        if not cur or not buf:
            return
        text = " ".join(buf)
        text = re.sub(r"-\s+", "", text)  # undo line-end hyphenation
        parts = CATRX.split(text)
        # parts: [pre, Cat, body, Cat, body, ...]
        for i in range(1, len(parts) - 1, 2):
            cat, body = parts[i], parts[i + 1]
            for sub in SUB.get(cat, []):
                n = len(re.findall(r"\b" + re.escape(sub) + r"\b", body))
                if n:
                    cur["uses"].setdefault(cat, {})
                    cur["uses"][cat][sub] = cur["uses"][cat].get(sub, 0) + n
            for kclass, rx in KEYS.items():
                if kclass.startswith("form:") and cat not in ("Fiber", "Other", "Food", "Dye"):
                    continue
                n = len(re.findall(rx, body, re.I))
                if n:
                    cur["uses"].setdefault("Kw", {})
                    cur["uses"]["Kw"][kclass] = cur["uses"]["Kw"].get(kclass, 0) + n
            east = sorted({e for e in EASTERN if re.search(r"\b" + e + r"\b", body)})
            if east:
                cur["eastern"].setdefault(cat, [])
                cur["eastern"][cat] = sorted(set(cur["eastern"][cat]) | set(east))
            cur["records"] += len(re.findall(r"\(\d+\s*:\s*\d", body))
    for ui, u in enumerate(units):
        lines = u.split("\n")
        # The catalog runs from scan unit 30 to 611; printed page = unit index + 3
        # (checked against running heads, e.g. unit 31 = p. 34, unit 601 = p. 604).
        if ui < 30 or ui > 611:
            continue
        printed = ui + 3
        for ln in lines:
            h = HEAD.match(ln.strip())
            if h:
                flush()
                name = h.group(1)
                cur = recs.setdefault(name, {"name": name, "common": h.group(2).strip(" ."), "uses": {},
                                             "eastern": {}, "records": 0, "pages": []})
                buf = []
                if printed and printed not in cur["pages"]:
                    cur["pages"].append(printed)
                continue
            if cur is not None:
                buf.append(ln)
        if cur is not None and printed and printed not in cur["pages"]:
            cur["pages"].append(printed)
    flush()
    good = {k: v for k, v in recs.items() if v["uses"]}
    json.dump(good, open(out, "w"), ensure_ascii=False)
    print(len(good), "species with uses")

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
