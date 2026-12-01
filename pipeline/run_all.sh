#!/bin/sh
# Rebuild all data for every active region in data/regions.json, then compile.
# Used by .github/workflows/refresh.yml. Keyed sources run only when their key is set as an
# environment variable (GitHub repository secrets); keys are never written to any file.
# A failing source is reported and skipped so one outage does not stop the refresh.
cd "$(dirname "$0")/.."
try() { echo "== $*"; "$@" || echo "!! failed: $*"; }
REGIONS=$(python3 -c "import json;print(' '.join(r['id'] for r in json.load(open('data/regions.json')) if r.get('active')))")
for R in $REGIONS; do
  export ETHNO_REGION=$R
  P=$(python3 -c "import json;print(next(r['inat_place_id'] for r in json.load(open('data/regions.json')) if r['id']=='$R'))")
  D=data/regions/$R
  try python3 pipeline/harvest_inat.py "$P" $D/inat.json
  try python3 pipeline/harvest_wikidata.py $D/inat.json $D/wikidata.json
  for i in 1 2 3 4 5 6 7 8; do python3 pipeline/harvest_ancestors.py $D/inat.json data/ancestors.json | grep -qE '^([0-9]+) of \1$' && break; done
  try python3 pipeline/harvest_places.py $D/places.json
  try python3 pipeline/harvest_ih.py $D/ih.json
  [ "$R" = us-nj ] && try python3 pipeline/harvest_landuse_nj.py $D/landuse.json
  try python3 pipeline/harvest_phenology.py 800
  [ -n "$NATIVE_LAND_KEY" ] && try python3 pipeline/harvest_nativeland.py
  [ -n "$MINDAT_KEY" ] && try python3 pipeline/harvest_mindat.py $D/mindat.json
done
# Shared sources (all regions)
try python3 pipeline/harvest_firsthand.py
try python3 pipeline/harvest_wplists.py
try python3 pipeline/harvest_lotus.py
try python3 pipeline/harvest_nutrition.py
try timeout 10800 python3 pipeline/harvest_globi.py
[ -n "$SI_KEY" ] && try python3 pipeline/harvest_objects_si.py schema/forms.json data/objects_si.json 50
[ -n "$CORE_KEY" ] && try timeout 7200 python3 pipeline/harvest_core.py 600
[ -n "$DPLA_KEY" ] && try python3 pipeline/harvest_objects_dpla.py schema/forms.json data/objects_dpla.json 30
for R in $REGIONS; do try python3 pipeline/compile.py $R; done
