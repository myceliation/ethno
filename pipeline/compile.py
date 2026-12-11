"""Compile harvested and curated data into the site's data files.

Steps
1. Build one lemma per iNaturalist taxon, plus curated non-living materials.
2. Translate Wikidata statements into facet tags (tier 4).
3. Apply curated species rows (direct) and group claims (inherited down the subtree).
4. Find patterns: groups where many members share a tag. These are candidate
   group claims for an editor to review ("commonalities").
Outputs go to site/data/.
"""
import json, os, re
from collections import defaultdict, Counter

import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import region as _region
if not sys.flags.utf8_mode:  # Windows defaults to cp1252; the data files are UTF-8
    import subprocess
    sys.exit(subprocess.call([sys.executable, "-X", "utf8"] + sys.argv))
REG = _region.get(sys.argv[1] if len(sys.argv) > 1 else None)
D = "data"                       # shared files (vocabulary, curated layer, ancestors, Moerman)
RD = REG["dir"]                  # this region's harvested files
OUT = f"docs/data/{REG['id']}"
os.makedirs(OUT, exist_ok=True)

inat = json.load(open(f"{RD}/inat.json"))
wd = json.load(open(f"{RD}/wikidata.json"))
anc = json.load(open(f"{D}/ancestors.json"))
cur = json.load(open(f"{D}/curated_nj.json"))
lib = json.load(open(f"{D}/sources_library.json"))
# Legal-harvest layer (hunting, trapping and fishing regulations), New Jersey only. See data/regs_nj.json.
if REG["id"] == "us-nj" and os.path.exists(f"{D}/regs_nj.json"):
    regs = json.load(open(f"{D}/regs_nj.json", encoding="utf-8"))
    cur["sources"] += regs["sources"]
    for r in regs["taxa"]:
        for i, (nt, sid) in enumerate(zip(r["notes"], r["regs"])):
            row = {"name": r["name"], "source": sid, "note": nt}
            if i == 0:
                row.update(uses=r["uses"], cites=r.get("cites", []))
            cur["taxa"].append(row)

WD_USE = {
    "medicinal plant": "use/medicine-ethnographic", "medication": "use/medicine-ethnographic",
    "traditional medicine": "use/medicine-ethnographic", "medicine": "use/medicine-ethnographic",
    "veterinary drug": "use/medicine-ethnographic",
    "fodder": "use/fodder", "fodder plant": "use/fodder", "forage": "use/fodder",
    "food": "use/food", "vegetable": "use/food", "food plant": "use/food", "human food": "use/food",
    "food ingredient": "use/food", "Sansai": "use/food", "useful plant": "use/food",
    "leaf vegetable": "use/food/greens", "salad": "use/food/greens",
    "fruit": "use/food/fruit", "fruit vegetable": "use/food/fruit",
    "nut": "use/food/nuts-seeds", "cereal": "use/food/nuts-seeds",
    "root vegetable": "use/food/roots-tubers",
    "spice": "use/food/spice-flavoring", "flavoring": "use/food/spice-flavoring",
    "flavor enhancer": "use/food/spice-flavoring", "herb": "use/food/spice-flavoring",
    "drink": "use/food/beverage-tea", "tea": "use/food/beverage-tea", "brewing": "use/food/beverage-tea",
    "coffee substitute": "use/food/beverage-tea",
    "fiber": "use/material/fiber", "cordage": "use/material/fiber/cordage",
    "wood": "use/material/wood", "building material": "use/material/wood/construction",
    "barrel": "use/material/wood/carving", "firewood": "use/material/wood/fuel",
    "dye": "use/material/dye-pigment", "dye plant": "use/material/dye-pigment",
    "natural dye": "use/material/dye-pigment", "food coloring": "use/material/dye-pigment",
    "insecticide": "use/material/pesticide-repellent", "pesticide": "use/material/pesticide-repellent",
    "repellent": "use/material/pesticide-repellent",
    "psychoactive drug": "use/psychoactive",
    "sacrifice ritual": "use/ritual-myth/sacred", "religious culture": "use/ritual-myth/sacred",
    "nectar source": "use/ecological/pollinator",
    "afforestation": "use/ecological/restoration", "erosion control": "use/ecological/restoration",
    "soil retention": "use/ecological/restoration", "green manure": "use/ecological/soil-builder",
    "mulch": "use/ecological/soil-builder",
    "ornamental plant": "use/ornamental", "ornamental tree": "use/ornamental", "ornament": "use/ornamental",
}
WD_EDIB = {
    "edible mushroom": ["use/food/fungus"], "choice mushroom": ["use/food/fungus"],
    "edible when cooked": ["use/food/fungus", "processing/cook"],
    "medicinal mushrooms": ["use/medicine-ethnographic"],
    "poisonous mushroom": ["hazard/toxic-part"], "deadly mushroom": ["hazard/deadly"],
    "psychoactive mushroom": ["use/psychoactive"], "caution mushroom": ["hazard/caution"],
}
# Compounds worth surfacing, with the tag they imply.
COMPOUNDS = {
    "psilocybin": "use/psychoactive", "psilocin": "use/psychoactive", "baeocystin": "use/psychoactive",
    "muscimol": "use/psychoactive", "ibotenic acid": "use/psychoactive",
    "N,N-dimethyltryptamine": "use/psychoactive", "bufotenin": "use/psychoactive",
    "mescaline": "use/psychoactive", "ergine": "use/psychoactive", "harmine": "use/psychoactive",
    "harmaline": "use/psychoactive", "salvinorin A": "use/psychoactive", "nicotine": "use/psychoactive",
    "caffeine": "use/psychoactive/stimulant", "thujone": "use/psychoactive",
    "scopolamine": "use/psychoactive/deliriant", "hyoscyamine": "use/psychoactive/deliriant",
    "atropine": "use/psychoactive/deliriant",
    "alpha-amanitin": "hazard/deadly", "α-amanitin": "hazard/deadly",
    "phalloidin": "hazard/toxic-part", "orellanine": "hazard/toxic-part", "gyromitrin": "hazard/toxic-raw",
    "muscarine": "hazard/toxic-part", "coprine": "hazard/caution",
    "coniine": "hazard/toxic-part", "cicutoxin": "hazard/toxic-part", "oenanthotoxin": "hazard/toxic-part",
    "ptaquiloside": "hazard/cumulative-toxin", "colchicine": "hazard/toxic-part",
    "aconitine": "hazard/toxic-part", "grayanotoxin I": "hazard/toxic-part", "taxine B": "hazard/toxic-part",
    "cytisine": "hazard/toxic-part", "amygdalin": "hazard/toxic-raw", "prunasin": "hazard/toxic-raw",
    "solanine": "hazard/toxic-part", "protoanemonin": "hazard/toxic-raw", "ricin": "hazard/toxic-part",
    "safrole": "hazard/cumulative-toxin", "urushiol": "hazard/allergen", "cantharidin": "hazard/toxic-part",
}
ICONIC = {"Plantae": "plant", "Fungi": "fungus", "Insecta": "animal/insect", "Arachnida": "animal/arachnid",
          "Aves": "animal/bird", "Mammalia": "animal/mammal", "Reptilia": "animal/reptile",
          "Amphibia": "animal/amphibian", "Actinopterygii": "animal/fish", "Mollusca": "animal/mollusk",
          "Animalia": "animal", "Chromista": "alga", "Protozoa": "other", None: "other"}

