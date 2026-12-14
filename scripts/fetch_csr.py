#!/usr/bin/env python3
"""District-wise CSR spend for the 149 IHR districts -> data/research/csr_district.json

Why not csr.gov.in directly: every csr.gov.in URL (home, MIS reports, district-wise)
returns HTTP 403 "Access Denied" from its Akamai edge to non-browser clients
(checked 2026-12-14), and its exports are CAPTCHA-gated. We do not circumvent that.

Source used instead: India Data Portal (ISB Bharti Institute) CKAN package
"corporate-social-responsibility-csr", which republishes MCA's National CSR Portal
data (MCA Corporate Data Management cell):
  * "CSR Expenditure: District and Sector Wise (MCA CDM)": FY2014-15..FY2024-25,
    state x district x development sector, PSU and non-PSU spend in Rs crore.
    -> byYear, total, bySector, state unallocated, Pan India.
  * "CSR Projects By Companies": older project-level extract, dataset year field
    2014..2019 only, and far from complete (does not reconcile with CDM totals).
    -> topCompanies, clearly labelled partial.

Re-runnable:  python3 -I scripts/fetch_csr.py            (download + build)
              python3 -I scripts/fetch_csr.py --no-download   (rebuild from raw)
Raw downloads (untrusted data) land in data/raw/csr/.
"""
import csv
import collections
import json
import os
import sys
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
RAW = os.path.join(ROOT, "data", "raw", "csr")
OUT = os.path.join(ROOT, "data", "research", "csr_district.json")
IHR = os.path.join(ROOT, "data", "ihr_districts.json")

CKAN = "https://ckan.indiadataportal.com/api/3/action/package_show?id=corporate-social-responsibility-csr"
DATASET_PAGE = "https://ckan.indiadataportal.com/dataset/corporate-social-responsibility-csr"
RESOURCES = {
    "district_sector_mca_cdm.csv": "CSR Expenditure: District and Sector Wise (MCA CDM)",
    "projects_by_companies.csv": "CSR Projects By Companies",
}
UA = "himalaya-landscape research script (urllib)"

# ihr_districts.json state key -> state_name in CDM file / company file
STATE_CDM = {
    "JAMMU & KASHMIR": "Jammu And Kashmir", "HIMACHAL PRADESH": "Himachal Pradesh",
    "UTTARAKHAND": "Uttarakhand", "LADAKH": "Ladakh", "MEGHALAYA": "Meghalaya",
    "SIKKIM": "Sikkim", "WEST BENGAL": "West Bengal", "ARUNACHAL PRADESH": "Arunachal Pradesh",
    "NAGALAND": "Nagaland", "ASSAM": "Assam", "MANIPUR": "Manipur", "MIZORAM": "Mizoram",
    "TRIPURA": "Tripura",
}
STATE_CO = dict(STATE_CDM, **{"JAMMU & KASHMIR": "Jammu and Kashmir"})

# (state_key, source spelling) -> LGD name in ihr_districts.json. Identity matches are automatic.
ALIAS = {
    ("UTTARAKHAND", "Rudraprayag"): "Rudra Prayag",
    ("UTTARAKHAND", "Uttarkashi"): "Uttar Kashi",
    ("UTTARAKHAND", "Udham Singh Nagar"): "Udam Singh Nagar",
    ("HIMACHAL PRADESH", "Lahaul And Spiti"): "Lahul And Spiti",
    ("HIMACHAL PRADESH", "Lahaul and Spiti"): "Lahul And Spiti",
    ("MIZORAM", "Siaha"): "Saiha",
    ("LADAKH", "Leh"): "Leh Ladakh",
    ("SIKKIM", "East Sikkim"): "Gangtok", ("SIKKIM", "East District"): "Gangtok",
    ("SIKKIM", "North Sikkim"): "Mangan", ("SIKKIM", "North District"): "Mangan",
    ("SIKKIM", "South Sikkim"): "Namchi", ("SIKKIM", "South District"): "Namchi",
    ("SIKKIM", "West Sikkim"): "Gyalshing", ("SIKKIM", "West District"): "Gyalshing",
}
NOT_MENTIONED = "Not Mentioned"


