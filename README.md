# Ethno

Ethno is a free, offline web app and open database of plants, fungi, animals, minerals, rocks and fossils in a region. For each one it shows what people have used it for, where and when it is found, who recorded the use, how reliable the record is, and what can harm you. Regions so far: New Jersey and Pennsylvania. See DESIGN.md for the full design.

## Structure

| Folder | Contents |
|---|---|
| `schema/` | `facets.json`, the controlled vocabulary; `schema.sql`, the planned SQLite schema for the Android app |
| `pipeline/` | Harvesters for iNaturalist, Wikidata and ancestor taxa; `compile.py`, which merges everything |
| `data/` | Harvested data and the hand-curated layer (`curated_nj.json`) |
| `docs/` | The static web app, served by GitHub Pages at `/ethno` |
| `docs/wiki/` | Wiki pages in Markdown; edit on GitHub |

## How entries are built

1. **Harvest.** Every species with verifiable iNaturalist observations in the region becomes an entry (a *lemma*). Minerals, rocks, fossils and earth materials are added from the curated layer.
2. **Tag.** Wikidata statements (uses, edibility, compounds found in the taxon) are translated into facet tags. These are tier 4: leads, not facts.
3. **Curate.** Species rows add direct tags with a source. Group claims (for example, "oak acorns need leaching") apply to every member of the group as *inherited* tags until a species row confirms or overrides them.
4. **Find patterns.** `compile.py` lists groups in which many members share a tag. An editor reviews these and turns good ones into group claims.
5. **Rules.** Generalizations people make ("cooking makes mushrooms safe") are stored with a verdict and documented exceptions.

## Source tiers

1. Peer-reviewed article or scholarly press book
2. Compiled scholarly database or reference work
3. Practitioner field guide
4. Machine-harvested open data
5. Editor draft; citation needed

## Rebuilding the data

```sh
sh pipeline/run_all.sh
```

Mindat data needs a free API key: set `MINDAT_KEY` and run `pipeline/harvest_mindat.py`. In GitHub, add it as a repository secret with the same name.

A GitHub Action (`.github/workflows/refresh.yml`) runs this monthly.

## Licenses

Code: choose a license before publishing. Wikidata content is CC0. iNaturalist observations carry their own licenses and are loaded live, not copied.

## Themes

The default theme is Leaf. Seasonal themes change with the month, and each season can be combined with an ecotype pattern. Nine more themes are hidden in `docs/themes/hyphae/` and unlock as readers find them; finding all nine opens a final theme. Theme choices and finds are stored in the reader's browser only.

## Offline downloads and verification

`tools/build_offline.py` builds a single HTML file with the whole app and data, plus Windows and Linux packages and `SHA256SUMS`. The **Release** workflow (`.github/workflows/release.yml`) builds those on GitHub, adds an Android APK and a macOS DMG, publishes a GitHub release, and attaches a signed build attestation to every file. Check a file with `gh attestation verify FILE --repo myceliation/ethno`. To PGP-sign the checksums as well, add `GPG_PRIVATE_KEY` and `GPG_PASSPHRASE` as repository secrets.

The Android APK is debug-signed, which is enough to install it directly. For a store-ready signed APK, add a release keystore later.

## Ethno Workbench

Double-click `Ethno Workbench.bat` (or run `python tools/ethno_workbench.py`). One window runs every step, shows a status light for each, checks each output, and offers the next step. Free keys: api.data.gov (Smithsonian), Biodiversity Heritage Library, Mindat.