# --- 1. lemmas -------------------------------------------------------------
name2id = {}
lemmas = {}
for t in inat:
    lid = t["id"]
    lemmas[lid] = {"id": lid, "n": t["name"], "c": t["common"], "k": ICONIC.get(t["iconic"], "other"),
                   "a": t["ancestry"][:-1], "o": t["obs"], "e": t.get("est"), "th": t["threatened"],
                   "t": {}, "notes": [], "cmp": []}
    name2id[t["name"]] = lid
    # lichens: iNat files them under Fungi; class Lecanoromycetes = 54743
    if 54743 in t["ancestry"]:
        lemmas[lid]["k"] = "lichen"

# Kinds iNaturalist's "iconic taxon" does not give: read them from the ancestry (class or higher).
KIND_BY_ANCESTOR = {
    "animal": {"animal/fish": {"Chondrichthyes", "Elasmobranchii", "Holocephali", "Petromyzonti", "Myxini"},
               "animal/crustacean": {"Malacostraca", "Branchiopoda", "Hexanauplia", "Ostracoda", "Copepoda", "Thecostraca", "Maxillopoda", "Crustacea"},
               "animal/myriapod": {"Diplopoda", "Chilopoda", "Symphyla", "Pauropoda", "Myriapoda"},
               "animal/springtail": {"Entognatha", "Collembola"},
               "animal/annelid": {"Clitellata", "Polychaeta", "Annelida"},
               "animal/cnidarian": {"Hydrozoa", "Scyphozoa", "Anthozoa", "Cnidaria"},
               "animal/echinoderm": {"Echinoidea", "Asteroidea", "Holothuroidea", "Ophiuroidea", "Echinodermata"}},
    "other": {"other/slime-mold": {"Myxomycetes", "Ceratiomyxomycetes", "Protosteliomycetes", "Mycetozoa"},
              "other/virus": {"Viruses"}, "other/bacterium": {"Bacteria"}, "other/protist": {"Protozoa", "Chromista"}},
}
for lem in lemmas.values():
    table = KIND_BY_ANCESTOR.get(lem["k"])
    if table:
        names = {anc[str(a)][0] for a in lem["a"] if str(a) in anc}
        for kind, group in table.items():
            if names & group:
                lem["k"] = kind
                break

def tag(lem, path, src, how, page=None):
    """how: 'd' direct, 'i' inherited from a group claim, 'w' Wikidata.
    A cited claim (with a page) replaces an uncited one of the same strength."""
    cur_ = lem["t"].get(path)
    rank = {"d": 3, "w": 2, "i": 1}
    if cur_ is None or rank[how] > rank[cur_[1]] or (rank[how] == rank[cur_[1]] and page and len(cur_) < 3):
        lem["t"][path] = [src, how] + ([page] if page else [])

