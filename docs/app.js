/* Ethno v0 — client-side app. Data: data/entries.json, data/taxa.json, data/meta.json */
"use strict";
const S = { entries: [], byId: new Map(), taxa: {}, meta: null, filtered: [], shown: 0, group: null,
  mapSet: null, mapSetName: "", map: null, obsLayer: null, pinLayer: null, poly: null, drawPts: [], drawing: false, pinMode: false, pendingPin: null };
let PLACE = 51;          // iNaturalist place of the chosen region (set on load)
let REGION = null;       // the chosen region record from data/regions.json
const RD = () => "data/" + REGION.id + "/";
const $ = (s) => document.querySelector(s);
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

/* ---------- storage (per-device; wrapped because it can throw) ---------- */
const store = {
  get(k, d) { try { const v = localStorage.getItem("ethno:" + k); return v ? JSON.parse(v) : d; } catch (e) { return d; } },
  set(k, v) { try { localStorage.setItem("ethno:" + k, JSON.stringify(v)); } catch (e) { /* storage unavailable */ } },
};
const lists = () => store.get("lists", {});
const flags = () => store.get("flags", {});   // observation id -> {at, note}
const pins = () => store.get("pins", []);     // {lat, lng, label, note, at}

/* ---------- load ---------- */
async function load() {
  const regions = await fetch("data/regions.json").then((r) => r.json());
  const want = store.get("region", regions[0].id);
  REGION = regions.find((r) => r.id === want) || regions[0];
  PLACE = REGION.inat_place_id; S.regions = regions;
  regionPicker();
  const [e, t, m] = await Promise.all(["entries", "taxa", "meta"].map((n) => fetch(`${RD()}${n}.json`).then((r) => r.json())));
  S.entries = e; S.taxa = t; S.meta = m;
  // Rebuild each entry's ancestry from parent pointers (the files store only the parent).
  const chain = new Map();
  const up = (id) => {
    if (chain.has(id)) return chain.get(id);
    const row = t[id]; const a = row && row[3] ? up(row[3]).concat([row[3]]) : [];
    chain.set(id, a); return a;
  };
  for (const x of e) x.a = x.p ? up(x.p).concat([x.p]) : [];
  for (const x of e) S.byId.set(String(x.id), x);
  buildFilters();
  window.addEventListener("hashchange", () => route());
  route();
  $("#build-info").textContent = `${REGION.name}: ${e.length.toLocaleString()} species and materials, ${e.filter((x) => x.t).length.toLocaleString()} with at least one recorded use or hazard.`;
  if ("serviceWorker" in navigator) navigator.serviceWorker.register("sw.js").catch(() => {});
}

/* ---------- region picker ---------- */
function regionPicker() {
  let box = document.getElementById("region-box");
  if (!box) {
    box = document.createElement("p"); box.id = "region-box"; box.className = "small";
    document.querySelector("header").appendChild(box);
  }
  box.innerHTML = `<label>Region <select id="region-sel">${S.regions.map((r) => `<option value="${esc(r.id)}" ${r.id === REGION.id ? "selected" : ""}>${esc(r.name)}</option>`).join("")}</select></label>`;
  box.querySelector("select").onchange = (ev) => { store.set("region", ev.target.value); location.reload(); };
  const sub = document.querySelector("header .sub");
  if (sub) sub.textContent = `Find what grows, lives and lies in the ground in ${REGION.name}, what people have used it for, and what can harm you.`;
  document.title = `Ethno: useful and harmful wild things in ${REGION.name}`;
}

/* ---------- helpers ---------- */
const taxonName = (id) => (S.taxa[id] || ["?", "", null]);
// Plain labels from schema/facets.json ("labels"); falls back to the path's last part.
function label(path) {
  const L = (S.meta && S.meta.facets.labels) || {};
  const parts = path.split("/");
  const own = L[path] || parts[parts.length - 1].replace(/-/g, " ").replace(/^./, (c) => c.toUpperCase());
  if (parts[1] === "form" && parts.length === 4) return own;
  if (parts.length >= 3) { const top = L[parts.slice(0, 2).join("/")]; if (top && top !== own) return `${top}: ${own.charAt(0).toLowerCase() + own.slice(1)}`; }
  return own;
}
const KW_LABEL = { "weapon-arrow": "Arrows", "weapon-bow": "Bows", "weapon-club-spear": "Clubs and spears", "fish-poison": "Fish poison",
  "arrow-poison": "Arrow poison", "predator-poison": "Predator poison", headwear: "Headwear", jewelry: "Jewelry", "regalia-dance": "Dance regalia",
  "body-paint": "Body paint", mourning: "Mourning", divination: "Divination", war: "War", purification: "Purification", "protection-charm": "Charms and protection" };
function kwLabel(k) {
  if (k.startsWith("form:")) { const f = (S.meta.forms || []).find((x) => x.group + "/" + x.id === k.slice(5)); return f ? f.label : k.slice(5); }
  return KW_LABEL[k] || k;
}
const SRC_TIER = (id) => (S.meta.sources[id] || { tier: 5 }).tier;
function tagHtml(path, v) {
  const how = v[1];
  const hz = path.startsWith("hazard/");
  const title = { d: "Curated", w: "Wikidata", i: "Inherited from group" }[how] + ` · tier ${SRC_TIER(v[0])}` + (v[2] ? ` · ${(S.meta.sources[v[0]] || {}).title || v[0]}, ${v[2]}` : "");
  const weak = path.startsWith("use/psychoactive") && v[0] === "wplists";
  const wtitle = weak ? ". Listed on a Wikipedia list only; may refer to trace amounts. Not confirmed by a second source" : "";
  return `<a href="#t/${encodeURIComponent(path)}" class="tag ${hz ? "hz" : ""} ${how === "i" ? "i" : ""} ${weak ? "weak" : ""}" title="${esc(title + wtitle)}. Tap to list everything with this tag.">${esc(label(path))}</a>`;
}
function entryLine(x) {
  const tags = Object.entries(x.t || {}).filter(([p]) => p.startsWith("use/") || p.startsWith("hazard/")).slice(0, 5).map(([p, v]) => tagHtml(p, v)).join("");
  const cls = typeof x.id === "number" ? "sci" : "";
  const nm = x.c ? `${esc(x.c)} (<span class="${cls}">${esc(x.n)}</span>)` : `<span class="${cls}">${esc(x.n)}</span>`;
  return `<a href="#e/${esc(x.id)}">${nm}</a> <span class="small">${esc(x.k)}${x.e ? ", " + x.e : ""}</span>${tags}`;
}

/* ---------- filters ---------- */
function flattenFacets(obj, prefix, out) {
  if (Array.isArray(obj)) { for (const v of obj) out.push(prefix + "/" + v); return out; }
  for (const [k, v] of Object.entries(obj)) { if (k.startsWith("_")) continue; out.push(prefix + "/" + k); flattenFacets(v, prefix + "/" + k, out); }
  return out;
}
function buildFilters() {
  const kinds = [...new Set(S.entries.map((x) => x.k.split("/")[0]))].sort();
  const allKinds = [...new Set(S.entries.map((x) => x.k))].sort();
  $("#f-kind").innerHTML = `<option value="">Any</option>` + allKinds.filter((k) => !kinds.includes(k) || true)
    .map((k) => `<option value="${k}">${k.includes("/") ? "— " : ""}${k.replace(/\//g, " › ")}</option>`).join("");
  const f = S.meta.facets;
  const tags = flattenFacets(f.use, "use", []).concat(f.hazard.map((h) => "hazard/" + h));
  $("#f-tag").innerHTML = `<option value="">Any</option>` + tags.map((t) => `<option value="${t}">${"— ".repeat(t.split("/").length - 2)}${esc(label(t).split(": ").pop())}${t.startsWith("hazard/") ? " (hazard)" : ""}</option>`).join("");
  for (const id of ["#q", "#f-kind", "#f-tag", "#f-est", "#f-ev"]) $(id).addEventListener("input", applyFilters);
  $("#more").onclick = (ev) => { ev.preventDefault(); render(200); };
  $("#group-clear").onclick = (ev) => { ev.preventDefault(); S.group = null; applyFilters(); };
  $("#to-inat").onclick = (ev) => { ev.preventDefault(); showInatLinks(S.filtered); };
  $("#to-map").onclick = (ev) => { ev.preventDefault(); setMapSet(S.filtered, describeFilter()); location.hash = "#map"; };
  $("#to-list").onclick = (ev) => { ev.preventDefault(); saveListUI(S.filtered.map((x) => String(x.id))); };
}
function describeFilter() {
  const parts = [];
  if ($("#q").value) parts.push(`"${$("#q").value}"`);
  if ($("#f-kind").value) parts.push($("#f-kind").value);
  if ($("#f-tag").value) parts.push(label($("#f-tag").value));
  if (S.group) parts.push("in " + taxonName(S.group)[0]);
  return parts.join(", ") || "all entries";
}
function applyFilters() {
  const q = $("#q").value.trim().toLowerCase(), kind = $("#f-kind").value, tg = $("#f-tag").value, est = $("#f-est").value, ev = $("#f-ev").value;
  S.filtered = S.entries.filter((x) => {
    if (q && !(x.n.toLowerCase().includes(q) || (x.c || "").toLowerCase().includes(q))) return false;
    if (kind && !(x.k === kind || x.k.startsWith(kind + "/"))) return false;
    if (S.group && !x.a.includes(S.group)) return false;
    if (est === "lenape") { if (!x.mo || !Object.values(x.mo.e).some((a) => a.includes("Delaware"))) return false; }
    else if (est === "eastern") { if (!x.mo || !Object.keys(x.mo.e).length) return false; }
    else if (est === "escape") { if (!(x.k.startsWith("plant") && x.e === "introduced" && Object.keys(x.t || {}).some((p) => p.startsWith("use/")))) return false; }
    else if (est === "early") { if (!x.fh) return false; }
    else if (est === "chem") { if (!x.hc) return false; }
    else if (est === "nutr") { if (!x.hn) return false; }
    else if (est === "ix") { if (!x.hi) return false; }
    else if (est === "threatened" ? !x.th : est && x.e !== est) return false;
    const t = x.t || {};
    if (tg) {
      const hits = Object.entries(t).filter(([p]) => p === tg || p.startsWith(tg + "/"));
      if (!hits.length) return false;
      if (ev && ev !== "none" && !hits.some(([, v]) => ev.includes(v[1]))) return false;
    } else if (ev === "none") { if (Object.keys(t).length) return false; }
    else if (ev) { if (!Object.values(t).some((v) => ev.includes(v[1]))) return false; }
    return true;
  });
  // Tagged entries first, then by number of observations.
  S.filtered.sort((a, b) => (!!b.t - !!a.t) || ((b.o || 0) - (a.o || 0)));
  $("#group-filter").hidden = !S.group;
  if (S.group) $("#group-name").textContent = `${taxonName(S.group)[1]} ${taxonName(S.group)[0]}`;
  $("#inat-links").innerHTML = "";
  S.shown = 0; $("#results").innerHTML = ""; render(200);
}
function render(n) {
  const slice = S.filtered.slice(S.shown, S.shown + n);
  $("#results").insertAdjacentHTML("beforeend", slice.map((x) => `<li>${entryLine(x)}</li>`).join(""));
  S.shown += slice.length;
  $("#count").textContent = `${S.filtered.length.toLocaleString()} entries match. Showing ${S.shown.toLocaleString()}.`;
  $("#more").hidden = S.shown >= S.filtered.length;
}

