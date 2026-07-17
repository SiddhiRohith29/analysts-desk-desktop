#!/usr/bin/env python3
"""
build_sponsors.py — build sponsors.json for The Analyst's Desk.

WHY YOU RUN THIS AND NOT CLAUDE:
  The USCIS/DOL files are large government downloads. This script turns them into one
  compact sponsors.json that the job tracker reads to show sponsorship badges and to
  weight match scores.

WHAT YOU NEED (both free, public domain, no signup):

  1) USCIS H-1B Employer Data Hub  (REQUIRED — approvals/denials per employer per year)
     https://www.uscis.gov/tools/reports-and-studies/h-1b-employer-data-hub
     -> "Employer Data Hub Files" -> download the CSV for each fiscal year you want.
     Expected columns (names vary slightly by year — this script is tolerant):
        Fiscal Year, Employer (Petitioner) Name, Petitioner City, Petitioner State,
        Initial Approval, Initial Denial, Continuing Approval, Continuing Denial

  2) DOL LCA Disclosure Data  (OPTIONAL — adds median wage by SOC code)
     https://www.dol.gov/agencies/eta/foreign-labor/performance
     -> "LCA Programs (H-1B, H-1B1, E-3)" -> download H-1B_Disclosure_Data_FY####.xlsx
     Expected columns: EMPLOYER_NAME, SOC_CODE, WAGE_RATE_OF_PAY_FROM, WAGE_UNIT_OF_PAY

USAGE:
    pip install pandas openpyxl
    python build_sponsors.py --uscis h1b_datahubexport-2024.csv h1b_datahubexport-2023.csv
    python build_sponsors.py --uscis *.csv --lca H-1B_Disclosure_Data_FY2024.xlsx
    python build_sponsors.py --uscis *.csv --min-filings 5 --out sponsors.json

THEN:
    - Running behind server.js? Drop sponsors.json next to JobTracker.html — it auto-loads.
    - Double-clicking the HTML? Open "Data & API" -> "Load sponsors.json" and pick the file.

NOTE ON APPROVAL RATES:
    This script keeps INITIAL and CONTINUING petitions separate on purpose. Headline
    "98% approval" figures blend them, and continuing petitions (renewals) approve at
    much higher rates — which inflates the number that matters to a new hire. The app
    shows the INITIAL rate.
"""

import argparse
import glob
import json
import re
import sys
from datetime import datetime, timezone

try:
    import pandas as pd
except ImportError:
    sys.exit("pandas is required.  Run:  pip install pandas openpyxl")

# --- must stay identical to normCo() in JobTracker.html ---
_SUFFIX_RX = re.compile(r"\b(inc|llc|ltd|limited|corp|corporation|co|company|plc|lp|llp|gmbh|holdings|group|usa|us)\b")

