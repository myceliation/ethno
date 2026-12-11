/* Entry-page photos, description, live panels and the "On this page" list.
   Everything here is fetched in the visitor's browser from free APIs that need no key
   (iNaturalist, Wikidata, Wikipedia, Wikimedia Commons, OpenAlex, GBIF).
   If a call fails, the part says so in one sentence and the rest of the page is unaffected.
   Loaded after app.js; wraps entryPage. */
"use strict";

const MEDIA_TAXA = new Map();   // iNat taxon id -> Promise of the taxon record (shared by all parts)
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
async function jget(url) {
  const r = await fetch(url);
  if (!r.ok) throw new Error("HTTP " + r.status);
  return r.json();
}
function plainText(html) {
  return (new DOMParser().parseFromString(String(html || ""), "text/html").body.textContent || "").replace(/\s+/g, " ").trim();
}
function inatTaxon(id) {
  if (!MEDIA_TAXA.has(id)) {
    const p = jget(`https://api.inaturalist.org/v1/taxa/${id}`).then((d) => (d.results || [])[0] || null);
    p.catch(() => MEDIA_TAXA.delete(id));
    MEDIA_TAXA.set(id, p);
  }
  return MEDIA_TAXA.get(id);
}
const wdClaims = (q, prop) => jget(`https://www.wikidata.org/w/api.php?action=wbgetclaims&entity=${encodeURIComponent(q)}&property=${prop}&format=json&origin=*`)
  .then((d) => ((d.claims || {})[prop] || []).map((c) => c.mainsnak && c.mainsnak.datavalue && c.mainsnak.datavalue.value).filter(Boolean));
const EXT = (target, text) => `<a href="${esc(target)}" target="_blank" rel="noopener">${esc(text)}</a>`;
function mfig(href, src, alt, caption) {
  return `<figure class="mfig"><a href="${esc(href)}" target="_blank" rel="noopener"><img src="${esc(src)}" alt="${esc(alt)}" loading="lazy"></a>${caption ? `<figcaption class="small">${esc(caption)}</figcaption>` : ""}</figure>`;
}

// Curated materials (clay, bog iron, some minerals) carry no Wikidata id. Find one by exact name match so they get a photo and a description too.
const QFOUND = new Map();
async function resolveQ(x) {
  if (x.q || typeof x.id === "number") return x.q || null;
  if (!QFOUND.has(x.id)) {
    QFOUND.set(x.id, jget(`https://www.wikidata.org/w/api.php?action=wbsearchentities&search=${encodeURIComponent(x.n)}&language=en&type=item&limit=5&format=json&origin=*`)
      .then((d) => ((d.search || []).find((h) => String(h.label || "").toLowerCase() === x.n.toLowerCase() && !/disambiguation|family name|given name/i.test(h.description || "")) || {}).id || null)
      .catch(() => null));
  }
  return QFOUND.get(x.id);
}

