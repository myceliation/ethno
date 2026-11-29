"""Forms: the kinds of things people make from natural materials, worldwide.

Each form has a group, a label, a regular expression used to find it in ethnographic
records, and the material classes it usually needs. The build writes schema/forms.json
from this file, and tags become use/form/<group>/<form>.
"""
import json, os

F = [
 # group, id, label, pattern, materials
 ("hunting-war", "bow", "Bow", r"\bbows?\b(?! ?drill)|bow ?staves?", ["wood"]),
 ("hunting-war", "arrow", "Arrow shaft", r"arrow ?shafts?|used (?:to make|for) arrows|arrows? (?:were )?made", ["wood", "stem"]),
 ("hunting-war", "arrow-point", "Arrow or dart point", r"arrow ?(?:points?|heads?)|projectile points?", ["stone", "bone", "wood"]),
 ("hunting-war", "fletching", "Fletching", r"fletch|feathered arrows?", ["feather"]),
 ("hunting-war", "spear-thrower", "Spear-thrower (atlatl)", r"atl?atl|spear[- ]?throwers?|throwing ?sticks?", ["wood"]),
 ("hunting-war", "spear", "Spear or lance", r"\bspears?\b|\blances?\b", ["wood", "stone"]),
 ("hunting-war", "harpoon", "Harpoon", r"harpoons?", ["bone", "antler", "wood"]),
 ("hunting-war", "club", "Club", r"\b(?:war ?)?clubs?\b", ["wood", "stone"]),
 ("hunting-war", "sling-bola", "Sling or bola", r"\bslings?\b|\bbolas?\b", ["fiber", "hide", "stone"]),
 ("hunting-war", "blowgun", "Blowgun and darts", r"blow ?guns?|blow ?pipes?", ["stem", "wood"]),
 ("hunting-war", "shield", "Shield", r"\bshields?\b", ["hide", "wood"]),
 ("hunting-war", "armor", "Armor", r"\barmou?r\b|breast ?plates?|cuirass", ["wood", "hide", "fiber"]),
 ("hunting-war", "helmet", "Helmet", r"\bhelmets?\b", ["wood", "hide"]),
 ("hunting-war", "trap-snare", "Trap or snare", r"\btraps?\b|\bsnares?\b|deadfalls?|pitfalls?", ["wood", "fiber"]),
 ("hunting-war", "bird-lime", "Bird lime or decoy", r"bird ?lime|\bdecoys?\b", ["resin", "wood", "plant"]),
 ("fishing", "weir", "Fish weir", r"\bweirs?\b|fish ?fences?", ["wood", "stone", "stem"]),
 ("fishing", "fish-trap", "Fish trap", r"fish ?traps?|basket ?traps?|eel ?pots?", ["stem", "fiber"]),
 ("fishing", "net", "Net", r"\bnets?\b|seines?|gill ?nets?|dip ?nets?", ["fiber"]),
 ("fishing", "fishhook", "Fishhook or gorge", r"fish ?hooks?|\bgorges?\b", ["bone", "wood", "shell"]),
 ("fishing", "fish-spear", "Fish spear or leister", r"fish ?spears?|leisters?|gigs?\b", ["wood", "bone"]),
 ("fishing", "line-float-sinker", "Line, float or sinker", r"fish(?:ing)? ?lines?|\bfloats?\b|sinkers?|net ?weights?", ["fiber", "wood", "stone"]),
 ("textile", "needle", "Needle", r"\bneedles?\b", ["bone", "plant"]),
 ("textile", "awl", "Awl or punch", r"\bawls?\b|punch", ["bone", "plant"]),
 ("textile", "thread", "Thread or sewing cord", r"\bthreads?\b|sewing (?:material|cord)", ["fiber", "sinew"]),
 ("textile", "spindle-loom", "Spindle or loom", r"spindles?|\blooms?\b|whorls?", ["wood"]),
 ("textile", "mat", "Mat", r"\bmats?\b|matting", ["stem", "leaf"]),
 ("textile", "basket", "Basket", r"baskets?|basketry", ["stem", "bark", "root"]),
 ("textile", "bag", "Bag or pouch", r"\bbags?\b|pouch(?:es)?|sacks?", ["fiber", "hide"]),
 ("textile", "footwear", "Footwear", r"sandals?|moccasins?|shoes?\b", ["fiber", "hide"]),
 ("textile", "clothing", "Clothing", r"cloth(?:ing|es)|skirts?|shirts?|leggings?|aprons?|capes?|robes?", ["fiber", "hide", "bark"]),
 ("textile", "blanket", "Blanket or bedding", r"blankets?|bedding|pillows?|mattress", ["fiber", "plant"]),
 ("container-cooking", "bowl-vessel", "Bowl or vessel", r"\bbowls?\b|vessels?|dishes|containers?|buckets?", ["wood", "bark", "gourd"]),
 ("container-cooking", "spoon-ladle", "Spoon or ladle", r"spoons?|ladles?|dippers?", ["wood", "gourd", "horn"]),
 ("container-cooking", "mortar", "Mortar and pestle", r"mortars?|pestles?", ["wood", "stone"]),
 ("container-cooking", "grinding-stone", "Grinding stone", r"metates?|manos?\b|grinding ?stones?|milling ?stones?", ["stone"]),
 ("container-cooking", "pottery", "Pottery", r"pottery|pots?\b|ceramic|potters?", ["clay", "temper"]),
 ("container-cooking", "drying-smoking", "Drying or smoking rack", r"drying ?racks?|smok(?:e|ing) (?:house|rack|meat|fish)", ["wood"]),
 ("container-cooking", "pit-oven", "Pit oven or roasting pit", r"pit ?ovens?|roasting ?pits?|earth ?ovens?", ["stone", "plant"]),
 ("shelter-transport", "house-frame", "House frame", r"house ?frames?|lodge ?poles?|tipi ?poles?|wigwam|wickiup|longhouse|framework", ["wood"]),
 ("shelter-transport", "roofing", "Roofing or covering", r"roof|thatch|shingles?|house ?cover", ["bark", "stem", "leaf"]),
 ("shelter-transport", "canoe", "Canoe or boat", r"canoes?|boats?|rafts?|kayaks?|dugouts?", ["wood", "bark"]),
 ("shelter-transport", "paddle", "Paddle or oar", r"paddles?|\boars?\b", ["wood"]),
 ("shelter-transport", "snowshoe-sled", "Snowshoe or sled", r"snow ?shoes?|sleds?|toboggans?", ["wood", "hide"]),
 ("shelter-transport", "cradleboard", "Cradleboard", r"cradle(?:board)?s?", ["wood", "fiber"]),
 ("fire-light", "fire-drill", "Fire drill or hearth", r"fire ?drills?|hearth ?boards?|bow ?drills?|fire ?making", ["wood"]),
 ("fire-light", "torch-lamp", "Torch or lamp", r"torch(?:es)?|lamps?|candles?|wicks?", ["resin", "fiber", "fat"]),
 ("music", "drum", "Drum or drumstick", r"\bdrums?\b|drum ?sticks?|drumming", ["wood", "hide"]),
 ("music", "rattle", "Rattle", r"rattles?", ["gourd", "seed", "shell"]),
 ("music", "flute-whistle", "Flute or whistle", r"flutes?|whistles?|flageolets?", ["stem", "wood", "bone"]),
 ("music", "rasp-bullroarer", "Rasp or bullroarer", r"rasps?|bull ?roarers?|scraping sticks?", ["wood"]),
 ("music", "string-instrument", "String instrument", r"musical bows?|fiddles?|string instruments?", ["wood", "fiber"]),
 ("music", "horn-trumpet", "Horn or trumpet", r"trumpets?|\bhorns?\b(?= used| made)", ["horn", "bark"]),
 ("adornment", "headdress", "Headdress or hat", r"headdress(?:es)?|\bhats?\b|headbands?|headgear|crowns?|wreaths?|garlands?|caps?\b", ["fiber", "feather", "plant"]),
 ("adornment", "beads-jewelry", "Beads or jewelry", r"beads?|necklaces?|bracelets?|earrings?|pendants?", ["seed", "shell", "bone", "stone"]),
 ("adornment", "comb", "Comb or hair ornament", r"\bcombs?\b|hair ?(?:ornaments?|brushes?)", ["wood", "bone"]),
 ("adornment", "mask", "Mask", r"\bmasks?\b|false ?faces?", ["wood", "fiber"]),
 ("adornment", "paint-tattoo", "Body paint or tattoo", r"face paint|body paint|tattoo", ["pigment", "soot"]),
 ("games", "game-piece", "Game piece or dice", r"\bdice\b|gaming|game pieces?|counters", ["seed", "bone", "wood"]),
 ("games", "ball-stick", "Ball or game stick", r"\bballs?\b(?= (?:game|play))|lacrosse|hoop and pole|shinny", ["wood", "hide"]),
 ("games", "toy-doll", "Toy or doll", r"\btoys?\b|\bdolls?\b|tops\b|pop ?guns?", ["wood", "plant"]),
 ("ritual-tool", "pipe", "Pipe", r"pipe ?stems?|\bpipes?\b|pipe ?bowls?", ["wood", "stone", "stem"]),
 ("ritual-tool", "prayer-stick", "Prayer stick or offering", r"prayer ?sticks?|offerings?|effig(?:y|ies)|medicine ?bundles?", ["wood", "plant"]),
 ("hide-butchery", "skinning-knife", "Knife or cutting tool", r"\bknives\b|\bknife\b|cutting ?tools?", ["stone", "bone", "wood"]),
 ("hide-butchery", "scraper-flesher", "Scraper or flesher", r"scrapers?|fleshers?|fleshing", ["stone", "bone"]),
 ("hide-butchery", "tanning", "Hide tanning", r"tann(?:ing|ed)|tan hides|hide preparation|dress(?:ing)? (?:hides|skins)", ["bark", "brain", "smoke"]),
 ("hide-butchery", "butchery", "Butchery", r"butcher|carcass|skinn(?:ing|ed)|gutting", ["stone", "bone"]),
 ("cultivation", "digging-stick-hoe", "Digging stick or hoe", r"digging ?sticks?|\bhoes?\b", ["wood", "bone", "shell"]),
 ("cultivation", "storage", "Storage pit or granary", r"storage pits?|cache pits?|granar(?:y|ies)|stored in", ["bark", "plant"]),
]

def write():
    here = os.path.dirname(os.path.abspath(__file__))
    out = [{"group": g, "id": i, "label": l, "pattern": p, "materials": m} for g, i, l, p, m in F]
    json.dump(out, open(os.path.join(here, "forms.json"), "w"), indent=1)
    return out

if __name__ == "__main__":
    print(len(write()), "forms")