/* ---------- iNaturalist links (daisy-chained taxon IDs) ---------- */
function inatUrls(items, extra = "") {
  const ids = items.filter((x) => typeof x.id === "number").map((x) => x.id);
  const out = [];
  for (let i = 0; i < ids.length; i += 150) out.push(`https://www.inaturalist.org/observations?${extra || "place_id=" + PLACE}&verifiable=true&taxon_ids=${ids.slice(i, i + 150).join(",")}`);
  return out;
}
function boundsParam() {
  if (!S.poly) return "";
  const b = S.poly.getBounds();
  return `swlat=${b.getSouth().toFixed(5)}&swlng=${b.getWest().toFixed(5)}&nelat=${b.getNorth().toFixed(5)}&nelng=${b.getEast().toFixed(5)}`;
}
function showInatLinks(items, target = "#inat-links") {
  const urls = inatUrls(items, boundsParam());
  const n = items.filter((x) => typeof x.id === "number").length;
  $(target).innerHTML = urls.length
    ? `<p class="small">${n.toLocaleString()} taxa, split into ${urls.length} search${urls.length > 1 ? "es" : ""} of up to 150 taxa${S.poly ? ", limited to the box around your drawn boundary" : " in New Jersey"}:</p><ol>${urls.map((u, i) => `<li><a href="${u}" target="_blank" rel="noopener">iNaturalist search ${i + 1}</a></li>`).join("")}</ol>`
    : `<p class="small">No living taxa in this set.</p>`;
}

/* ---------- entry page ---------- */
function entryPage(id) {
  const x = S.byId.get(id);
  if (!x) { $("#v-entry").innerHTML = "<p>Entry not found.</p>"; return; }
  const crumbs = x.a.map((a) => { const [n, r] = taxonName(a); return `<a href="#g/${a}" title="${esc(r)}">${esc(n)}</a>`; }).join(" › ");
  const groups = { use: [], part: [], processing: [], hazard: [] };
  for (const [p, v] of Object.entries(x.t || {})) { const f = p.split("/")[0]; (groups[f] = groups[f] || []).push([p, v]); }
  const rows = Object.entries(groups).filter(([, v]) => v.length).map(([f, v]) => `<tr><th>${f}</th><td>${v.map(([p, vv]) => tagHtml(p, vv)).join(" ")}</td></tr>`).join("");
  const bySrc = new Map();
  for (const [p, v] of Object.entries(x.t || {})) { if (!bySrc.has(v[0])) bySrc.set(v[0], []); if (v[2]) bySrc.get(v[0]).push(v[2]); }
  for (const [k, pages] of bySrc) { const c = {}; for (const pg of pages) c[pg] = (c[pg] || 0) + 1; bySrc.set(k, Object.entries(c).map(([pg, n]) => n > 1 ? `${pg} (${n} uses)` : pg)); }
  for (const n of x.notes || []) if (!bySrc.has(n[1])) bySrc.set(n[1], []);
  const srcList = [...bySrc.entries()].map(([s, pg]) => { const so = S.meta.sources[s] || { title: s, tier: 5 }; return `<li>${so.url ? `<a href="${esc(so.url)}" target="_blank" rel="noopener">${esc(so.title)}</a>` : esc(so.title)}${so.author ? ", " + esc(so.author) : ""}${so.year ? " (" + so.year + ")" : ""}. Tier ${so.tier}.${pg.length ? `<br><span class="small">${pg.map(esc).join("; ")}</span>` : ""}</li>`; }).join("");
  const looks = S.meta.lookalikes.filter(([a, b]) => String(a) === id || String(b) === id).map(([a, b]) => S.byId.get(String(String(a) === id ? b : a))).filter(Boolean);
  const rules = S.meta.rules.filter((r) => r.exceptions.some((e) => String(e.id) === id));
  const inList = Object.entries(lists()).filter(([, ids]) => ids.includes(id)).map(([n]) => n);
  const num = typeof x.id === "number";
  $("#v-entry").innerHTML = `
    <p class="crumbs">${crumbs}</p>
    <h2>${x.c ? esc(x.c) + " " : ""}<span class="${typeof x.id === "number" ? "sci" : ""}">${esc(x.n)}</span></h2>
    <p class="small">${esc(x.k)}${x.e ? ` · ${x.e} in ${esc(REGION.name)} (iNaturalist)` : ""}${x.th ? ' · <span class="warn">threatened</span>' : ""}${x.o ? ` · ${x.o.toLocaleString()} observations in ${esc(REGION.name)}` : ""}${x.where ? " · " + esc(x.where) : ""}</p>
    ${x.st ? `<p>Status: range <b>${esc(x.st[0] || "?")}</b>, behavior <b>${esc(x.st[1] || "?")}</b>.</p>` : ""}
    ${rows ? `<table>${rows}</table>` : "<p class='small'>No tags yet.</p>"}
    ${tagKey()}
    ${(x.notes || []).map((n) => { const so = S.meta.sources[n[1]]; const st = so ? (so.url ? `<a href="${esc(so.url)}" target="_blank" rel="noopener">${esc(so.title)}</a>` : esc(so.title)) + `, tier ${so.tier}` : esc(String(n[1] || "unknown source")); return `<blockquote>${esc(n[0])} <span class="small">(${n[2] === "i" ? "inherited from group; " : n[2] === "w" ? "Wikidata; " : ""}${st})</span></blockquote>`; }).join("")}
    ${x.cmp ? `<p>Notable compounds recorded (Wikidata): ${x.cmp.map(esc).join(", ")}${x.nc > x.cmp.length ? `; ${x.nc} compounds recorded in all` : ""}.</p>` : x.nc ? `<p class="small">${x.nc} chemical compounds recorded on Wikidata.</p>` : ""}
    ${x.mo ? `<h3>Recorded Native American uses</h3>
      <p class="small">From Moerman, <i>Native American Ethnobotany</i> (1998)${x.mo.p.length ? ", p. " + x.mo.p.join(", ") : ""}${x.mo.as ? `, listed there as <i>${esc(x.mo.as)}</i>` : ""}. ${x.mo.n} records. Counts are records, not separate peoples.</p>
      <table>${Object.entries(x.mo.u).map(([c, subs]) => `<tr><th>${c === "Kw" ? "Objects and themes" : c === "Drug" ? "Medicine" : esc(c)}</th><td>${Object.entries(subs).sort((a, b) => b[1] - a[1]).map(([k, n]) => `${esc(c === "Kw" ? kwLabel(k) : k)} (${n})`).join(", ")}${x.mo.e[c] ? `<br><span class="small">Eastern peoples: ${x.mo.e[c].map((e) => e === "Delaware" ? "<b>Delaware (Lenape)</b>" : esc(e)).join(", ")}</span>` : ""}</td></tr>`).join("")}</table>
      <p class="small">Medicinal records describe what was done historically. They are not advice.</p>` : ""}
    ${x.fh ? `<h3>In early accounts</h3>${x.fh.map(([l, q, u]) => `<blockquote>“${esc(q)}”<br><span class="small">${esc(l)} · <a href="${esc(u)}" target="_blank" rel="noopener">read it in the book</a></span></blockquote>`).join("")}<p class="small">Quoted from public-domain texts as scanned, including old spellings and scanning errors such as f for long s.</p>` : ""}
    ${x.web ? `<h3>Saved pages that name this</h3><ul>${x.web.map(([t, u]) => `<li>${u ? `<a href="${esc(u)}" target="_blank" rel="noopener">${esc(t)}</a>` : esc(t)}</li>`).join("")}</ul>` : ""}
    ${looks.length ? `<p class="warn">Lookalikes: ${looks.map((l) => `<a href="#e/${l.id}">${esc(l.c || l.n)}</a>`).join(", ")}</p>` : ""}
    ${rules.length ? `<p>Rules that name this entry: ${rules.map((r) => `<a href="#rules">${esc(r.claim)}</a>`).join("; ")}</p>` : ""}
    ${srcList ? `<h3>Sources</h3><ul>${srcList}</ul>` : ""}
    <h3>Links</h3>
    <ul>
      ${num ? `<li><a href="https://www.inaturalist.org/taxa/${x.id}" target="_blank" rel="noopener">iNaturalist taxon page</a></li>
      <li><a href="https://www.inaturalist.org/observations?place_id=${PLACE}&taxon_id=${x.id}" target="_blank" rel="noopener">Observations in ${esc(REGION.name)}</a></li>
      <li><a href="#" id="e-map">Show on map</a></li>` : ""}
      ${x.q ? `<li><a href="https://www.wikidata.org/wiki/${x.q}" target="_blank" rel="noopener">Wikidata ${x.q}</a></li>` : ""}
      <li><a href="https://www.inaturalist.org/observations/upload" target="_blank" rel="noopener">Submit your own observation to iNaturalist</a></li>
      ${moreLinks(x)}
    </ul>
    <p>Lists: ${inList.length ? inList.map(esc).join(", ") : "none"} · <a href="#" id="e-add">Add to a list</a></p>`;
  if (num) $("#e-map").onclick = (ev) => { ev.preventDefault(); setMapSet([x], x.c || x.n); location.hash = "#map"; };
  $("#e-add").onclick = (ev) => { ev.preventDefault(); saveListUI([id], true); };
}