/* ---------- photo strip and About paragraph ---------- */
async function mediaPhotos(x, host) {
  try {
    let html = "";
    const q = await resolveQ(x);
    if (typeof x.id === "number") {
      const t = await inatTaxon(x.id);
      const all = ((t && t.taxon_photos) || []).map((p) => p.photo).filter((p) => p && p.medium_url);
      let use = all.filter((p) => p.license_code).slice(0, 8);
      if (!use.length && t && t.default_photo && t.default_photo.medium_url) use = [t.default_photo];
      html = use.map((p) => mfig(p.id ? `https://www.inaturalist.org/photos/${p.id}` : `https://www.inaturalist.org/taxa/${x.id}`, p.medium_url, `${x.c || x.n} (${x.n})`, p.attribution || "")).join("");
    } else if (q) {
      const files = (await wdClaims(q, "P18")).filter((f) => typeof f === "string").slice(0, 4);
      html = files.map((f) => mfig(`https://commons.wikimedia.org/wiki/File:${encodeURIComponent(f.replace(/ /g, "_"))}`,
        `https://commons.wikimedia.org/wiki/Special:FilePath/${encodeURIComponent(f)}?width=480`, `${x.c || x.n}`, "Wikimedia Commons (author and licence on the file page)")).join("");
    }
    host.innerHTML = html || "";
    if (!html && (typeof x.id === "number" || q)) host.innerHTML = `<p class="small">No photo found.</p>`;
  } catch (e) { host.innerHTML = `<p class="small">Could not load photos. You may be offline.</p>`; }
}
async function mediaAbout(x, host) {
  try {
    let text = "", url = "";
    if (typeof x.id === "number") {
      const t = await inatTaxon(x.id);
      if (t && t.wikipedia_summary) { text = plainText(t.wikipedia_summary); url = t.wikipedia_url || ""; }
    }
    const q = text ? null : await resolveQ(x);
    if (!text && q) {
      const d = await jget(`https://www.wikidata.org/w/api.php?action=wbgetentities&ids=${encodeURIComponent(q)}&props=sitelinks&sitefilter=enwiki&format=json&origin=*`);
      const sl = (((d.entities || {})[q] || {}).sitelinks || {}).enwiki;
      if (sl && sl.title) {
        const s = await jget(`https://en.wikipedia.org/api/rest_v1/page/summary/${encodeURIComponent(sl.title.replace(/ /g, "_"))}`);
        text = plainText(s.extract); url = (s.content_urls && s.content_urls.desktop && s.content_urls.desktop.page) || `https://en.wikipedia.org/wiki/${encodeURIComponent(sl.title.replace(/ /g, "_"))}`;
      }
    }
    if (text) host.innerHTML = `<p>${esc(text)}</p><p class="small">${url ? EXT(url, "Read more on Wikipedia") + " · " : ""}Text from Wikipedia, CC BY-SA</p>`;
  } catch (e) { /* show nothing */ }
}

/* ---------- collapsible panels ---------- */
function mediaPanel(title, loader) {
  const d = document.createElement("details");
  d.className = "panel";
  d.innerHTML = `<summary>${esc(title)}</summary><div class="pbody"></div>`;
  const body = d.querySelector(".pbody");
  let done = false;
  d.addEventListener("toggle", () => {
    if (!d.open || done) return;
    done = true;
    body.innerHTML = `<p class="small">Loading…</p>`;
    loader(body).catch(() => { body.innerHTML = `<p class="small">Could not load this. You may be offline.</p>`; });
  });
  return d;
}

// a. Life stages, sex and signs. Throttled to one request a second, as iNaturalist asks.
const TERM_WANTED = /life stage|^sex$|flowers and fruits|plant phenology|evidence of presence/i;
async function panelStages(x, body) {
  let terms;
  try {
    terms = (await jget(`https://api.inaturalist.org/v1/controlled_terms/for_taxon?taxon_id=${x.id}`)).results || [];
    if (!terms.length) {
      // for_taxon returned nothing (seen in testing for every taxon). Work out the same answer from the full term list and the taxon's ancestors.
      const [all, t] = await Promise.all([jget("https://api.inaturalist.org/v1/controlled_terms"), inatTaxon(x.id)]);
      const anc = new Set([...(t && t.ancestor_ids) || [], x.id]);
      const ok = (o) => (!o.taxon_ids || o.taxon_ids.some((i) => anc.has(i))) && !(o.excepted_taxon_ids || []).some((i) => anc.has(i));
      terms = (all.results || []).filter(ok).map((tm) => ({ ...tm, values: (tm.values || []).filter(ok) }));
    }
  } catch (e) { body.innerHTML = `<p class="small">Could not load photos. You may be offline.</p>`; return; }
  const jobs = [];
  for (const t of terms.filter((t) => TERM_WANTED.test(t.label || ""))) for (const v of t.values || []) jobs.push([t, v]);
  const todo = jobs.slice(0, 14);
  if (!todo.length) { body.innerHTML = `<p class="small">iNaturalist has no annotation terms for this group.</p>`; return; }
  body.innerHTML = `<p class="small" data-status>Loading, one request per second…</p><div data-rows></div>
    <p class="small">Photos are research-grade iNaturalist observations with open licences, most-voted first. Labels come from iNaturalist annotations.</p>`;
  const rows = body.querySelector("[data-rows]"), status = body.querySelector("[data-status]");
  let shown = 0, failed = 0;
  for (let i = 0; i < todo.length; i++) {
    if (!body.isConnected) return;
    await sleep(1000);
    const [t, v] = todo[i];
    status.textContent = `Loading ${i + 1} of ${todo.length}…`;
    try {
      const d = await jget(`https://api.inaturalist.org/v1/observations?taxon_id=${x.id}&term_id=${t.id}&term_value_id=${v.id}&photos=true&quality_grade=research&photo_licensed=true&per_page=3&order_by=votes`);
      const figs = (d.results || []).filter((o) => o.photos && o.photos[0]).slice(0, 3).map((o) => {
        const p = o.photos[0];
        return mfig(o.uri || `https://www.inaturalist.org/observations/${o.id}`, (p.url || "").replace("square", "small"), `${x.c || x.n}: ${t.label}, ${v.label}`, p.attribution || "");
      });
      if (figs.length) { rows.insertAdjacentHTML("beforeend", `<h4>${esc(t.label)}: ${esc(v.label)}</h4><div class="mrow">${figs.join("")}</div>`); shown++; }
    } catch (e) { failed++; }
  }
  status.textContent = shown ? "" : failed ? "Could not load photos. You may be offline." : "No annotated photos found for this species.";
}

