# Instructions for AI agents working in this repository

Read `docs/agents/BLUEPRINT.md` first. It explains the architecture, every file, the data formats and the rules the build follows. Current counts are in `docs/agents/STATE.md`.

When you change anything:

1. Keep every claim tied to a source, tier and page. Never invent citations.
2. Add new tags to `schema/facets.json` (or new forms to `schema/forms.py`) before using them.
3. Run `python pipeline/compile.py`. It rebuilds `docs/data/` and rewrites `docs/agents/STATE.md`.
4. Update the matching section of `docs/agents/BLUEPRINT.md` in the same commit.
5. Write user-facing text in plain English (Wikipedia Manual of Style, federal plain-language style).
6. No doses or preparations for medicinal, psychoactive or poisonous uses; no exact locations for protected species or unlisted archaeological sites.
7. Ethno's own work is under the Viral Public License (VPL); third-party data keep their licenses.