/* ---------- key, scale and outside lookups (critique 4 Dec 2026) ---------- */
function tagKey() {
  const all = [...$("#f-tag").options].map((o) => o.value).filter(Boolean);
  const byTop = {}; for (const t of all) { const top = t.split("/").slice(0, 2).join("/"); (byTop[top] = byTop[top] || []).push(t); }
  const tiers = [...new Set(Object.values(S.meta.sources || {}).map((s) => s.tier))].sort();
  return `<details class="key"><summary>Key: what the tags mean, how sure they are, and every tag</summary>
    <p><span class="tag">Curated</span> solid border: taken from a named book or study.
    <span class="tag i">Inherited</span> dashed: recorded for the genus or family, not this species.
    <span class="tag hz">Hazard</span> red: can harm you.
    <span class="tag weak">Weak</span> dotted: listed on a Wikipedia list only, with no second source. Tap any tag to list every entry that has it.</p>
    <p><b>Source tiers</b> (shown when you hover or long-press a tag): 1 is a primary scholarly source (field study, ethnography, monograph); 2 a reference work; 3 a database such as Wikidata; 4 a general site; 5 not yet rated. Lower is more trustworthy.${tiers.length ? ` This region uses tiers ${tiers.join(", ")}.` : ""}</p>
    <p><b>Every tag</b> (${all.length}):</p>
    ${Object.entries(byTop).map(([top, ts]) => `<details><summary>${esc(label(top))} (${ts.length})</summary><p>${ts.map((t) => `<a class="tag ${t.startsWith("hazard/") ? "hz" : ""}" href="#t/${encodeURIComponent(t)}">${esc(label(t))}</a>`).join(" ")}</p></details>`).join("")}
  </details>`;
}
function moreLinks(x) {
  const n = encodeURIComponent(x.n), c = encodeURIComponent(x.c || x.n), t = Object.keys(x.t || {}).join(" ");
  const L = [[`https://en.wikipedia.org/wiki/Special:Search?search=${n}`, "Wikipedia"],
    [`https://www.globalbioticinteractions.org/?sourceTaxon=${n}`, "Every recorded interaction (GloBI)"],
    [`https://scholar.google.com/scholar?q=%22${n}%22+ethnobotany+OR+traditional+use`, "Studies of its uses (Google Scholar)"],
    [`https://pfaf.org/user/Plant.aspx?LatinName=${n}`, "Plants for a Future (if it is a plant)"]];
  if (/food|edible|culinary/.test(t)) L.push([`https://www.google.com/search?q=${c}+foraging+recipe`, "Recipes"]);
  if (/psycho|ritual|ceremon|smok|halluc|intox|stimul|sedat|narcot/.test(t) || x.mo && /Psychological|Hallucinogen|Narcotic|Stimulant|Ceremonial/.test(JSON.stringify(x.mo.u)))
    L.push([`https://psychonautwiki.org/w/index.php?search=${n}`, "PsychonautWiki"], [`https://www.erowid.org/search.php?q=${n}`, "Erowid (trip and effect reports)"], [`https://www.google.com/search?q=site%3Adose.wiki+${n}`, "dose.wiki (Josie Kins; effects and safety)"]);
  return L.map(([u, l]) => `<li><a href="${u}" target="_blank" rel="noopener">${esc(l)}</a></li>`).join("");
}

/* ---------- lists ---------- */
function saveListUI(ids, append = false) {
  const names = Object.keys(lists());
  const box = document.createElement("form");
  box.innerHTML = `<p><label>List name <input list="list-names" required></label>
    <datalist id="list-names">${names.map((n) => `<option value="${esc(n)}">`).join("")}</datalist>
    <button>Save ${ids.length.toLocaleString()} entr${ids.length === 1 ? "y" : "ies"}</button> <button type="button" class="cancel">Cancel</button></p>`;
  const host = location.hash.startsWith("#e/") ? $("#v-entry") : $("#inat-links");
  host.appendChild(box);
  box.querySelector("input").focus();
  box.querySelector(".cancel").onclick = () => box.remove();
  box.onsubmit = (ev) => {
    ev.preventDefault();
    const name = box.querySelector("input").value.trim(); if (!name) return;
    const L = lists(); L[name] = [...new Set((append || names.includes(name) ? (L[name] || []) : []).concat(ids))];
    store.set("lists", L);
    box.innerHTML = `<p class="small">Saved to list "${esc(name)}" (${L[name].length.toLocaleString()} entries). <a href="#lists">Open lists</a></p>`;
  };
}
function listsPage() {
  const L = lists();
  const names = Object.keys(L);
  $("#v-lists").innerHTML = `<h2>Your lists</h2>
    <p class="small">Your lists are saved in this browser only. To keep a copy or move lists to another device, select Export.</p>
    ${names.length ? `<table><tr><th>List</th><th>Entries</th><th></th></tr>${names.map((n) => `<tr><td>${esc(n)}</td><td>${L[n].length}</td>
      <td><a href="#" data-a="view" data-n="${esc(n)}">View</a> · <a href="#" data-a="map" data-n="${esc(n)}">Map</a> · <a href="#" data-a="inat" data-n="${esc(n)}">iNaturalist</a> · <a href="#" data-a="del" data-n="${esc(n)}">Delete</a></td></tr>`).join("")}</table>` : "<p>No lists yet. On Browse, filter and choose \"Save as list\", or add single entries from their pages.</p>"}
    <div id="list-out"></div>
    <h3>Export and import</h3>
    <p><button id="exp">Export lists, pins and flags</button> <label>Import file <input type="file" id="imp" accept=".json"></label></p>`;
  $("#v-lists").onclick = (ev) => {
    const a = ev.target.closest("a[data-a]"); if (!a) return; ev.preventDefault();
    const n = a.dataset.n, items = (L[n] || []).map((i) => S.byId.get(i)).filter(Boolean);
    if (a.dataset.a === "view") $("#list-out").innerHTML = `<h3>${esc(n)}</h3><ol>${items.map((x) => `<li>${entryLine(x)} <a href="#" data-rm="${esc(x.id)}" data-n="${esc(n)}" class="small">remove</a></li>`).join("")}</ol>`;
    if (a.dataset.a === "map") { setMapSet(items, n); location.hash = "#map"; }
    if (a.dataset.a === "inat") showInatLinks(items, "#list-out");
    if (a.dataset.a === "del") { a.outerHTML = `<a href="#" data-a="del2" data-n="${esc(n)}" class="warn">Confirm delete</a>`; }
    if (a.dataset.a === "del2") { delete L[n]; store.set("lists", L); listsPage(); }
  };
  $("#list-out").onclick = (ev) => {
    const r = ev.target.closest("a[data-rm]"); if (!r) return; ev.preventDefault();
    L[r.dataset.n] = L[r.dataset.n].filter((i) => i !== r.dataset.rm); store.set("lists", L); r.closest("li").remove();
  };
  $("#exp").onclick = () => {
    const blob = new Blob([JSON.stringify({ lists: lists(), pins: pins(), flags: flags(), boundary: store.get("boundary", null) }, null, 1)], { type: "application/json" });
    const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = "ethno-user-data.json"; a.click();
  };
  $("#imp").onchange = async (ev) => {
    try {
      const d = JSON.parse(await ev.target.files[0].text());
      store.set("lists", Object.assign(lists(), d.lists || {}));
      store.set("pins", pins().concat(d.pins || []));
      store.set("flags", Object.assign(flags(), d.flags || {}));
      if (d.boundary) store.set("boundary", d.boundary);
      listsPage();
    } catch (e) { $("#list-out").innerHTML = `<p class="warn">That file could not be read.</p>`; }
  };
}

/* ---------- map ---------- */
function initMap() {
  if (S.map) { setTimeout(() => S.map.invalidateSize(), 50); return; }
  S.map = L.map("map").setView([40.1, -74.6], 8);
  L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", { maxZoom: 19, attribution: "&copy; OpenStreetMap contributors" }).addTo(S.map);
  S.obsLayer = L.layerGroup().addTo(S.map);
  S.pinLayer = L.layerGroup().addTo(S.map);
  const saved = store.get("boundary", null);
  if (saved) S.poly = L.polygon(saved, { color: "#8a1c12", weight: 2, fill: false }).addTo(S.map);
  drawPins();
  S.map.on("click", mapClick);
  $("#draw").onclick = () => { S.drawing = true; S.drawPts = []; S.pinMode = false; status("Click points to draw the boundary, then press Finish."); $("#draw-done").hidden = false; };
  $("#draw-done").onclick = finishDraw;
  $("#draw-clear").onclick = () => { if (S.poly) S.map.removeLayer(S.poly); S.poly = null; store.set("boundary", null); status("Boundary cleared."); };
  $("#pin-add").onclick = () => { S.pinMode = true; S.drawing = false; status("Click the map where you want the pin."); };
  $("#reload-obs").onclick = loadObs;
  $("#pin-cancel").onclick = () => { $("#pin-form").hidden = true; S.pendingPin = null; };
  $("#pin-save").onclick = () => {
    if (!S.pendingPin) return;
    const P = pins(); P.push({ lat: S.pendingPin.lat, lng: S.pendingPin.lng, label: $("#pin-label").value || "My pin", note: $("#pin-note").value, at: new Date().toISOString() });
    store.set("pins", P); $("#pin-form").hidden = true; S.pendingPin = null; drawPins();
  };
  S.obsLayer.on("popupopen", (ev) => {
    const b = ev.popup.getElement().querySelector("[data-flag]"); if (!b) return;
    b.onclick = () => { const F = flags(); const id = b.dataset.flag; if (F[id]) delete F[id]; else F[id] = { at: new Date().toISOString() }; store.set("flags", F); S.map.closePopup(); loadObs(); };
  });
  setTimeout(() => S.map.invalidateSize(), 50);
}
function status(t) { $("#map-status").textContent = t; }
let drawLine = null;
function mapClick(ev) {
  if (S.drawing) {
    S.drawPts.push([ev.latlng.lat, ev.latlng.lng]);
    if (drawLine) S.map.removeLayer(drawLine);
    drawLine = L.polyline(S.drawPts, { color: "#8a1c12", dashArray: "4" }).addTo(S.map);
  } else if (S.pinMode) {
    S.pinMode = false; S.pendingPin = ev.latlng; $("#pin-form").hidden = false; $("#pin-label").focus();
    status(`New pin at ${ev.latlng.lat.toFixed(5)}, ${ev.latlng.lng.toFixed(5)}.`);
  }
}
function finishDraw() {
  S.drawing = false; $("#draw-done").hidden = true;
  if (drawLine) { S.map.removeLayer(drawLine); drawLine = null; }
  if (S.drawPts.length < 3) { status("A boundary needs at least three points."); return; }
  if (S.poly) S.map.removeLayer(S.poly);
  S.poly = L.polygon(S.drawPts, { color: "#8a1c12", weight: 2, fill: false }).addTo(S.map);
  store.set("boundary", S.drawPts);
  status("Boundary saved. Observations and iNaturalist links now use it.");
  loadObs();
}
function drawPins() {
  if (!S.pinLayer) return;
  S.pinLayer.clearLayers();
  pins().forEach((p, i) => {
    const m = L.circleMarker([p.lat, p.lng], { radius: 7, color: "#1a3d8f", fillColor: "#fff", fillOpacity: 1, weight: 3 }).addTo(S.pinLayer);
    m.bindPopup(`<b>${esc(p.label)}</b><br>${esc(p.note)}<br><span class="small">${esc(p.at.slice(0, 10))}</span><br><a href="#" data-pin="${i}">Delete pin</a>`);
    m.on("popupopen", (ev) => { const a = ev.popup.getElement().querySelector("[data-pin]"); a.onclick = (e) => { e.preventDefault(); const P = pins(); P.splice(i, 1); store.set("pins", P); drawPins(); }; });
  });
}
function inPoly(lat, lng, pts) {
  let inside = false;
  for (let i = 0, j = pts.length - 1; i < pts.length; j = i++) {
    const [yi, xi] = pts[i], [yj, xj] = pts[j];
    if ((yi > lat) !== (yj > lat) && lng < ((xj - xi) * (lat - yi)) / (yj - yi) + xi) inside = !inside;
  }
  return inside;
}
function setMapSet(items, name) { S.mapSet = items.filter((x) => typeof x.id === "number"); S.mapSetName = name; }
async function loadObs() {
  if (!S.mapSet || !S.mapSet.length) { status("Nothing selected to map."); return; }
  const ids = S.mapSet.slice(0, 500).map((x) => x.id);
  $("#map-what").textContent = `Showing: ${S.mapSetName} (${S.mapSet.length.toLocaleString()} taxa${S.mapSet.length > 500 ? "; the first 500 by observation count" : ""}).`;
  const where = S.poly ? boundsParam() : `place_id=${PLACE}`;
  const url = `https://api.inaturalist.org/v1/observations?${where}&taxon_id=${ids.join(",")}&verifiable=true&per_page=200&order_by=observed_on`;
  status("Loading observations from iNaturalist…");
  let d;
  try { d = await (await fetch(url)).json(); } catch (e) { status("Could not reach iNaturalist. You may be offline."); return; }
  S.obsLayer.clearLayers();
  const F = flags(); let shown = 0, hiddenOut = 0, obscured = 0;
  for (const o of d.results || []) {
    if (!o.geojson) continue;
    const [lng, lat] = o.geojson.coordinates;
    if (S.poly && !inPoly(lat, lng, store.get("boundary", []))) { hiddenOut++; continue; }
    const flagged = !!F[o.id];
    const name = o.taxon ? (o.taxon.preferred_common_name || o.taxon.name) : "Unknown";
    const pop = `<b>${esc(name)}</b><br>${esc(o.observed_on || "")} · ${esc(o.quality_grade)}<br>
      ${o.obscured ? "<i>Location obscured by iNaturalist.</i><br>" : ""}
      <a href="https://www.inaturalist.org/observations/${o.id}" target="_blank" rel="noopener">Open on iNaturalist</a>
      (vote there if the location is wrong)<br><button data-flag="${o.id}">${flagged ? "Remove my “not here” flag" : "Mark “not here” for me"}</button>`;
    if (o.obscured) {
      obscured++;
      L.circle([lat, lng], { radius: o.positional_accuracy || 15000, color: flagged ? "#999" : "#8a1c12", dashArray: "5", weight: 1, fill: false }).bindPopup(pop).addTo(S.obsLayer);
    } else {
      L.circleMarker([lat, lng], { radius: 5, color: flagged ? "#999" : "#8a1c12", fillOpacity: flagged ? 0.2 : 0.7, weight: 1 }).bindPopup(pop).addTo(S.obsLayer);
    }
    shown++;
  }
  status(`${shown} observations shown (${obscured} obscured) of ${d.total_results.toLocaleString()} matching; the API returns the latest 200.${hiddenOut ? ` ${hiddenOut} fell outside your boundary.` : ""}`);
}

