#!/usr/bin/env python3
"""
TCC check: one command after a /reloadui (or logout).

  1. runs tcc_market_views.py: listings vs market, my sales (time to sell), opportunities
  2. compares with the last check and writes check_summary.json + prints a short report:
       new sales since last check, listings per guild, above-market items, likely sales,
       top flip leads, and which dashboard files changed (unchanged ones need no upload)
  3. runs tcc_coach.py to rebuild the coach's Tasks.lua (automatic Listings section,
     hand-written sections from coach_plan.json)

Usage: python3 tcc_check.py
       (finds your ESO folder; keeps its files in Documents/TCC; writes the plan into AddOns/CoachClaude)
   or: python3 tcc_check.py <ESO live folder> <work folder> [AddOns/CoachClaude folder]
State (first-seen listings, sales log, last check) lives in <work>/market_state.json.
"""
import csv, glob, hashlib, json, os, subprocess, sys
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))


def rows(path):
    return list(csv.DictReader(open(path, encoding="utf-8"))) if path else []


def digest(path, skip=("snapshot_date", "days_listed", "listed_for")):
    """Content hash that ignores fields which change with the clock alone."""
    rs = rows(path)
    keep = [{k: v for k, v in r.items() if k not in skip} for r in rs]
    return hashlib.sha256(json.dumps(keep, sort_keys=True).encode()).hexdigest()[:16]


def main(live, work, coach_dir=None):
    os.makedirs(work, exist_ok=True)
    state_path = os.path.join(work, "market_state.json")
    before = json.load(open(state_path)) if os.path.exists(state_path) else {}
    seen_sales = set(before.get("sold", {}))
    last = before.get("last_check", {})

    views = os.path.join(work, "views")          # this run's CSVs; older runs' files are removed when allowed
    os.makedirs(views, exist_ok=True)
    for f in glob.glob(os.path.join(views, "*_2*.csv")):
        try:
            os.remove(f)
        except OSError:
            pass
    out = subprocess.run([sys.executable, "-I", os.path.join(HERE, "tcc_market_views.py"), live, views, state_path],
                         capture_output=True, text=True, check=True)
    views_out = json.loads(out.stdout)
    made = views_out["paths"]

    state = json.load(open(state_path))
    listings, sales, opps = rows(made.get("listings_vs_market")), rows(made.get("my_sales")), rows(made.get("opportunities"))
    new_sales = [v for k, v in state.get("sold", {}).items() if k not in seen_sales]
    new_sales.sort(key=lambda r: r["sale_time"], reverse=True)

    by_guild = {}
    for r in listings:
        g = by_guild.setdefault(r["guild"], {"listings": 0, "asking": 0})
        g["listings"] += 1
        g["asking"] += int(r["list_price_gold"])
    changed = {}
    digests = {}
    for kind, path in made.items():
        if not path:
            continue
        digests[kind] = digest(path)
        changed[kind] = digests[kind] != last.get("digests", {}).get(kind)

    summary = {
        "checked_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "server": views_out.get("server"),
        "ttc_site": views_out.get("ttc_site"),
        "files": made,
        "changed": changed,
        "new_sales": new_sales,
        "new_sales_net": sum(s["net_gold"] for s in new_sales),
        "sales_total": len(sales),
        "sales_total_net": sum(int(s["net_gold"]) for s in sales),
        "listings": len(listings),
        "asking": sum(int(r["list_price_gold"]) for r in listings),
        "by_guild": by_guild,
        "likely_to_sell": sum(int(r["likely_to_sell"]) for r in listings),
        "likely_net": sum(int(r["likely_net_gold"]) for r in listings),
        "above_market": [{k: r[k] for k in ("item", "guild", "quantity", "unit_gold", "market_sale_avg_gold",
                                             "gap_vs_sale_avg_pct", "market_sales_30d", "list_price_gold")}
                         for r in listings if r["status"] == "Above market"],
        "top_flips": [{k: r[k] for k in ("item", "market_low_gold", "buy_cap_gold", "market_sale_avg_gold",
                                          "margin_per_unit_gold", "market_sales_30d")} for r in opps[:5]],
        "previous_check": last.get("at"),
    }
    state["last_check"] = {"at": summary["checked_at"], "digests": digests}
    json.dump(state, open(state_path, "w"), indent=1)
    json.dump(summary, open(os.path.join(work, "check_summary.json"), "w"), indent=1)

    print(f"TCC check {summary['checked_at']} ({summary['server']} megaserver; previous: {summary['previous_check'] or 'none'})")
    print(f"  New sales: {len(new_sales)} (~{summary['new_sales_net']:,} net)")
    for s in new_sales[:12]:
        print(f"    {s['sale_time']}  {s['item']} x{s['quantity']}  {s['total_gold']:,}  ({s['time_to_sell']})")
    print(f"  Since tracking began: {summary['sales_total']} sales, ~{summary['sales_total_net']:,} net")
    print(f"  Listings: {summary['listings']}, ~{summary['asking']:,} asking  "
          + ", ".join(f"{g} {v['listings']}" for g, v in by_guild.items()))
    print(f"  Likely to sell: {summary['likely_to_sell']} (~{summary['likely_net']:,} net)   Above market: {len(summary['above_market'])}")
    print("  Dashboard files changed: " + (", ".join(k for k, v in changed.items() if v) or "none"))

    if coach_dir:
        sys.stdout.flush()
        subprocess.run([sys.executable, "-I", os.path.join(HERE, "tcc_coach.py"), work, coach_dir], check=True)


if __name__ == "__main__":
    if len(sys.argv) > 2:
        main(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else None)
    else:
        sys.path.insert(0, HERE)
        from tcc_export import find_live
        live = sys.argv[1] if len(sys.argv) > 1 else find_live()
        work = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(live))), "TCC")
        main(live, work, os.path.join(live, "AddOns", "CoachClaude"))