# --- 2. Wikidata -----------------------------------------------------------
for sid, w in wd.items():
    lem = lemmas.get(int(sid))
    if not lem:
        continue
    lem["q"] = w["qid"]
    for u in w["uses"]:
        if u in WD_USE:
            tag(lem, WD_USE[u], "wd", "w")
    for e in w["edibility"]:
        for p in WD_EDIB.get(e, []):
            tag(lem, p, "wd", "w")
    lem["nc"] = w["n_compounds"]
    for comp in w["compounds"]:
        if comp in COMPOUNDS:
            lem["cmp"].append(comp)
            tag(lem, COMPOUNDS[comp], "wd", "w")

# --- 2b. Moerman, Native American Ethnobotany (1998) -----------------------
MO = {
 "Food": {"Starvation Food": "use/food/famine-food", "Fruit": "use/food/fruit", "Beverage": "use/food/beverage-tea",
          "Spice": "use/food/spice-flavoring", "Sweetener": "use/food/sap-syrup", "Bread & Cake": "use/food/flour-starch",
          "Porridge": "use/food/flour-starch", "*": "use/food"},
 "Fiber": {"Basketry": "use/material/fiber/basketry", "Mats, Rugs & Bedding": "use/material/fiber/basketry",
           "Cordage": "use/material/fiber/cordage", "Sewing Material": "use/material/fiber/cordage",
           "Clothing": "use/material/fiber/textile", "Building Material": "use/material/wood/construction",
           "Canoe Material": "use/material/wood/boat", "Caulking Material": "use/material/resin-pitch/waterproofing",
           "*": "use/material/fiber"},
 "Dye": {"*": "use/material/dye-pigment"},
 "Drug": {**{k: "use/medicine-ethnographic/" + g for g, ks in {
            "respiratory": ["Cold Remedy", "Cough Medicine", "Expectorant", "Pulmonary Aid", "Respiratory Aid", "Throat Aid", "Tuberculosis Remedy", "Nose Medicine"],
            "gastrointestinal": ["Gastrointestinal Aid", "Antidiarrheal", "Antiemetic", "Carminative", "Cathartic", "Laxative", "Liver Aid", "Anthelmintic", "Hemorrhoid Remedy", "Dietary Aid", "Emetic"],
            "skin-wound": ["Dermatological Aid", "Burn Dressing", "Disinfectant", "Hemostat", "Antihemorrhagic"],
            "pain-fever": ["Analgesic", "Anesthetic", "Febrifuge", "Diaphoretic", "Antirheumatic (External)", "Antirheumatic (Internal)", "Orthopedic Aid", "Toothache Remedy", "Sports Medicine"],
            "reproductive": ["Gynecological Aid", "Reproductive Aid", "Abortifacient", "Contraceptive", "Breast Treatment", "Venereal Aid"],
            "pediatric": ["Pediatric Aid"], "urinary-kidney": ["Kidney Aid", "Urinary Aid", "Diuretic"],
            "heart-blood": ["Heart Medicine", "Blood Medicine", "Hypotensive"], "eye-ear-mouth": ["Eye Medicine", "Ear Medicine", "Oral Aid"],
            "nervous-mental": ["Psychological Aid", "Anticonvulsive", "Vertigo Medicine"],
            "tonic-general": ["Tonic", "Panacea", "Strengthener", "Misc. Disease Remedy", "Cancer Treatment"],
            "antidote-snakebite": ["Antidote", "Snakebite Remedy"], "veterinary": ["Veterinary Aid"]}.items() for k in ks},
          "Hallucinogen": "use/psychoactive/hallucinogen", "Narcotic": "use/psychoactive/narcotic", "Stimulant": "use/psychoactive/stimulant",
          "Sedative": "use/psychoactive/sedative", "Poison": "use/poison/recorded-poison",
          "Ceremonial Medicine": "use/ritual-myth/ceremonial-medicine", "Witchcraft Medicine": "use/ritual-myth/witchcraft-protection",
          "Love Medicine": "use/ritual-myth/love", "Hunting Medicine": "use/ritual-myth/hunting-gambling-luck",
          "Gambling Medicine": "use/ritual-myth/hunting-gambling-luck", "Basket Medicine": "use/ritual-myth/ceremonial-medicine",
          "Herbal Steam": "use/ritual-myth/purification", "*": "use/medicine-ethnographic"},
 "Kw": {"weapon-arrow": "use/material/tool/arrow-shaft", "weapon-bow": "use/material/tool/bow", "weapon-club-spear": "use/material/tool/club-spear",
        "fish-poison": "use/poison/fish", "arrow-poison": "use/poison/arrow", "predator-poison": "use/poison/predator",
        "headwear": "use/regalia/headwear", "jewelry": "use/regalia/jewelry", "regalia-dance": "use/regalia/dance",
        "body-paint": "use/regalia/body-paint", "mourning": "use/ritual-myth/mourning", "divination": "use/ritual-myth/divination",
        "war": "use/ritual-myth/war", "purification": "use/ritual-myth/purification", "protection-charm": "use/ritual-myth/witchcraft-protection"},
 "Other": {"Ceremonial Items": "use/ritual-myth/sacred", "Sacred Items": "use/ritual-myth/sacred", "Good Luck Charm": "use/ritual-myth/sacred",
           "Fuel": "use/material/wood/fuel", "Tinder": "use/material/fire/tinder", "Lighting": "use/material/fire",
           "Hunting & Fishing Item": "use/material/tool/hunting-fishing", "Weapon": "use/material/tool/weapon",
           "Tools": "use/material/tool", "Cooking Tools": "use/material/tool/cooking", "Containers": "use/material/bark/container",
           "Smoking Tools": "use/smoking-mixture", "Smoke Plant": "use/smoking-mixture", "Snuff": "use/smoking-mixture",
           "Incense & Fragrance": "use/material/resin-pitch/incense", "Insecticide": "use/poison/insect",
           "Paint": "use/regalia/body-paint", "Glue": "use/material/resin-pitch/glue",
           "Waterproofing Agent": "use/material/resin-pitch/waterproofing", "Soap": "use/material/soap-saponin",
           "Hide Preparation": "use/material/bark/tannin", "Toys & Games": "use/material/craft/toy-game",
           "Jewelry": "use/regalia/jewelry", "Decorations": "use/regalia/decoration",
           "Musical Instrument": "use/material/craft/musical-instrument"},
}
moerman = json.load(open(f"{D}/moerman_uses.json"))
syn = json.load(open(f"{D}/synonyms_moerman.json"))["map"] if os.path.exists(f"{D}/synonyms_moerman.json") else {}
mo_hits = 0
for old, rec in moerman.items():
    nm = old if old in name2id else syn.get(old)
    if nm not in name2id:      # synonym target not recorded in this region
        continue
    lem = lemmas[name2id[nm]]
    pg = ("p. " + ", ".join(map(str, rec["pages"][:3]))) if rec["pages"] else None
    for cat, subs in rec["uses"].items():
        for sub in subs:
            path = ("use/form/" + sub[5:]) if sub.startswith("form:") else (MO.get(cat, {}).get(sub) or MO.get(cat, {}).get("*"))
            if path:
                tag(lem, path, "moerman1998", "d", pg)
                if path.startswith("use/poison"):
                    tag(lem, "hazard/toxic-part", "moerman1998", "d", pg)
    mo = lem.setdefault("mo", {"u": {}, "e": {}, "p": [], "n": 0, "as": None})
    for cat, subs in rec["uses"].items():
        for sub, n in subs.items():
            mo["u"].setdefault(cat, {})[sub] = mo["u"].get(cat, {}).get(sub, 0) + n
    for cat, peoples in rec["eastern"].items():
        mo["e"][cat] = sorted(set(mo["e"].get(cat, [])) | set(peoples))
    mo["p"] = sorted(set(mo["p"]) | set(rec["pages"]))
    mo["n"] += rec["records"]
    if old != nm:
        mo["as"] = old
    mo_hits += 1