/* ---------- patterns, rules, sources ---------- */
function patternsPage() {
  const P = S.meta.patterns;
  $("#v-patterns").innerHTML = `<h2>Patterns</h2>
    <p>These are groups (genera, families and orders) where at least 3 members, and at least 40 percent of members, share the same use or hazard. Only curated and Wikidata records count. A pattern suggests that other members may share the use. It is not proof: check each species.</p>
    <table><tr><th>Group</th><th>Shared tag</th><th>Members</th></tr>
    ${P.map((p) => `<tr><td><a href="#g/${p.gid}">${esc(p.common ? p.common + " (" + p.group + ")" : p.group)}</a> <span class="small">${p.rank}</span></td><td>${tagHtml(p.tag, ["wd", "w"])}</td><td>${p.with} of ${p.of}</td></tr>`).join("")}</table>
    <h2>Group claims in use</h2>
    <p>These apply to every member of the group as inherited tags (dashed outline).</p>
    <ul>${S.meta.groups.map((g) => `<li><b>${esc(g.group)}</b>: ${(g.uses || []).concat(g.hazards || []).map((t) => esc(t.replace(/-/g, " "))).join(", ")}${g.note ? ". " + esc(g.note) : ""} <span class="small">Tier ${SRC_TIER(g.source)}.</span></li>`).join("")}</ul>`;
}
function rulesPage() {
  $("#v-rules").innerHTML = `<h2>Rules and their exceptions</h2>
    <p>People often assume that what is true of one species is true of its relatives, or that what is safe in one country is safe in another. These are common assumptions and the cases where they fail.</p>
    ${S.meta.rules.map((r) => { const so = S.meta.sources[r.source] || {}; return `<h3>“${esc(r.claim)}”</h3>
      <p>Verdict: <b class="${r.verdict === "fails" ? "warn" : ""}">${esc(r.verdict)}</b>. Scope: ${esc(r.scope)}. Source: ${so.url ? `<a href="${esc(so.url)}" target="_blank" rel="noopener">${esc(so.title)}</a>` : esc(so.title || r.source)} (tier ${so.tier ?? 5}).</p>
      <ul>${r.exceptions.map((e) => `<li>${e.id ? `<a href="#e/${e.id}" class="sci">${esc(e.lemma)}</a>` : `<span class="sci">${esc(e.lemma)}</span>`}: ${esc(e.note)}</li>`).join("")}</ul>`; }).join("")}`;
}
function sourcesPage() {
  const tiers = S.meta.facets.source_tier;
  const lib = S.meta.library;
  const byTopic = {};
  for (const b of lib) for (const t of b.topics) (byTopic[t] = byTopic[t] || []).push(b);
  $("#v-sources").innerHTML = `<h2>Sources</h2>
    <h3>Reliability tiers</h3><ol>${Object.entries(tiers).map(([k, v]) => `<li value="${k}">${esc(v)}</li>`).join("")}</ol>
    <h3>Cited works</h3><ul>${Object.values(S.meta.sources).map((s) => `<li>${s.url ? `<a href="${esc(s.url)}" target="_blank" rel="noopener">${esc(s.title)}</a>` : esc(s.title)}${s.author ? ", " + esc(s.author) : ""}${s.year ? " (" + s.year + ")" : ""}. Tier ${s.tier}.</li>`).join("")}</ul>
    <h3>Ethnographic bibliography to mine (${S.meta.bibliography.length} works)</h3>
    <p class="small">Primary ethnographic and historical sources, taken from the reference list at <a href="https://paleoforaging.com/references/" target="_blank" rel="noopener">paleoforaging.com</a>. Works on eastern peoples are listed first, since they bear most directly on New Jersey.</p>
    <details><summary>Show list</summary><ul>${S.meta.bibliography.slice().sort((a, b) => b.eastern_relevance - a.eastern_relevance).map((b) => `<li>${esc(b.author)} (${b.year ?? "n.d."}). <i>${esc(b.title)}</i>.${b.eastern_relevance ? " <b>Eastern.</b>" : ""}${(b.bhl || []).map((h) => ` <a href="${esc(h.url)}" target="_blank" rel="noopener">BHL</a>`).join("")}</li>`).join("")}</ul></details>
    <h3>Seed and propagation sources</h3>
    <table><tr><th>Group</th><th>Region</th><th>Terms</th></tr>${S.meta.propagation.map((p) => `<tr><td>${p.url ? `<a href="${esc(p.url)}" target="_blank" rel="noopener">${esc(p.name)}</a>` : esc(p.name)}</td><td>${esc(p.region)}</td><td>${esc(p.terms)}${p.verified ? "" : ' <span class="small">(not yet checked)</span>'}</td></tr>`).join("")}</table>
    <h3>Reference library to mine (${lib.length} works)</h3>
    <p class="small">Titles from the editor's local library, grouped by topic. Facts are being extracted from these into curated rows; the books themselves are not hosted here.</p>
    ${Object.entries(byTopic).sort().map(([t, bs]) => `<details><summary>${esc(t.replace(/-/g, " "))} (${bs.length})</summary><ul>${bs.map((b) => `<li>${esc(b.title)}${b.author ? ", " + esc(b.author) : ""}${b.tier ? ` <span class="small">tier ${b.tier}</span>` : ""}</li>`).join("")}</ul></details>`).join("")}`;
}

/* ---------- routing ---------- */
function route() {
  const h = location.hash.slice(1) || "browse";
  const [view, arg] = h.split("/");
  document.querySelectorAll(".view").forEach((v) => v.classList.remove("on"));
  document.querySelectorAll("nav a").forEach((a) => a.classList.toggle("on", a.getAttribute("href") === "#" + view));
  if (view === "e") { entryPage(arg); $("#v-entry").classList.add("on"); window.scrollTo(0, 0); return; }
  if (view === "g") { S.group = Number(arg); location.hash = "#browse"; return; }
  if (view === "t") { // tag link: pick the tag (or its nearest listed parent) in the browse filter
    let tg = decodeURIComponent(h.slice(2)); const opts = [...$("#f-tag").options].map((o) => o.value);
    while (tg && !opts.includes(tg)) tg = tg.split("/").slice(0, -1).join("/");
    S.group = null; $("#q").value = ""; $("#f-kind").value = ""; $("#f-tag").value = tg || ""; location.hash = "#browse"; return; }
  const el = $("#v-" + view) || $("#v-browse");
  el.classList.add("on");
  if (view === "browse" || !$("#v-" + view)) applyFilters();
  if (view === "map") { initMap(); if (S.mapSet) loadObs(); }
  if (view === "lists") listsPage();
  if (view === "patterns") patternsPage();
  if (view === "rules") rulesPage();
  if (view === "sources") sourcesPage();
}
load();