// b. Art, plates and old illustrations from Wikimedia Commons.
const ART_RE = /illustration|plate|drawing|painting|engraving|lithograph|art|stamp|coat of arms|herbarium|skeleton|anatomy|diagram/i;
async function panelArt(x, body) {
  const bhl = typeof x.id === "number" ? `<li>${EXT("https://www.biodiversitylibrary.org/name/" + encodeURIComponent(x.n.split(" ").slice(0, 2).join("_")), "Search old books about it in the Biodiversity Heritage Library")}</li>` : "";
  let cat = null;
  const q = await resolveQ(x);
  if (q) {
    try { cat = (await wdClaims(q, "P373")).find((c) => typeof c === "string") || null; }
    catch (e) { body.innerHTML = `<p class="small">Could not load images. You may be offline.</p>${bhl ? `<ul>${bhl}</ul>` : ""}`; return; }
  }
  let out = "";
  if (cat) {
    let pages = [];
    try {
      const d = await jget(`https://commons.wikimedia.org/w/api.php?action=query&generator=categorymembers&gcmtitle=${encodeURIComponent("Category:" + cat)}&gcmtype=file&gcmlimit=40&prop=imageinfo&iiprop=url|extmetadata&iiurlwidth=320&format=json&origin=*`);
      pages = Object.values((d.query || {}).pages || {}).filter((p) => p.imageinfo && p.imageinfo[0] && p.imageinfo[0].thumburl);
    } catch (e) { body.innerHTML = `<p class="small">Could not load images. You may be offline.</p>`; return; }
    const meta = (p, k) => plainText((((p.imageinfo[0].extmetadata || {})[k]) || {}).value);
    const score = (p) => ART_RE.test(p.title + " " + meta(p, "Categories") + " " + meta(p, "ObjectName")) ? 0 : 1;
    pages.sort((a, b) => score(a) - score(b));
    const figs = pages.slice(0, 24).map((p) => {
      const i = p.imageinfo[0];
      const cap = [meta(p, "Artist"), (meta(p, "DateTimeOriginal").match(/\d{4}(-\d\d-\d\d)?/) || [""])[0], meta(p, "LicenseShortName")].filter(Boolean).join(" · ");
      return mfig(i.descriptionurl, i.thumburl, p.title.replace(/^File:/, "").replace(/\.\w+$/, ""), cap);
    });
    out = figs.length ? `<div class="mrow">${figs.join("")}</div><p class="small">Images from Wikimedia Commons. Each file page gives the full author and licence.</p>` : `<p class="small">The Commons category has no images.</p>`;
  } else out = `<p class="small">${q ? "No Wikimedia Commons category is linked to this entry." : "This entry has no Wikidata record, so no Commons images were looked up."}</p>`;
  const catLink = cat ? `<li>${EXT("https://commons.wikimedia.org/wiki/Category:" + encodeURIComponent(cat.replace(/ /g, "_")), "Wikimedia Commons category: " + cat)}</li>` : "";
  body.innerHTML = out + ((catLink || bhl) ? `<ul>${catLink}${bhl}</ul>` : "");
}

