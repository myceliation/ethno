# Ethno blueprint (for AI agents and developers)

This file explains how Ethno is built, so an agent or developer can reuse its structure, its data, or parts of its pipeline in a larger project. It is not linked from the site's menus. Current counts, file sizes and the build date are in `STATE.md` in this folder, which the build rewrites every time it runs.

Editors: when you change the pipeline, the schema or the site, update the matching section here in the same commit. `STATE.md` updates itself.

## 1. What Ethno is

An open, offline-first index of everything in a region that people can gather, use, learn from or need to avoid: organisms of all kingdoms, minerals, rocks, fossils and earth materials. Each fact is stored as a statement:

> thing → relation → value, at a place and time, among people, according to a source (with tier and page), with a risk level, under an access rule.

The full design is in `/DESIGN.md` (also at `wiki/design.md` on the site). Regions built so far: New Jersey (iNaturalist place 51) and Pennsylvania (place 42). The design grows to the whole world one region pack at a time.

## 2. Architecture

- **No server.** Python scripts harvest and compile data into static JSON; a static site (GitHub Pages, `docs/`) reads it. Live calls from the browser go only to public APIs (iNaturalist, GBIF, OpenStreetMap Overpass).
- **Offline.** A service worker caches the app and data. `tools/build_offline.py` inlines everything into one HTML file that works from `file://`. The release workflow wraps that file as an Android APK, a macOS DMG, a Windows ZIP and a Linux tarball.
- **Builds run on the editor's PC** through `tools/ethno_workbench.py`, a Tk GUI with one button per step and a status light for each. A monthly GitHub Action reruns the open-data harvesters.

```
harvest_*.py ──► data/regions/<id>/*.json ──► compile.py <id> ──► docs/data/<id>/*.json ──► docs/ (static site)
     ▲                ▲                                   │
 polite.py      curated_nj.json                   build_offline.py ──► dist/ (+ release.yml: apk, dmg, sums, attestations)
 (robots.txt,   moerman_uses.json
  rate limit)   inbox_parsed.json (pages the editor saved)
```

## 3. Repository map