/* ===================== v0.2 additions: places, gallery, wiki, specimens, registry ===================== */
const REPO = "https://github.com/myceliation/ethno";
const X = { places: null, topics: null, wikiIndex: null, pmap: null, pLayers: {}, osmLayer: null, galShown: 0 };
const PLACE_GROUPS = {
  "Collections": { types: ["collection-institution", "collection-collection", "collection-herbarium"], color: "#1a3d8f" },
  "Gardens and estates": { types: ["garden-botanical", "garden-arboretum", "garden", "historic-estate", "monastery", "farm", "nature-center", "reserve", "orchard"], color: "#2e7d32" },
  "Fossil localities": { types: ["fossil-locality"], color: "#8d6e63" },
  "Mines and mineral sites": { types: ["mine-or-occurrence", "mineral-locality", "quarry", "mill-or-furnace-site"], color: "#8a1c12" },
  "Meteorites (falls, finds and hammers)": { types: ["meteorite-fall", "meteorite-find", "meteorite-hammer", "meteorite"], color: "#6a1b9a" },
  "Springs, caves and shipwrecks": { types: ["spring", "cave", "shipwreck"], color: "#0277bd" },
  "Ghost towns, battlefields and digs": { types: ["ghost-town", "battlefield", "archaeological-site"], color: "#5d4037" },
  "Historic places": { types: ["historic-place"], color: "#9e9d24", off: true },
  "Cemeteries": { types: ["cemetery"], color: "#616161", off: true },
  "Superfund (contaminated) sites": { types: ["superfund"], color: "#d50000" },
  "Public land": { types: ["public-land"], color: "#33691e" },
};
async function loadExtra() {
  if (X.places) return;
  const [p, t, w] = await Promise.all([fetch(RD() + "places.json"), fetch(RD() + "topics.json"), fetch("wiki/index.json")].map((f) => f.then((r) => r.json())));
  X.places = p; X.topics = t; X.wikiIndex = w;
}
function placePopup(pl) {
  const bits = [];
  if (pl.formation) bits.push(`Formation: ${esc(pl.formation)}`);
  if (pl.age) bits.push(`Age: ${esc(pl.age)}${pl.ma && pl.ma[0] ? ` (${pl.ma[0]}–${pl.ma[1]} million years)` : ""}`);
  if (pl.n_taxa) bits.push(`${pl.n_taxa} fossil occurrences recorded`);
  if (pl.commodities) bits.push(`Commodities: ${pl.commodities.map(esc).join(", ")}`);
  if (pl.status) bits.push(`Status: ${esc(pl.status)}`);
  if (pl.city) bits.push(esc(pl.city));
  if (pl.type && pl.type.startsWith("meteorite-")) {
    bits.push(`${pl.type === "meteorite-find" ? "Found" : "Seen to fall"}${pl.year ? ` in ${esc(pl.year)}` : ""}${pl.class ? ` · class ${esc(pl.class)}` : ""}${pl.mass_g ? ` · ${pl.mass_g >= 1000 ? (pl.mass_g / 1000).toLocaleString() + " kg" : pl.mass_g + " g"} recovered` : ""}`);
    if (pl.struck) bits.push(`<b>Hammer:</b> struck ${esc(pl.struck)} (<a href="${esc(pl.hammer_src)}" target="_blank" rel="noopener">source</a>)`);
    const q = encodeURIComponent(pl.name.replace(/ \(.*\)/, "") + " meteorite");
    bits.push(`<a href="https://en.wikipedia.org/w/index.php?search=${q}" target="_blank" rel="noopener">Wikipedia</a> · <a href="https://www.google.com/search?q=${q}+strewnfield" target="_blank" rel="noopener">Strewnfield maps and finds</a>`);
    bits.push(`<span class="small">Do not hunt on private or protected land without permission; meteorites found on federal land belong to the government.</span>`);
  }
  return `<b>${esc(pl.name)}</b><br><span class="small">${esc(pl.type.replace(/-/g, " "))}</span><br>${bits.join("<br>")}${pl.url ? `<br><a href="${esc(pl.url)}" target="_blank" rel="noopener">Source record</a>` : ""}`;
}
async function placesPage() {
  await loadExtra();
  if (!X.pmap) {
    X.pmap = L.map("pmap").setView([40.1, -74.6], 8);
    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", { maxZoom: 19, attribution: "&copy; OpenStreetMap contributors" }).addTo(X.pmap);
    $("#place-types").innerHTML = Object.entries(PLACE_GROUPS).map(([g, v]) => {
      const n = X.places.filter((p) => v.types.includes(p.type)).length;
      return `<label class="legend"><input type="checkbox" data-g="${esc(g)}" ${v.off ? "" : "checked"}> <span style="background:${v.color}"></span>${esc(g)} (${n})</label>`;
    }).join("");
    for (const [g, v] of Object.entries(PLACE_GROUPS)) {
      const layer = L.layerGroup();
      for (const pl of X.places.filter((p) => v.types.includes(p.type)))
        L.circleMarker([pl.lat, pl.lng], { radius: pl.type === "meteorite-hammer" ? 9 : pl.type && pl.type.startsWith("meteorite") ? 7 : 5, color: pl.type === "meteorite-hammer" ? "#000" : v.color, fillColor: v.color, weight: pl.type === "meteorite-hammer" ? 3 : 1, fillOpacity: 0.7 }).bindPopup(placePopup(pl)).addTo(layer);
      if (!v.off) layer.addTo(X.pmap); X.pLayers[g] = layer;
    }
    $("#place-types").onchange = (ev) => { const g = ev.target.dataset.g; if (!g) return; ev.target.checked ? X.pLayers[g].addTo(X.pmap) : X.pmap.removeLayer(X.pLayers[g]); };
    $("#osm-load").onclick = loadOsm;
  }
  setTimeout(() => X.pmap.invalidateSize(), 50);
}
async function loadOsm() {
  if (X.pmap.getZoom() < 12) { $("#pmap-status").textContent = "Zoom in further (to town level) before loading OpenStreetMap features."; return; }
  const b = X.pmap.getBounds(), bb = `${b.getSouth()},${b.getWest()},${b.getNorth()},${b.getEast()}`;
  const q = `[out:json][timeout:25];(nwr["landuse"="orchard"](${bb});nwr["leisure"="garden"](${bb});nwr["landuse"="allotments"](${bb});
    node["natural"="tree"]["produce"](${bb});node["natural"="tree"]["species"~"Juglans|Carya|Castanea|Malus|Prunus|Pyrus|Morus|Diospyros|Asimina|Corylus|Quercus"](${bb});
    nwr["landuse"="cemetery"](${bb});nwr["landuse"="quarry"](${bb}););out center 400;`;
  $("#pmap-status").textContent = "Asking OpenStreetMap…";
  try {
    const r = await fetch("https://overpass-api.de/api/interpreter", { method: "POST", body: "data=" + encodeURIComponent(q) });
    const d = await r.json();
    if (X.osmLayer) X.pmap.removeLayer(X.osmLayer);
    X.osmLayer = L.layerGroup().addTo(X.pmap);
    for (const e of d.elements) {
      const lat = e.lat ?? e.center?.lat, lng = e.lon ?? e.center?.lon; if (lat == null) continue;
      const t = e.tags || {};
      const kind = t.landuse || t.leisure || t.natural;
      const what = t.species || t["species:en"] || t.produce || t.genus || "";
      L.circleMarker([lat, lng], { radius: 4, color: "#ef6c00", weight: 1, fillOpacity: 0.8 })
        .bindPopup(`<b>${esc(t.name || kind)}</b><br>${esc(kind)}${what ? "<br>" + esc(what) : ""}<br><a href="https://www.openstreetmap.org/${e.type}/${e.id}" target="_blank" rel="noopener">OpenStreetMap record</a>`).addTo(X.osmLayer);
    }
    $("#pmap-status").textContent = `${d.elements.length} OpenStreetMap features loaded (orange): orchards, gardens, allotments, fruit and nut trees, cemeteries, quarries.`;
  } catch (e) { $("#pmap-status").textContent = "OpenStreetMap could not be reached. You may be offline."; }
}

/* ---------- gallery (tag-based, booru style) ---------- */
async function galleryPage(reset = true) {
  if (reset) { X.galShown = 0; $("#gal").innerHTML = ""; }
  if (!S.filtered.length) applyFilters();
  const items = S.filtered.filter((x) => typeof x.id === "number").slice(X.galShown, X.galShown + 30);
  X.galShown += items.length;
  $("#gal-more").hidden = X.galShown >= S.filtered.filter((x) => typeof x.id === "number").length;
  if (!items.length) { $("#gal").innerHTML = "<p>No living taxa in the current selection.</p>"; return; }
  let d;
  try { d = await (await fetch(`https://api.inaturalist.org/v1/taxa/${items.map((x) => x.id).join(",")}`)).json(); }
  catch (e) { $("#gal").insertAdjacentHTML("beforeend", "<p>Photos need a connection.</p>"); return; }
  const photo = new Map(d.results.map((t) => [t.id, t.default_photo]));
  $("#gal").insertAdjacentHTML("beforeend", items.map((x) => {
    const ph = photo.get(x.id);
    const tags = Object.keys(x.t || {}).filter((p) => p.startsWith("use/") || p.startsWith("hazard/")).slice(0, 4)
      .map((p) => `<a href="#" class="tag ${p.startsWith("hazard/") ? "hz" : ""}" data-tag="${esc(p)}">${esc(label(p))}</a>`).join(" ");
    return `<figure>${ph ? `<a href="#e/${x.id}"><img loading="lazy" src="${esc(ph.medium_url || ph.square_url)}" alt="${esc(x.c || x.n)}"></a>` : `<a href="#e/${x.id}">No photo</a>`}
      <figcaption><a href="#e/${x.id}">${esc(x.c || x.n)}</a><br>${tags}<br><span class="small">${ph ? esc(ph.attribution) : ""}</span></figcaption></figure>`;
  }).join(""));
}
document.addEventListener("click", (ev) => {
  const a = ev.target.closest("#gal a[data-tag]"); if (!a) return; ev.preventDefault();
  $("#f-tag").value = a.dataset.tag; applyFilters(); galleryPage(true);
});

