#!/usr/bin/env python3
"""Phase 0 kill test for the Attest Stack.

Answers, with numbers, the two pre-committed kill criteria from IDEATION.md §10
plus the crosswalk question raised by the 2026-07-25 feasibility check:

  1. LINKAGE COVERAGE — what fraction of FY2026 checkbook spending dollars link
     to an Expense Budget line at flux grain (agency x budget code), and at the
     coarser agency x expense-category grain?  Pre-committed threshold: >= 60%
     at some sub-agency grain, else flux coarsens or the Grid Desk fallback fires.

  2. CIRCULARITY BASELINE (the Oklahoma test, adapted) — for the classification
     feature, does a trivial payee->category lookup already predict the recorded
     expense category?  If lookup accuracy >= 0.90 on held-out rows, the
     LLM-classification feature is presumed circular and is cut.

  3. FIELD AUDIT — which columns the Spending API actually returns (codes vs
     names), since the crosswalk from spending expense_category names to budget
     object codes is the known open risk.

Run from a machine with open internet (NOT the CC sandbox):

    python3 phase0/kill_test.py            # default: Parks (846) + Police (056)
    python3 phase0/kill_test.py 846 056 069 040   # any agency codes
    python3 phase0/kill_test.py --out some/path.md

Stdlib only. Prints PASS/FAIL verdicts and writes a timestamped run to
phase0/runs/kill_test_<UTC>.md.

OUTPUT POLICY (locked 2026-07-25). `phase0/kill_test_report.md` is a CURATED,
hand-appended document and is NEVER a write target of this script. It is the
only surviving record of the measured Run-1/Run-2 numbers — no source data is
cached in the repo and both APIs are live and mutable, so an overwrite is
unrecoverable. Runs land in phase0/runs/ under a timestamped name opened with
mode "x", so a collision raises instead of clobbering. Raw runs are evidence:
do not gitignore them.

Budget data: Socrata mwzb-yiwb (Expense Budget, OMB). Spending data: Checkbook
NYC API (sanctioned public API, XML over POST, 20k records/page).
"""

import argparse
import csv
import io
import json
import urllib.request
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from datetime import UTC, datetime
from pathlib import Path

CURATED_REPORT = Path(__file__).parent / "kill_test_report.md"
RUNS_DIR = Path(__file__).parent / "runs"

FY = "2026"
SOCRATA_BUDGET = "https://data.cityofnewyork.us/resource/mwzb-yiwb.json"
CHECKBOOK_API = "https://www.checkbooknyc.com/api"
PAGE = 20000          # Checkbook max per call
MAX_PAGES = 25        # safety cap per agency (500k rows)
LINKAGE_THRESHOLD = 0.60
CIRCULARITY_THRESHOLD = 0.90

SPEND_COLUMNS = [
    "agency", "department", "expense_category", "budget_code",
    "check_amount", "issue_date", "payee_name", "document_id",
    "spending_category", "fiscal_year",
]


def fetch_budget_rows(agency_codes):
    """All FY2026 Expense Budget rows for the given agencies, latest publication."""
    rows, offset = [], 0
    in_list = ",".join(f"'{c}'" for c in agency_codes)
    while True:
        q = (f"{SOCRATA_BUDGET}?$limit=50000&$offset={offset}"
             f"&$where=fiscal_year='{FY}' AND agency_number in({in_list})")
        with urllib.request.urlopen(q.replace(" ", "%20"), timeout=120) as r:
            batch = json.load(r)
        rows.extend(batch)
        if len(batch) < 50000:
            break
        offset += 50000
    if not rows:
        return []
    latest = max(r["publication_date"] for r in rows)
    return [r for r in rows if r["publication_date"] == latest]


def checkbook_request(agency_code, records_from):
    cols = "".join(f"<column>{c}</column>" for c in SPEND_COLUMNS)
    body = f"""<request>
  <type_of_data>Spending</type_of_data>
  <records_from>{records_from}</records_from>
  <max_records>{PAGE}</max_records>
  <search_criteria>
    <criteria><name>fiscal_year</name><type>value</type><value>{FY}</value></criteria>
    <criteria><name>agency_code</name><type>value</type><value>{agency_code}</value></criteria>
  </search_criteria>
  <response_columns>{cols}</response_columns>
</request>"""
    req = urllib.request.Request(
        CHECKBOOK_API, data=body.encode(), method="POST",
        headers={"Content-Type": "application/xml"})
    with urllib.request.urlopen(req, timeout=300) as r:
        return r.read()