| Path | Role |
|---|---|
| `schema/facets.json` | Controlled vocabulary. Every tag is a path in it, such as `use/material/wood/bow` or `hazard/deadly`. A path implies all its parents. |
| `schema/forms.py` → `forms.json` | 68 made-object forms (bow, weir, net, needle, drum, armor…) with a detection regex and usual materials. Tags become `use/form/<group>/<id>`. |
| `schema/schema.sql` | Planned SQLite schema for the worldwide build and the app. The JSON files follow the same model. |
| `pipeline/region.py` | Reads `data/regions.json`. Every harvester takes its region from the `ETHNO_REGION` environment variable; `compile.py` takes it as its first argument. |
| `pipeline/harvest_inat.py` | Every species with verifiable observations in a place (species_counts, 500 per page, 1 req/s). |
| `pipeline/harvest_wikidata.py` | Joins on Wikidata P3151 (iNat taxon ID); pulls P789 edibility, P366 use, and compounds via reverse P703 (mostly LOTUS data). With `ETHNO_WD_REUSE=1` it copies answers for taxa another region already asked about and queries only the rest (use when adding a neighbouring region; leave unset for the monthly refresh). |
| `pipeline/harvest_ancestors.py` | Names and ranks of every ancestor taxon, for subtree browsing. Resumable. |
| `pipeline/parse_moerman.py` | Turns the text of Moerman, *Native American Ethnobotany* (1998), into use counts per species, category and subcategory, with peoples and printed pages. Stores facts only, never text. Scan unit + 3 = printed page (units 30–611 are the catalog). |
| `pipeline/resolve_synonyms.py` | Maps old names to current ones through the GBIF species-match API. |
| `pipeline/harvest_places.py` | USGS MRDS mines (WFS), Paleobiology Database collections, GBIF GRSciColl collections, Wikidata gardens and estates (bounding-box SPARQL), Wikidata minerals with a type locality in the region. |
| `pipeline/harvest_ih.py` | Index Herbariorum herbaria. |
| `pipeline/harvest_places.py` (section `wdplaces`) | Wikidata places in the region's bounding box: springs, caves, battles, archaeological sites, mounds, shipwrecks, meteorites, ghost towns, Superfund sites, cemeteries, mills and furnaces, quarries, public land, and National Register listings (P649). |
| `pipeline/harvest_landuse_nj.py` | NJ only. NJ DEP land use change layers: orchard (2200) or farmland (2100, 2140, 2300, 2400) that became old field, brush or forest, plus 2015 "former agricultural wetland" (2150). Centroids with acres and years. Class codes are numbers in these services. |
| `pipeline/harvest_phenology.py` | Month-of-year observation counts for a region's most-observed tagged species (field `ph`). The site fetches the rest live. |
| `pipeline/harvest_lotus.py` | Chemistry from LOTUS (Zenodo 10.5281/zenodo.19360665, CC0): compounds per species with pathway, superclass and class (NPClassifier) and the DOI of each study. Common compound names come from PubChem by InChIKey. Writes `data/lotus.json`; compile adds `chem/<pathway>` tags and `docs/data/<id>/chem.json`. |
| `pipeline/harvest_nutrition.py` | Nutrients per 100 g from USDA SR28 (public domain), matched by the scientific name SR28 gives each food; a few hand matches; genus-level foods (for example acorns, `Quercus spp.`) are marked as genus-level. Writes `data/nutrition.json`. |
| `pipeline/harvest_wplists.py` | Tags from English Wikipedia list articles (poisonous plants, deadly mushrooms, edible seeds, herbalism, psychoactive plants, woods and others; 26 lists). Takes only listed items (first link in each bullet or table row, before "See also"), resolves them to Wikidata items, and records each list's revision. Tier 3; genus articles count only on warning lists. Wikipedia refuses heavy anonymous traffic from shared cloud addresses, so run it from a home PC if refused. |
| `pipeline/harvest_globi.py` | Species interactions from GloBI (eats, eaten by, parasite of, pollinates, host of...). Drops "interacts with" and "co-occurs with". Detail goes to chem.json as `ix`; entries get `hi` (count). |
| `pipeline/harvest_core.py` | Open-access papers per species from CORE (needs CORE_KEY). Detail to chem.json as `pp`; entries get `hp`. CORE is slow (several seconds a query) and rejects long OR queries. |
| `pipeline/harvest_nativeland.py` | Indigenous territories, languages and treaties over a region from Native Land Digital (needs NATIVE_LAND_KEY): names, links and share of sample points only. Shown by the wiki directive `{{territories}}`. |
| `pipeline/harvest_objects_dpla.py` | DPLA records of physical objects for each form (needs DPLA_KEY). Shown on form pages with the Smithsonian sample. |
| `tools/check_no_keys.py` | Blocks a publish if any key value from the key files appears in a file git would upload. Run by push_to_github.bat. |
| `pipeline/harvest_gbif_download.py` | GBIF bulk occurrence download for the region (needs a GBIF account; citable DOI). |
| `pipeline/harvest_firsthand.py` | Short quotes per species from public-domain works on the Internet Archive (Kalm, Heckewelder, Zeisberger, Densmore, Mason, Rau). Filters out index lines, tables and sentences without a use word. Field `fh`. |
| `pipeline/harvest_bhl.py` | Biodiversity Heritage Library links for bibliography works (needs a free key). |
| `pipeline/harvest_mindat.py` | Mindat localities (needs a free key; written but not yet run). |
| `pipeline/harvest_objects_si.py` | Smithsonian anthropology objects per form (needs a free api.data.gov key). |
| `pipeline/fetch_pages.py`, `import_saved_pages.py` | Save web pages to `data/inbox/` and parse them. Parsers for Mindat locality and mineral pages, Native American Ethnobotany Database pages, and a generic parser that records which species a page names. |
| `pipeline/polite.py` | Shared fetcher: honest User-Agent, robots.txt and Content-Signal checks, one request per second per host. `ETHNO_IGNORE_ROBOTS=1` is the editor's own switch. |
| `pipeline/compile.py` | Merges everything into `docs/data/` and writes `docs/agents/STATE.md`. Kinds come from iNaturalist's iconic taxon, then `KIND_BY_ANCESTOR` refines `animal` and `other` from the ancestry (sharks and rays are fish; crustacean, myriapod, springtail, annelid, cnidarian, echinoderm; slime-mold, virus, bacterium, protist). Re-runs itself in Python UTF-8 mode, so it works on Windows without `PYTHONUTF8`. |
| `data/curated_nj.json` | Hand-curated layer: sources, species rows with page citations, group claims, materials, rules with exceptions, propagation sources. |
| `data/regs_nj.json` | Legal-harvest layer for New Jersey: animals the 2026 hunting, trapping and fishing digests let people take (136 taxa, 14 regulation pages, tier 2). Each row quotes the regulation in a note. Tags: `use/food/protein` only where the rule names consumption or a game/food fish or shellfish; `use/material/hide-bone-sinew/fur` for furbearer trapping seasons; `use/material/bait` for listed baitfish. Bullfrog food use cites FAO's cultured-species sheet. Species list extracted by DeepSeek, quotes checked against the saved page text; compile.py appends it to the curated rows. |
| `data/registry.json` | Every source used or planned, with access type and status. |
| `data/methods_sources.json` | Sources that describe how forms were made and used, with evidence type and period. |
| `data/regions.json` | Region definitions (iNat place, bounding box, GBIF and Wikidata names). |
| `docs/` | The site: `index.html`, `app.js` (browse, entries, lists, wiki, gallery, sources), `explore.js` (map), `relief.js` (Imhof-style hillshade drawn in the browser from Terrarium elevation tiles), `themes.js`, `style.css`, `wiki/*.md`, `data/regions.json`, `data/<region>/*.json`. |
| `tools/ethno_workbench.py` | GUI that runs every step and publishes. |
| `tools/build_offline.py` | Builds `dist/` and `SHA256SUMS`. |
| `.github/workflows/` | `refresh.yml` (monthly data rebuild), `release.yml` (all downloads, checksums, build attestations, optional PGP). |
| `android/` | Minimal WebView app that loads the single-file build. |