/* ---------- wiki ---------- */
function md(src) {
  const lines = src.split("\n"); let html = "", inList = false;
  const inline = (t) => esc(t).replace(/`([^`]+)`/g, "<code>$1</code>").replace(/\*\*([^*]+)\*\*/g, "<b>$1</b>").replace(/\*([^*]+)\*/g, "<i>$1</i>")
    .replace(/\[([^\]]+)\]\(([^)]+)\)/g, (m, t, u) => `<a href="${u}"${u.startsWith("http") ? ' target="_blank" rel="noopener"' : ""}>${t}</a>`);
  let para = [];
  const flushP = () => { if (para.length) { html += `<p>${inline(para.join(" "))}</p>`; para = []; } };
  for (const ln of lines) {
    const dir = ln.match(/^\{\{(\w+)\s*([^}]*)\}\}\s*$/);
    if (dir) { flushP(); if (inList) { html += "</ul>"; inList = false; } html += directive(dir[1], dir[2].trim()); continue; }
    if (/^#{1,3} /.test(ln)) { flushP(); if (inList) { html += "</ul>"; inList = false; } const n = ln.match(/^#+/)[0].length; html += `<h${n + 1}>${inline(ln.slice(n + 1))}</h${n + 1}>`; continue; }
    if (/^[-*] /.test(ln)) { flushP(); if (!inList) { html += "<ul>"; inList = true; } html += `<li>${inline(ln.slice(2))}</li>`; continue; }
    if (/^\|/.test(ln)) { flushP(); const cells = ln.split("|").slice(1, -1).map((c) => c.trim()); if (cells.every((c) => /^-+$/.test(c))) continue; html += `<table><tr>${cells.map((c) => `<td>${inline(c)}</td>`).join("")}</tr></table>`; continue; }
    if (/^> /.test(ln)) { flushP(); html += `<blockquote>${inline(ln.slice(2))}</blockquote>`; continue; }
    if (!ln.trim()) { flushP(); if (inList) { html += "</ul>"; inList = false; } continue; }
    para.push(ln.trim());
  }
  flushP(); if (inList) html += "</ul>";
  return html;
}
function directive(name, arg) {
  if (name === "list") return topicHtml(arg);
  if (name === "places") {
    const ps = X.places.filter((p) => p.type === arg);
    return ps.length ? `<p class="small">${ps.length} places.</p><ul>${ps.slice(0, 400).map((p) => `<li>${p.url ? `<a href="${esc(p.url)}" target="_blank" rel="noopener">${esc(p.name)}</a>` : esc(p.name)}${p.formation ? ", " + esc(p.formation) : ""}${p.age ? ", " + esc(p.age) : ""}${p.commodities ? ": " + p.commodities.map(esc).join(", ") : ""}${p.city ? ", " + esc(p.city) : ""}</li>`).join("")}</ul>` : "<p class='small'>No places of this type yet.</p>";
  }
  if (name === "territories") {
    const nl = S.meta.native_land;
    if (!nl) return `<p class="small">Not harvested for ${esc(REGION.name)} yet.</p>`;
    const grp = (k, h) => { const xs = nl.items.filter((x) => x.kind === k); return xs.length ? `<h4>${h}</h4><ul>${xs.map((x) => `<li><a href="${esc(x.url)}" target="_blank" rel="noopener">${esc(x.name)}</a> <span class="small">(about ${Math.max(1, Math.round(x.share * 100))}% of the region)</span></li>`).join("")}</ul>` : ""; };
    return grp("territory", "Territories") + grp("language", "Languages") + grp("treaty", "Treaties and cessions") +
      `<p class="small">From Native Land Digital (native-land.ca), retrieved ${esc(nl.retrieved)}. Native Land Digital states that its map is not an authoritative or legal source; boundaries overlap and are disputed. Share is the part of a grid of sample points that falls inside each area. For accurate information, contact the nations themselves.</p>`;
  }
  if (name === "lenape") {
    const ls = S.entries.filter((x) => x.mo && Object.values(x.mo.e).some((a) => a.includes("Delaware")));
    return `<p class="small">${ls.length} plants.</p><ul>${ls.map((x) => `<li>${entryLine(x)} <span class="small">(${Object.entries(x.mo.e).filter(([, a]) => a.includes("Delaware")).map(([c]) => c).join(", ")})</span></li>`).join("")}</ul>`;
  }
  return "";
}
function topicHtml(key) {
  const fams = X.topics[key];
  if (!fams) return `<p class="small">No entries with this tag yet.</p>`;
  const n = Object.values(fams).reduce((a, v) => a + v.length, 0);
  return `<p class="small">${n} entries in ${Object.keys(fams).length} families. Tag: ${esc(label(key))}.</p>` +
    Object.entries(fams).sort((a, b) => b[1].length - a[1].length).map(([f, ids]) =>
      `<h4>${esc(f)} (${ids.length})</h4><ul>${ids.map((i) => S.byId.get(String(i))).filter(Boolean).map((x) => `<li>${entryLine(x)}</li>`).join("")}</ul>`).join("");
}
async function wikiPage(slug) {
  await loadExtra();
  const v = $("#v-wiki");
  if (!slug) {
    const tags = [...new Set(X.wikiIndex.flatMap((p) => p.tags))].sort();
    const topicKeys = Object.keys(X.topics).sort();
    v.innerHTML = `<h2>Wiki</h2>
      <p><b><a href="#wiki/forms">Made things</a></b>: bows, nets, weirs, needles, drums, armor and 60 more forms, with species, sources and museum objects.</p>
      <h3>Pages</h3><ul>${X.wikiIndex.map((p) => `<li><a href="#wiki/${p.slug}">${esc(p.title)}</a> <span class="small">${p.tags.map(esc).join(", ")}</span></li>`).join("")}</ul>
      <p class="small">Tags: ${tags.map(esc).join(" · ")}</p>
      <h3>Compiled lists</h3>
      <p class="small">One list for every use or hazard tag held by at least three entries, grouped by family. Built automatically from the database.</p>
      <ul>${topicKeys.map((k) => `<li><a href="#wiki/t:${encodeURIComponent(k)}">${esc(label(k))}</a> <span class="small">${Object.values(X.topics[k]).reduce((a, x) => a + x.length, 0)}</span></li>`).join("")}</ul>`;
    return;
  }
  if (slug.startsWith("f:")) {
    const f = S.meta.forms.find((x) => x.id === slug.slice(2));
    if (!f) { v.innerHTML = "<p>Form not found.</p>"; return; }
    const ms = S.meta.methods.filter((m) => m.forms.includes(f.id) || m.forms.includes(f.group) || m.forms.includes("*"));
    const ob = S.meta.objects[f.id];
    v.innerHTML = `<p class="crumbs"><a href="#wiki">Wiki</a> › <a href="#wiki/forms">Made things</a> › ${esc(f.group.replace(/-/g, " "))}</p>
      <h2>${esc(f.label)}</h2>
      <p>Usual materials: ${f.materials.map(esc).join(", ")}.</p>
      <h3>Species recorded for this use</h3>${topicHtml("use/form/" + f.group + "/" + f.id)}
      <h3>How it was made and used: sources</h3>
      <p class="small">First-hand accounts, museum studies, experiments and modern instructions. Page references are still being extracted.</p>
      <table><tr><th>Source</th><th>Evidence</th><th>Period and place</th></tr>${ms.map((m) => `<tr><td>${esc(m.author)} (${esc(m.year)}). <i>${esc(m.title)}</i></td><td>${esc(m.evidence)}</td><td>${esc(m.period)}; ${esc(m.region)}</td></tr>`).join("")}</table>
      <h3>Museum objects</h3>
      ${ob ? `<p class="small">${ob.total.toLocaleString()} matching objects in the Smithsonian anthropology collections. A sample:</p><ul>${ob.objects.map((o) => `<li>${o.url ? `<a href="${esc(o.url)}" target="_blank" rel="noopener">${esc(o.title)}</a>` : esc(o.title)}${o.culture ? ", " + esc(o.culture) : ""}${o.date ? ", " + esc(o.date) : ""}${o.place ? " (" + esc(o.place) + ")" : ""}</li>`).join("")}</ul>` : `<p class="small">Not harvested yet. Add a free api.data.gov key in the workbench and run the museum objects step.</p>`}
      ${(() => { const od = (S.meta.objects_dpla || {})[f.id]; return od && od.total ? `<p class="small">${od.total.toLocaleString()} matching records in U.S. libraries, archives and museums (DPLA). A sample:</p><ul>${od.objects.slice(0, 15).map((o) => `<li>${o.url ? `<a href="${esc(o.url)}" target="_blank" rel="noopener">${esc(o.title || "Untitled")}</a>` : esc(o.title || "Untitled")}${o.holder ? ", " + esc(o.holder) : ""}${o.date ? ", " + esc(o.date) : ""}${o.place ? " (" + esc(o.place) + ")" : ""}</li>`).join("")}</ul>` : ""; })()}`;
    return;
  }
  if (slug === "forms") {
    const groups = [...new Set(S.meta.forms.map((f) => f.group))];
    v.innerHTML = `<p class="crumbs"><a href="#wiki">Wiki</a></p><h2>Made things</h2>
      <p>Every kind of object people make from natural materials, grouped by purpose. Each page lists the species recorded for it, the sources that describe how it was made, and museum objects as evidence.</p>
      ${groups.map((g) => `<h3>${esc(g.replace(/-/g, " "))}</h3><ul>${S.meta.forms.filter((f) => f.group === g).map((f) => { const n = X.topics["use/form/" + g + "/" + f.id]; const c = n ? Object.values(n).reduce((a, x) => a + x.length, 0) : 0; return `<li><a href="#wiki/f:${f.id}">${esc(f.label)}</a> <span class="small">${c} species</span></li>`; }).join("")}</ul>`).join("")}`;
    return;
  }
  if (slug.startsWith("t:")) {
    const key = decodeURIComponent(slug.slice(2));
    v.innerHTML = `<p class="crumbs"><a href="#wiki">Wiki</a> › compiled list</p><h2>${esc(label(key))}</h2>${topicHtml(key)}`;
    return;
  }
  try {
    const src = await (await fetch(`wiki/${slug}.md`)).text();
    v.innerHTML = `<p class="crumbs"><a href="#wiki">Wiki</a></p><div class="wiki">${md(src)}</div>
      <p class="small"><a href="${REPO}/edit/main/docs/wiki/${slug}.md" target="_blank" rel="noopener">Edit on GitHub</a> · <a href="${REPO}/commits/main/docs/wiki/${slug}.md" target="_blank" rel="noopener">History</a></p>`;
  } catch (e) { v.innerHTML = "<p>Page not found.</p>"; }
}

/* ---------- live specimen panel on entry pages ---------- */
async function specimenPanel(x) {
  const host = document.getElementById("e-spec"); if (!host) return;
  const u = `https://api.gbif.org/v1/occurrence/search?scientificName=${encodeURIComponent(x.n)}&stateProvince=${encodeURIComponent(REGION.state)}&basisOfRecord=PRESERVED_SPECIMEN&limit=0&facet=year&facet=institutionCode&year.facetLimit=400&institutionCode.facetLimit=8`;
  try {
    const d = await (await fetch(u)).json();
    if (!d.count) { host.innerHTML = `No ${esc(REGION.name)} specimens found in GBIF under this name.`; return; }
    const yrs = (d.facets.find((f) => f.field === "YEAR") || { counts: [] }).counts.map((c) => +c.name).sort((a, b) => a - b);
    const inst = (d.facets.find((f) => f.field === "INSTITUTION_CODE") || { counts: [] }).counts.map((c) => `${esc(c.name)} (${c.count})`).join(", ");
    host.innerHTML = `${d.count.toLocaleString()} specimen records from ${esc(REGION.name)}${yrs.length ? `, collected ${yrs[0]}–${yrs[yrs.length - 1]}` : ""}. Held by: ${inst || "unknown"}. <a href="https://www.gbif.org/occurrence/search?q=${encodeURIComponent(x.n)}&state_province=${encodeURIComponent(REGION.state)}&basis_of_record=PRESERVED_SPECIMEN" target="_blank" rel="noopener">View on GBIF</a>`;
  } catch (e) { host.innerHTML = "Specimen data needs a connection."; }
}
const _entryPage = entryPage;
entryPage = function (id) {
  _entryPage(id);
  const x = S.byId.get(id); if (!x) return;
  const links = $("#v-entry ul:last-of-type");
  if (typeof x.id === "number") {
    $("#v-entry").insertAdjacentHTML("beforeend", `<h3>Specimens in collections</h3><p class="small" id="e-spec">Loading GBIF specimen records…</p>`);
    specimenPanel(x);
  }
  if (x.md && links) links.insertAdjacentHTML("afterbegin", `<li><a href="https://www.mindat.org/min-${esc(x.md)}.html" target="_blank" rel="noopener">Mindat mineral page</a></li>`);
  if (!x.md && x.k.startsWith("mineral") && links) links.insertAdjacentHTML("afterbegin", `<li><a href="https://www.mindat.org/search.php?search=${encodeURIComponent(x.n)}" target="_blank" rel="noopener">Search Mindat</a></li>`);
};

