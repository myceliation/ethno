# Ethno: design

## Purpose

Ethno is an open index of everything in a region that people can gather, use, learn from or need to avoid, whether it is alive or not. For each thing it records:

- what it is
- what it has been used for
- where and when it can be found
- who used it, and who documented it
- how certain the record is
- what the risks are
- whether and how it may be taken.

The aim is a single, searchable whole built from many partial lists. Each source covers only one slice: a field guide covers edible plants, a herbarium covers specimens, a mineral database covers localities, an ethnography covers one people. Ethno classifies the entries in each list, finds what they have in common, and merges them into one structure. That structure can be filtered by any combination of the dimensions below.

## The core abstraction

Every fact in Ethno is a statement of this form:

> A **thing** has a **relation** to a **value**, at a **place** and **time**, among **people**, according to a **source**, with a level of **risk**, under an **access rule**.

Example: *Apocynum cannabinum* (thing) was used for cordage (relation and value) in the eastern woodlands (place) historically (time) by the Cherokee, Chippewa and Meskwaki (people), according to Moerman 1998, p. 78 (source, tier 2). It is poisonous if eaten (risk). It is a native plant with no collecting restriction on private land with permission (access).

Each part of the statement is one dimension of the database.

## Dimensions

### 1. Thing (the lemma)

One entry per kind of thing.

| Kind | Examples | Main identifier |
|---|---|---|
| Organisms, all kingdoms | plants, fungi, lichens, algae, insects, fish, birds, mammals | iNaturalist taxon ID, GBIF key |
| Cultivated and feral forms | landraces, heirloom fruit, escaped garden plants, feral livestock | taxon plus cultivar name |
| Minerals | willemite, franklinite, prehnite | Mindat ID, Wikidata ID |
| Rocks and lithic materials | argillite, chert, jasper, basalt | geologic unit (Macrostrat) |
| Fossils | shark teeth, belemnites, amber | Paleobiology Database taxon and collection |
| Earth materials | clay, ochre, bog iron, marl, salt, peat | USGS commodity code |
| Compounds | psilocybin, amatoxins, safrole | Wikidata or PubChem ID; linked to the organisms that contain them |

### 2. Use

What the thing is used for or known for: food, drink, recorded medicine, psychoactive and ritual use, materials (wood, fiber, bark, resin, dye, soap, fire, hide and bone, stone, clay, ore, gem), tools, crafts, fodder, ecological roles, collecting and science, myth and naming, and propagation (seed, cuttings, spawn). The full controlled list is in `schema/facets.json`.

### 2a. Made things (forms)

The kinds of objects people make from natural materials, worldwide: hunting and war gear (bows, arrows, spear-throwers, harpoons, shields, armor), fishing gear (weirs, traps, nets, hooks), textiles and sewing (needles, awls, thread, baskets, mats, clothing), containers and cooking tools, shelter and transport (house frames, canoes, snowshoes), fire and light, music (drums, rattles, flutes), adornment (headdresses, beads, masks), games, ritual objects, hide work and butchery, and cultivation tools. Each form links to the species recorded for it, to sources that describe how it was made and used (first-hand accounts, museum studies, experiments and modern instructions, each with its period), and to museum objects that prove its use by a culture at a date. The list is in `schema/forms.py`.

### 3. Part, process and effort

Which part is used, how it is processed (leaching, boiling, retting, knapping), how it is preserved, how large and clumped the resource is, and how much effort it takes (return rate in kilocalories per hour, where the literature gives one).

### 4. Place

| Place type | Examples | Why it matters |
|---|---|---|
| Wild habitat and ecotype | Pine Barrens bogs, Watchung basalt ridges | where the thing grows or occurs |
| Curated places | botanical gardens, arboreta, college campuses, monastery grounds, historic estates | documented plantings, often with public inventories |
| Legacy and abandoned places | abandoned gardens, old homesteads and orchards, cemeteries, mill and furnace sites | persistent plantings and escaped cultivars; links to the Decay Atlas |
| Collections | herbaria, fungaria, entomology and geology museums, seed banks | archived specimens that show where and when a thing was found |
| Geological sites | mines, prospects, quarries, type localities, fossil localities, gravel bars | where minerals, rocks and fossils can be found |
| Exchange points | seed libraries, seed swaps, restoration nurseries | where propagules can be obtained legally |

### 5. Time

Month of the year (phenology from observation counts), historical presence (dates of specimens, first and last records), geologic age (for rocks and fossils) and cultural period (for recorded uses).

### 6. People

The peoples and cultures with recorded uses (for New Jersey, especially the Lenape), the people who documented them, and the communities that keep the knowledge now (foraging educators, seed networks, mineral clubs).

### 7. Evidence

| Evidence type | Source examples | Strength |
|---|---|---|
| Specimen | herbarium, fungarium and museum records (via GBIF) | strong for presence at a time and place |
| Observation | iNaturalist research-grade records | strong for presence; varies by group |
| Inventory | garden and arboretum collection lists, checklists | strong for curated presence |
| Literature | peer-reviewed papers, scholarly books (tier 1), compiled references (tier 2), field guides (tier 3) | depends on tier |
| Ethnographic record | Moerman, primary ethnographies | strong for historical use, not for safety |
| Oral and video | interviews, instructional videos | lead only |
| Machine-harvested | Wikidata statements | lead only |

Every claim also records how it was reached: **direct** (stated for this species), **inherited** (stated for a group the species belongs to) or **pattern** (many members of the group share it; awaiting review).

### 8. Risk

Toxicity (acute, cumulative, raw-only), deadly lookalikes, parasites and pathogens, contaminants taken up from soil or water, allergens, and physical hazards (mine shafts, cliffs, tides).

### 9. Access

Who owns the land and what its rules allow, collecting permits, protected and threatened status, invasive-species rules (do not spread), licenses (shellfish, game, fish), archaeological law (artifacts stay where they are), and cultural sensitivity.

### 10. Relations between things

Lookalike, substitute (same use), host or substrate (a fungus on a tree), contains (an organism contains a compound; a rock contains a mineral), occurs in (a fossil in a formation), and transfer rules (generalizations from one thing or place to another, with their exceptions).

## Method

1. **Harvest** each list into its own file, keeping the source.
2. **Classify** each entry into the dimensions above using the controlled vocabulary.
3. **Find patterns**: groups (genera, families, formations, place types) where many members share a tag.
4. **Compile** each thing into one lemma, carrying every claim with its source, page and strength.
5. **Link** lemmas to places, times, people and each other.
6. **Review**: editors confirm patterns, add citations and record exceptions as rules.
7. **Publish** as static files that work offline, with nothing running on a server.

## Scale

The design is not tied to New Jersey. A region is an iNaturalist place, a bounding box and the matching names used by GBIF and Wikidata (`data/regions.json`). The goal is one data pack per region, built by the same pipeline, so the whole world can be covered piece by piece while each download stays small enough for a phone.

## Mapping to files

| Dimension | Stored in |
|---|---|
| Thing | `lemma` table; `docs/data/entries.json` |
| Use, part, process, risk | `claim` table; `t` field of each entry |
| Place | `place` table; `docs/data/places.json` |
| Time | `phenology` table; specimen years loaded live from GBIF |
| People | Moerman records (`mo` field); `people` field of claims |
| Evidence | `source` table with tier; strength flag on each claim |
| Access | `status` table; `hazard/legal-restriction` and `hazard/collecting-restriction` tags |
| Relations | `relation`, `transfer_rule` and `rule_exception` tables |
| Free-form notes | `docs/wiki/` pages, editable on GitHub |
