/* Ethno Explore: map-first view, modelled on the Decay Atlas layout.
   Side panel: search, filter chips with live counts, layers, and a list of what is in view.
   Map: observation tiles for the filtered species, places, your pins and boundary.
   Tapping a place or the map opens a card over the map; nothing navigates away. */
"use strict";
(function () {
  const E = { on: false, map: null, tiles: null, placeL: {}, pinL: null, polyL: null, osmL: null, sel: null,
    F: null, ids: [], here: [], timer: 0, mode: "" };
  const esc2 = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const st = { get(k, d) { try { const v = localStorage.getItem("ethno:" + k); return v ? JSON.parse(v) : d; } catch (e) { return d; } },
    set(k, v) { try { localStorage.setItem("ethno:" + k, JSON.stringify(v)); } catch (e) {} } };
  const fmt = (n) => Number(n || 0).toLocaleString();

  const USE = [["food", "Food"], ["form", "Made things"], ["material", "Materials"], ["medicine-ethnographic", "Recorded medicine"],
    ["psychoactive", "Psychoactive"], ["ritual-myth", "Ritual and myth"], ["regalia", "Regalia"], ["poison", "Poisons"],
    ["smoking-mixture", "Smoking"], ["fodder", "Fodder"], ["ecological", "Ecological"], ["collecting-hobby", "Collecting"]];
  const KIND = [["plant", "Plants"], ["fungus", "Fungi"], ["lichen", "Lichens"], ["animal/insect", "Insects"], ["animal", "Other animals"],
    ["alga", "Algae"], ["mineral", "Minerals"], ["rock", "Rocks"], ["fossil", "Fossils"], ["earth-material", "Earth materials"]];
  const STAT = [["native", "Native"], ["introduced", "Introduced"], ["threatened", "Threatened"], ["lenape", "Lenape use recorded"], ["eastern", "Eastern Native use"], ["escape", "Introduced useful plants"], ["early", "In early accounts"]];
  const HAZ = [["any", "Any"], ["safe", "Hide hazards"], ["only", "Only hazards"]];
  const EVI = [["d", "Curated or ethnographic"], ["w", "Wikidata"], ["i", "Inherited from group"]];
  const PL = [["Collections", ["collection-institution", "collection-collection", "collection-herbarium"], "#1a3d8f"],
    ["Gardens and estates", ["garden-botanical", "garden-arboretum", "garden", "historic-estate", "monastery", "farm", "nature-center", "reserve", "orchard"], "#2e7d32"],
    ["Former orchards", ["orchard-candidate"], "#c77700"], ["Former farmland", ["farm-candidate"], "#a1887f"],
    ["Fossil localities", ["fossil-locality"], "#8d6e63"], ["Mines and mineral sites", ["mine-or-occurrence", "mineral-locality", "quarry"], "#8a1c12"],
    ["Springs and caves", ["spring", "cave"], "#1f7a8c"], ["Meteorites (falls, finds and hammers)", ["meteorite", "meteorite-fall", "meteorite-find", "meteorite-hammer"], "#5b2a86"],
    ["Battlefields and archaeology", ["battlefield", "archaeological-site", "mound-earthwork"], "#6d4c41"],
    ["Historic places", ["historic-place"], "#7b6d8d"], ["Ghost towns, mills and furnaces", ["ghost-town", "mill-or-furnace-site"], "#5d5d5d"],
    ["Cemeteries", ["cemetery"], "#8e8e7a"], ["Shipwrecks", ["shipwreck"], "#0d47a1"], ["Public land", ["public-land"], "#33691e"],
    ["Contaminated sites", ["superfund"], "#d50000"]];
  const LOOK_ONLY = ["archaeological-site", "mound-earthwork", "battlefield", "shipwreck", "cemetery", "historic-place"];
  const defaults = () => ({ q: "", use: {}, kind: {}, stat: {}, haz: "any", ev: { d: true, w: true, i: false }, obs: true, pl: { 0: true, 1: true, 2: true, 14: true }, base: document.documentElement.getAttribute("data-theme") === "lamplight" ? "glow" : "streets", pins: true });

  function match(x, F, skip) {
    if (F.q) { const q = F.q.toLowerCase(); if (!(x.n.toLowerCase().includes(q) || (x.c || "").toLowerCase().includes(q))) return false; }
    const t = x.t || {};
    const evOK = (v) => F.ev[v[1]];
    if (skip !== "use") { const u = Object.keys(F.use).filter((k) => F.use[k]);
      if (u.length && !Object.entries(t).some(([p, v]) => evOK(v) && u.some((k) => p === "use/" + k || p.startsWith("use/" + k + "/")))) return false; }
    if (skip !== "kind") { const k = Object.keys(F.kind).filter((k) => F.kind[k]);
      if (k.length && !k.some((kk) => kk === "animal" ? (x.k.startsWith("animal") && x.k !== "animal/insect") : (x.k === kk || x.k.startsWith(kk + "/")))) return false; }
    if (skip !== "stat") { const s = Object.keys(F.stat).filter((k) => F.stat[k]);
      if (s.length && !s.some((k) => k === "threatened" ? x.th : k === "lenape" ? (x.mo && Object.values(x.mo.e).some((a) => a.includes("Delaware")))
        : k === "eastern" ? (x.mo && Object.keys(x.mo.e).length)
        : k === "escape" ? (x.k.startsWith("plant") && x.e === "introduced" && Object.keys(t).some((p) => p.startsWith("use/")))
        : k === "early" ? !!x.fh : x.e === k)) return false; }
    if (skip !== "haz" && F.haz !== "any") { const hz = Object.keys(t).some((p) => p.startsWith("hazard/"));
      if (F.haz === "safe" && hz) return false; if (F.haz === "only" && !hz) return false; }
    return true;
  }
  const anyFilter = (F) => F.q || Object.values(F.use).some(Boolean) || Object.values(F.kind).some(Boolean) || Object.values(F.stat).some(Boolean) || F.haz !== "any";

  function build() {
    const el = document.createElement("div");
    el.id = "xapp"; el.className = "xapp"; el.hidden = true;
    el.innerHTML = `
      <aside class="xside">
        <div class="xhead">
          <p class="xnav"><a href="#browse">Ethno</a> · <a href="#browse">Browse</a> · <a href="#wiki">Wiki</a> · <a href="#offline">Offline</a></p>
          <h1>Map <small class="xreg"></small></h1>
          <div class="xbig"><div><b id="xN">…</b>species match</div><div><b id="xV">…</b>seen in this view</div><div><b id="xP">…</b>places in view</div></div>
        </div>
        <div class="xscroll">
          <div class="xsec"><input id="xq" type="search" placeholder="Search by common or scientific name" autocomplete="off">
            <p class="xrow"><button type="button" class="xbtn" id="xReset">Clear filters</button><button type="button" class="xbtn ghost" id="xFit">Whole region</button><button type="button" class="xbtn ghost" id="xLoc">Where am I</button></p></div>
          <div class="xsec"><h2>What it is used for</h2><div class="chips" id="xUse"></div></div>
          <div class="xsec"><h2>What it is</h2><div class="chips" id="xKind"></div></div>
          <div class="xsec"><h2>Status and people</h2><div class="chips" id="xStat"></div></div>
          <div class="xsec"><h2>Hazards</h2><div class="seg" id="xHaz"></div></div>
          <details class="xsec"><summary>Which evidence counts</summary><div class="chips" id="xEv"></div>
            <p class="xnote">Inherited tags come from a claim about a whole group, such as every oak. They are off by default.</p></details>
          <div class="xsec"><h2>Layers</h2>
            <p class="xrow" id="xBase"></p>
            <label class="tog"><input type="checkbox" id="xObs"> Observations of matching species (iNaturalist)</label>
            <div class="chips" id="xPl"></div>
            <label class="tog"><input type="checkbox" id="xPins"> My pins and boundary</label>
            <p class="xrow"><button type="button" class="xbtn ghost" id="xOsm">Orchards, gardens and fruit trees here (OpenStreetMap)</button></p>
            <p class="xrow"><button type="button" class="xbtn ghost" id="xDraw">Draw boundary</button><button type="button" class="xbtn ghost" id="xPin">Add a pin</button></p>
            <p class="xnote" id="xLayNote"></p></div>
          <div class="xsec"><h2 id="xListH">Seen in this view</h2><ul class="xlist" id="xList"></ul><p class="xnote" id="xListNote"></p></div>
          <div class="xsec"><h2>Places in this view</h2><ul class="xlist" id="xPlist"></ul></div>
        </div>
      </aside>
      <div class="xmapwrap"><div id="xmap"></div><div class="xcard" id="xcard" hidden></div><div class="xstatus" id="xstatus"></div></div>`;
    document.body.appendChild(el);
  }

  function chipRow(id, list, obj, counts) {
    document.getElementById(id).innerHTML = list.map(([k, l]) =>
      `<button type="button" class="chip" data-k="${esc2(k)}" aria-pressed="${!!obj[k]}">${esc2(l)}${counts ? ` <small>${fmt(counts[k])}</small>` : ""}</button>`).join("");
  }
  function counts(field, list) {
    const c = {}; const F = E.F;
    for (const [k] of list) {
      const G = JSON.parse(JSON.stringify(F)); G[field] = { [k]: true };
      c[k] = S.entries.reduce((n, x) => n + (match(x, G) ? 1 : 0), 0);
    }
    return c;
  }
  function render() {
    const F = E.F;
    chipRow("xUse", USE, F.use, counts("use", USE));
    chipRow("xKind", KIND, F.kind, counts("kind", KIND));
    chipRow("xStat", STAT, F.stat, counts("stat", STAT));
    chipRow("xEv", EVI, F.ev);
    document.getElementById("xHaz").innerHTML = HAZ.map(([k, l]) => `<button type="button" data-k="${k}" aria-pressed="${F.haz === k}">${l}</button>`).join("");
    document.getElementById("xPl").innerHTML = PL.map(([l, types, col], i) => {
      const n = (X.places || []).filter((p) => types.includes(p.type)).length;
      return `<button type="button" class="chip" data-k="${i}" aria-pressed="${!!F.pl[i]}"><span class="dot" style="background:${col}"></span>${esc2(l)} <small>${fmt(n)}</small></button>`; }).join("");
    document.getElementById("xObs").checked = F.obs; document.getElementById("xPins").checked = F.pins;
    document.getElementById("xq").value = F.q;
    const set = S.entries.filter((x) => match(x, F));
    E.set = set;
    E.ids = set.filter((x) => typeof x.id === "number").sort((a, b) => (b.o || 0) - (a.o || 0)).map((x) => x.id);
    document.getElementById("xN").textContent = fmt(set.length);
    st.set("explore", F);
    drawBase(); drawObs(); drawPlaces(); drawPins(); refreshHere();
  }
  const BASES = [["streets", "Streets"], ["relief", "Streets and relief"], ["imhof", "Relief only"], ["topo", "Topographic"], ["glow", "Night glow"]];
  function drawBase() {
    document.getElementById("xBase").innerHTML = `<span class="seg">${BASES.map(([k, l]) => `<button type="button" data-base="${k}" aria-pressed="${E.F.base === k}">${l}</button>`).join("")}</span>`;
    if (E.baseKey === E.F.base) return;
    for (const l of E.baseLayers || []) E.map.removeLayer(l);
    const osm = () => L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", { maxZoom: 19, attribution: "&copy; OpenStreetMap contributors · observations &copy; iNaturalist" });
    const b = E.F.base;
    E.baseLayers = b === "topo" ? [L.tileLayer("https://{s}.tile.opentopomap.org/{z}/{x}/{y}.png", { maxZoom: 17, subdomains: "abc", attribution: "&copy; OpenStreetMap contributors, SRTM · style &copy; OpenTopoMap (CC BY-SA)" })]
      : b === "imhof" ? [L.gridLayer.relief({ attribution: "Relief from Terrarium elevation tiles (AWS Open Data)" })]
      : b === "relief" ? [osm(), L.gridLayer.relief({ overlay: true, opacity: 0.55, className: "relief-mult", attribution: "Relief: Terrarium elevation" })]
      : b === "glow" ? [L.gridLayer.relief({ glow: true, attribution: "Contours from Terrarium elevation tiles (AWS Open Data)" }),
          L.tileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Base/MapServer/tile/{z}/{y}/{x}", { maxZoom: 16, className: "glowroads", attribution: "Streets: Esri, HERE, Garmin, &copy; OpenStreetMap contributors · observations &copy; iNaturalist" }),
          L.tileLayer("https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Reference/MapServer/tile/{z}/{y}/{x}", { maxZoom: 16, className: "glowlabels" })]
      : [osm()];
    E.baseLayers.forEach((l, i) => { l.addTo(E.map); l.setZIndex(i - 2); });
    E.baseKey = b;
  }

  function drawObs() {
    if (E.tiles) { E.map.removeLayer(E.tiles); E.tiles = null; }
    const note = document.getElementById("xLayNote");
    if (!E.F.obs) { note.textContent = ""; return; }
    if (!anyFilter(E.F)) { note.textContent = "Select a use, kind or status to see where those species have been observed."; return; }
    const ids = E.ids.slice(0, 250);
    if (!ids.length) { note.textContent = "No living species match these filters."; return; }
    const q = `taxon_id=${ids.join(",")}&verifiable=true&color=%232f6b2a`;
    E.tiles = L.layerGroup([
      L.tileLayer(`https://api.inaturalist.org/v1/grid/{z}/{x}/{y}.png?${q}`, { maxZoom: 10, opacity: 0.75 }),
      L.tileLayer(`https://api.inaturalist.org/v1/points/{z}/{x}/{y}.png?${q}`, { minZoom: 11, maxZoom: 19 })]).addTo(E.map);
    note.textContent = E.ids.length > 250 ? `Showing observations of the 250 most-recorded of ${fmt(E.ids.length)} matching species. Narrow the filters to see the rest.` : `Showing observations of ${fmt(ids.length)} species. Select a spot on the map to see what was found there.`;
  }

  function drawPlaces() {
    for (const k in E.placeL) E.map.removeLayer(E.placeL[k]);
    E.placeL = {};
    PL.forEach(([l, types, col], i) => {
      if (!E.F.pl[i]) return;
      E.placeL[i] = L.layerGroup((X.places || []).filter((p) => types.includes(p.type)).map((p) =>
        L.circleMarker([p.lat, p.lng], { renderer: E.r, radius: p.type === "meteorite-hammer" ? 9 : 5, color: p.type === "meteorite-hammer" ? "#000" : col, weight: p.type === "meteorite-hammer" ? 3 : 1.5, fillColor: col, fillOpacity: 0.55 })
          .on("click", (e) => { L.DomEvent.stop(e); placeCard(p); }))).addTo(E.map);
    });
    listPlaces();
  }
  function drawPins() {
    if (E.pinL) E.map.removeLayer(E.pinL);
    E.pinL = L.layerGroup().addTo(E.map);
    if (!E.F.pins) return;
    for (const p of st.get("pins", [])) L.circleMarker([p.lat, p.lng], { radius: 7, color: "#1a3d8f", weight: 3, fillColor: "#fff", fillOpacity: 1 })
      .on("click", (e) => { L.DomEvent.stop(e); card(`<h3>${esc2(p.label)}</h3><p>${esc2(p.note || "")}</p><p class="xnote">Your pin, ${esc2((p.at || "").slice(0, 10))}</p>`); }).addTo(E.pinL);
    const b = st.get("boundary", null);
    if (b) L.polygon(b, { color: "#8a1c12", weight: 2, fill: false }).addTo(E.pinL);
  }

  function card(html) {
    const c = document.getElementById("xcard");
    c.innerHTML = `<button type="button" class="xclose" aria-label="Close">×</button>${html}`;
    c.hidden = false;
    c.querySelector(".xclose").onclick = () => { c.hidden = true; };
  }
  function tagChips(x, n = 8) {
    return Object.entries(x.t || {}).filter(([p, v]) => (p.startsWith("use/") || p.startsWith("hazard/")) && E.F.ev[v[1]])
      .slice(0, n).map(([p]) => `<span class="tag ${p.startsWith("hazard/") ? "hz" : ""}">${esc2(label(p))}</span>`).join(" ");
  }
  function entryCard(x, extra = "") {
    card(`<p class="xnote">${esc2(x.k)}${x.e ? " · " + x.e : ""}${x.th ? " · threatened" : ""}</p>
      <h3>${x.c ? esc2(x.c) + " " : ""}<i>${esc2(x.n)}</i></h3><p>${tagChips(x, 12) || '<span class="xnote">No tags yet.</span>'}</p>
      ${x.ph && typeof sparkSVG === "function" ? `<p>${sparkSVG(x.ph, 120, 24)}<br><span class="xnote">Most observed: ${peakMonths(x.ph)}</span></p>` : ""}
      ${x.mo ? `<p class="xnote">${x.mo.n} recorded Native American uses (Moerman 1998).</p>` : ""}${extra}
      <p class="xrow"><a class="xbtn" href="#e/${x.id}">Full page</a>${typeof x.id === "number" ? `<button type="button" class="xbtn ghost" id="xOnly">Show only this species</button>` : ""}</p>`);
    const b = document.getElementById("xOnly");
    if (b) b.onclick = () => { E.F = Object.assign(defaults(), { q: x.n, pl: E.F.pl, obs: true, ev: E.F.ev }); render(); };
  }
  function placeCard(p) {
    const bits = [];
    if (p.formation) bits.push(["Formation", p.formation]); if (p.age) bits.push(["Age", p.age]);
    if (p.n_taxa) bits.push(["Fossil records", p.n_taxa]); if (p.commodities) bits.push(["Commodities", p.commodities.join(", ")]);
    if (p.minerals) bits.push(["Minerals", p.minerals.slice(0, 30).join(", ")]); if (p.specimens) bits.push(["Specimens", fmt(p.specimens)]);
    if (p.status) bits.push(["Status", p.status]); if (p.city) bits.push(["Town", p.city]);
    const met = String(p.type).startsWith("meteorite-");
    if (met) { bits.push(["Fall or find", p.type === "meteorite-find" ? "Found on the ground" : "Seen to fall"]); if (p.year) bits.push(["Year", p.year]); if (p.class) bits.push(["Class", p.class]);
      if (p.mass_g) bits.push(["Mass recovered", p.mass_g >= 1000 ? (p.mass_g / 1000).toLocaleString() + " kg" : p.mass_g + " g"]); if (p.struck) bits.push(["Hammer: struck", p.struck]); }
    const mq = encodeURIComponent(String(p.name).replace(/ \(.*\)/, "") + " meteorite");
    card(`<p class="xnote">${esc2(p.type.replace(/-/g, " "))}</p><h3>${esc2(p.name)}</h3>
      <table>${bits.map(([k, v]) => `<tr><th>${esc2(k)}</th><td>${esc2(v)}</td></tr>`).join("")}</table>
      <p class="xrow">${p.url ? `<a class="xbtn" href="${esc2(p.url)}" target="_blank" rel="noopener">Source record</a>` : ""}
      <a class="xbtn ghost" href="https://www.google.com/maps/search/?api=1&query=${p.lat},${p.lng}" target="_blank" rel="noopener">Satellite and directions</a></p>
      ${LOOK_ONLY.includes(p.type) ? `<p class="xnote"><b>Look, don't dig.</b> Collecting, digging or metal detecting at archaeological sites, battlefields, cemeteries and wrecks is illegal on most public land and harms the record.</p>` : ""}
      ${met ? `<p class="xrow"><a class="xbtn ghost" href="https://en.wikipedia.org/w/index.php?search=${mq}" target="_blank" rel="noopener">Wikipedia</a>${p.hammer_src ? `<a class="xbtn ghost" href="${esc2(p.hammer_src)}" target="_blank" rel="noopener">Hammer source</a>` : ""}<a class="xbtn ghost" href="https://www.google.com/search?q=${mq}+strewnfield" target="_blank" rel="noopener">Strewnfield maps</a></p>
        <p class="xnote">Map point from the Meteoritical Bulletin, via NASA's Meteorite Landings data; older points are rounded. Meteorites found on US federal land belong to the government; elsewhere ask the landowner.</p>` : ""}
      ${p.type === "superfund" ? `<p class="xnote warn"><b>Contaminated site.</b> Do not forage plants, fungi or animals on or downstream of it.</p>` : ""}
      ${p.basis ? `<p class="xnote">Why it is a candidate: ${esc2(p.basis)}</p>` : ""}
      <p class="xnote">A place on this map is not permission to enter or collect.</p>`);
  }

  async function refreshHere() {
    clearTimeout(E.timer);
    E.timer = setTimeout(async () => {
      const list = document.getElementById("xList"), note = document.getElementById("xListNote");
      listPlaces();
      if (E.map.getZoom() < 9) { list.innerHTML = ""; note.textContent = "Zoom in to a county or closer to list the matching species seen here."; document.getElementById("xV").textContent = "–"; return; }
      const b = E.map.getBounds();
      const u = `https://api.inaturalist.org/v1/observations/species_counts?verifiable=true&per_page=500&swlat=${b.getSouth()}&swlng=${b.getWest()}&nelat=${b.getNorth()}&nelng=${b.getEast()}`;
      note.textContent = "Loading…";
      let d;
      try { d = await (await fetch(u)).json(); } catch (e) { note.textContent = "Needs a connection to list species in view."; return; }
      const inSet = new Set(E.ids);
      const rows = d.results.filter((r) => inSet.has(r.taxon.id) || !anyFilter(E.F)).map((r) => [S.byId.get(String(r.taxon.id)), r.count]).filter(([x]) => x);
      E.here = rows;
      document.getElementById("xV").textContent = fmt(rows.length);
      list.innerHTML = rows.slice(0, 150).map(([x, n]) => `<li><button type="button" data-id="${x.id}"><span class="t">${esc2(x.c || x.n)}</span> <small>${fmt(n)} obs.</small><br><span class="s"><i>${esc2(x.n)}</i> ${tagChips(x, 4)}</span></button></li>`).join("")
        || `<li class="xnote">Nothing matching has been recorded in this view. Zoom out or change the filters.</li>`;
      note.textContent = d.total_results > 500 ? "Counts cover the 500 most-observed species in this view." : "";
    }, 450);
  }
  function listPlaces() {
    const b = E.map.getBounds(); const out = [];
    PL.forEach(([l, types, col], i) => { if (!E.F.pl[i]) return;
      for (const p of X.places || []) if (types.includes(p.type) && b.contains([p.lat, p.lng])) out.push([p, col]); });
    document.getElementById("xP").textContent = fmt(out.length);
    E.vplaces = out;
    document.getElementById("xPlist").innerHTML = out.slice(0, 80).map(([p, col], i) => `<li><button type="button" data-p="${i}"><span class="dot" style="background:${col}"></span><span class="t">${esc2(p.name)}</span><br><span class="s">${esc2(p.type.replace(/-/g, " "))}</span></button></li>`).join("")
      || `<li class="xnote">No places of the chosen kinds in this view.</li>`;
  }

  async function mapClick(e) {
    if (E.mode === "draw") { E.pts.push([e.latlng.lat, e.latlng.lng]); if (E.line) E.map.removeLayer(E.line); E.line = L.polyline(E.pts, { color: "#8a1c12", dashArray: "4" }).addTo(E.map); return; }
    if (E.mode === "pin") { E.mode = ""; card(`<h3>New pin</h3><p><label>Label <input id="xpl"></label></p><p><label>Note <input id="xpn"></label></p><p class="xrow"><button type="button" class="xbtn" id="xps">Save pin</button></p>`);
      document.getElementById("xps").onclick = () => { const P = st.get("pins", []); P.push({ lat: e.latlng.lat, lng: e.latlng.lng, label: document.getElementById("xpl").value || "My pin", note: document.getElementById("xpn").value, at: new Date().toISOString() }); st.set("pins", P); document.getElementById("xcard").hidden = true; drawPins(); }; return; }
    if (!E.F.obs || !anyFilter(E.F) || E.map.getZoom() < 11) return;
    const ids = E.ids.slice(0, 250).join(",");
    card(`<p class="xnote">Looking for observations near this spot…</p>`);
    try {
      const d = await (await fetch(`https://api.inaturalist.org/v1/observations?taxon_id=${ids}&lat=${e.latlng.lat}&lng=${e.latlng.lng}&radius=0.4&verifiable=true&per_page=40&order_by=observed_on`)).json();
      const flags = st.get("flags", {});
      card(`<h3>Within 400 m of here</h3>${d.results.length ? `<ul class="xlist">${d.results.map((o) => { const x = S.byId.get(String(o.taxon && o.taxon.id));
        return `<li><span class="t">${esc2(x ? (x.c || x.n) : (o.taxon ? o.taxon.name : "?"))}</span> <small>${esc2(o.observed_on || "")}${o.obscured ? " · location obscured" : ""}${flags[o.id] ? " · you flagged not here" : ""}</small><br>
        <span class="s">${x ? `<a href="#e/${x.id}">Entry</a> · ` : ""}<a href="https://www.inaturalist.org/observations/${o.id}" target="_blank" rel="noopener">Observation</a> · <a href="#" data-flag="${o.id}">${flags[o.id] ? "Remove not-here flag" : "Not here any more"}</a></span></li>`; }).join("")}</ul>`
        : `<p class="xnote">No matching observations within 400 m.</p>`}`);
      document.getElementById("xcard").onclick = (ev) => { const a = ev.target.closest("[data-flag]"); if (!a) return; ev.preventDefault();
        const F2 = st.get("flags", {}); const id = a.dataset.flag; if (F2[id]) delete F2[id]; else F2[id] = { at: new Date().toISOString() }; st.set("flags", F2);
        a.textContent = F2[id] ? "Remove not-here flag" : "Not here any more"; };
    } catch (err) { card(`<p class="xnote">Needs a connection.</p>`); }
  }

  async function osm() {
    if (E.map.getZoom() < 12) { status("Zoom in to town level first."); return; }
    const b = E.map.getBounds(), bb = `${b.getSouth()},${b.getWest()},${b.getNorth()},${b.getEast()}`;
    const q = `[out:json][timeout:25];(nwr["landuse"="orchard"](${bb});nwr["leisure"="garden"](${bb});nwr["landuse"="allotments"](${bb});node["natural"="tree"]["produce"](${bb});node["natural"="tree"]["genus"~"Juglans|Carya|Castanea|Malus|Prunus|Pyrus|Morus|Diospyros|Asimina|Corylus"](${bb});nwr["landuse"="cemetery"](${bb}););out center 400;`;
    status("Asking OpenStreetMap…");
    try {
      const d = await (await fetch("https://overpass-api.de/api/interpreter", { method: "POST", body: "data=" + encodeURIComponent(q) })).json();
      if (E.osmL) E.map.removeLayer(E.osmL);
      E.osmL = L.layerGroup(d.elements.map((e) => { const lat = e.lat ?? e.center?.lat, lng = e.lon ?? e.center?.lon, t = e.tags || {};
        return lat == null ? null : L.circleMarker([lat, lng], { renderer: E.r, radius: 4, color: "#ef6c00", weight: 1, fillOpacity: 0.85 })
          .on("click", (ev) => { L.DomEvent.stop(ev); card(`<p class="xnote">OpenStreetMap</p><h3>${esc2(t.name || t.landuse || t.leisure || t.natural)}</h3><p>${esc2([t.landuse || t.leisure || t.natural, t.species || t.genus || t.produce].filter(Boolean).join(" · "))}</p><p><a class="xbtn" href="https://www.openstreetmap.org/${e.type}/${e.id}" target="_blank" rel="noopener">Record</a></p>`); }); }).filter(Boolean)).addTo(E.map);
      status(`${d.elements.length} OpenStreetMap features (orange).`);
    } catch (e) { status("OpenStreetMap could not be reached."); }
  }
  function status(t) { document.getElementById("xstatus").textContent = t; }

  function wire() {
    const el = document.getElementById("xapp");
    el.addEventListener("click", (ev) => {
      const bb = ev.target.closest("[data-base]"); if (bb) { E.F.base = bb.dataset.base; render(); return; }
      const c = ev.target.closest(".chip, #xHaz button, .xlist button"); if (!c) return;
      const F = E.F, host = c.parentElement.id, k = c.dataset.k;
      if (host === "xUse") F.use[k] = !F.use[k]; else if (host === "xKind") F.kind[k] = !F.kind[k];
      else if (host === "xStat") F.stat[k] = !F.stat[k]; else if (host === "xEv") F.ev[k] = !F.ev[k];
      else if (host === "xHaz") F.haz = k; else if (host === "xPl") F.pl[k] = !F.pl[k];
      else if (c.dataset.id) { const x = S.byId.get(c.dataset.id); if (x) entryCard(x); return; }
      else if (c.dataset.p) { const [p] = E.vplaces[+c.dataset.p]; E.map.setView([p.lat, p.lng], Math.max(E.map.getZoom(), 13)); placeCard(p); return; }
      else return;
      render();
    });
    let qt; document.getElementById("xq").oninput = (e) => { clearTimeout(qt); qt = setTimeout(() => { E.F.q = e.target.value.trim(); render(); }, 300); };
    document.getElementById("xReset").onclick = () => { E.F = defaults(); render(); };
    document.getElementById("xFit").onclick = () => { const b = REGION.bbox; E.map.fitBounds([[b[1], b[0]], [b[3], b[2]]]); };
    document.getElementById("xLoc").onclick = () => E.map.locate({ setView: true, maxZoom: 14 });
    document.getElementById("xObs").onchange = (e) => { E.F.obs = e.target.checked; render(); };
    document.getElementById("xPins").onchange = (e) => { E.F.pins = e.target.checked; render(); };
    document.getElementById("xOsm").onclick = osm;
    document.getElementById("xPin").onclick = () => { E.mode = "pin"; status("Tap the map where the pin goes."); };
    document.getElementById("xDraw").onclick = (ev) => {
      if (E.mode !== "draw") { E.mode = "draw"; E.pts = []; ev.target.textContent = "Finish boundary"; status("Tap points around the area, then press Finish boundary."); return; }
      E.mode = ""; ev.target.textContent = "Draw boundary"; if (E.line) { E.map.removeLayer(E.line); E.line = null; }
      if (E.pts.length >= 3) { st.set("boundary", E.pts); status("Boundary saved."); } else status("A boundary needs at least three points.");
      drawPins();
    };
    E.map.on("moveend", refreshHere);
    E.map.on("click", mapClick);
    E.map.on("locationerror", () => status("Location is not available."));
  }

  async function show() {
    await loadExtra();
    if (!document.getElementById("xapp")) {
      build();
      E.map = L.map("xmap", { zoomControl: true }).setView(st.get("explore-view-" + REGION.id, [(REGION.bbox[1] + REGION.bbox[3]) / 2, (REGION.bbox[0] + REGION.bbox[2]) / 2]), st.get("explore-zoom-" + REGION.id, 8));
      E.r = L.canvas({ padding: 0.3 });
      L.control.scale({ imperial: true }).addTo(E.map);
      E.map.on("moveend", () => { st.set("explore-view-" + REGION.id, [E.map.getCenter().lat, E.map.getCenter().lng]); st.set("explore-zoom-" + REGION.id, E.map.getZoom()); });
      E.F = Object.assign(defaults(), st.get("explore", {}));
      if (!E.F.base) E.F.base = "streets";
      wire();
    }
    document.getElementById("xapp").hidden = false; document.body.classList.add("xon");
    document.querySelector(".xreg").textContent = REGION.name;
    E.on = true; render();
    setTimeout(() => E.map.invalidateSize(), 60);
  }
  function hide() { const el = document.getElementById("xapp"); if (el) el.hidden = true; document.body.classList.remove("xon"); E.on = false; }

  const prev = route;
  route = function () {
    const v = (location.hash.slice(1) || "browse").split("/")[0];
    if (v === "map" || v === "places") { document.querySelectorAll(".view").forEach((s) => s.classList.remove("on")); show(); return; }
    hide(); prev();
  };
  // "Show on map" from Browse, Lists and entry pages: carry the chosen species into the map filters.
  setMapSet = function (items, name) {
    E.pendingIds = items.filter((x) => typeof x.id === "number").map((x) => x.id);
    E.F = Object.assign(defaults(), { q: items.length === 1 ? items[0].n : "" });
    if (items.length > 1) { const tg = document.getElementById("f-tag").value; if (tg && tg.startsWith("use/")) E.F.use[tg.split("/")[1]] = true; }
  };
})();
