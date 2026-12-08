"""Ethno Workbench: one window that runs every Ethno build step on your own PC.

Each step shows a status light:
  grey = not run, yellow = running, green = ran and its output checked out,
  amber = skipped (missing key, or the site's rules refused the request), red = failed.
After each step the app checks the output file and offers the next step.

Run:  python tools/ethno_workbench.py         (window)
      python tools/ethno_workbench.py --cli   (no window; runs every step in order)
Keys are saved in tools/keys.json, which is git-ignored.
"""
import json, os, subprocess, sys, threading, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = lambda *a: os.path.join(ROOT, *a)
KEYFILE = P("tools", "keys.json")

def count_json(path):
    """Number of records in a JSON output (or lines in a text file), for checking a step worked."""
    if not path.endswith(".json"):
        return sum(1 for line in open(path, encoding="utf-8") if line.strip())
    d = json.load(open(path, encoding="utf-8"))
    if isinstance(d, list):
        return len(d)
    if isinstance(d, dict):
        if "map" in d:
            return len(d["done"])
        return sum(len(v) if isinstance(v, (list, dict)) else 1 for v in d.values())
    return 0

# name, script and args, output to check, minimum records, key needed
# {R} is the region id and {P} its iNaturalist place id, both from data/regions.json.
# Choose the region on the Keys and settings tab.
STEPS = [
    ("iNaturalist species list", ["harvest_inat.py", "{P}", "data/regions/{R}/inat.json"], "data/regions/{R}/inat.json", 1000, None),
    ("Wikidata uses and compounds", ["harvest_wikidata.py", "data/regions/{R}/inat.json", "data/regions/{R}/wikidata.json"], "data/regions/{R}/wikidata.json", 1000, None),
    ("Ancestor taxa (run until complete)", ["harvest_ancestors.py", "data/regions/{R}/inat.json", "data/ancestors.json"], "data/ancestors.json", 1000, None),
    ("Old-name matching (GBIF)", ["resolve_synonyms.py", "data/moerman_uses.json", "data/regions/{R}/inat.json", "data/synonyms_moerman.json"], "data/synonyms_moerman.json", 100, None),
    ("Places: mines, fossils, collections, gardens, historic places", ["harvest_places.py", "data/regions/{R}/places.json"], "data/regions/{R}/places.json", 500, None),
    ("Index Herbariorum (herbaria)", ["harvest_ih.py", "data/regions/{R}/ih.json"], "data/regions/{R}/ih.json", 1, None),
    ("Former orchards and farmland (New Jersey only)", ["harvest_landuse_nj.py", "data/regions/{R}/landuse.json"], "data/regions/{R}/landuse.json", 1, "NJ"),
    ("Seasons (observations by month)", ["harvest_phenology.py", "800"], "data/regions/{R}/phenology.json", 100, None),
    ("Quotes from early accounts", ["harvest_firsthand.py"], "data/firsthand.json", 10, None),
    ("Chemistry (LOTUS, about 110 MB download)", ["harvest_lotus.py"], "data/lotus.json", 100, None),
    ("Nutrients (USDA SR28)", ["harvest_nutrition.py"], "data/nutrition.json", 100, None),
    ("Wikipedia lists (poisonous, edible, medicinal and more)", ["harvest_wplists.py"], "data/wplists.json", 10, None),
    ("Species interactions (GloBI, about 1 hour)", ["harvest_globi.py"], "data/globi.json", 100, None),
    ("Open-access papers (CORE)", ["harvest_core.py", "600"], "data/core_papers.json", 10, "CORE_KEY"),
    ("Indigenous territories (Native Land)", ["harvest_nativeland.py"], "data/regions/{R}/nativeland.json", 1, "NATIVE_LAND_KEY"),
    ("DPLA museum and library records", ["harvest_objects_dpla.py", "schema/forms.json", "data/objects_dpla.json", "30"], "data/objects_dpla.json", 1, "DPLA_KEY"),
    ("Biodiversity Heritage Library links", ["harvest_bhl.py", "data/sources_bibliography.json", "data/bhl_links.json"], "data/bhl_links.json", 1, "BHL_KEY"),
    ("Mindat localities", ["harvest_mindat.py", "data/regions/{R}/mindat.json"], "data/regions/{R}/mindat.json", 1, "MINDAT_KEY"),
    ("Fetch page list (data/urls.txt)", ["fetch_pages.py", "data/urls.txt", "data/inbox"], None, 0, None),
    ("Import saved pages (data/inbox)", ["import_saved_pages.py", "data/inbox", "docs/data/{R}/entries.json", "data/inbox_parsed.json"], "data/inbox_parsed.json", 0, None),
    ("Smithsonian museum objects", ["harvest_objects_si.py", "schema/forms.json", "data/objects_si.json"], "data/objects_si.json", 1, "SI_KEY"),
    ("GBIF bulk download (needs a GBIF account)", ["harvest_gbif_download.py"], None, 0, "GBIF_USER"),
    ("Compile the site data", ["compile.py", "{R}"], "docs/data/{R}/entries.json", 1000, None),
    ("Build offline downloads", ["../tools/build_offline.py"], "dist/SHA256SUMS", 0, None),
]