// c. Research papers from OpenAlex (no key, no email sent).
async function papersList(name, extra) {
  // Match the name in the title or abstract only; a full-text match returns papers that merely mention it.
  const u = `https://api.openalex.org/works?filter=title_and_abstract.search:${encodeURIComponent('"' + name + '"')}${extra ? "&search=" + encodeURIComponent(extra) : ""}&per-page=10&sort=cited_by_count:desc&select=id,title,publication_year,primary_location,open_access,doi,cited_by_count`;
  let d;
  try { d = await jget(u); } catch (e) { await sleep(4000); d = await jget(u); }
  return (d.results || []).filter((w) => w.title).map((w) => {
    const j = w.primary_location && w.primary_location.source && w.primary_location.source.display_name;
    return `<li>${EXT(w.doi || w.id, plainText(w.title))}${w.publication_year ? ` (${w.publication_year})` : ""}${j ? `, <i>${esc(j)}</i>` : ""}${w.open_access && w.open_access.is_oa ? (w.open_access.oa_url ? ` · ${EXT(w.open_access.oa_url, "free copy (PDF or page)")}` : ` <span class="small">free to read</span>`) : ""}</li>`;
  }).join("");
}
async function panelPapers(x, body) {
  const [a, b] = await Promise.allSettled([papersList(x.n), papersList(x.n, "ethnobotany OR traditional OR medicinal OR edible OR food")]);
  if (a.status === "rejected" && b.status === "rejected") { body.innerHTML = `<p class="small">Could not load papers. You may be offline.</p>`; return; }
  const A = a.value || "", B = b.value || "";
  const busy = `<p class="small">OpenAlex is busy and refused this search. Close and reopen this panel in a minute, or ${EXT(`https://openalex.org/works?search=${encodeURIComponent(x.n)}`, "search OpenAlex yourself")}.</p>`;
  body.innerHTML = (a.status === "rejected" ? `<h4>Most cited</h4>` + busy : A ? `<h4>Most cited</h4><ol>${A}</ol>` : `<p class="small">No papers found with this name.</p>`) +
    (b.status === "rejected" ? `<h4>On uses</h4>` + busy : B ? `<h4>On uses</h4><ol>${B}</ol>` : "") +
    `<p class="small">Search results from OpenAlex, matched on the scientific name in the title or abstract. Check that each paper is about this species.</p>`;
}