print("Moerman records attached:", mo_hits)

# --- 2c. pages the editor saved and parsed (import_saved_pages.py) ---------
inbox = json.load(open(f"{RD}/inbox_parsed.json")) if os.path.exists(f"{RD}/inbox_parsed.json") else {}
for m in inbox.get("mentions", []):
    for nm in m["species"]:
        if nm in name2id:
            lemmas[name2id[nm]].setdefault("web", []).append([m["title"][:120], m["url"]])
for u in inbox.get("uses", []):
    if u.get("species") in name2id and u.get("category"):
        cat = u["category"].split()[0]
        path = MO.get(cat, {}).get(u.get("subcategory") or "") or MO.get(cat, {}).get("*")
        if path:
            tag(lemmas[name2id[u["species"]]], path, "naeb-saved", "d", u.get("url"))

# --- 2e. quotes from public-domain first-hand works (harvest_firsthand.py) --
fh = json.load(open(f"{D}/firsthand.json")) if os.path.exists(f"{D}/firsthand.json") else {}
for nm, qs in fh.items():
    if nm in name2id:
        lemmas[name2id[nm]]["fh"] = [[q["label"], q["quote"], q["url"]] for q in qs[:6]]

# --- 2d. seasonal observation counts (harvest_phenology.py) -----------------
phen = json.load(open(f"{RD}/phenology.json")) if os.path.exists(f"{RD}/phenology.json") else {}
for sid, months in phen.items():
    if int(sid) in lemmas and sum(months):
        lemmas[int(sid)]["ph"] = months

# --- 2f. chemistry (harvest_lotus.py) and nutrients (harvest_nutrition.py) ----
# Detail goes to a separate chem.json, loaded only when an entry or the chemistry
# page is opened. Entries get tags (chem/<pathway>/<class>) and small flags.
def slug(x):
    return re.sub(r"[^a-z0-9]+", "-", x.lower()).strip("-")
CHEM_LABELS = {}
chem_out, comp_idx = {}, {}
lotus = json.load(open(f"{D}/lotus.json")) if os.path.exists(f"{D}/lotus.json") else {"organisms": {}, "compounds": {}}
for nm, c in lotus["organisms"].items():
    if nm not in name2id:
        continue
    lid = name2id[nm]
    for pw in c["pw"]:
        CHEM_LABELS["chem/" + slug(pw)] = pw
        tag(lemmas[lid], "chem/" + slug(pw), "lotus", "d")
    for cl in c["cl"]:
        # NPClassifier classes sit under one pathway; file each under its most common one
        pw0 = next(iter(c["pw"]), "other")
        CHEM_LABELS[f"chem/{slug(pw0)}/{slug(cl)}"] = cl
    lemmas[lid]["hc"] = c["n"]
    chem_out[str(lid)] = {"ch": c}
