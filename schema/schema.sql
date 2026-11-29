-- Ethno database schema (SQLite). One "lemma" (entry) per taxon or material.
-- Every factual claim lives in its own row and points to a source.

CREATE TABLE lemma (
  id            TEXT PRIMARY KEY,      -- "inat:47126", "min:willemite", "rock:argillite"
  kind          TEXT NOT NULL,         -- subject path, e.g. "plant/tree", "mineral/silicate"
  name          TEXT NOT NULL,         -- scientific name or mineral name
  common_name   TEXT,
  inat_taxon_id INTEGER,
  gbif_key      INTEGER,
  wikidata_qid  TEXT,
  mindat_id     INTEGER,
  rank          TEXT,
  ancestry      TEXT,                  -- iNat ancestor IDs, "/"-separated
  summary       TEXT                   -- plain-language one-paragraph description
);

CREATE TABLE source (
  id     TEXT PRIMARY KEY,             -- "cal:878", "doi:10.1073/pnas.2201113119", "wd"
  title  TEXT NOT NULL,
  author TEXT,
  year   INTEGER,
  url    TEXT,
  tier   INTEGER NOT NULL              -- see facets.json source_tier
);

-- Tagged claims: uses, parts, processing, hazards.
CREATE TABLE claim (
  lemma_id  TEXT NOT NULL REFERENCES lemma(id),
  facet     TEXT NOT NULL,             -- "use", "part", "processing", "hazard"
  value     TEXT NOT NULL,             -- path from facets.json, e.g. "use/material/wood/bow"
  note      TEXT,
  region    TEXT,                      -- NULL = applies everywhere the lemma occurs
  source_id TEXT REFERENCES source(id),
  page      TEXT
);

-- Status is per region, on two axes.
CREATE TABLE status (
  lemma_id  TEXT NOT NULL REFERENCES lemma(id),
  region    TEXT NOT NULL,             -- "US-NJ", iNat place ID, or ISO code
  range     TEXT,                      -- facets.status_range
  behavior  TEXT,                      -- facets.status_behavior
  source_id TEXT REFERENCES source(id)
);

-- Lookalikes and other links between lemmas.
CREATE TABLE relation (
  a        TEXT NOT NULL REFERENCES lemma(id),
  b        TEXT NOT NULL REFERENCES lemma(id),
  type     TEXT NOT NULL,              -- "deadly-lookalike", "lookalike", "same-use", "host", "substrate"
  note     TEXT,
  source_id TEXT REFERENCES source(id)
);

-- Generalizations that apply to a whole group, with their exceptions.
CREATE TABLE transfer_rule (
  id          TEXT PRIMARY KEY,
  scope       TEXT NOT NULL,           -- lemma ID or taxon group
  claim       TEXT NOT NULL,           -- the rule as people state it
  valid_where TEXT,                    -- regions where it holds
  verdict     TEXT NOT NULL,           -- "holds", "fails", "partial"
  source_id   TEXT REFERENCES source(id)
);
CREATE TABLE rule_exception (
  rule_id   TEXT NOT NULL REFERENCES transfer_rule(id),
  lemma_id  TEXT,
  note      TEXT NOT NULL,
  source_id TEXT REFERENCES source(id)
);

-- Time and place: monthly observation counts per region (from iNat histograms).
CREATE TABLE phenology (
  lemma_id TEXT NOT NULL REFERENCES lemma(id),
  region   TEXT NOT NULL,
  month    INTEGER NOT NULL,
  obs      INTEGER NOT NULL
);

-- Return rates for foraging effort.
CREATE TABLE return_rate (
  lemma_id      TEXT NOT NULL REFERENCES lemma(id),
  kcal_per_hour REAL,
  note          TEXT,
  source_id     TEXT REFERENCES source(id)
);

-- Seed, propagule and specimen sources (seed libraries, restoration groups).
CREATE TABLE propagation_source (
  id        TEXT PRIMARY KEY,
  name      TEXT NOT NULL,
  kind      TEXT,                      -- "restoration-org", "seed-library", "society-chapter"
  region    TEXT,
  lemma_ids TEXT,                      -- comma-separated, NULL = general
  terms     TEXT,
  url       TEXT,
  verified  INTEGER DEFAULT 0          -- 1 once checked against the group's own site
);

-- User layer lives on the device only and is never uploaded unless the user submits it.
-- Shapes: saved lists, own pins, "not here" flags, drawn boundaries (GeoJSON).

-- Places: gardens, collections, mines, fossil localities, exchange points.
CREATE TABLE place (
  id     TEXT PRIMARY KEY,     -- "pbdb:1313", "mrds:10012345", "grsc:<uuid>", "wd:Q123"
  type   TEXT NOT NULL,        -- facets.place_type leaf
  name   TEXT NOT NULL,
  lat    REAL, lng REAL,
  detail TEXT,                 -- JSON: formation, age, commodities, collection kinds
  url    TEXT,
  source_id TEXT REFERENCES source(id)
);
CREATE TABLE place_lemma (       -- a thing documented at a place
  place_id TEXT NOT NULL REFERENCES place(id),
  lemma_id TEXT NOT NULL REFERENCES lemma(id),
  evidence TEXT,                 -- facets.evidence_type
  year     INTEGER,
  source_id TEXT REFERENCES source(id)
);
-- Peoples with recorded use, attached to claims.
CREATE TABLE claim_people (
  lemma_id TEXT NOT NULL, facet TEXT NOT NULL, value TEXT NOT NULL,
  people   TEXT NOT NULL,       -- e.g. "Delaware (Lenape)"
  source_id TEXT REFERENCES source(id), page TEXT
);
-- Wiki pages and media are files in docs/wiki/ and are not stored here.
