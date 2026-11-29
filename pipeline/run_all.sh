#!/bin/sh
# Rebuild all data. Takes about 25 minutes because the harvesters respect API rate limits.
set -e
cd "$(dirname "$0")/.."
python3 pipeline/harvest_inat.py 51 data/inat_nj.json
python3 pipeline/harvest_wikidata.py data/inat_nj.json data/wikidata_nj.json
until python3 pipeline/harvest_ancestors.py data/inat_nj.json data/ancestors.json | grep -qE '^([0-9]+) of \1$'; do :; done
python3 pipeline/harvest_places.py data/places_nj.json
[ -n "$MINDAT_KEY" ] && python3 pipeline/harvest_mindat.py data/mindat_nj.json || true
python3 pipeline/compile.py