for cname, orgs in lotus["compounds"].items():
    ids = [name2id[o] for o in orgs if o in name2id]
    if ids:
        comp_idx[cname] = ids
nutr = json.load(open(f"{D}/nutrition.json")) if os.path.exists(f"{D}/nutrition.json") else {}
def stem(b):
    g, e = (b.split() + [""])[:2]
    return g + " " + e[:-2]
nutr_stem = {stem(k): k for k in nutr if not k.startswith("genus:")}
for nm, lid in name2id.items():
    foods, level = None, "species"
    if nm in nutr:
        foods = nutr[nm]
    elif stem(nm) in nutr_stem:
        foods = nutr[nutr_stem[stem(nm)]]
    elif "genus:" + nm.split()[0] in nutr:
        foods, level = nutr["genus:" + nm.split()[0]], "genus"
    if foods:
        lemmas[lid]["hn"] = 1 if level == "species" else 2
        chem_out.setdefault(str(lid), {})["nu"] = {"level": level, "foods": foods}
print(sum(1 for v in chem_out.values() if "ch" in v), "with chemistry;",
      sum(1 for v in chem_out.values() if "nu" in v), "with nutrients;", len(comp_idx), "named compounds")

# --- 2g. Wikipedia lists (harvest_wplists.py) -------------------------------
# Tertiary source: a species on "List of poisonous plants" gets that tag with how='w'
# (same weight as Wikidata). A genus article on a warning or drug list tags the
# region's species in that genus with how='i' (inherited group claim).
qid2lid = {lem["q"]: lid for lid, lem in lemmas.items() if lem.get("q")}
genus2lids = {}
for lid, lem in lemmas.items():
    if isinstance(lid, int) and " " in lem["n"]:
        genus2lids.setdefault(lem["n"].split()[0], []).append(lid)
wpl = json.load(open(f"{D}/wplists.json")) if os.path.exists(f"{D}/wplists.json") else {}
n_wp = 0
for title, L in wpl.items():
    for item in L["items"]:
        q, art = item if isinstance(item, list) else (item, "")
        if q in qid2lid:
            tag(lemmas[qid2lid[q]], L["tag"], "wplists", "w", title); n_wp += 1
        elif L.get("genus") and re.fullmatch(r"[A-Z][a-z]+", art or "") and art in genus2lids:
            for lid in genus2lids[art]:
                tag(lemmas[lid], L["tag"], "wplists", "i", title); n_wp += 1
print(n_wp, "tags from Wikipedia lists")

# --- 2h. interactions (harvest_globi.py) -> chem.json detail -----------------
globi = json.load(open(f"{D}/globi.json")) if os.path.exists(f"{D}/globi.json") else {}
# The harvester renamed reverse-side records it knew; finish the job for the rest and merge.
GINV = {"visits": "visitedBy", "visitedBy": "visits", "hasHost": "hostOf", "hostOf": "hasHost", "eats": "eatenBy", "eatenBy": "eats",
        "preysOn": "preyedUponBy", "preyedUponBy": "preysOn", "pollinates": "pollinatedBy", "pollinatedBy": "pollinates",
        "parasiteOf": "hasParasite", "hasParasite": "parasiteOf", "pathogenOf": "hasPathogen", "hasPathogen": "pathogenOf",
        "visitsFlowersOf": "flowersVisitedBy", "flowersVisitedBy": "visitsFlowersOf", "hasVector": "vectorOf", "vectorOf": "hasVector",
        "hasDispersalVector": "dispersalVectorOf", "dispersalVectorOf": "hasDispersalVector", "symbiontOf": "symbiontOf",
        "mutualistOf": "mutualistOf", "commensalistOf": "commensalistOf", "kills": "killedBy", "killedBy": "kills",
        "ectoparasiteOf": "hasEctoparasite", "hasEctoparasite": "ectoparasiteOf", "endoparasiteOf": "hasEndoparasite",
        "hasEndoparasite": "endoparasiteOf", "parasitoidOf": "hasParasitoid", "hasParasitoid": "parasitoidOf"}
def gnorm(rel):
    out = {}
    for t, ps in rel.items():
        if t.endswith(" (reverse)"):
            t = GINV.get(t[:-10])
            if not t:
                continue
        for p, c in ps.items():
            out.setdefault(t, {})[p] = out.get(t, {}).get(p, 0) + c
    return out
globi = {k: gnorm(v) for k, v in globi.items()}
n_ix = 0
for nm, rel in globi.items():
    if nm not in name2id or not rel:
        continue
    lid = name2id[nm]
    keep = {}
    for itype, partners in rel.items():
        top = sorted(partners.items(), key=lambda kv: (-(kv[0] in name2id), -kv[1]))[:15]
        keep[itype] = [[p, c, name2id.get(p)] for p, c in top] + ([["…", len(partners) - 15, None]] if len(partners) > 15 else [])
    chem_out.setdefault(str(lid), {})["ix"] = keep
    lemmas[lid]["hi"] = sum(len(v) for v in rel.values())
    n_ix += 1
print(n_ix, "species with interactions")