## 4. Data formats (site files)

**`docs/data/entries.json`** is an array of lemmas. Short keys keep the file small:

| Key | Meaning |
|---|---|
| `id` | iNat taxon ID (number), or a string such as `min:willemite`, `earth:bog-iron`, `fossil:big-brook` |
| `n`, `c` | scientific or material name; common name |
| `k` | kind, a `subject` path from facets (`plant`, `fungus`, `animal/insect`, `mineral`…) |
| `p` | iNat ID of the immediate parent taxon. The app rebuilds full ancestry (`a`, root first) from `taxa.json` on load. |
| `o`, `e`, `th` | observations in the region; `native` or `introduced`; threatened flag |
| `t` | tags: `{ "use/food/fruit": [sourceId, how, page?] }`. `how` is `d` direct, `w` Wikidata, `i` inherited from a group claim. |
| `mo` | Moerman summary: `u` category → subcategory → record count (category `Kw` holds keyword classes such as `form:fishing/weir`), `e` category → eastern peoples named, `p` printed pages, `n` records, `as` the old name if renamed |
| `q`, `md` | Wikidata QID; Mindat mineral ID |
| `cmp`, `nc` | notable compounds; total compounds on Wikidata |
| `ph` | observations by month, January first (seasonality) |
| `hc` | number of compounds reported (detail in chem.json) |
| `hn` | nutrients measured: 1 species-level, 2 genus-level |
| `fh` | early accounts: `[work, quote, link]` from public-domain texts |
| `notes`, `st`, `where`, `web` | notes `[text, source, how]`; status `[range, behavior, source]`; location text for materials; saved web pages naming the entry |

**`taxa.json`**: `{ancestorId: [name, rank, common, parentId]}`; parent pointers form the whole tree. **`places.json`**: points with `id, type, name, lat, lng, url, source` plus type-specific fields (`formation, age, ma, n_taxa, commodities, status, minerals, specimens, city`). **`topics.json`**: `{tagPath: {family: [entryIds]}}`, one list per tag held by at least three entries. **`meta.json`**: sources (with tiers), rules, lookalikes, patterns, group claims, facets, forms, methods, museum objects, registry, bibliography, library index, regions.

## 4a. Size and speed techniques in use

- Gzip on the wire: GitHub Pages compresses JSON, so `entries.json` travels at about a quarter of its size. Short keys and short tag paths still matter for memory and parse time on phones.
- Parent pointers instead of full ancestry in every entry: about 25 percent smaller after compression.
- Place coordinates rounded to 5 decimal places (about 1 m).
- The offline single file stores all data gzip-compressed and base64-encoded, and unpacks it with the browser's DecompressionStream on first use (7.6 MB down to 2.0 MB). Needs a browser from 2023 or later.
- Canvas rendering for map points; observation density comes as image tiles from iNaturalist instead of individual points.
- Planned for the worldwide build: columnar, dictionary-encoded tables in SQLite or Parquet; delta-encoded sorted IDs; HTTP range requests (read only the pages of the database you need); PMTiles vector basemaps.