def regions():
    try:
        return json.load(open(os.path.join(ROOT, "data", "regions.json"), encoding="utf-8"))
    except Exception:
        return [{"id": "us-nj", "name": "New Jersey", "inat_place_id": 51}]

def resolve(step, keys):
    """Fill {R} and {P} for the chosen region."""
    rid = keys.get("REGION") or "us-nj"
    reg = next((r for r in regions() if r["id"] == rid), regions()[0])
    f = lambda x: x.replace("{R}", reg["id"]).replace("{P}", str(reg.get("inat_place_id", "")))
    name, args, out, minimum, key = step
    return name, [f(a) for a in args], f(out) if out else out, minimum, key, reg

def run_step(i, keys, log):
    name, args, out, minimum, key, reg = resolve(STEPS[i], keys)
    if key == "NJ":
        if reg["id"] != "us-nj":
            log(f"[skip] {name}: only available for New Jersey so far."); return "skip"
        key = None
    if key and not keys.get(key):
        log(f"[skip] {name}: needs {key}. Enter it at the top and run again.")
        return "skip"
    env = dict(os.environ, **{k: str(v) for k, v in keys.items() if v and k != "REGION"}, PYTHONIOENCODING="utf-8", PYTHONUTF8="1", ETHNO_REGION=reg["id"])
    if keys.get("IGNORE_ROBOTS"):
        env["ETHNO_IGNORE_ROBOTS"] = "1"
    script = os.path.normpath(P("pipeline", args[0]))
    t0 = time.time()
    proc = subprocess.Popen([sys.executable, script] + args[1:], cwd=ROOT, env=env,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
    refused = False
    for line in proc.stdout:
        line = line.rstrip()
        if line:
            log("   " + line)
            refused = refused or line.startswith("REFUSED")
    proc.wait()
    if refused and proc.returncode == 0 and out is None:
        log(f"[ok] {name}: finished; some sites refused (see above). Save those pages from your browser into data/inbox.")
        return "ok"
    if refused:
        log(f"[skip] {name}: the site's rules refused this request. Save the pages from your browser into data/inbox, or ask the site for API access.")
        return "skip"
    if proc.returncode != 0:
        log(f"[fail] {name}: exited with code {proc.returncode}.")
        return "fail"
    if out is None:
        log(f"[ok] {name} ({time.time() - t0:.0f} s)."); return "ok"
    try:
        n = count_json(P(out))
    except Exception as e:
        log(f"[fail] {name}: could not read {out} ({e}).")
        return "fail"
    if n < minimum:
        log(f"[fail] {name}: only {n} records in {out}; expected at least {minimum}.")
        return "fail"
    log(f"[ok] {name}: {n} records in {out} ({time.time() - t0:.0f} s).")
    return "ok"

def publish(log):
    """Commit and push to github.com/myceliation/ethno, creating the repo if the GitHub CLI is installed."""
    def sh(cmd):
        r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
        out = (r.stdout + r.stderr).strip()
        if out:
            log("   " + out.replace("\n", "\n   "))
        return r.returncode
    if sh(["git", "--version"]) != 0:
        log("[fail] Git is not installed (git-scm.com)."); return "fail"
    if not os.path.isdir(P(".git")):
        sh(["git", "init", "-b", "main"])
    sh(["git", "add", "-A"]); sh(["git", "commit", "-m", "Update Ethno"])
    if sh(["git", "remote", "get-url", "origin"]) != 0:
        if sh(["gh", "--version"]) == 0:
            if sh(["gh", "repo", "view", "myceliation/ethno"]) != 0:
                sh(["gh", "repo", "create", "myceliation/ethno", "--public", "--source", ".", "--remote", "origin"])
            else:
                sh(["git", "remote", "add", "origin", "https://github.com/myceliation/ethno.git"])
        else:
            log("[skip] Create an empty public repo named ethno at github.com/new, then press Publish again.")
            sh(["git", "remote", "add", "origin", "https://github.com/myceliation/ethno.git"])
            return "skip"
    if sh(["git", "push", "-u", "origin", "main"]) != 0:
        log("[fail] Push failed; see the message above."); return "fail"
    if sh(["gh", "--version"]) == 0:
        sh(["gh", "api", "-X", "POST", "repos/myceliation/ethno/pages", "-f", "source[branch]=main", "-f", "source[path]=/docs"])
    log("[ok] Published. Site: https://myceliation.github.io/ethno/ (first build takes a minute or two)")
    return "ok"

# One shared key file for all projects, so other tools and agents on this PC can find it.
# tools/keys.json is read first; the shared file fills in anything missing. Neither is uploaded.
SHARED_KEYS = os.path.join(os.path.expanduser("~"), "Documents", "Claude", "api-keys.json")

def load_keys():
    k = {}
    for f in (SHARED_KEYS, KEYFILE):
        try:
            k.update({a: b for a, b in json.load(open(f, encoding="utf-8")).items() if b not in ("", None)})
        except Exception:
            pass
    return k

def save_keys(k):
    os.makedirs(os.path.dirname(KEYFILE), exist_ok=True)
    json.dump(k, open(KEYFILE, "w"), indent=1)
    try:  # keep the shared file in step
        shared = json.load(open(SHARED_KEYS, encoding="utf-8")) if os.path.exists(SHARED_KEYS) else {}
        shared.update({a: b for a, b in k.items() if a != "REGION"})
        os.makedirs(os.path.dirname(SHARED_KEYS), exist_ok=True)
        json.dump(shared, open(SHARED_KEYS, "w", encoding="utf-8"), indent=1)
    except Exception:
        pass

# ------------------------------------------------------------------ CLI
def cli():
    keys = load_keys()
    for i, s in enumerate(STEPS):
        print(f"== {i + 1}. {s[0]}")
        st = run_step(i, keys, print)
        if st == "fail":
            print("Stopped at a failed step."); return 1
    return 0

# ------------------------------------------------------------------ GUI
PAPER, INK, GREEN, RULE, MUTED = "#f7f9f2", "#1d2a1a", "#2f6b2a", "#bccbb0", "#5c6b55"
LIGHT = {"idle": "#b9c2b2", "run": "#f2c200", "ok": "#2e7d32", "skip": "#ef8f00", "fail": "#c62828"}

def gui():
    import tkinter as tk, webbrowser
    from tkinter import ttk, messagebox, scrolledtext
    root = tk.Tk(); root.title("Ethno Workbench"); root.geometry("1120x720"); root.configure(bg=PAPER)
    st = ttk.Style(root); st.theme_use("clam")
    serif, sans = ("Georgia", 22, "bold"), ("Segoe UI", 10)
    st.configure(".", background=PAPER, foreground=INK, font=sans, fieldbackground="#ffffff", bordercolor=RULE)
    st.configure("TButton", padding=(10, 4), background="#e3ecd6", relief="flat")
    st.map("TButton", background=[("active", "#cfe0bc")])
    st.configure("Go.TButton", background=GREEN, foreground="#ffffff", font=("Segoe UI", 10, "bold"))
    st.map("Go.TButton", background=[("active", "#24561f")])
    st.configure("TNotebook", background=PAPER, borderwidth=0); st.configure("TNotebook.Tab", padding=(14, 6), background="#e3ecd6")
    st.map("TNotebook.Tab", background=[("selected", PAPER)])
    st.configure("Treeview", rowheight=24, background="#ffffff", fieldbackground="#ffffff"); st.configure("Treeview.Heading", background="#e3ecd6", font=("Segoe UI", 9, "bold"))
    st.configure("Muted.TLabel", foreground=MUTED); st.configure("Head.TLabel", font=serif, foreground=GREEN)
    keys = load_keys()

    head = ttk.Frame(root, padding=(18, 14, 18, 6)); head.pack(fill="x")
    ttk.Label(head, text="Ethno Workbench", style="Head.TLabel").pack(side="left")
    ttk.Label(head, text="   Build, check and publish the Ethno database from your own PC.", style="Muted.TLabel").pack(side="left", pady=(8, 0))
    ttk.Separator(root).pack(fill="x", padx=18)

    body = ttk.Frame(root, padding=(18, 10)); body.pack(fill="both", expand=True)
    left = ttk.Frame(body); left.pack(side="left", fill="y")
    ttk.Label(left, text="Steps", font=("Georgia", 13, "bold")).pack(anchor="w", pady=(0, 6))
    nb = ttk.Notebook(body); nb.pack(side="left", fill="both", expand=True, padx=(18, 0))
    logtab = ttk.Frame(nb, padding=6); srctab = ttk.Frame(nb, padding=6); settab = ttk.Frame(nb, padding=12)
    nb.add(logtab, text="Log"); nb.add(srctab, text="Sources"); nb.add(settab, text="Keys and settings")
    logbox = scrolledtext.ScrolledText(logtab, wrap="word", font=("Consolas", 10), bg="#ffffff", fg=INK, relief="flat", borderwidth=1)
    logbox.pack(fill="both", expand=True)
    for tagname, col in (("ok", LIGHT["ok"]), ("skip", LIGHT["skip"]), ("fail", LIGHT["fail"]), ("head", GREEN)):
        logbox.tag_configure(tagname, foreground=col, font=("Consolas", 10, "bold"))

    def log(msg):
        def w():
            tagname = "ok" if msg.startswith("[ok]") else "skip" if msg.startswith("[skip]") else "fail" if msg.startswith("[fail]") else "head" if msg.strip().startswith("==") else None
            logbox.insert("end", msg + "\n", tagname); logbox.see("end")
        root.after(0, w)

    # --- keys and settings
    kv = {}
    KEYROWS = [("SI_KEY", "api.data.gov key (Smithsonian, USDA FoodData, NPS)", "https://api.data.gov/signup/"),
               ("BHL_KEY", "Biodiversity Heritage Library key", "https://www.biodiversitylibrary.org/getapikey.aspx"),
               ("MINDAT_KEY", "Mindat API key", "https://www.mindat.org/a/openmindat"),
               ("CORE_KEY", "CORE (open-access papers) key", "https://core.ac.uk/services/api"),
               ("NATIVE_LAND_KEY", "Native Land Digital key", "https://native-land.ca/resources/api-docs/"),
               ("DPLA_KEY", "DPLA key (arrives by email)", "https://pro.dp.la/developers/policies#get-a-key"),
               ("EUROPEANA_KEY", "Europeana API key", "https://pro.europeana.eu/pages/get-api"),
               ("TROVE_KEY", "Trove API key", "https://trove.nla.gov.au/about/create-something/using-api"),
               ("PROTECTED_PLANET_TOKEN", "Protected Planet token", "https://api.protectedplanet.net/request"),
               ("GBIF_USER", "GBIF user name (for bulk downloads)", "https://www.gbif.org/user/profile"),
               ("GBIF_PASSWORD", "GBIF password (stays on this PC)", "https://www.gbif.org/user/profile")]
    for r, (k, label, where) in enumerate(KEYROWS):
        ttk.Label(settab, text=label).grid(row=r, column=0, sticky="w", pady=4)
        kv[k] = tk.StringVar(value=keys.get(k, ""))
        ttk.Entry(settab, textvariable=kv[k], width=40, show="•").grid(row=r, column=1, padx=8)
        ttk.Button(settab, text="Get a free key", command=lambda u=where: webbrowser.open(u)).grid(row=r, column=2)
    N = len(KEYROWS)
    ign = tk.BooleanVar(value=bool(keys.get("IGNORE_ROBOTS")))
    ttk.Checkbutton(settab, text="Ignore robots.txt on my page-fetch runs", variable=ign).grid(row=N + 1, column=0, columnspan=2, sticky="w", pady=(14, 2))
    ttk.Label(settab, text="Keys stay on this PC, in tools/keys.json and Documents\\Claude\\api-keys.json. Neither is ever uploaded.", style="Muted.TLabel").grid(row=N + 2, column=0, columnspan=3, sticky="w", pady=(10, 0))
    ttk.Label(settab, text="Region to harvest and compile").grid(row=N + 3, column=0, sticky="w", pady=(14, 2))
    regs = regions()
    regvar = tk.StringVar(value=next((f"{r['name']} ({r['id']})" for r in regs if r["id"] == keys.get("REGION")), f"{regs[0]['name']} ({regs[0]['id']})"))
    ttk.Combobox(settab, textvariable=regvar, values=[f"{r['name']} ({r['id']})" for r in regs], state="readonly", width=37).grid(row=N + 3, column=1, padx=8, pady=(14, 2))
    ttk.Label(settab, text="To add a region, add a line to data/regions.json with its iNaturalist place id and bounding box.", style="Muted.TLabel").grid(row=N + 4, column=0, columnspan=3, sticky="w")
    def current():
        rid = regvar.get().rsplit("(", 1)[-1].rstrip(")")
        return dict({k: v.get().strip() for k, v in kv.items()}, IGNORE_ROBOTS=ign.get(), REGION=rid)
    ttk.Button(settab, text="Save", style="Go.TButton", command=lambda: (save_keys(current()), log("Settings saved."))).grid(row=N + 5, column=0, sticky="w", pady=14)

    # --- sources
    cols = ("kind", "access", "status")
    tree = ttk.Treeview(srctab, columns=cols, show="tree headings", height=18)
    tree.heading("#0", text="Source"); tree.column("#0", width=300)
    for c, w in zip(cols, (110, 140, 150)):
        tree.heading(c, text=c.capitalize()); tree.column(c, width=w)
    tree.pack(fill="both", expand=True)
    try:
        reg = json.load(open(P("data", "registry.json"), encoding="utf-8"))
    except Exception:
        reg = []
    label = {"integrated": "In use", "planned": "Planned", "needs-key": "Needs a key", "blocked-here": "Planned", "manual": "Save pages by hand"}
    for i, r in enumerate(reg):
        tree.insert("", "end", iid=str(i), text=r["name"], values=(r["kind"], r["access"], label.get(r["status"], r["status"])))
    bar = ttk.Frame(srctab); bar.pack(fill="x", pady=(8, 0))
    def open_sel():
        sel = tree.selection()
        if sel and reg[int(sel[0])].get("url"):
            webbrowser.open(reg[int(sel[0])]["url"])
    def open_path(*parts):
        path = P(*parts)
        if not os.path.exists(path):
            os.makedirs(path, exist_ok=True) if "." not in os.path.basename(path) else open(path, "a").close()
        os.startfile(path) if hasattr(os, "startfile") else webbrowser.open("file://" + path)
    ttk.Button(bar, text="Open site in browser", command=open_sel).pack(side="left")
    ttk.Button(bar, text="Open inbox folder", command=lambda: open_path("data", "inbox")).pack(side="left", padx=6)
    ttk.Button(bar, text="Edit page list", command=lambda: open_path("data", "urls.txt")).pack(side="left")
    ttk.Label(srctab, text="For a site that refuses automated access, open it in your browser, save the pages with SingleFile into the inbox folder, then run Import saved pages.",
              style="Muted.TLabel", wraplength=620).pack(anchor="w", pady=(8, 0))

    # --- steps with lights
    lights, state = [], {"busy": False}
    all_steps = [s[0] for s in STEPS] + ["Publish to GitHub"]
    for i, name in enumerate(all_steps):
        row = ttk.Frame(left); row.pack(fill="x", pady=1)
        c = tk.Canvas(row, width=16, height=16, highlightthickness=0, bg=PAPER); c.pack(side="left")
        dot = c.create_oval(2, 2, 14, 14, fill=LIGHT["idle"], outline="")
        lights.append((c, dot))
        ttk.Button(row, text="Run", width=4, command=lambda i=i: start([i])).pack(side="left", padx=6)
        ttk.Label(row, text=f"{i + 1}. {name}").pack(side="left")
    ttk.Button(left, text="Run all steps", style="Go.TButton", command=lambda: start(list(range(len(all_steps))))).pack(fill="x", pady=(14, 4))
    legend = ttk.Frame(left); legend.pack(anchor="w", pady=(6, 0))
    for k, t in (("ok", "done"), ("skip", "skipped"), ("fail", "failed"), ("run", "running")):
        c = tk.Canvas(legend, width=12, height=12, highlightthickness=0, bg=PAPER); c.pack(side="left"); c.create_oval(1, 1, 11, 11, fill=LIGHT[k], outline="")
        ttk.Label(legend, text=t + "   ", style="Muted.TLabel").pack(side="left")

    def setlight(i, s_):
        root.after(0, lambda: lights[i][0].itemconfig(lights[i][1], fill=LIGHT[s_]))
    def start(idx):
        if state["busy"]:
            messagebox.showinfo("Busy", "A step is already running."); return
        k = current(); nb.select(logtab)
        def work():
            state["busy"] = True
            for i in idx:
                setlight(i, "run"); log(f"\n== {i + 1}. {all_steps[i]}")
                s_ = publish(log) if i == len(STEPS) else run_step(i, k, log)
                setlight(i, s_)
                if s_ == "fail":
                    root.after(0, lambda i=i: messagebox.showerror("Step failed", f"Step {i + 1} failed. The log shows why."))
                    break
                if len(idx) == 1 and i + 1 < len(all_steps):
                    root.after(0, lambda i=i, s_=s_: messagebox.showinfo("Next step", f"Step {i + 1} {'finished' if s_ == 'ok' else 'was skipped'}.\n\nNext: {i + 2}. {all_steps[i + 1]}"))
            state["busy"] = False
        threading.Thread(target=work, daemon=True).start()
    log("Ethno Workbench. Run the steps in order, or press Run all steps.")
    log("Every request names itself and follows each site's robots.txt unless you turn that off in Keys and settings.")
    if "--screenshot" in sys.argv:
        root.after(1500, root.destroy)
    root.mainloop()

if __name__ == "__main__":
    sys.exit(cli() if "--cli" in sys.argv else gui())
