#!/usr/bin/env python3
"""
TCC check: one command after a /reloadui (or logout).

  1. runs tcc_market_views.py: listings vs market, my sales (time to sell), opportunities
  2. compares with the last check and writes check_summary.json + prints a short report:
       new sales since last check, listings per guild, above-market items, likely sales,
       top flip leads, and which dashboard files changed (unchanged ones need no upload)
  3. reads what the Coach addon bought at guild stores (approved buys, dry runs logged separately)
  4. runs tcc_coach.py to rebuild the coach's Tasks.lua (automatic Listings section,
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


def coach_buys(live, since):
    """Store actions the Coach addon logged (CoachClaude_SV ... buys) after `since` (epoch seconds)."""
    path = os.path.join(live, "SavedVariables", "CoachClaude.lua")
    if not os.path.exists(path):
        return []
    sys.path.insert(0, HERE)
    from tcc_export import read_var
    try:
        sv = read_var(path, "CoachClaude_SV")
    except (ValueError, json.JSONDecodeError):
        return []
    found = []

    def walk(node):
        if isinstance(node, dict):
            if isinstance(node.get("buys"), (list, dict)):
                b = node["buys"]
                found.extend(b.values() if isinstance(b, dict) else b)
            for v in node.values():
                if isinstance(v, dict) and v is not node.get("buys"):
                    walk(v)
    walk(sv)
    return sorted((b for b in found if int(b.get("t", 0)) > since), key=lambda b: b.get("t", 0))


def inventory_counts(live, server):
    """Item name -> total count across bags, bank, craft bag and houses (Inventory Insight)."""
    path = os.path.join(live, "SavedVariables", "IIfA.lua")
    if not os.path.exists(path):
        return {}
    sys.path.insert(0, HERE)
    from tcc_export import read_var
    try:
        d = read_var(path, "IIFA_DATABASE")
    except (ValueError, json.JSONDecodeError):
        return {}
    counts = {}
    for acct, a in d.items():
        if not str(acct).startswith("@"):
            continue
        servers = a.get("servers", {})
        srv = servers.get(server) or next(iter(servers.values()), {})
        for v in srv.get("DBv3", {}).values():
            name = v.get("itemName", "")
            for b in v.get("locations", {}).values():
                counts[name] = counts.get(name, 0) + sum(b.get("bagSlot", {}).values())
    return counts


def coach_notes(live):
    """What the player flagged in game: items sent to the coach, and active crafting writs."""
    path = os.path.join(live, "SavedVariables", "CoachClaude.lua")
    if not os.path.exists(path):
        return [], []
    sys.path.insert(0, HERE)
    from tcc_export import read_var
    try:
        sv = read_var(path, "CoachClaude_SV")
    except (ValueError, json.JSONDecodeError):
        return [], []
    L = lambda x: list(x.values()) if isinstance(x, dict) else (x or [])
    inbox, writs = [], []
    for acct in sv.get("Default", {}).values():
        a = acct.get("$AccountWide", {})
        inbox += L(a.get("inbox"))
        for q in L((a.get("writs") or {}).get("quests")):
            writs.append({"name": q.get("name"), "steps": [s for s in L(q.get("steps")) if not s.get("done")]})
    return inbox, writs


def assess(live, server, items):
    """Intel on each item the player sent to the coach: worth, movement, price signal, and what to do
    if selling or if buying. The player's intent is unknown, so both angles are given."""
    if not items:
        return []
    sys.path.insert(0, HERE)
    from tcc_export import Market
    try:
        mk = Market(os.path.join(live, "AddOns"), server)
    except Exception:
        return items
    out, seen = [], set()
    for it in sorted(items, key=lambda i: -int(i.get("t", 0))):
        name = it.get("name", "")
        if name in seen:            # one card per item, newest send wins
            continue
        seen.add(name)
        s = mk.by_name(name) or {}
        sa = float(s.get("SA") or s.get("A") or 0)
        se, ec, ask = int(s.get("SE") or 0), int(s.get("EC") or 0), float(s.get("A") or 0)
        count = int(it.get("count") or 1)
        value = round(sa * count)
        card = dict(it, sale_avg=round(sa, 1), sales_month=se, listed=ec, value=value)
        if not sa:
            card.update(headline="no market data", selling="TTC has no sales for this; ask Claude.", buying="No price history to judge a deal.")
            out.append(card); continue
        movement = "high movement" if se >= 100 else ("steady movement" if se >= 20 else "slow movement")
        worth = "low value" if sa < 100 else ("mid value" if sa < 1000 else "high value")
        gap = round((ask / sa - 1) * 100) if ask else 0
        price = (f"listings {gap}% over what sells" if gap >= 15 else
                 (f"listings {-gap}% under what sells" if gap <= -10 else "listings near what sells"))
        each = f"~{round(sa):,}" if sa >= 10 else f"~{sa:.0f}"
        if value < 1000:
            selling = f"~{value:,} for all {count}: not worth a trader slot. Keep, use or vendor."
        elif se >= 20:
            selling = f"List at about {round(sa):,} each (~{round(value * 0.92):,} for all after fees); it moves."
        else:
            selling = f"About {round(sa):,} each, but only {se} sales a month: list only with a spare slot."
        buying = (f"Plenty listed ({ec:,}); don't pay more than {each} each." if ec >= se else
                  f"Scarce ({ec} listed for {se} sales a month); fair price is {each}, so expect to pay near it.")
        card.update(headline=f"{movement} · {worth} ({each} each) · {price}", selling=selling, buying=buying,
                    ask_gap=gap)
        out.append(card)
    return out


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
    # stock targets from coach_plan.json: {"stock": [{"item": "Rubedite Ingot", "min": 100}]}
    plan_path = os.path.join(work, "coach_plan.json")
    targets = (json.load(open(plan_path)).get("stock", []) if os.path.exists(plan_path) else [])
    counts = inventory_counts(live, summary.get("server") or "EU") if targets else {}
    summary["stock_low"] = [{"item": t["item"], "have": counts.get(t["item"], 0), "min": int(t["min"])}
                            for t in targets if counts.get(t["item"], 0) < int(t["min"])]
    summary["inbox"], summary["writs"] = coach_notes(live)
    summary["inbox"] = assess(live, summary.get("server") or "EU", summary["inbox"])
    buys = coach_buys(live, int(last.get("coach_buys_t", 0)))
    real = [b for b in buys if not b.get("dry")]
    summary["coach_buys"] = real
    summary["coach_spent"] = sum(int(b["total"]) for b in real)
    summary["coach_dry_runs"] = [b for b in buys if b.get("dry")]
    state["last_check"] = {"at": summary["checked_at"], "digests": digests,
                           "coach_buys_t": max([int(b.get("t", 0)) for b in buys] + [int(last.get("coach_buys_t", 0))])}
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
    if summary["coach_buys"] or summary["coach_dry_runs"]:
        print(f"  Coach store buys: {len(real)} (~{summary['coach_spent']:,} spent)"
              + (f", {len(summary['coach_dry_runs'])} dry-run" if summary["coach_dry_runs"] else ""))
        for b in buys[-12:]:
            print(f"    {'DRY ' if b.get('dry') else ''}{b['item']} x{b['qty']} @ {round(float(b['unit'])):,} = {int(b['total']):,}"
                  f"  at {b.get('guild', '?')}  ({b.get('how', '')})")
    for s_ in summary["stock_low"]:
        print(f"  Low stock: {s_['item']} {s_['have']:,} (target {s_['min']:,})")
    if summary["inbox"]:
        for i in summary["inbox"][:10]:
            print(f"  Intel: {i.get('name')} x{i.get('count', 1)}: {i.get('headline', '')}")
    for w in summary["writs"]:
        if w["steps"]:
            print(f"  Writ: {w['name']}: " + "; ".join(s_["text"] for s_ in w["steps"]))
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