## 4d. Keys

API keys never go in the site, in browser code, in the repository or in any published file. Keyed APIs run only in local scripts or in the GitHub Action, which gets keys from repository secrets (push_to_github.bat copies them there with `gh secret set`); only the resulting data is published. Keys live on the editor's PC: `tools/keys.json` (git-ignored) and the shared file `Documents\Claude\api-keys.json`, which other tools and agents on that PC may read. Never commit keys or copy them into `docs/`. Harvesters read keys from environment variables of the same names (SI_KEY, BHL_KEY, MINDAT_KEY, CORE_KEY, NATIVE_LAND_KEY, DPLA_KEY, EUROPEANA_KEY, TROVE_KEY, PROTECTED_PLANET_TOKEN, GBIF_USER, GBIF_PASSWORD, GBIF_EMAIL); the workbench sets them.

## 4c. Writing standards

User-facing text follows the GOV.UK content design guide and the U.S. Federal Plain Language Guidelines: put the point first, use short sentences and everyday words, write in sentence case, use active voice, and start button and link text with a verb. Tag names shown to users come from `labels` in `schema/facets.json`; never show raw tag paths.

## 4b. Visual design

Map base layers: Streets (OSM), Streets and relief, Relief only (Imhof-style, `relief.js`), Topographic (OpenTopoMap), and Night glow: contour lines from Terrarium elevation drawn as warm light on near-black with two blurred copies for the bleed, after Evan Applegate's backlit maps, with Esri's dark canvas streets thresholded and tinted amber above them. The Lamplight style uses Night glow by default.


Early-web base: serif text, system fonts only (no web-font downloads), one column, generous spacing. Selectable styles in `docs/themes/styles/`: Unigrid (after Vignelli's National Park Service system), Topographic (USGS quadrangle palette), Night (red light, for dark adaptation) and Lamplight (warm backlit glow). Seasonal and ecotype themes, nine hidden themes and a final theme are in `themes.js` and `docs/themes/hyphae/`.

## 5. Rules the build follows

- Every claim keeps its source, tier (1 peer-reviewed … 5 editor draft) and page where known. Book citations were checked against the passage before they were added.
- Inherited and Wikidata tags are leads. The site labels them and leaves inherited tags out of filters by default.
- No doses, preparations or recipes for medicinal, psychoactive or poisonous uses. Classes are recorded; instructions are not.
- No exact locations for rare or protected species, or for unlisted archaeological sites. iNat's obscured coordinates are shown as obscured.
- Facts only from copyrighted books; no text. Third-party data keep their licenses (see `/LICENSE`). Ethno's own code and compiled data are under the Viral Public License (VPL).
- Harvesters respect robots.txt and rate limits unless the editor switches that off for a run.

## 6. Reusing Ethno

- **Data only:** take `docs/data/*.json`. The formats are above; `facets.json` and `forms.json` give the vocabulary.
- **Another region:** add an entry to `data/regions.json`, then run the harvesters with that region's iNat place ID and bounding box. (Making every harvester read `regions.json` directly is the next refactor; today `harvest_inat.py` takes the place ID as an argument and `harvest_places.py` has the bounding box near the top.)
- **The pattern finder:** `compile.py` section 4 counts how often a tag is shared within each genus, family, tribe or order and reports groups at 40 percent or more with at least three members. It works for any tagged taxonomy.
- **The workbench:** `STEPS` in `tools/ethno_workbench.py` is a plain list of (label, script and arguments, output file, minimum records, key needed). Copy the GUI and replace the list.

## 7. Known limits and next work

1. Add more regions (New York, Delaware, Maryland, then all US states); add county-level land use for other states from the national land cover data (NLCD).
2. Worldwide core as one SQLite database plus PMTiles basemaps, read over HTTP range requests, hosted on GitHub Releases or IPFS (GitHub Pages limits: 1 GB per site, 100 MB per file).
3. Cross the abandoned-orchard candidates with VAP records and historical aerial photos to grade confidence.
4. More complete place layers from primary sources: EPA Superfund (the Wikidata list is partial), PAD-US public land, NJ shellfish water classes, NPS battlefield boundaries.
5. Page-level extraction of methods from public-domain first-hand sources (BHL, Internet Archive, HathiTrust).
6. OCR for scanned books (Tesseract is on the editor's PC).
7. Worldwide ethnobotany beyond Moerman (PROTA, PROSEA, Dr. Duke's databases, regional works).