def parse_spending(xml_bytes):
    """Return (rows, record_count, error_text). Tolerant of schema drift."""
    root = ET.fromstring(xml_bytes)
    status = root.findtext(".//status/result") or root.findtext(".//result") or ""
    messages = " ".join(e.text or "" for e in root.iter("message"))
    if "fail" in status.lower() or "error" in messages.lower():
        return [], 0, messages or status
    count = int(root.findtext(".//record_count") or 0)
    rows = []
    for tx in root.iter("transaction"):
        rows.append({child.tag: (child.text or "").strip() for child in tx})
    return rows, count, ""


def fetch_spending(agency_code):
    rows, start, pages = [], 1, 0
    while pages < MAX_PAGES:
        raw = checkbook_request(agency_code, start)
        batch, count, err = parse_spending(raw)
        if err:
            return rows, err
        rows.extend(batch)
        pages += 1
        if len(rows) >= count or not batch:
            break
        start += PAGE
    return rows, ""


def dollars(v):
    try:
        return float(v.replace(",", "") or 0)
    except (ValueError, AttributeError):
        return 0.0


def norm(s):
    return " ".join((s or "").upper().split())


def linkage(agency_code, budget_rows, spend_rows):
    """Coverage of spend dollars against budget keys at two candidate grains."""
    budget_codes = {norm(r.get("budget_code_number", "")) for r in budget_rows
                    if r.get("agency_number") == agency_code}
    # budget names too: spending budget_code may come back as code or name
    budget_names = {norm(r.get("budget_code_name", "")) for r in budget_rows
                    if r.get("agency_number") == agency_code}
    object_names = {norm(r.get("object_code_name", "")) for r in budget_rows
                    if r.get("agency_number") == agency_code}
    class_names = {norm(r.get("object_class_name", "")) for r in budget_rows
                   if r.get("agency_number") == agency_code}

    total = linked_bc = linked_cat = 0.0
    by_category = defaultdict(lambda: [0.0, 0.0])   # spending_category -> [linked, total]
    for row in spend_rows:
        amt = dollars(row.get("check_amount"))
        total += amt
        bc = norm(row.get("budget_code"))
        linked = bool(bc and (bc in budget_codes or bc in budget_names
                              or bc.split()[0] in budget_codes))
        if linked:
            linked_bc += amt
        sc = norm(row.get("spending_category")) or "(none)"
        by_category[sc][1] += amt
        if linked:
            by_category[sc][0] += amt
        cat = norm(row.get("expense_category"))
        if cat and (cat in object_names or cat in class_names):
            linked_cat += amt
    # Expense flux is only honest against expense-side spending; capital spend
    # maps to the capital plan by design, not the expense budget (confirmed by
    # the 2026-07-25 run: Parks capital contracts $597.8M at 0.0% linkage vs
    # payroll 99.5% / contracts 97.2%). Verdict therefore uses expense-side
    # coverage; whole-agency coverage stays reported for the audit page.
    EXPENSE_EXCLUDE = {"CAPITAL CONTRACTS", "TRUST & AGENCY"}
    exp_linked = sum(lk for sc, (lk, tot) in by_category.items()
                     if sc not in EXPENSE_EXCLUDE)
    exp_total = sum(tot for sc, (lk, tot) in by_category.items()
                    if sc not in EXPENSE_EXCLUDE)
    return {
        "total_dollars": total,
        "budget_code_coverage": linked_bc / total if total else 0.0,
        "expense_side_coverage": exp_linked / exp_total if exp_total else 0.0,
        "expense_side_dollars": exp_total,
        "category_name_coverage": linked_cat / total if total else 0.0,
        "n_spend_rows": len(spend_rows),
        "n_budget_lines": sum(1 for r in budget_rows
                              if r.get("agency_number") == agency_code),
        "by_spending_category": {
            sc: {"coverage": (lk / tot if tot else 0.0), "dollars": tot}
            for sc, (lk, tot) in sorted(by_category.items(),
                                        key=lambda kv: -kv[1][1])
        },
    }


def circularity(spend_rows):
    """Payee->expense_category majority-vote lookup vs holdout. High accuracy
    means the category is derivable from payee identity alone -> classification
    feature is circular (the Oklahoma failure) and gets cut."""
    labeled = [(norm(r.get("payee_name")), norm(r.get("expense_category")))
               for r in spend_rows
               if r.get("payee_name") and r.get("expense_category")]
    if len(labeled) < 200:
        return None
    split = int(len(labeled) * 0.8)
    train, hold = labeled[:split], labeled[split:]
    table = defaultdict(Counter)
    for payee, cat in train:
        table[payee][cat] += 1
    lookup = {p: c.most_common(1)[0][0] for p, c in table.items()}
    seen = [(p, c) for p, c in hold if p in lookup]
    if not seen:
        return None
    correct = sum(1 for p, c in seen if lookup[p] == c)
    return {"holdout_n": len(seen), "lookup_accuracy": correct / len(seen),
            "payee_coverage": len(seen) / len(hold)}