/* ---------- registry on the Sources page ---------- */
const _sourcesPage = sourcesPage;
sourcesPage = function () {
  _sourcesPage();
  const R = S.meta.registry, st = { integrated: "In use", planned: "Planned", "needs-key": "Needs an API key", "blocked-here": "Not reachable from the build machine; planned", manual: "Manual lookup" };
  const kinds = [...new Set(R.map((r) => r.kind))];
  $("#v-sources").insertAdjacentHTML("afterbegin", `<h2>Source registry</h2>
    <p>Every database, archive, library and place list that Ethno uses or plans to use. "In use" means its data is already in Ethno.</p>
    ${kinds.map((k) => `<h3>${esc(k.replace(/-/g, " "))}</h3><table><tr><th>Source</th><th>Covers</th><th>Access</th><th>Status</th></tr>${R.filter((r) => r.kind === k).map((r) => `<tr><td>${r.url ? `<a href="${esc(r.url)}" target="_blank" rel="noopener">${esc(r.name)}</a>` : esc(r.name)}</td><td>${esc(r.covers)}</td><td>${esc(r.access)}${r.license ? `<br><span class="small">${esc(r.license)}</span>` : ""}</td><td>${esc(st[r.status] || r.status)}</td></tr>`).join("")}</table>`).join("")}`);
};

/* ---------- routing for new views ---------- */
const _route = route;
route = function () {
  const h = location.hash.slice(1) || "browse";
  const [view, ...rest] = h.split("/");
  if (["places", "gallery", "wiki"].includes(view)) {
    document.querySelectorAll(".view").forEach((v) => v.classList.remove("on"));
    document.querySelectorAll("nav a").forEach((a) => a.classList.toggle("on", a.getAttribute("href") === "#" + view));
    $("#v-" + view).classList.add("on");
    if (view === "places") placesPage();
    if (view === "gallery") galleryPage(true);
    if (view === "wiki") wikiPage(rest.join("/"));
    return;
  }
  _route();
};
$("#gal-more").onclick = (ev) => { ev.preventDefault(); galleryPage(false); };

/* ---------- offline downloads and install ---------- */
function offlinePage() {
  const REL = REPO + "/releases/latest/download/";
  const files = [
    ["ethno-android.apk", "Android app (APK)", "Install it after allowing installs from your browser or file manager. Works offline."],
    ["ethno-offline-windows.zip", "Windows", "Unzip, then open ethno-offline.html in any browser."],
    ["ethno-offline-macos.dmg", "macOS", "Open the disk image, then open ethno-offline.html."],
    ["ethno-offline.tar.gz", "Linux (or any system)", "Extract, then open ethno-offline.html."],
    ["ethno-offline.html", "Single file", "One HTML file with everything inside. Works on any device with a browser."],
  ];
  $("#v-offline").innerHTML = `<h2>Offline</h2>
    ${window.ETHNO_OFFLINE ? `<p class="warn">You are using an offline copy. Map backgrounds and photos load only when you are online.</p>` : ""}
    <h3>Add to your home screen</h3>
    <ul>
      <li><b>Android (Chrome, Firefox, Brave):</b> open this site, open the browser menu, and choose "Install app" or "Add to Home screen".</li>
      <li><b>iPhone and iPad (Safari):</b> open this site, tap Share, then "Add to Home Screen".</li>
      <li><b>Desktop (Chrome, Edge, Chromium):</b> click the install icon at the right end of the address bar.</li>
    </ul>
    <p class="small">After the first visit the app and all its data are saved on the device and work without internet.</p>
    <h3>Downloads</h3>
    <table><tr><th>File</th><th>For</th><th>How to use</th></tr>
    ${files.map(([f, who, how]) => `<tr><td><a href="${REL}${f}">${f}</a></td><td>${who}</td><td>${how}</td></tr>`).join("")}</table>
    <h3>Check that a download is genuine</h3>
    <p>Every file is built by GitHub Actions from the public source code in <a href="${REPO}" target="_blank" rel="noopener">${REPO.replace("https://", "")}</a>. Three ways to check it:</p>
    <ol>
      <li><b>Checksum.</b> Compare the file's SHA-256 hash with <a href="${REL}SHA256SUMS">SHA256SUMS</a>.
        Windows PowerShell: <code>Get-FileHash FILE -Algorithm SHA256</code>. macOS and Linux: <code>shasum -a 256 FILE</code>.</li>
      <li><b>Build attestation.</b> With the GitHub CLI: <code>gh attestation verify FILE --repo myceliation/ethno</code>. This proves GitHub built the file from this repository and shows the exact commit.</li>
      <li><b>PGP signature</b> (when present). Download <a href="${REL}SHA256SUMS.asc">SHA256SUMS.asc</a> and run <code>gpg --verify SHA256SUMS.asc SHA256SUMS</code> after importing the maintainer's public key.</li>
    </ol>
    <p class="small">You can also build everything yourself: clone the repository and run <code>python tools/build_offline.py</code>.</p>`;
}
{
  const _r = route;
  route = function () {
    if ((location.hash.slice(1) || "").split("/")[0] === "offline") {
      document.querySelectorAll(".view").forEach((v) => v.classList.remove("on"));
      document.querySelectorAll("nav a").forEach((a) => a.classList.toggle("on", a.getAttribute("href") === "#offline"));
      $("#v-offline").classList.add("on"); offlinePage(); return;
    }
    _r();
  };
}

/* ---------- seasonality sparklines ---------- */
const MONTHS = "JFMAMJJASOND";
function sparkSVG(m, w = 132, h = 30) {
  const max = Math.max(...m, 1), bw = w / 12;
  return `<svg class="spark" viewBox="0 0 ${w} ${h + 10}" width="${w}" height="${h + 10}" role="img" aria-label="Observations by month">
    ${m.map((v, i) => { const bh = Math.max(v ? 1.5 : 0, (v / max) * h); return `<rect x="${(i * bw + 1).toFixed(1)}" y="${(h - bh).toFixed(1)}" width="${(bw - 2).toFixed(1)}" height="${bh.toFixed(1)}" fill="currentColor" opacity="${v / max >= 0.5 ? 0.95 : 0.45}"><title>${"Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(" ")[i]}: ${v}</title></rect>`; }).join("")}
    ${[...MONTHS].map((c, i) => `<text x="${(i * bw + bw / 2).toFixed(1)}" y="${h + 9}" font-size="7" text-anchor="middle" fill="currentColor" opacity=".6">${c}</text>`).join("")}</svg>`;
}
function peakMonths(m) {
  const max = Math.max(...m); if (!max) return "";
  const names = "January February March April May June July August September October November December".split(" ");
  const on = m.map((v) => v >= max * 0.5);
  const runs = []; let start = -1;
  for (let i = 0; i < 13; i++) { const v = i < 12 && on[i]; if (v && start < 0) start = i; if (!v && start >= 0) { runs.push([start, i - 1]); start = -1; } }
  return runs.map(([a, b]) => a === b ? names[a] : `${names[a]} to ${names[b]}`).join("; ");
}
async function seasonPanel(x) {
  if (typeof x.id !== "number") return;
  const host = document.getElementById("e-season"); if (!host) return;
  let m = x.ph;
  if (!m) {
    try {
      const d = await (await fetch(`https://api.inaturalist.org/v1/observations/histogram?taxon_id=${x.id}&place_id=${PLACE}&interval=month_of_year&verifiable=true`)).json();
      m = Array.from({ length: 12 }, (_, i) => d.results.month_of_year[String(i + 1)] || 0); x.ph = m;
    } catch (e) { host.innerHTML = `<span class="small">Seasonality needs a connection.</span>`; return; }
  }
  host.innerHTML = m.some(Boolean) ? `${sparkSVG(m)}<br><span class="small">Most observed: ${peakMonths(m)}. Counts are iNaturalist observations in ${esc(REGION.name)} by month, all years.</span>` : `<span class="small">Too few observations to show a season.</span>`;
}
{
  const _ep = entryPage;
  entryPage = function (id) {
    _ep(id);
    const x = S.byId.get(id); if (!x || typeof x.id !== "number") return;
    const after = document.querySelector("#v-entry table") || document.querySelector("#v-entry h2");
    after.insertAdjacentHTML("afterend", `<h3>Season</h3><p id="e-season" class="season"><span class="small">Loading…</span></p>`);
    seasonPanel(x);
  };
}


/* ---------- chemistry and nutrients ---------- */
let CHEM = null;
async function chem() {
  if (!CHEM) CHEM = await (await fetch(RD() + "chem.json")).json();
  return CHEM;
}
const NU = [["kcal", "Energy", "kcal"], ["water", "Water", "g"], ["protein", "Protein", "g"], ["fat", "Fat", "g"], ["satfat", "Saturated fat", "g"],
  ["carb", "Carbohydrate", "g"], ["fiber", "Fiber", "g"], ["sugar", "Sugars", "g"], ["Ca", "Calcium", "mg"], ["Fe", "Iron", "mg"],
  ["Mg", "Magnesium", "mg"], ["P", "Phosphorus", "mg"], ["K", "Potassium", "mg"], ["Zn", "Zinc", "mg"], ["vitC", "Vitamin C", "mg"],
  ["vitA", "Vitamin A", "µg RAE"], ["folate", "Folate", "µg"], ["B12", "Vitamin B12", "µg"]];
