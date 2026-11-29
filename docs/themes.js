/* Ethno themes: default leaf theme, seasons, season x ecotype, hidden themes and a final theme.
   Hidden themes live in docs/themes/hyphae/ and are loaded only once found. */
"use strict";
(function () {
  const T = {
    get(k, d) { try { const v = localStorage.getItem("ethno:" + k); return v ? JSON.parse(v) : d; } catch (e) { return d; } },
    set(k, v) { try { localStorage.setItem("ethno:" + k, JSON.stringify(v)); } catch (e) {} },
  };
  const enc = (svg) => `url("data:image/svg+xml,${encodeURIComponent(svg)}")`;

  /* ---------- patterns (drawn in the page margins, behind the text column) ---------- */
  const PAT = {
    leaf: (c) => `<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64" viewBox="0 0 64 64"><g fill="none" stroke="${c}" stroke-width="1.2" opacity=".5"><path d="M10 40 C10 22 26 12 38 12 C38 26 28 40 10 40 Z"/><path d="M10 40 L34 16"/><path d="M42 58 C44 46 54 40 62 40 C60 50 52 58 42 58 Z"/><path d="M42 58 L58 44"/></g></svg>`,
    pine: (c) => `<svg xmlns="http://www.w3.org/2000/svg" width="48" height="48" viewBox="0 0 48 48"><g stroke="${c}" stroke-width="1" opacity=".55" fill="none"><path d="M8 40 L20 8 M12 40 L20 8 M16 40 L20 8"/><path d="M32 44 L40 18 M36 44 L40 18 M40 44 L40 18"/></g></svg>`,
    marsh: (c) => `<svg xmlns="http://www.w3.org/2000/svg" width="40" height="40" viewBox="0 0 40 40"><g stroke="${c}" stroke-width="1" opacity=".55" fill="none"><path d="M6 40 C8 26 6 14 2 4"/><path d="M14 40 C14 28 16 16 22 6"/><path d="M26 40 C26 30 30 22 36 18"/></g></svg>`,
    oak: (c) => `<svg xmlns="http://www.w3.org/2000/svg" width="72" height="72" viewBox="0 0 72 72"><g fill="none" stroke="${c}" stroke-width="1.2" opacity=".5"><path d="M36 64 L36 50 C26 52 22 46 26 42 C18 42 18 34 24 32 C18 28 22 20 28 22 C26 14 34 10 36 16 C38 10 46 14 44 22 C50 20 54 28 48 32 C54 34 54 42 46 42 C50 46 46 52 36 50"/></g></svg>`,
    basalt: (c) => `<svg xmlns="http://www.w3.org/2000/svg" width="56" height="48" viewBox="0 0 56 48"><g fill="none" stroke="${c}" stroke-width="1" opacity=".5"><path d="M14 0 L28 8 L28 24 L14 32 L0 24 L0 8 Z"/><path d="M42 16 L56 24 L56 40 L42 48 L28 40 L28 24 Z"/></g></svg>`,
    bog: (c) => `<svg xmlns="http://www.w3.org/2000/svg" width="36" height="36" viewBox="0 0 36 36"><g fill="${c}" opacity=".35"><circle cx="6" cy="6" r="2.5"/><circle cx="20" cy="12" r="1.8"/><circle cx="30" cy="28" r="2.8"/><circle cx="10" cy="26" r="1.5"/></g></svg>`,
  };
  /* ---------- palettes ---------- */
  const PAL = {
    leaf:   { paper: "#f7f9f2", ink: "#1d2a1a", rule: "#bccbb0", link: "#2f6b2a", visited: "#5b4a1f", warn: "#8a1c12", margin: "#e3ecd6", pat: "#5f8f4e" },
    spring: { paper: "#fbfcf3", ink: "#22301c", rule: "#cfdcb9", link: "#3d7d2a", visited: "#8a4f7a", warn: "#a1271b", margin: "#eef5d9", pat: "#c58fb0" },
    summer: { paper: "#f6f8ef", ink: "#16240f", rule: "#b4c79c", link: "#1f5a1a", visited: "#7a5a0f", warn: "#8a1c12", margin: "#d8e6c0", pat: "#3f7a33" },
    autumn: { paper: "#fbf5ea", ink: "#2b1d10", rule: "#d9c3a0", link: "#8a3f0f", visited: "#5c3a1a", warn: "#7a1010", margin: "#f0dcc0", pat: "#b5651d" },
    winter: { paper: "#f4f6f7", ink: "#1b2329", rule: "#c3ccd2", link: "#1f4d5c", visited: "#4a3d6b", warn: "#8a1c12", margin: "#dde4e8", pat: "#2e5d4b" },
  };
  const ECO = { leaf: "Leaf litter", pine: "Pine Barrens", marsh: "Salt marsh", oak: "Highlands oak forest", basalt: "Basalt ridge", bog: "Sphagnum bog" };
  const SEASON_OF = (m) => (m >= 2 && m <= 4 ? "spring" : m >= 5 && m <= 7 ? "summer" : m >= 8 && m <= 10 ? "autumn" : "winter");

  /* ---------- hidden themes: name -> [label, css file, hint] ---------- */
  const HIDDEN = {
    "fly-agaric":   ["Fly agaric", "themes/hyphae/a9f1.css", "A red cap with white warts"],
    "fluorescent":  ["Shortwave", "themes/hyphae/b27c.css", "A stone that glows green in the dark"],
    "foxfire":      ["Foxfire", "themes/hyphae/c3e0.css", "A mushroom that glows on its own"],
    "nineties":     ["1997", "themes/hyphae/d415.css", "Knock on the sign seven times"],
    "bog-iron":     ["Bog iron", "themes/hyphae/e58b.css", "What the furnaces at Batsto ate"],
    "amber":        ["Amber", "themes/hyphae/f6d2.css", "An insect, held for ninety million years"],
    "brood":        ["Brood", "themes/hyphae/0a7e.css", "Seventeen years underground"],
    "herbarium":    ["Herbarium", "themes/hyphae/1b93.css", "Look in five drawers of specimens"],
    "cartographer": ["Cartographer", "themes/hyphae/2c48.css", "Draw a line around something"],
  };
  const FINAL = ["Mycelium", "themes/hyphae/ff00.css"];
  const STYLES = { unigrid: ["Unigrid (park brochure)", "themes/styles/unigrid.css"], topo: ["Topographic (USGS quad)", "themes/styles/topo.css"],
    night: ["Night (red light)", "themes/styles/night.css"], lamplight: ["Lamplight (backlit)", "themes/styles/lamplight.css"] };

  const found = () => T.get("found", {});
  function unlock(key) {
    const f = found();
    if (f[key]) return;
    f[key] = new Date().toISOString();
    T.set("found", f);
    toast(`Theme found: ${HIDDEN[key][0]}. ${Object.keys(f).length} of ${Object.keys(HIDDEN).length}.`);
    if (Object.keys(HIDDEN).every((k) => f[k])) setTimeout(() => toast("Every hidden theme found. Mycelium is open."), 2500);
    renderPicker();
  }
  function toast(msg) {
    const d = document.createElement("div");
    d.textContent = msg;
    d.style.cssText = "position:fixed;left:50%;bottom:1.2em;transform:translateX(-50%);background:var(--ink);color:var(--paper);padding:.5em .9em;font:14px Verdana,sans-serif;z-index:9999;max-width:90vw";
    document.body.appendChild(d);
    setTimeout(() => d.remove(), 3500);
  }

  /* ---------- apply ---------- */
  let cssLink = null;
  function setVars(p, patKey) {
    const r = document.documentElement.style;
    r.setProperty("--paper", p.paper); r.setProperty("--ink", p.ink); r.setProperty("--rule", p.rule);
    r.setProperty("--link", p.link); r.setProperty("--visited", p.visited); r.setProperty("--warn", p.warn);
    document.documentElement.style.background = `${p.margin} ${enc(PAT[patKey](p.pat))}`;
    document.body.style.background = p.paper;
  }
  function apply(choice) {
    if (cssLink) { cssLink.remove(); cssLink = null; }
    document.documentElement.removeAttribute("data-theme");
    document.documentElement.style.cssText = "";
    document.body.style.background = "";
    const [kind, a, b] = (choice || "leaf").split(":");
    if (kind === "leaf") setVars(PAL.leaf, "leaf");
    else if (kind === "season") { const s = a === "auto" ? SEASON_OF(new Date().getMonth()) : a; setVars(PAL[s], b || "leaf"); }
    else if (kind === "plain") { /* original paper look */ }
    else if (kind === "style" && STYLES[a]) {
      const file = STYLES[a][1];
      if (window.ETHNO_FILES && window.ETHNO_FILES[file]) { cssLink = document.createElement("style"); cssLink.textContent = window.ETHNO_FILES[file]; }
      else { cssLink = document.createElement("link"); cssLink.rel = "stylesheet"; cssLink.href = file; }
      document.head.appendChild(cssLink); document.documentElement.setAttribute("data-theme", a);
    }
    else if (kind === "hidden" && (found()[a] || (a === "mycelium" && finalOpen()))) {
      const file = a === "mycelium" ? FINAL[1] : HIDDEN[a][1];
      if (window.ETHNO_FILES && window.ETHNO_FILES[file]) {   // single-file offline build
        cssLink = document.createElement("style"); cssLink.textContent = window.ETHNO_FILES[file];
      } else { cssLink = document.createElement("link"); cssLink.rel = "stylesheet"; cssLink.href = file; }
      document.head.appendChild(cssLink);
      document.documentElement.setAttribute("data-theme", a);
    } else setVars(PAL.leaf, "leaf");
    T.set("theme", choice);
  }
  const finalOpen = () => Object.keys(HIDDEN).every((k) => found()[k]);

  /* ---------- picker (in the footer) ---------- */
  function renderPicker() {
    let box = document.getElementById("theme-box");
    if (!box) {
      box = document.createElement("div"); box.id = "theme-box";
      document.querySelector("footer").prepend(box);
    }
    const cur = T.get("theme", "leaf");
    const [kind, a, b] = cur.split(":");
    const f = found(), n = Object.keys(f).length;
    const opts = [["leaf", "Leaf (default)"], ["season:auto", "Season (changes with the month)"], ["season:spring", "Spring"], ["season:summer", "Summer"],
      ["season:autumn", "Autumn"], ["season:winter", "Winter"], ["plain", "Plain paper"]]
      .concat(Object.entries(STYLES).map(([k, v]) => [`style:${k}`, v[0]]))
      .concat(Object.entries(HIDDEN).filter(([k]) => f[k]).map(([k, v]) => [`hidden:${k}`, v[0]]))
      .concat(finalOpen() ? [["hidden:mycelium", "Mycelium"]] : []);
    const selVal = kind === "season" ? `season:${a}` : cur;
    box.innerHTML = `<p class="small"><label>Theme <select id="theme-sel">${opts.map(([v, l]) => `<option value="${v}" ${v === selVal ? "selected" : ""}>${l}</option>`).join("")}</select></label>
      <label ${kind === "season" ? "" : "hidden"}>Ecotype <select id="eco-sel">${Object.entries(ECO).map(([k, l]) => `<option value="${k}" ${k === (b || "leaf") ? "selected" : ""}>${l}</option>`).join("")}</select></label>
      <span title="${Object.entries(HIDDEN).filter(([k]) => !f[k]).map(([, v]) => v[2]).join(" · ")}">Hidden themes found: ${n} of ${Object.keys(HIDDEN).length}</span></p>`;
    box.querySelector("#theme-sel").onchange = (ev) => { let v = ev.target.value; if (v.startsWith("season:")) v += ":" + (box.querySelector("#eco-sel").value || "leaf"); apply(v); renderPicker(); };
    box.querySelector("#eco-sel").onchange = (ev) => { const s = box.querySelector("#theme-sel").value; apply(`${s}:${ev.target.value}`); };
  }

  /* ---------- triggers ---------- */
  const ENTRY_EGGS = { "Amanita muscaria": "fly-agaric", "Omphalotus illudens": "foxfire", "Panellus stipticus": "foxfire",
    "Magicicada septendecim": "brood", "Willemite": "fluorescent", "Bog iron": "bog-iron", "Cretaceous amber": "amber" };
  const specSeen = new Set(T.get("spec-seen", []));
  function onHash() {
    const h = location.hash;
    if (!h.startsWith("#e/")) return;
    setTimeout(() => {
      const name = (document.querySelector("#v-entry h2 span") || {}).textContent || "";
      if (ENTRY_EGGS[name]) unlock(ENTRY_EGGS[name]);
      if (document.getElementById("e-spec")) {
        specSeen.add(h); T.set("spec-seen", [...specSeen]);
        if (specSeen.size >= 5) unlock("herbarium");
      }
    }, 400);
  }
  window.addEventListener("hashchange", onHash);
  let knocks = 0, knockT = 0;
  document.querySelector("header h1").addEventListener("click", () => {
    const now = Date.now(); knocks = now - knockT < 900 ? knocks + 1 : 1; knockT = now;
    if (knocks >= 7) { unlock("nineties"); knocks = 0; }
    if (knocks >= 3 && document.documentElement.getAttribute("data-theme") === "mycelium") { knocks = 0; location.hash = "#spore"; }
  });
  // Drawing a boundary on the map saves it; watch storage writes from the app.
  const origSet = Storage.prototype.setItem;
  Storage.prototype.setItem = function (k, v) { origSet.apply(this, arguments); if (k === "ethno:boundary" && v && v !== "null") unlock("cartographer"); };

  /* ---------- the deepest layer: a spore print grown from the order themes were found ---------- */
  function sporePrint() {
    const f = found();
    const order = Object.entries(f).sort((a, b) => a[1].localeCompare(b[1])).map(([k]) => k);
    let seed = order.join("").split("").reduce((a, c) => (a * 31 + c.charCodeAt(0)) >>> 0, 7);
    const rnd = () => ((seed = (seed * 1664525 + 1013904223) >>> 0) / 4294967296);
    const gills = 120 + Math.floor(rnd() * 80);
    let lines = "";
    for (let i = 0; i < gills; i++) {
      const ang = (i / gills) * Math.PI * 2, len = 120 + rnd() * 70, w = 0.4 + rnd() * 1.6;
      lines += `<line x1="200" y1="200" x2="${(200 + Math.cos(ang) * len).toFixed(1)}" y2="${(200 + Math.sin(ang) * len).toFixed(1)}" stroke="currentColor" stroke-width="${w.toFixed(2)}" opacity="${(0.25 + rnd() * 0.6).toFixed(2)}"/>`;
    }
    return `<svg viewBox="0 0 400 400" style="max-width:100%;color:var(--ink)"><circle cx="200" cy="200" r="22" fill="var(--paper)"/>${lines}<circle cx="200" cy="200" r="18" fill="var(--paper)" stroke="currentColor"/></svg>`;
  }
  window.addEventListener("hashchange", () => {
    if (location.hash !== "#spore") return;
    if (document.documentElement.getAttribute("data-theme") !== "mycelium") { location.hash = "#browse"; return; }
    document.querySelectorAll(".view").forEach((v) => v.classList.remove("on"));
    let v = document.getElementById("v-spore");
    if (!v) { v = document.createElement("section"); v.id = "v-spore"; v.className = "view"; document.querySelector("main").appendChild(v); }
    const f = found();
    v.innerHTML = `<h2>Spore print</h2>
      <p>Every reader who finds all the hidden themes grows a different print. Yours comes from the order in which you found them:</p>
      <ol>${Object.entries(f).sort((a, b) => a[1].localeCompare(b[1])).map(([k, t]) => `<li>${HIDDEN[k][0]} <span class="small">${t.slice(0, 10)}</span></li>`).join("")}</ol>
      ${sporePrint()}
      <p class="small">Decomposers turn what is finished into what comes next. Everything in this database is a lemma waiting to be broken down into something else.</p>`;
    v.classList.add("on");
  });

  apply(T.get("theme", "leaf"));
  document.addEventListener("DOMContentLoaded", renderPicker);
  if (document.readyState !== "loading") renderPicker();
  window.EthnoThemes = { unlock, apply };
})();