def norm_co(s):
    s = str(s or "").lower()
    s = s.replace(".", "").replace(",", "")
    s = s.replace("&", " and ")
    s = _SUFFIX_RX.sub("", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def pick(df, *candidates):
    """Find a column by fuzzy name match; returns the real column name or None."""
    lowered = {c.lower().strip(): c for c in df.columns}
    for cand in candidates:
        c = cand.lower()
        if c in lowered:
            return lowered[c]
    for cand in candidates:
        c = cand.lower()
        for lc, real in lowered.items():
            if c in lc:
                return real
    return None


def to_int(v):
    try:
        if pd.isna(v):
            return 0
        return int(float(v))
    except Exception:
        return 0


def load_uscis(paths):
    employers = {}
    years_seen = set()
    for path in paths:
        print(f"  reading {path} …")
        try:
            df = pd.read_csv(path, encoding="latin-1", low_memory=False)
        except Exception as e:
            print(f"    !! skipped ({e})")
            continue

        c_name = pick(df, "Employer (Petitioner) Name", "Employer Petitioner Name", "employer")
        c_year = pick(df, "Fiscal Year", "fiscal_year", "year")
        c_ia = pick(df, "Initial Approval", "initial approvals", "new employment approval")
        c_id = pick(df, "Initial Denial", "initial denials")
        c_ca = pick(df, "Continuing Approval", "continuing approvals")
        c_cd = pick(df, "Continuing Denial", "continuing denials")
        c_state = pick(df, "Petitioner State", "state")
        c_city = pick(df, "Petitioner City", "city")

        if not c_name:
            print("    !! no employer-name column found; columns are:")
            print("      ", list(df.columns)[:12])
            continue

        for row in df.itertuples(index=False):
            d = dict(zip(df.columns, row))
            raw = str(d.get(c_name, "") or "").strip()
            key = norm_co(raw)
            if not key:
                continue
            yr = to_int(d.get(c_year)) if c_year else 0
            if yr:
                years_seen.add(yr)
            e = employers.setdefault(key, {
                "name": raw, "ia": 0, "id": 0, "ca": 0, "cd": 0,
                "total": 0, "lastFiled": 0, "state": "", "city": "",
            })
            e["ia"] += to_int(d.get(c_ia)) if c_ia else 0
            e["id"] += to_int(d.get(c_id)) if c_id else 0
            e["ca"] += to_int(d.get(c_ca)) if c_ca else 0
            e["cd"] += to_int(d.get(c_cd)) if c_cd else 0
            if yr > e["lastFiled"]:
                e["lastFiled"] = yr
                if c_state:
                    e["state"] = str(d.get(c_state, "") or "")[:2]
                if c_city:
                    e["city"] = str(d.get(c_city, "") or "")
    for e in employers.values():
        e["total"] = e["ia"] + e["id"] + e["ca"] + e["cd"]
    return employers, sorted(years_seen)


ANNUALIZE = {"Year": 1, "Hour": 2080, "Month": 12, "Week": 52, "Bi-Weekly": 26, "Hourly": 2080}

def load_lca_wages(paths, employers):
    """Attach median annual wage per SOC code, per employer."""
    bucket = {}
    for path in paths:
        print(f"  reading {path} …")
        try:
            if path.lower().endswith((".xlsx", ".xls")):
                df = pd.read_excel(path)
            else:
                df = pd.read_csv(path, encoding="latin-1", low_memory=False)
        except Exception as e:
            print(f"    !! skipped ({e})")
            continue

        c_name = pick(df, "EMPLOYER_NAME", "employer name")
        c_soc = pick(df, "SOC_CODE", "soc code")
        c_wage = pick(df, "WAGE_RATE_OF_PAY_FROM", "wage rate of pay from")
        c_unit = pick(df, "WAGE_UNIT_OF_PAY", "wage unit of pay")
        if not (c_name and c_soc and c_wage):
            print("    !! missing expected LCA columns; skipping this file")
            continue

        for row in df[[c for c in [c_name, c_soc, c_wage, c_unit] if c]].itertuples(index=False):
            vals = list(row)
            raw, soc, wage = vals[0], vals[1], vals[2]
            unit = vals[3] if len(vals) > 3 else "Year"
            key = norm_co(raw)
            if key not in employers:
                continue
            try:
                w = float(str(wage).replace("$", "").replace(",", ""))
            except Exception:
                continue
            mult = ANNUALIZE.get(str(unit).strip().title(), 1)
            annual = w * mult
            if annual < 15000 or annual > 900000:
                continue
            bucket.setdefault(key, {}).setdefault(str(soc)[:7], []).append(annual)

    for key, socs in bucket.items():
        med = {}
        for soc, arr in socs.items():
            arr.sort()
            med[soc] = int(arr[len(arr) // 2])
        employers[key]["medianWage"] = med
    return employers


def main():
    ap = argparse.ArgumentParser(description="Build sponsors.json from USCIS + DOL public data")
    ap.add_argument("--uscis", nargs="+", required=True, help="USCIS Employer Data Hub CSV file(s)")
    ap.add_argument("--lca", nargs="*", default=[], help="DOL LCA disclosure file(s) (optional, adds wages)")
    ap.add_argument("--out", default="sponsors.json")
    ap.add_argument("--min-filings", type=int, default=1,
                    help="drop employers with fewer total filings (raise to shrink the file)")
    ap.add_argument("--since", type=int, default=0, help="only keep employers who filed in/after this year")
    args = ap.parse_args()

    uscis_paths = [p for pat in args.uscis for p in (glob.glob(pat) or [pat])]
    lca_paths = [p for pat in args.lca for p in (glob.glob(pat) or [pat])]

    print("Reading USCIS Employer Data Hub …")
    employers, years = load_uscis(uscis_paths)
    if not employers:
        sys.exit("No employers parsed. Check that you passed the USCIS Data Hub CSV(s).")
    print(f"  parsed {len(employers):,} employers across fiscal years {years}")

    if lca_paths:
        print("Reading DOL LCA disclosure data (wages) …")
        load_lca_wages(lca_paths, employers)

    before = len(employers)
    employers = {
        k: v for k, v in employers.items()
        if v["total"] >= args.min_filings and (not args.since or v["lastFiled"] >= args.since)
    }
    print(f"  kept {len(employers):,} of {before:,} after filters")

    out = {
        "meta": {
            "generatedAt": datetime.now(timezone.utc).isoformat(),
            "years": years,
            "employers": len(employers),
            "sources": ["USCIS H-1B Employer Data Hub"] + (["DOL LCA Disclosure Data"] if lca_paths else []),
            "note": "Initial vs continuing petitions kept separate on purpose; continuing (renewal) approvals inflate blended rates.",
        },
        "employers": employers,
    }
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(out, f, separators=(",", ":"))

    import os
    mb = os.path.getsize(args.out) / 1e6
    print(f"\nWrote {args.out}  ({mb:.1f} MB, {len(employers):,} employers)")
    if mb > 4:
        print("  Tip: >4 MB may not cache in browser storage. Either run behind server.js")
        print("       (recommended — no size limit), or re-run with --min-filings 5 --since 2022")
    print("\nNext: put sponsors.json beside JobTracker.html (server.js auto-loads it),")
    print("      or use Data & API -> Load sponsors.json if you double-click the HTML.")


if __name__ == "__main__":
    main()
