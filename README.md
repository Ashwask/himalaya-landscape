# Himalaya Landscape: who does what where

A district-level map of the Indian Himalayan Region (IHR), from Ladakh to Mizoram, with Nepal, Bhutan, Tibet and northern Pakistan shown as the wider Himalayan arc.

**Live:** https://ashwask.github.io/himalaya-landscape/

It answers four questions, district by district:

1. **Who works here?** 654 researched actors: NGOs, CSOs and community bodies, social enterprises and producer groups, research bodies, government and multilateral programmes, company CSR (e.g. Royal Enfield Social Mission, HDFC Parivartan, hydro PSUs), philanthropies, international NGOs and UN agencies. Each has a confidence level, source links and a 2026 status.
2. **Where are Rainmatter partners?** Partners listed on rainmatter.org/partners, with their own words from The Grove.
3. **Where does money land?** MCA CSR spend for 122 districts, FY2014-15 to FY2024-25, by year and sector; public schemes, multilateral loans and funders.
4. **Where is need high and presence thin?** NITI aspirational districts, ISRO landslide exposure rank, NDMA high-risk glacial lakes, NITI MPI, NFHS-5 stunting, forest cover.

Every actor carries a **2026 status**: Active 2025-26 (dated evidence from 2025 or 2026), Closed, No 2025-26 evidence, Registry listing only (a registered body with no dated programme; shown on the map but not counted as coverage in the need view), or Not date-checked (first-pass records). The map has an "Active 2025-26 only" switch.

Every actor row shows its **NGO Darpan ID**, **MCA CIN** and **CSR-1** number where a public source reports one, or `NF` (not found).

## Using it

- **Map lenses:** actors, Rainmatter partners, theme breadth, dominant theme, need vs presence, CSR, aspirational, landslide rank, forest cover, ST population, child stunting, MPI.
- **Filters:** zoom to a state; filter every lens by one of 15 themes.
- **Districts × areas of work:** pick a state to see each district against the 15 areas of work; click a number for the actors.
- **Lens bar:** six categories (Who works here, Gaps, Need and risk, Pressures, Money, Commons) with one Measure dropdown each.
- **Landscape overlay:** river basins (HydroSHEDS, checked against ICIMOD), protected areas (OpenStreetMap) and ICIMOD cross-border landscapes drawn over any lens; click a unit for its districts, actors and areas of work. Deep link `#unit=basins`.
- **Public money by district:** MGNREGA spend, persondays and households (FY2025-26 and FY2024-25), Jal Jeevan Mission tap coverage, PMGSY roads built, Aspirational Blocks; state totals for DMF, SDRF/NDRF, CAMPA and Vibrant Villages.
- **Human-wildlife conflict and species monitoring:** actors tagged from their own sources for conflict work and for species documentation (badges, measures, directory filter); a conflict card with Uttarakhand deaths and injuries by forest division, conflict species by district and state totals; districts with named conflict species and no conflict actor appear in the partnership leads.
- **Risk-matched gaps:** each district risk (landslide, glacial lake, deadly disaster, stunting, poverty, depopulation, forest loss) is matched to the area of work that answers it; a partnership-leads table lists risks no actor there works on. Our analysis, labelled as such.
- **Pressures and change:** forest-cover change 2021-23 (FSI), hydropower operating and pipeline MW (CEA, Oct 2026), disasters 2013-26, Uttarakhand out-migration, tourist and pilgrim numbers.
- **Commons and institutions:** Van Panchayats, Mizoram village councils, Meghalaya community reserves, Sixth Schedule councils, and a state table of customary and statutory community bodies with FRA and BMC totals.
- **Click a district** for its actors, IDs, Grove posts, CSR by year and sector, funders and need flags.
- **Deep links:** `#d=Pithoragarh`, `#lens=gap`, `#state=Sikkim`, `#money`, `#arc`, `#src`.
- **Tabs:** Landscape, Money, Himalayan arc, Sources & method (every source URL, plus each dataset's caveats).

## Data and honesty rules

- Sourced figures only. Gaps are marked `NF`, never filled in.
- **Confidence:** `high` means the actor's own site or report names the district; `med` means a credible third party does; `low` means a state-level source only.
- **Darpan IDs:** ngodarpan.gov.in sits behind a captcha, so most Darpan IDs come from the NGO's self-filed give.do profile. Check them on the portal before relying on one.
- **CSR:** csr.gov.in blocks automated access, so CSR comes from the India Data Portal's open CKAN mirror of MCA data. District figures are a floor: spend reported only at state or national level is not attributed to a district.
- **Need vs presence** is our own analysis and is labelled as such on the page. Registry-only listings do not count as presence.
- **Partners named but not profiled:** organisations named only inside another organisation's Grove post are listed on the Sources tab, so none are silently dropped.
- **Funders checked with no Himalayan evidence** (e.g. CIFF, IKEA Foundation, Packard, Oak) and those whose sites could not be read (e.g. Systemiq, Bezos Earth Fund, Laudes) are listed in the dataset notes, not as records.
- **Boundaries:** LGD 2024 district layer via Bharatlas (Survey of India depiction). Mirpur and Muzaffarabad appear as on the official map but carry no data. Neighbours come from geoBoundaries and are context only.

## Build

```
python3 scripts/make_geo.py   # only if geo/ boundary downloads change (geo/ is gitignored)
python3 scripts/fetch_csr.py  # refresh district CSR from the India Data Portal
python3 build.py              # merge data/research/*.json -> index.html (single file, no external requests)
```

- `data/research/*.json` holds the researched data. `SPEC.md` gives the record format and sourcing rules.
- `rf_grove.json` is an extract of the public grove-landscape data.
- `index.html` is self-contained (about 650 KB) and makes no network requests.

## Licence

MIT for code. Data belongs to the cited sources; check each source's terms before reuse.