# BHL title search returns loose matches; keep one only if it shares most of the work's
# significant title words.
_bhl = json.load(open(f"{D}/bhl_links.json")) if os.path.exists(f"{D}/bhl_links.json") else {}
def bhl_match(b):
    words = lambda t: {w for w in re.findall(r"[a-z]{4,}", (t or "").lower())} - {"with", "from", "their", "which", "plants", "north", "america", "american"}
    want = words(b.get("title"))
    keep = [h for h in (_bhl.get(b["id"]) or []) if want and len(want & words(h.get("title"))) >= max(2, int(0.6 * len(want)))]
    return keep or None

# --- 2i. open-access papers (harvest_core.py) -> chem.json detail ------------
core = json.load(open(f"{D}/core_papers.json")) if os.path.exists(f"{D}/core_papers.json") else {}
n_pp = 0
for nm, rows in core.items():
    if nm in name2id and rows:
        chem_out.setdefault(str(name2id[nm]), {})["pp"] = rows
        lemmas[name2id[nm]]["hp"] = len(rows); n_pp += 1
print(n_pp, "species with open-access papers")

# --- 3. curated ------------------------------------------------------------
def apply_row(lem, row, how):
    src = row.get("source", "editor")
    for u in row.get("uses", []):
        tag(lem, "use/" + u, src, how)
    for p in row.get("parts", []):
        tag(lem, "part/" + p, src, how)
    for p in row.get("processing", []):
        tag(lem, "processing/" + p, src, how)
    for h in row.get("hazards", []):
        tag(lem, "hazard/" + h, src, how)
    for ci in row.get("cites", []):
        tag(lem, ci["tag"], ci["source"], how, ci["page"])
    if row.get("note"):
        lem["notes"].append([row["note"], src, how])
    if row.get("status"):
        lem["st"] = [row["status"].get("range"), row["status"].get("behavior"), src]

group_ids = {}
for aid, (nm, rk, cm) in anc.items():
    group_ids.setdefault(nm, []).append(int(aid))
for g in cur["group_claims"]:
    gids = set(group_ids.get(g["group"], []))
    if not gids:
        print("group not found:", g["group"])
        continue
    g["ids"] = sorted(gids)
    for lem in lemmas.values():
        if gids & set(lem["a"]):
            apply_row(lem, g, "i")

materials = []
for row in cur["taxa"]:
    lid = name2id.get(row["name"])
    if lid is None:
        print("not in NJ list:", row["name"])
        continue
    apply_row(lemmas[lid], row, "d")
for m in (cur["materials"] if REG["id"] == "us-nj" else []):
    lem = {"id": m["id"], "n": m["name"], "c": None, "k": m["kind"], "a": [], "o": None, "e": None,
           "th": False, "t": {}, "notes": [], "cmp": [], "where": m.get("where")}
    apply_row(lem, m, "d")
    materials.append(lem)

# Minerals with a type locality in the region (Wikidata, with Mindat IDs).
places_raw = json.load(open(f"{RD}/places.json")) if os.path.exists(f"{RD}/places.json") else {}
by_min = {}
for m in places_raw.get("minerals", []):
    r = by_min.setdefault(m["name"].lower(), {"name": m["name"], "qid": m["qid"], "locs": set(), "mindat": m.get("mindat")})
    r["locs"].add(m["type_locality"])
    r["mindat"] = r["mindat"] or m.get("mindat")
mat_by_name = {m["n"].lower(): m for m in materials}
for key, r in sorted(by_min.items()):
    lem = mat_by_name.get(key)
    if lem is None:
        lem = {"id": "min:" + re.sub(r"[^a-z0-9]+", "-", key), "n": r["name"], "c": None, "k": "mineral", "a": [], "o": None,
               "e": None, "th": False, "t": {}, "notes": [], "cmp": []}
        materials.append(lem)
    lem["q"] = r["qid"]
    lem["where"] = lem.get("where") or ("Type locality: " + ", ".join(sorted(r["locs"])))
    if r["mindat"]:
        lem["md"] = r["mindat"]
    tag(lem, "use/collecting-hobby/type-locality-mineral", "wd", "w")
    tag(lem, "use/collecting-hobby/specimen", "wd", "w")

lookalikes = []
for row in cur["taxa"]:
    for l in row.get("lookalikes", []):
        if row["name"] in name2id and l in name2id:
            lookalikes.append([name2id[row["name"]], name2id[l]])

rules = []
for r in cur["rules"]:
    r = dict(r)
    r["exceptions"] = [dict(e, id=name2id.get(e["lemma"])) for e in r["exceptions"]]
    rules.append(r)

# --- 4. commonalities ------------------------------------------------------
# For each ancestor group, count members with direct or Wikidata evidence per tag.
members = defaultdict(list)
for lem in lemmas.values():
    for a in lem["a"]:
        members[a].append(lem)
patterns = []
for gid, ms in members.items():
    nm, rk, cm = anc.get(str(gid), ["?", "?", None])
    if rk not in ("genus", "family", "order", "tribe", "subfamily") or len(ms) < 3:
        continue
    cnt = Counter(p for m in ms for p, (s, how, *_) in m["t"].items()
                  if how in "dw" and (p.startswith("use/") or p.startswith("hazard/")))
    for p, n in cnt.items():
        if n >= 3 and n / len(ms) >= 0.4:
            patterns.append({"group": nm, "gid": gid, "rank": rk, "common": cm, "tag": p,
                             "with": n, "of": len(ms), "share": round(n / len(ms), 2)})
