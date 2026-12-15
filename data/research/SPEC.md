# Himalaya Landscape: research spec (shared by all research agents)

Project: "Who Does What Where" district-level ecosystem map of the Indian Himalayan Region (IHR, 149 LGD districts,
list in data/ihr_districts.json) with Nepal / Bhutan / Pakistan-administered / Tibet as country-level context.
Audience: Rainmatter Foundation partnership & ecosystem team. Will be PUBLISHED publicly.

## Hard rules
- ONLY credible, sourced, verified facts. No general knowledge, no inference. Every record carries >=1 source URL
  you actually opened or saw in a search result. If unknown, write "NF" (not found). Never guess an ID.
- District names MUST be spelled exactly as in data/ihr_districts.json (e.g. "Lahul And Spiti", "Uttar Kashi",
  "Rudra Prayag", "Leh Ladakh", "Udam Singh Nagar", "Pauri Garhwal", "Tehri Garhwal", "Gangtok", "Mangan").
  If a source only names a state, leave districts [] and put the state in states.
- Registration IDs: look for the org's NGO Darpan Unique ID (format like "UK/2017/0123456", from ngodarpan.gov.in,
  the org's own website/annual report/CSR-1 page, or GuideStar/GiveIndia/Credibility Alliance listings) and/or
  MCA CIN (21 chars, e.g. "U85300UR2010NPL012345", from MCA/zaubacorp/tofler/thecompanycheck for Section 8 cos)
  and CSR-1 registration number ("CSR00012345") where reported. Record exactly as reported + the URL where seen.
  Mark "NF" if not found. Do NOT fabricate.
- Confidence: high = org's own site/report names the district; med = credible third party names it; low = state-level only.

## Controlled theme vocabulary (use only these)
Education; Health & Nutrition; Women & Gender; Livelihoods & Rural Dev; Agriculture & Horticulture;
Forests & Commons; Water & Springs; Biodiversity & Wildlife; Disaster Risk & Glaciers; Climate Action;
Clean Energy; Governance & Rights; Skills & Enterprise; Tourism & Culture; Waste & Circularity

## Actor record (JSON)
{"name":"", "kind":"ngo|se|academic|network|govt|cbo|research|fpo", "group":"rf|broader",
 "states":["Uttarakhand"], "districts":["Almora"], "themes":["Water & Springs"],
 "hq":"", "website":"", "darpan_id":"NF", "darpan_src":"", "cin":"NF", "cin_src":"", "csr1":"NF",
 "fcra":"NF", "founded":"", "confidence":"high|med|low", "sources":["https://..."], "what":"one factual line"}
group "rf" = listed on rainmatter.org/partners (check that page).

Write your output as a single JSON file: {"actors":[...], "notes":"gaps/caveats", "sources":[...]} at the path given.
Aim for depth: as many genuinely present actors as you can verify (target 40+ for a big region).
Keep prose out of the file; keep "what" to one short factual line. No em-dashes in any text.

## Addendum, pass 2 (2026-12-14): 2026 currency, funders, companies, global bodies
New `kind` values: `csr` (company / corporate foundation running CSR here), `funder` (philanthropy or grant-maker,
Indian or global), `ingo` (international NGO or its India arm), `un` (UN agency or intergovernmental body).
Extra fields on EVERY record (keep the base fields too):
  "as_of": "YYYY-MM" date of the newest source that shows this work,
  "status": "active" (evidence dated 2025 or 2026) | "closed" (source says ended) | "unclear" (newest evidence before 2025),
  "last_evidence_year": 2026,
  "sector": "one short line on the sector/domain, e.g. 'snow leopard conservation, community conservancies'",
  "programmes": [{"name":"", "districts":[], "themes":[], "partners":["implementing NGO/CBO names"], "years":"2024-2026",
                  "amount":"as reported or NF", "source":"https://..."}],
  "grantees": ["org names this funder/company funds in the IHR, only if a source names them"]
Rules: prefer the org's own 2025-26 annual report, CSR report (CSR-2 / annual action plan), grants database or
programme page. A programme only counts for a district if a source names the district or a place you can map
unambiguously (give the place in the programme name). Mark status honestly; do not drop older work, flag it unclear.
Web search budget is shared and limited: use at most ~20 WebSearch calls, then WebFetch known URLs directly.

## Addendum, pass 3 (2026-12-14): landscape lenses
District indicator files are named `indicators_<topic>.json` and use the SAME shape as indicators.json:
{"indicators": {"<key>": {"label":"full label", "short":"short label (<=28 chars)", "unit":"%|Rs Cr|count|...",
  "year":"YYYY or YYYY-YY", "source":"publisher, document, table", "source_url":"https://...",
  "higher_is":"worse|better|neutral", "values":{"<exact LGD district>": number}, "state_values":{"STATE NAME UPPER": number},
  "coverage":"n/149", "nf_districts":[...], "note":"caveats"}}, "events":[...], "notes":"...", "sources":[...]}
Values are numbers only, keyed by exact district names from data/ihr_districts.json. If a source uses an older
parent district, put the value on the parent and list child districts in the note; never split a number yourself.
Point items (projects, events, institutions with a location) go in "events" or "points" arrays:
{"name","type","district","state","lat","lon","date":"YYYY-MM-DD or YYYY","value":"as reported","source"}; lat/lon only
if the source gives them or they are an unambiguous named place you geocode from OpenStreetMap Nominatim
(note "geocoded: OSM"). Web search is nearly exhausted: use at most 5 WebSearch calls; prefer WebFetch / curl of
official dashboards, open data portals (data.gov.in CSV, India-WRIS, state portals) and published PDFs.
Raw downloads go under data/raw/<topic>/ (gitignored). Never fabricate; NF for gaps.

## Addendum, pass 4 (2026-12-15): human-wildlife conflict and species knowledge
Two sub-areas under "Biodiversity & Wildlife": `hwc` (human-wildlife conflict: prevention, response, compensation
support, coexistence, crop/livestock protection, rescue/conflict animals, corridors for conflict reduction) and
`species` (species documentation and monitoring: surveys, camera traps, inventories, checklists, new-species
records, PBRs, citizen-science counts, herbaria/taxonomy).
Tag records: data/research/subtags_*.json = {"records":[{"name": exact existing actor name, "file": its actors_*.json,
"subtags":["hwc"|"species"], "evidence":"one line quoting/paraphrasing the source", "source":"URL", "as_of":"YYYY-MM",
"districts":[optional, only districts where the source places THIS sub-area work]}], "new_actors":[full SPEC actor
records with an extra "subtags" field], "notes":"..."}. Tag only from the org's own pages, reports, or credible
press naming this work; never from the theme alone. "Conflict" meaning armed conflict does not count.
District indicators use the pass-3 shape in indicators_wildlife.json.