// e. Books, recipes, groups and study material. Open Library and iNaturalist are fetched live;
//    the rest are search links into named sites (no key needed, nothing is sent but the name).
async function panelBooks(x, body) {
  const n = x.n, c = x.c || x.n, N = encodeURIComponent(n), C = encodeURIComponent(c);
  const tags = Object.keys(x.t || {}).join(" ");
  const [ol, pr] = await Promise.allSettled([
    jget(`https://openlibrary.org/search.json?q=${encodeURIComponent('"' + n + '"' + (c !== n ? ' OR "' + c + '"' : ""))}&limit=10&fields=key,title,author_name,first_publish_year,ebook_access,ia,isbn`),
    jget(`https://api.inaturalist.org/v1/projects?q=${N}&per_page=6`)]);
  const books = ol.status === "fulfilled" ? (ol.value.docs || []) : [];
  const read = (b) => b.ebook_access === "public" ? EXT(`https://archive.org/details/${b.ia[0]}`, "read free") :
    b.ebook_access === "borrowable" ? EXT(`https://openlibrary.org${b.key}`, "borrow free") : "";
  const buy = (b) => b.isbn && b.isbn.length ? `${EXT(`https://bookshop.org/search?keywords=${b.isbn[0]}`, "buy new")} · ${EXT(`https://www.abebooks.com/servlet/SearchResults?isbn=${b.isbn[0]}`, "buy used")} · ${EXT(`https://search.worldcat.org/search?q=bn:${b.isbn[0]}`, "find in a library")}` : "";
  let h = `<h4>Books</h4>` + (books.length ? `<ol>${books.map((b) => `<li>${EXT(`https://openlibrary.org${b.key}`, b.title)}${b.author_name ? `, ${esc(b.author_name.slice(0, 2).join(", "))}` : ""}${b.first_publish_year ? ` (${b.first_publish_year})` : ""}<br><span class="small">${[read(b), buy(b)].filter(Boolean).join(" · ")}</span></li>`).join("")}</ol>` : `<p class="small">No books found on Open Library with this name.</p>`);
  h += `<p class="small">More: ${EXT(`https://archive.org/search?query=${N}&sin=TXT`, "full text of old books (Internet Archive)")} · ${EXT(`https://www.biodiversitylibrary.org/search?searchTerm=${N}`, "Biodiversity Heritage Library")} · ${EXT(`https://www.gutenberg.org/ebooks/search/?query=${C}`, "Project Gutenberg")} · ${EXT(`https://search.worldcat.org/search?q=${N}`, "all library copies (WorldCat)")}</p>`;
  if (/food|edible|culinary|beverage|protein|sap-syrup|spice/.test(tags) || /mushroom|fungus/.test(x.k)) {
    h += `<h4>Recipes</h4><p>${[[`https://foragerchef.com/?s=${C}`, "Forager Chef"], [`https://honest-food.net/?s=${C}`, "Hunter Angler Gardener Cook"], [`https://www.eattheweeds.com/?s=${C}`, "Eat the Weeds"], [`https://en.wikibooks.org/w/index.php?search=${C}+Cookbook`, "Wikibooks Cookbook"], [`https://www.allrecipes.com/search?q=${C}`, "Allrecipes"]].map(([u, l]) => EXT(u, l)).join(" · ")}</p><p class="small">Identify with certainty before you eat anything wild. These sites are not checked by Ethno.</p>`;
  }
  const projects = pr.status === "fulfilled" ? (pr.value.results || []) : [];
  h += `<h4>Groups and projects</h4>` + (projects.length ? `<ul>${projects.map((p) => `<li>${EXT(`https://www.inaturalist.org/projects/${p.slug}`, p.title)} <span class="small">(iNaturalist project)</span></li>`).join("")}</ul>` : "");
  const clubs = [];
  if (/fung|mushroom|lichen/.test(x.k)) clubs.push([`https://namyco.org/clubs/`, "Mushroom clubs (North American Mycological Association)"]);
  if (/plant|tree|shrub|herb|fern|moss/.test(x.k)) clubs.push([`https://www.fna.org/`, "Flora of North America"], [`https://www.nativeplanttrust.org/`, "Native Plant Trust (New England)"]);
  if (/bird/.test(x.k)) clubs.push([`https://www.allaboutbirds.org/guide/${encodeURIComponent((x.c || "").replace(/ /g, "_"))}`, "All About Birds (Cornell Lab)"]);
  if (/insect|spider|myriapod|crustacean/.test(x.k)) clubs.push([`https://bugguide.net/index.php?q=search&keys=${N}`, "BugGuide"]);
  clubs.push([`https://www.reddit.com/search/?q=${C}`, "Reddit discussions"]);
  h += `<p class="small">${clubs.map(([u, l]) => EXT(u, l)).join(" · ")}</p>`;
  body.innerHTML = h;
}

// f. Gardens and collections that grow it: GBIF records of living specimens (botanical-garden accessions).
async function panelGardens(x, body) {
  const m = await jget(`https://api.gbif.org/v1/species/match?name=${encodeURIComponent(x.n)}`);
  if (!m.usageKey) { body.innerHTML = `<p class="small">GBIF does not know this name.</p>`; return; }
  const q = `taxonKey=${m.usageKey}&basisOfRecord=LIVING_SPECIMEN&limit=0&facet=datasetKey&datasetKey.facetLimit=12`;
  const all = await jget(`https://api.gbif.org/v1/occurrence/search?${q}`);
  const fac = (d) => ((d.facets || [])[0] || { counts: [] }).counts;
  const rows = fac(all);
  if (!rows.length) { body.innerHTML = `<p class="small">No garden or living collection has published a record of this species to GBIF.</p>`; return; }
  const ds = await Promise.all(rows.map((r) => jget(`https://api.gbif.org/v1/dataset/${r.name}`).catch(() => ({ title: r.name }))));
  body.innerHTML = `<p>${all.count.toLocaleString()} living-collection records from these gardens and collections:</p>
    <ul>${rows.map((r, i) => `<li>${EXT(`https://www.gbif.org/occurrence/search?taxon_key=${m.usageKey}&basis_of_record=LIVING_SPECIMEN&dataset_key=${r.name}`, ds[i].title || r.name)} (${r.count})${ds[i].homepage ? ` · ${EXT(ds[i].homepage, "garden's own site")}` : ""}</li>`).join("")}</ul>
    <p class="small">From GBIF records of living specimens, mostly botanical-garden and arboretum accession lists. Only gardens that publish their lists to GBIF appear. Also try ${EXT(`https://plantsearch.bgci.org/`, "BGCI PlantSearch")}.</p>`;
}