patterns.sort(key=lambda x: (-x["share"], -x["with"]))

# --- compiled topic lists ---------------------------------------------------
def family_of(lem):
    for a in reversed(lem["a"]):
        v = anc.get(str(a))
        if v and v[1] == "family":
            return v[0]
    return lem["k"].split("/")[0]
topics = {}
for lem in list(lemmas.values()) + materials:
    for p, v in lem["t"].items():
        if v[1] == "i":
            continue
        parts = p.split("/")
        for depth in range(2, len(parts) + 1):
            key = "/".join(parts[:depth])
            topics.setdefault(key, {}).setdefault(family_of(lem), set()).add(lem["id"])
topics = {k: {f: sorted(v, key=str) for f, v in fams.items()} for k, fams in topics.items()
          if sum(len(v) for v in fams.values()) >= 3}

# --- places -----------------------------------------------------------------
places = []
if inbox.get("places"):
    places_raw["mindat_saved"] = inbox["places"]
if os.path.exists(f"{RD}/landuse.json"):
    places_raw["orchards"] = json.load(open(f"{RD}/landuse.json"))
if os.path.exists(f"{RD}/ih.json"):
    places_raw["ih"] = json.load(open(f"{RD}/ih.json"))
for key in ("ih", "mindat_saved", "grscicoll", "gardens", "pbdb", "mrds", "wdplaces", "orchards", "meteorites"):
    for pl in places_raw.get(key, []):
        if pl.get("lat") is None:
            continue
        pl = dict(pl, lat=round(pl["lat"], 5), lng=round(pl["lng"], 5))
        places.append({k: v for k, v in pl.items() if v not in (None, [], "")})
json.dump(places, open(f"{OUT}/places.json", "w"), separators=(",", ":"), ensure_ascii=False)
json.dump(topics, open(f"{OUT}/topics.json", "w"), separators=(",", ":"), ensure_ascii=False)
print(len(places), "places;", len(topics), "compiled topic lists")

# --- write -----------------------------------------------------------------
# Keep only ancestors actually used, as {id: [name, rank, common]}.
used = {a for l in lemmas.values() for a in l["a"]}
parent = {}
for l in lemmas.values():
    for i in range(1, len(l["a"])):
        parent[l["a"][i]] = l["a"][i - 1]
# Each ancestor stores its parent, so entries need only their immediate parent ("p");
# the app rebuilds full ancestry on load. Saves about a quarter of entries.json.
taxa_out = {k: v[:3] + [parent.get(int(k), 0)] for k, v in anc.items() if int(k) in used}
entries = list(lemmas.values()) + materials
for e in entries:
    if e.get("a"):
        e["p"] = e["a"][-1]
    e.pop("a", None)
    if not e["notes"]: del e["notes"]
    if not e["cmp"]: del e["cmp"]
    if not e["t"]: del e["t"]
srcs = {s["id"]: s for s in cur["sources"]}
for b in lib:
    srcs.setdefault(b["id"], {"id": b["id"], "title": b["title"], "author": b["author"], "tier": b["tier"] or 5})
srcs["moerman1998"] = {"id": "moerman1998", "title": "Native American Ethnobotany", "author": "Moerman DE", "year": 1998, "tier": 2,
    "note": "Timber Press. 44,691 recorded uses of 4,029 plants by 291 societies, compiled from 206 sources."}
for k, t in [("usgs-mrds", "USGS Mineral Resources Data System"), ("pbdb", "Paleobiology Database"),
             ("gbif-grscicoll", "GBIF Registry of Scientific Collections"), ("njdep-lulc", "NJ DEP Land Use/Land Cover, 1995–2015")]:
    srcs[k] = {"id": k, "title": t, "tier": 2}
srcs["naeb-saved"] = {"id": "naeb-saved", "title": "Native American Ethnobotany Database (BRIT), pages saved by the editor", "tier": 2}
srcs["wplists"] = {"id": "wplists", "title": "Wikipedia list articles (English)", "url": "https://en.wikipedia.org/wiki/Category:Lists_of_plants", "tier": 3,
    "note": "Each tag names the list it came from; the exact revisions used are in data/wplists.json."}
srcs["globi"] = {"id": "globi", "title": "Global Biotic Interactions (GloBI)", "url": "https://www.globalbioticinteractions.org/", "tier": 2,
    "note": "Poelen JH, Simons JD, Mungall CJ. 2014. Global Biotic Interactions: an open infrastructure to share and analyze species-interaction datasets. Ecological Informatics 24:148-159."}
srcs["core"] = {"id": "core", "title": "CORE: open-access research papers", "url": "https://core.ac.uk/", "tier": 2}
srcs["dpla"] = {"id": "dpla", "title": "Digital Public Library of America", "url": "https://dp.la/", "tier": 3}
srcs["lotus"] = {"id": "lotus", "title": "LOTUS natural products dataset (frozen, union Wikidata, 2026-04-13)", "url": "https://doi.org/10.5281/zenodo.19360665", "tier": 2,
    "note": "Rutz A et al. 2022. The LOTUS initiative for open knowledge management in natural products research. eLife 11:e70780. Each compound–organism record cites a published paper."}