def download():
    os.makedirs(RAW, exist_ok=True)
    req = urllib.request.Request(CKAN, headers={"User-Agent": UA})
    raw = urllib.request.urlopen(req, timeout=60).read()
    open(os.path.join(RAW, "ckan_package.json"), "wb").write(raw)
    pkg = json.loads(raw)["result"]
    by_name = {r["name"]: r for r in pkg["resources"]}
    meta = {}
    for fname, rname in RESOURCES.items():
        r = by_name[rname]
        print("downloading", rname)
        req = urllib.request.Request(r["url"], headers={"User-Agent": UA})
        data = urllib.request.urlopen(req, timeout=600).read()  # follows 302 to object store
        if data.lstrip()[:1] == b"<":
            raise SystemExit(f"{rname}: got HTML, not CSV")
        open(os.path.join(RAW, fname), "wb").write(data)
        meta[fname] = {"resource": rname, "url": r["url"], "last_modified": r.get("last_modified")}
    json.dump(meta, open(os.path.join(RAW, "resources_meta.json"), "w"), indent=1)


def num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return 0.0


def r2(x):
    return round(x + 0.0, 2)


def build():
    ihr = json.load(open(IHR))
    lgd = {(sk, d) for sk, ds in ihr.items() for d in ds}
    cdm_to_key = {v: k for k, v in STATE_CDM.items()}
    co_to_key = {v: k for k, v in STATE_CO.items()}

    def resolve(state_key, src):
        name = ALIAS.get((state_key, src), src)
        return name if (state_key, name) in lgd else None

    # ---------- CDM district x sector x year ----------
    rows = list(csv.DictReader(open(os.path.join(RAW, "district_sector_mca_cdm.csv"), newline="")))
    years = sorted({r["financial_year"] for r in rows})
    by_year = collections.defaultdict(lambda: collections.defaultdict(float))
    by_sector = collections.defaultdict(lambda: collections.defaultdict(float))
    psu = collections.defaultdict(float)
    unalloc = collections.defaultdict(lambda: collections.defaultdict(float))
    state_total = collections.defaultdict(lambda: collections.defaultdict(float))
    national = collections.defaultdict(lambda: collections.defaultdict(float))
    unmatched = set()
    for r in rows:
        amt = num(r["amount_spent_psu_in_cr"]) + num(r["amount_spent_non_psu_in_cr"])
        fy, st, ds = r["financial_year"], r["state_name"], r["district_name"]
        if st in ("Pan India", "Pan India (Other Centralized Funds)", NOT_MENTIONED):
            national[st if st != NOT_MENTIONED else "Not Mentioned (no state)"][fy] += amt
            continue
        sk = cdm_to_key.get(st)
        if not sk:
            continue
        state_total[sk][fy] += amt
        if ds in (NOT_MENTIONED, ""):
            unalloc[sk][fy] += amt
            continue
        name = resolve(sk, ds)
        if name is None:
            # West Bengal / Assam rows outside the IHR districts are expected; record others
            if sk not in ("WEST BENGAL", "ASSAM"):
                unmatched.add(f"{st} / {ds}")
            continue
        by_year[name][fy] += amt
        by_sector[name][r["development_sector"]] += amt
        psu[name] += num(r["amount_spent_psu_in_cr"])

    # ---------- company-level (partial, 2014..2019) ----------
    co = collections.defaultdict(lambda: collections.defaultdict(float))
    co_cin = {}
    co_years = set()
    co_unmatched = set()
    with open(os.path.join(RAW, "projects_by_companies.csv"), newline="") as fh:
        for r in csv.DictReader(fh):
            sk = co_to_key.get(r["state_name"])
            if not sk or r["district_name"] in (NOT_MENTIONED, ""):
                continue
            name = resolve(sk, r["district_name"])
            if name is None:
                if sk not in ("WEST BENGAL", "ASSAM"):
                    co_unmatched.add(f"{r['state_name']} / {r['district_name']} (company file)")
                continue
            co_years.add(r["year"][:4])
            co[name][r["company_name"].strip()] += num(r["amount_spent_in_lakhs"]) / 100.0
            co_cin[r["company_name"].strip()] = r["cin"]

    districts, no_data = {}, []
    for sk, ds in ihr.items():
        for d in ds:
            present = d in by_year
            entry = {"state": STATE_CDM[sk]}
            if present:
                entry["byYear"] = {y: r2(by_year[d].get(y, 0.0)) for y in years}
                entry["total"] = r2(sum(by_year[d].values()))
                entry["psuShareTotal"] = r2(psu[d])
                entry["bySector"] = {k: r2(v) for k, v in sorted(by_sector[d].items(), key=lambda kv: -kv[1]) if r2(v) > 0}
            else:
                entry["byYear"] = None
                entry["total"] = None
                entry["bySector"] = None
                no_data.append(f"{STATE_CDM[sk]} / {d}")
            top = sorted(co.get(d, {}).items(), key=lambda kv: -kv[1])[:5]
            entry["topCompanies"] = [{"company": c, "cin": co_cin.get(c, "NF"), "amountCr": r2(a)} for c, a in top if r2(a) > 0]
            districts[d] = entry

    states = {}
    for sk in ihr:
        states[STATE_CDM[sk]] = {
            "unallocatedByYear": {y: r2(unalloc[sk].get(y, 0.0)) for y in years},
            "unallocatedTotal": r2(sum(unalloc[sk].values())),
            "stateTotalByYear": {y: r2(state_total[sk].get(y, 0.0)) for y in years},
            "stateTotal": r2(sum(state_total[sk].values())),
        }

    out = {
        "years": years,
        "unit": "INR crore (PSU + non-PSU amount spent)",
        "districts": districts,
        "unmatched": sorted(unmatched | co_unmatched),
        "noSourceData": no_data,
        "states": states,
        "panIndia": {k: {"byYear": {y: r2(v.get(y, 0.0)) for y in years}, "total": r2(sum(v.values()))}
                     for k, v in national.items()},
        "source": DATASET_PAGE,
        "sourceResources": json.load(open(os.path.join(RAW, "resources_meta.json")))
        if os.path.exists(os.path.join(RAW, "resources_meta.json")) else RESOURCES,
        "notes": (
            "MCA National CSR Portal data (MCA Corporate Data Management) as republished by India Data Portal; "
            "csr.gov.in itself returns HTTP 403 to scripted clients and its exports are CAPTCHA-gated, so it was not scraped. "
            "byYear: 0 means no CSR spend tagged to that district in that FY; null byYear/total means the district does not "
            "appear in the source at all (listed in noSourceData: mostly districts carved out after the source's district "
            "master, whose spend is booked under the parent district, plus Muzaffarabad and Mirpur). "
            "states.unallocated = spend tagged to the state with district 'Not Mentioned'; for West Bengal and Assam this is "
            "statewide, not IHR-only. panIndia = spend tagged 'Pan India' or with no state, national context. "
            "bySector covers all FYs. Sikkim source already uses new district names (Gangtok, Mangan, Namchi, Gyalshing, Pakyong); "
            "Soreng is not separate. topCompanies come from the older India Data Portal 'CSR Projects By Companies' extract "
            "(dataset year field " + (f"{min(co_years)} to {max(co_years)}" if co_years else "NF") + ") which is far from complete "
            "and does not reconcile with the CDM totals: indicative only, amountCr summed over that window. "
            "Latest complete FY in source: " + years[-1] + "."
        ),
    }
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    json.dump(out, open(OUT, "w"), ensure_ascii=False, indent=1)
    have = sum(1 for v in districts.values() if v["byYear"] is not None)
    print(f"wrote {OUT}: {have}/{len(districts)} districts with data x {len(years)} FYs; "
          f"unmatched {len(out['unmatched'])}; noSourceData {len(no_data)}")


if __name__ == "__main__":
    if "--no-download" not in sys.argv:
        download()
    build()