def resolve_out_path(explicit):
    """Where this run is written. Never the curated report (see module docstring)."""
    if explicit:
        path = Path(explicit)
        if path.resolve() == CURATED_REPORT.resolve():
            raise SystemExit(
                f"refusing to write {path}: that file is the curated, hand-appended "
                "record of the measured runs and is never a write target. Omit --out "
                "to land a timestamped run in phase0/runs/, then append by hand."
            )
        return path
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    return RUNS_DIR / f"kill_test_{stamp}.md"


def main():
    ap = argparse.ArgumentParser(description="Phase 0 kill test (see module docstring).")
    ap.add_argument("agencies", nargs="*", default=[], help="agency codes; default 846 056")
    ap.add_argument("--out", default=None, help="output path; default phase0/runs/<timestamp>.md")
    args = ap.parse_args()

    out_path = resolve_out_path(args.out)
    agencies = args.agencies or ["846", "056"]   # Parks, Police
    report = ["# Phase 0 kill test report", "",
              f"Fiscal year {FY}; agencies {', '.join(agencies)}.", ""]
    budget_rows = fetch_budget_rows(agencies)
    report.append(f"Budget rows fetched (latest publication): {len(budget_rows)}")
    verdicts = []

    for code in agencies:
        spend_rows, err = fetch_spending(code)
        report.append(f"\n## Agency {code}")
        if err:
            report.append(f"SPENDING API ERROR: {err}")
            verdicts.append((code, "BLOCKED", 0.0))
            continue
        if spend_rows:
            report.append(f"Fields returned by Spending API: "
                          f"{sorted(spend_rows[0].keys())}")
        link = linkage(code, budget_rows, spend_rows)
        best = link["expense_side_coverage"]
        report.append(f"Spend rows: {link['n_spend_rows']}; "
                      f"budget lines: {link['n_budget_lines']}; "
                      f"total ${link['total_dollars']:,.0f}")
        report.append(f"Coverage at agency x budget_code (all spend): "
                      f"{link['budget_code_coverage']:.1%}")
        report.append(f"EXPENSE-SIDE coverage (verdict grain; excludes capital "
                      f"and trust categories): {link['expense_side_coverage']:.1%} "
                      f"of ${link['expense_side_dollars']:,.0f}")
        report.append(f"Coverage at agency x expense-category name: "
                      f"{link['category_name_coverage']:.1%}")
        report.append("Coverage by spending category (tests the capital-vs-"
                      "expense hypothesis — expense flux should only be "
                      "measured against expense-side categories):")
        for sc, stats in link["by_spending_category"].items():
            report.append(f"  - {sc}: {stats['coverage']:.1%} of "
                          f"${stats['dollars']:,.0f}")
        circ = circularity(spend_rows)
        if circ:
            report.append(f"Oklahoma baseline: payee->category lookup accuracy "
                          f"{circ['lookup_accuracy']:.1%} on {circ['holdout_n']} "
                          f"holdout rows ({circ['payee_coverage']:.0%} payees seen)")
            if circ["lookup_accuracy"] >= CIRCULARITY_THRESHOLD:
                report.append("-> CLASSIFICATION FEATURE PRESUMED CIRCULAR: CUT "
                              "(pre-committed rule)")
        verdicts.append((code, "PASS" if best >= LINKAGE_THRESHOLD else "FAIL", best))

    report.append("\n## Verdict")
    for code, verdict, best in verdicts:
        report.append(f"- Agency {code}: {verdict} (best-grain coverage {best:.1%}; "
                      f"threshold {LINKAGE_THRESHOLD:.0%})")
    if all(v == "FAIL" for _, v, _ in verdicts):
        report.append("\nALL AGENCIES FAIL -> coarsen flux grain or trigger the "
                      "Grid Desk fallback (pre-committed).")

    out = "\n".join(report)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    # mode "x": a collision raises rather than silently replacing a prior run.
    with open(out_path, "x") as f:
        f.write(out + "\n")
    print(out)
    print(f"\n[run written to {out_path}]")


if __name__ == "__main__":
    main()