srcs["usda-sr28"] = {"id": "usda-sr28", "title": "USDA National Nutrient Database for Standard Reference, Release 28 (SR Legacy)", "url": "https://fdc.nal.usda.gov/", "tier": 1}
srcs["wd"] = {"id": "wd", "title": "Wikidata (machine-harvested)", "url": "https://www.wikidata.org", "tier": 4}
json.dump(entries, open(f"{OUT}/entries.json", "w"), separators=(",", ":"), ensure_ascii=False)
json.dump({"by_id": chem_out, "compounds": comp_idx}, open(f"{OUT}/chem.json", "w"), separators=(",", ":"), ensure_ascii=False)
json.dump(taxa_out, open(f"{OUT}/taxa.json", "w"), separators=(",", ":"), ensure_ascii=False)
json.dump({"sources": srcs, "rules": rules, "lookalikes": lookalikes, "patterns": patterns,
           "groups": cur["group_claims"], "propagation": cur["propagation"],
           "facets": (lambda f: (f["labels"].update(CHEM_LABELS), f)[1])(json.load(open("schema/facets.json"))), "library": lib, "bibliography": [dict(b, bhl=bhl_match(b))
                            for b in json.load(open(f"{D}/sources_bibliography.json"))],
           "registry": json.load(open(f"{D}/registry.json")),
           "forms": json.load(open("schema/forms.json")),
           "methods": json.load(open(f"{D}/methods_sources.json")),
           "objects": json.load(open(f"{D}/objects_si.json")) if os.path.exists(f"{D}/objects_si.json") else {},
           "objects_dpla": json.load(open(f"{D}/objects_dpla.json")) if os.path.exists(f"{D}/objects_dpla.json") else {},
           "native_land": json.load(open(f"{RD}/nativeland.json")) if os.path.exists(f"{RD}/nativeland.json") else None,
           "regions": json.load(open(f"{D}/regions.json")),
           "region": {k: v for k, v in REG.items() if k != "dir"}},
          open(f"{OUT}/meta.json", "w"), separators=(",", ":"), ensure_ascii=False)
tagged = sum(1 for e in entries if e.get("t"))
print(len(entries), "entries;", tagged, "tagged;", len(patterns), "patterns;", len(rules), "rules")


# --- agent-facing state file ------------------------------------------------
def write_state():
    import datetime, shutil
    os.makedirs("docs/agents", exist_ok=True)
    shutil.copy("schema/facets.json", "docs/agents/facets.json")
    shutil.copy("schema/forms.json", "docs/agents/forms.json")
    def size(p):
        return f"{os.path.getsize(p) / 1e6:.1f} MB" if os.path.exists(p) else "missing"
    tagged = [e for e in entries if e.get("t")]
    how = Counter(v[1] for e in tagged for v in e["t"].values())
    kinds = Counter(e["k"].split("/")[0] for e in entries)
    ptypes = Counter(p["type"] for p in places)
    cited = sum(1 for e in tagged for v in e["t"].values() if len(v) > 2)
    lines = [
        "# Ethno build state", "",
        "Rewritten by `pipeline/compile.py` on every build. Do not edit by hand.", "",
        f"- Built: {datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%d %H:%M')} UTC",
        f"- Region: {REG['name']} ({REG['id']})",
        f"- Entries: {len(entries):,} ({len(tagged):,} with tags)",
        f"- Tags: {sum(how.values()):,} (direct {how.get('d', 0):,}, Wikidata {how.get('w', 0):,}, inherited {how.get('i', 0):,}); {cited:,} carry a page reference",
        f"- Entries with Moerman records: {sum(1 for e in entries if e.get('mo')):,}",
        f"- Places: {len(places):,}", f"- Topic lists: {len(topics):,}", f"- Patterns awaiting review: {len(patterns):,}",
        f"- Rules: {len(rules)}", f"- Sources in registry: {len(json.load(open(f'{D}/registry.json')))}", "",
        "## Entries by kind", "", "| Kind | Count |", "|---|---|"] + [f"| {k} | {n:,} |" for k, n in kinds.most_common()] + [
        "", "## Places by type", "", "| Type | Count |", "|---|---|"] + [f"| {k} | {n:,} |" for k, n in ptypes.most_common()] + [
        "", "## Site data files", "", "| File | Size |", "|---|---|"] + [
        f"| {OUT}/{f} | {size(OUT + '/' + f)} |" for f in sorted(os.listdir(OUT))] + [""]
    open(f"docs/agents/STATE-{REG['id']}.md", "w").write("\n".join(lines))
    idx = ["# Ethno build state", "", "One file per region, rewritten by `pipeline/compile.py` on every build.", ""]
    for r in _region.all_regions():
        f = f"docs/agents/STATE-{r['id']}.md"
        if os.path.exists(f):
            first = [l for l in open(f) if l.startswith("- Built:")]
            idx.append(f"- [{r['name']}](STATE-{r['id']}.md) {first[0][2:].strip() if first else ''}")
    open("docs/agents/STATE.md", "w").write("\n".join(idx) + "\n")
write_state()
print("wrote docs/agents/STATE.md")

# Region list for the app's picker (only regions that have been built).
built = [dict({k: v for k, v in r.items() if k != "active"}) for r in _region.all_regions() if os.path.exists(f"docs/data/{r['id']}/entries.json")]
json.dump(built, open("docs/data/regions.json", "w"), indent=1)