const fmtN = (v) => v >= 100 ? Math.round(v) : v >= 10 ? v.toFixed(1).replace(/\.0$/, "") : v.toFixed(2).replace(/0$/, "").replace(/\.0$/, "");
function nutrTable(nu, name) {
  const f = nu.foods;
  return `${nu.level === "genus" ? `<p class="warn">USDA did not name the species. These figures are for ${esc(name.split(" ")[0])} in general.</p>` : ""}
    <table class="nutr"><tr><th>Per 100 g</th>${f.map((x) => `<th><a href="https://fdc.nal.usda.gov/food-details/${x[0]}/nutrients" target="_blank" rel="noopener">${esc(x[1])}</a></th>`).join("")}</tr>
    ${NU.filter(([k]) => f.some((x) => x[2][k] != null)).map(([k, l, u]) => `<tr><td>${l} (${u})</td>${f.map((x) => `<td>${x[2][k] != null ? fmtN(x[2][k]) : "–"}</td>`).join("")}</tr>`).join("")}</table>
    <p class="small">Source: USDA National Nutrient Database for Standard Reference, Release 28. Values are for the edible part as described in each column heading.</p>`;
}
const IX = { eats: "Eats", eatenBy: "Eaten by", preysOn: "Preys on", preyedUponBy: "Preyed on by", parasiteOf: "Parasite of",
  hasParasite: "Its parasites", endoparasiteOf: "Internal parasite of", hasEndoparasite: "Its internal parasites",
  ectoparasiteOf: "External parasite of", hasEctoparasite: "Its external parasites", pathogenOf: "Causes disease in",
  hasPathogen: "Its diseases", pollinates: "Pollinates", pollinatedBy: "Pollinated by", visitsFlowersOf: "Visits flowers of",
  flowersVisitedBy: "Flowers visited by", hostOf: "Host of", hasHost: "Its hosts", livesOn: "Lives on", hasEpibiont: "Has living on it",
  livesInsideOf: "Lives inside", hasEndobiont: "Has living inside it", symbiontOf: "Symbiont of", mutualistOf: "Mutualist of",
  kills: "Kills", killedBy: "Killed by", visits: "Visits", visitedBy: "Visited by", parasitoidOf: "Parasitoid of",
  hasParasitoid: "Its parasitoids", vectorOf: "Carries", hasVector: "Carried by", commensalistOf: "Commensal with",
  hasDispersalVector: "Seeds or spores spread by", dispersalVectorOf: "Spreads seeds or spores of", dispersedBy: "Seeds or spores spread by",
  laysEggsOn: "Lays eggs on", hasEggsLaidOnBy: "Eggs laid on it by" };
function ixBlock(ix) {
  const order = Object.keys(IX);
  const rows = Object.entries(ix).sort((a, b) => (order.indexOf(a[0]) + 99) % 999 - (order.indexOf(b[0]) + 99) % 999);
  return `<table class="ix">${rows.map(([t, ps]) => `<tr><th>${esc(IX[t] || t.replace(/([A-Z])/g, " $1").toLowerCase())}</th><td>${ps.map(([p, c, id]) =>
    p === "…" ? `<a href="https://www.globalbioticinteractions.org/?sourceTaxon=${encodeURIComponent(S.ixName || "")}&interactionType=${t}" target="_blank" rel="noopener">and ${c} more (open the full list)</a>` : id ? `<a href="#e/${id}" title="${esc(p)}">${esc(S.byId.get(String(id))?.c || p)}</a>` : `<i>${esc(p)}</i>`).join(", ")}</td></tr>`).join("")}</table>
    <p class="small">Source: Global Biotic Interactions (GloBI), which gathers published and observed interaction records. Linked names are in this region's list.</p>`;
}
function chemBlock(c) {
  const tot = Object.values(c.pw).reduce((a, b) => a + b, 0) || 1;
  return `<p>${c.n} compounds have been reported from this species in ${c.nrefs} published ${c.nrefs === 1 ? "study" : "studies"}.</p>
    <table class="chem"><tr><th>Compound pathway</th><th>Compounds</th><th></th></tr>
    ${Object.entries(c.pw).map(([k, v]) => `<tr><td><a href="#browse" data-chemtag="chem/${k.toLowerCase().replace(/[^a-z0-9]+/g, "-")}">${esc(k)}</a></td><td>${v}</td><td><span class="bar" style="width:${Math.round(100 * v / tot)}px"></span></td></tr>`).join("")}</table>
    ${Object.keys(c.cl).length ? `<p><b>Main classes:</b> ${Object.entries(c.cl).slice(0, 12).map(([k, v]) => `${esc(k)} (${v})`).join(", ")}</p>` : ""}
    ${c.named.length ? `<p><b>Named compounds:</b> ${c.named.slice(0, 30).map(esc).join(", ")}${c.named.length > 30 ? "…" : ""}</p>` : ""}
    ${c.refs.length ? `<p class="small">Studies: ${c.refs.slice(0, 8).map((d) => `<a href="https://doi.org/${esc(d)}" target="_blank" rel="noopener">${esc(d)}</a>`).join(" · ")}${c.nrefs > 8 ? ` and ${c.nrefs - 8} more` : ""}</p>` : ""}
    <p class="small">Source: LOTUS natural products dataset (CC0). A compound listed here was detected in this species by at least one study. This does not mean it is present in every plant or part, in useful or harmful amounts, or that the species is safe to use.</p>`;
}
document.addEventListener("click", (ev) => {
  const a = ev.target.closest("[data-chemtag]"); if (!a) return;
  ev.preventDefault(); location.hash = "#browse";
  setTimeout(() => { $("#f-tag").value = a.dataset.chemtag; applyFilters(); }, 50);
});
{
  const _ep = entryPage;
  entryPage = function (id) {
    _ep(id);
    const x = S.byId.get(id); if (!x || !(x.hc || x.hn || x.hi || x.hp)) return;
    const host = document.querySelector("#e-season")?.parentElement ? document.querySelector("#e-season") : document.querySelector("#v-entry h2");
    host.insertAdjacentHTML("afterend", `<div id="e-chem"><p class="small">Loading chemistry and nutrients…</p></div>`);
    chem().then((C) => {
      const d = C.by_id[String(id)] || {}; S.ixName = x.n;
      $("#e-chem").innerHTML = (d.ix ? `<h3>Interactions with other species</h3>${ixBlock(d.ix)}` : "") +
        (d.nu ? `<h3>Nutrients</h3>${nutrTable(d.nu, x.n)}` : "") + (d.ch ? `<h3>Chemistry</h3>${chemBlock(d.ch)}` : "") +
        (d.pp ? `<h3>Open-access papers</h3><ul>${d.pp.map(([t, y, doi, link]) => `<li><a href="${esc(link)}" target="_blank" rel="noopener">${esc(t)}</a>${y ? ` (${y})` : ""}</li>`).join("")}</ul>
          <p class="small">Found through CORE, which indexes papers from university repositories and open-access journals. Search terms: the scientific name with edible, medicinal or ethnobotany. Check each paper; not all are peer-reviewed.</p>` : "");
    }).catch(() => { $("#e-chem").innerHTML = `<p class="small">Chemistry needs the data file, which has not loaded.</p>`; });
  };
}
async function chemPage(q) {
  const v = $("#v-chem");
  v.innerHTML = `<h2>Chemistry and nutrients</h2><p class="small">Loading…</p>`;
  const C = await chem();
  const pw = {};
  for (const x of S.entries) for (const t of Object.keys(x.t || {})) if (t.startsWith("chem/")) pw[t] = (pw[t] || 0) + 1;
  const labels = S.meta?.facets?.labels || {};
  const nut = Object.entries(C.by_id).filter(([, d]) => d.nu && d.nu.level === "species").map(([id, d]) => [S.byId.get(id), d.nu.foods[0]]).filter(([x]) => x);
  v.innerHTML = `<h2>Chemistry and nutrients</h2>
    <p>Search for a compound to see which species in ${esc(REGION.name)} it has been reported from. Data come from LOTUS, which links each compound to the published study that found it.</p>
    <form id="chem-f"><label>Compound <input id="chem-q" size="32" placeholder="for example muscimol, hordenine, salicin" value="${esc(q || "")}"></label> <button>Search</button></form>
    <div id="chem-r"></div>
    <h3>By compound pathway</h3>
    <p>Number of species with at least one reported compound in each pathway. Choose one to list the species.</p>
    <table>${Object.entries(pw).filter(([t]) => t.split("/").length === 2).sort((a, b) => b[1] - a[1]).map(([t, n]) => `<tr><td><a href="#browse" data-chemtag="${t}">${esc(labels[t] || t.slice(5))}</a></td><td>${n}</td></tr>`).join("")}</table>
    <h3>Nutrients per 100 g</h3>
    <p>Species that USDA has analysed, highest energy first. Choose a name for the full table.</p>
    <table class="nutr"><tr><th>Species</th><th>Food as analysed</th><th>kcal</th><th>Protein (g)</th><th>Fat (g)</th><th>Carbohydrate (g)</th><th>Fiber (g)</th></tr>
    ${nut.sort((a, b) => (b[1][2].kcal || 0) - (a[1][2].kcal || 0)).map(([x, f]) => `<tr><td><a href="#e/${x.id}">${esc(x.c || x.n)}</a><br><i class="small">${esc(x.n)}</i></td><td>${esc(f[1])}</td>${["kcal", "protein", "fat", "carb", "fiber"].map((k) => `<td>${f[2][k] != null ? fmtN(f[2][k]) : "–"}</td>`).join("")}</tr>`).join("")}</table>`;
  const run = (term) => {
    term = term.trim().toLowerCase(); if (!term) { $("#chem-r").innerHTML = ""; return; }
    const hits = Object.keys(C.compounds).filter((c) => c.includes(term)).slice(0, 40);
    $("#chem-r").innerHTML = hits.length ? hits.map((c) => `<p><b>${esc(c)}</b>: ${C.compounds[c].map((id) => S.byId.get(String(id))).filter(Boolean).map((x) => `<a href="#e/${x.id}">${esc(x.c || x.n)}</a> <i class="small">${esc(x.n)}</i>`).join(", ")}</p>`).join("")
      : `<p>No species in ${esc(REGION.name)} has a reported compound with that name. LOTUS uses common chemical names; try a shorter part of the name.</p>`;
  };
  $("#chem-f").onsubmit = (ev) => { ev.preventDefault(); history.replaceState(null, "", "#chem/" + encodeURIComponent($("#chem-q").value)); run($("#chem-q").value); };
  if (q) run(q);
}
{
  const _r = route;
  route = function () {
    const [view, ...rest] = (location.hash.slice(1) || "").split("/");
    if (view === "chem") {
      document.querySelectorAll(".view").forEach((v) => v.classList.remove("on"));
      document.querySelectorAll("nav a").forEach((a) => a.classList.toggle("on", a.getAttribute("href") === "#chem"));
      $("#v-chem").classList.add("on"); chemPage(decodeURIComponent(rest.join("/"))); return;
    }
    _r();
  };
}