// g. dose.wiki (Josie Kins and contributors): harm-reduction articles on this species, its genus,
//    or a psychoactive compound recorded in it. Index built by pipeline/harvest_dosewiki.py; links only.
let DOSEWIKI = null;
async function doseWikiLinks(x) {
  DOSEWIKI = DOSEWIKI || jget("data/dosewiki.json").catch(() => null);
  const D = await DOSEWIKI; if (!D) return [];
  const L = new Map(), add = (slug, why) => { if (!L.has(slug)) L.set(slug, why); };
  for (const s of D.sp[x.n] || []) add(s, "about this species");
  for (const s of D.g[String(x.n).split(" ")[0]] || []) add(s, `about other species in the genus ${String(x.n).split(" ")[0]}, not necessarily this one`);
  if (typeof x.id === "number") {
    const C = await chem().catch(() => null), named = C && C.by_id && C.by_id[x.id] && C.by_id[x.id].ch && C.by_id[x.id].ch.named;
    for (const n of named || []) { const s = D.c[String(n).toLowerCase()]; if (s) add(s, `on ${n}, a compound recorded in it (LOTUS)`); }
  }
  return [...L].map(([s, why]) => `<li>${EXT(`https://dose.wiki/${s}`, `dose.wiki: ${D.t[s] || s}`)} <span class="small">(${esc(why)})</span></li>`);
}

// d. Names in other languages and status (GBIF and iNaturalist).
const IUCN = { EX: "extinct", EW: "extinct in the wild", CR: "critically endangered", EN: "endangered", VU: "vulnerable", NT: "near threatened", LC: "least concern", DD: "data deficient", NE: "not evaluated" };
async function panelNames(x, body) {
  const m = await jget(`https://api.gbif.org/v1/species/match?name=${encodeURIComponent(x.n)}`);
  const key = m && m.usageKey;
  const [vn, red, taxon] = await Promise.allSettled([
    key ? jget(`https://api.gbif.org/v1/species/${key}/vernacularNames?limit=200`) : Promise.reject(),
    key ? jget(`https://api.gbif.org/v1/species/${key}/iucnRedListCategory`) : Promise.reject(),
    inatTaxon(x.id)]);
  let html = "";
  if (vn.status === "fulfilled") {
    const by = {};
    for (const r of vn.value.results || []) {
      const lang = (r.language || "und").toLowerCase().replace(/^en$/, "eng"), nm = (r.vernacularName || "").trim();
      if (!nm) continue;
      const l = (by[lang] = by[lang] || []);
      if (l.length < 3 && !l.some((z) => z.toLowerCase() === nm.toLowerCase())) l.push(nm);
    }
    const langName = (c) => { if (c === "und") return "Language not given"; try { return new Intl.DisplayNames(["en"], { type: "language" }).of(c) || c; } catch (e) { return c; } };
    const codes = Object.keys(by).sort((a, b) => (a === "eng" ? -1 : b === "eng" ? 1 : a === "und" ? 1 : b === "und" ? -1 : a < b ? -1 : 1));
    html += codes.length ? `<table>${codes.map((c) => `<tr><th>${esc(langName(c))}</th><td>${by[c].map(esc).join(", ")}</td></tr>`).join("")}</table>` : `<p class="small">GBIF lists no common names for this species.</p>`;
  } else html += `<p class="small">${key ? "Could not load names. You may be offline." : "GBIF does not recognise this name."}</p>`;
  const stat = [];
  if (red.status === "fulfilled" && red.value) {
    const c = red.value.code || red.value.category || "";
    const word = IUCN[String(c).toUpperCase()] || String(c).toLowerCase().replace(/_/g, " ");
    if (word) stat.push(`IUCN Red List (world): ${esc(word)}`);
  }
  if (taxon.status === "fulfilled" && taxon.value) {
    const st = REGION && REGION.state ? String(REGION.state).toLowerCase() : "";
    for (const c of taxon.value.conservation_statuses || []) {
      const pl = c.place || {}, pn = String(pl.display_name || pl.name || "").toLowerCase();
      if (pl.id === PLACE || /united states/.test(pn) || (st && pn.includes(st)))
        stat.push(`${esc(c.place ? c.place.name || c.place.display_name : "")}: ${esc(c.status_name || c.status || "")}${c.authority ? ` (${esc(c.authority)})` : ""}`);
    }
  }
  html += stat.length ? `<h4>Status</h4><ul>${stat.map((s) => `<li>${s}</li>`).join("")}</ul>` : `<p class="small">No conservation status found for the United States or ${esc(REGION ? REGION.name : "this region")}.</p>`;
  body.innerHTML = html + `<p class="small">Names and status from GBIF and iNaturalist.</p>`;
}

/* ---------- "On this page" jump list ---------- */
function jumpTargets(root) {
  const out = [];
  for (const el of root.querySelectorAll("h3, details.panel, [data-jump]")) {
    const text = el.dataset.jump || (el.tagName === "DETAILS" ? el.querySelector("summary").textContent : el.textContent);
    out.push([text.trim(), el]);
  }
  return out;
}
let jumpObserver = null;
function setupJump(root, nav) {
  let sig = "";
  const refresh = () => {
    const items = jumpTargets(root);
    const s = items.map((i) => i[0]).join("|");
    if (s === sig) return;
    sig = s;
    nav.innerHTML = "";
    if (items.length < 2) return;
    nav.append("On this page: ");
    items.forEach(([text, el], i) => {
      const a = document.createElement("a");
      a.href = "#"; a.textContent = text;
      a.onclick = (ev) => { ev.preventDefault(); if (el.tagName === "DETAILS") el.open = true; el.scrollIntoView({ behavior: "smooth", block: "start" }); };
      nav.append(a, i < items.length - 1 ? " · " : "");
    });
  };
  if (jumpObserver) jumpObserver.disconnect();
  let timer = 0;
  jumpObserver = new MutationObserver(() => { clearTimeout(timer); timer = setTimeout(refresh, 80); });
  jumpObserver.observe(root, { childList: true, subtree: true });
  refresh();
}

/* ---------- hook into the entry page ---------- */
{
  const _prev = entryPage;
  entryPage = function (id) {
    _prev(id);
    const x = S.byId.get(id); if (!x) return;
    const root = $("#v-entry");
    const small = root.querySelector("h2 + p.small") || root.querySelector("h2");
    if (!small) return;
    const photos = document.createElement("div"); photos.className = "mstrip";
    const about = document.createElement("div"); about.className = "mabout";
    const nav = document.createElement("p"); nav.className = "small jump";
    small.after(photos, about, nav);
    // Mark the tag table so the jump list can name it.
    const first = root.querySelector(":scope > table");
    if (first && /^(use|part|processing|hazard)$/.test((first.querySelector("th") || {}).textContent || "")) first.dataset.jump = "Uses and tags";
    const num = typeof x.id === "number";
    // Panels go after the key (and so before the Moerman section).
    const panels = [];
    if (num) panels.push(mediaPanel("Life stages, sex and signs", (b) => panelStages(x, b)));
    panels.push(mediaPanel("Art, plates and old illustrations", (b) => panelArt(x, b)));
    panels.push(mediaPanel("Research papers", (b) => panelPapers(x, b)));
    if (num) panels.push(mediaPanel("Names in other languages and status", (b) => panelNames(x, b)));
    panels.push(mediaPanel("Books, recipes and groups", (b) => panelBooks(x, b)));
    if (num && /plant|tree|shrub|herb|fern|vine|grass|sedge|moss|fung/.test(x.k || "")) panels.push(mediaPanel("Gardens and collections that grow it", (b) => panelGardens(x, b)));
    const anchor = root.querySelector(":scope > details.key");
    if (anchor) anchor.after(...panels); else nav.after(...panels);
    setupJump(root, nav);
    mediaPhotos(x, photos); mediaAbout(x, about);
    doseWikiLinks(x).then((li) => {
      if (!li.length) return;
      const ul = (root.querySelector('a[href*="globalbioticinteractions.org/?sourceTaxon"]') || {}).parentElement?.parentElement;
      if (ul) ul.insertAdjacentHTML("beforeend", li.join("") + `<li class="small">dose.wiki is a harm-reduction wiki by Josie Kins and contributors. Ethno shows no doses.</li>`);
    });
  };
}
