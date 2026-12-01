# Ethno backlog

Last updated: 30 November 2026. Work still to do, from Guy's requests and Claude's recommendations. Any Claude session working on Ethno should read this file and NEEDED-FROM-GUY.md first, pick from the top of each section, and update both files when done. Rules for all work: plain-language copy (GOV.UK and federal plain-language style), facts only from copyrighted books, no doses or preparations for medicinal, psychoactive or poisonous uses, no exact locations for protected species or unlisted sites, keys never in the site or repo, everything under the Viral Public License.

## 0. Guy's critique (do first)

- [ ] Guy plans a full exploratory critique of the site. Read `CRITIQUE-NOTES.md` (git-ignored, with screenshots in `critique\`), fix or answer every item, and mark each done there. Items marked `!!` come first.

## A. Fixes

- [ ] Theme menu shows "Leaf (default)" when the Mycelium theme (or another hidden theme) is applied.
- [ ] Wikipedia list parser misses lists written as paragraphs or columns ("List of vegetables" gave 0 items; "Medicinal plants of the American West" gave 9). Add a parser for those layouts.
- [ ] Some Wikipedia psychoactive-list tags are misleading (red maple, tall fescue, reed canary grass: trace alkaloids). Show the list name and a note on those entries, or require a second source before showing "Psychoactive".
- [ ] GloBI interaction types still include some raw names (for example "arbuscular mycorrhizal host of"); add plain labels.
- [ ] Check the Android and Mac builds on the first GitHub push.

## B. Recommended next builds (Claude's recommendations, Guy agreed most are good)

1. [ ] **Access and law layer.** Where foraging, rockhounding, fossil collecting and metal detecting are allowed, by land manager: NJ State Parks (N.J.A.C. 7:2), NJ Fish and Wildlife management areas (N.J.A.C. 7:25), PA DCNR state parks and forests, county parks, National Park Service (36 CFR 2.1), US Forest Service, US Fish and Wildlife refuges. Use PAD-US for land manager boundaries. Cite the regulation for every rule.
2. [ ] **"In season near me now."** Phone view using GPS and the month counts (`ph`): what is fruiting, flowering or up this week within a chosen distance.
3. [ ] **Northeast regions.** New York, Delaware, Maryland, Connecticut, Massachusetts, rest of New England. One line each in data/regions.json, then run the workbench per region.
4. [ ] **Offline map backgrounds.** Protomaps PMTiles extract per region so maps work with no signal.
5. [ ] **Lookalike cards.** Each edible beside its dangerous lookalike, with distinguishing features and sources.
6. [ ] **Printable field cards.** One page per species or per list, early-web style, print-ready PDF.
7. [ ] **Corrections form.** GitHub issue template (and a link on each entry) so users and Guy can report errors.
8. [ ] **Shared species core + small region packs** (needed before all-US or global): species facts once, regions hold only occurrence, places and seasons. Consider SQLite (sql.js) or sharded JSON.

## C. More data sources

- [ ] Biodiversity Heritage Library by species: old books that name each species (for the "early accounts" section). NameGetDetail calls are large; page through them.
- [ ] USA National Phenology Network: leaf-out, flowering and fruiting dates.
- [ ] Mindat localities (key works; workbench step exists, not run).
- [ ] Lichen and fungus specimen portals: Consortium of Lichen Herbaria, MyCoPortal; iDigBio.
- [ ] Open Context archaeology (public, coarse locations only).
- [ ] Library of Congress and Chronicling America: historic newspapers (famine foods, foraging, local uses).
- [ ] USGS topoView historical topographic maps as a map layer (old mills, mines, farms, roads).
- [ ] EPA Envirofacts and Superfund boundaries (contamination warnings for foraging).
- [ ] Macrostrat geology layer (rock units for rockhounding and fossils).
- [ ] PubChem bioactivity and Dr. Duke's Phytochemical and Ethnobotanical Databases (public domain).
- [ ] OpenAlex for papers (faster and broader than CORE).
- [ ] Europeana, Trove, Protected Planet harvesters (when keys arrive).
- [ ] Met Museum, Art Institute of Chicago, Cleveland Museum of Art open APIs for made objects.
- [ ] Nutrition for insects and lichens from peer-reviewed compilations (USDA has almost none).
- [ ] Atlas of Living Australia, PROTA (tropical Africa) and regional floras for global stages.

## D. Earlier requests from Guy not yet done

- [ ] Parse facts from the books on Guy's PC: Turner, *Ancient Pathways, Ancestral Knowledge*; Kuhnlein, *Traditional Plant Foods of Canadian Indigenous Peoples*; Deur, *Keeping It Living*; Turner, *The Earth's Blanket*; Kallas, *Edible Wild Plants*; then others he ranks.
- [ ] Calories per hour of foraging (return rates) from peer-reviewed hunter-gatherer studies; show on food entries.
- [ ] Seed-sharing and ecotype seed groups layer and page.
- [ ] Mound and earthwork maps (for example Gregory Little's atlas), public sites only.
- [ ] Metal-detecting layer: where it is legal, known public sites, and the rules.
- [ ] War areas and battlefields beyond Wikidata: NPS American Battlefield Protection Program boundaries.
- [ ] Abandoned orchards and farms outside New Jersey (national land cover change, NLCD).
- [ ] Cross abandoned-orchard candidates with VAP records and historical aerial photos to grade confidence.
- [ ] Making methods with dated first-hand sources (bows, nets, weirs, needles, armor, instruments, butchery), extended beyond the current forms pages.
- [ ] Worldwide expansion in stages (see NEEDED-FROM-GUY.md for region order and hosting decision).
- [ ] Data compression for the global build (dictionary or columnar encoding; measured gains were small at state scale).

## E. Done (for reference)

Regions (NJ, PA) with picker; plain tag labels; GOV.UK-style copy; relief and Night glow maps; Lamplight style; season sparklines; early-accounts quotes; former orchards and farmland (NJ); historic place layers; chemistry (LOTUS + PubChem names) and Chemistry page; USDA nutrients; Wikipedia list tags; GloBI interactions; Native Land territories page; Smithsonian and DPLA object records; CORE papers (partial); workbench with region picker and key fields; monthly refresh with repository secrets; key check before publish; offline builds; agent blueprint.
