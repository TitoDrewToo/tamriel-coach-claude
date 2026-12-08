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
    # the same item sent twice gives one intel card (the latest send wins)
    latest = {}
    for i in sorted(inbox, key=lambda i: i.get("t") or 0):
        latest[(i.get("name") or "").lower()] = i
    return list(latest.values()), writs


def coach_state(live):
    """Your ticks in game: task id -> {"s": done|clear|remove|skip|partial|approved, ...}."""
    path = os.path.join(live, "SavedVariables", "CoachClaude.lua")
    if not os.path.exists(path):
        return {}
    sys.path.insert(0, HERE)
    from tcc_export import read_var
    try:
        sv = read_var(path, "CoachClaude_SV")
    except (ValueError, json.JSONDecodeError):
        return {}
    out = {}
    for acct in sv.get("Default", {}).values():
        st = (acct.get("$AccountWide") or {}).get("state") or {}
        out.update({str(k): v for k, v in st.items() if isinstance(v, dict)})
    return out


GONE = {"done": "done", "clear": "cleared", "remove": "never again"}


def tidy_plan(plan_path, state, listings, sold, buys, now):
    """Drop finished tasks from coach_plan.json so the list stays short (standing groups are never
       trimmed: "standing": true, a daily "reset", or "keep" in the name):
       - ticked Done, Clear or Never-suggest-again in game;
       - buy tasks whose store buys reached the quantity;
       - sell tasks whose item was listed or sold (in that quantity) after the task was added.
       New tasks get an "added" time so older listings of the same item don't complete them."""
    if not os.path.exists(plan_path):
        return []
    plan = json.load(open(plan_path))
    dropped, changed = [], False
    for g in plan.get("groups", []):
        if g.get("standing") or g.get("reset") or "keep" in (g.get("name", "") + " " + g.get("where", "")).lower():
            continue                     # standing lists (and keep lists): a tick means "stored" or "done today", not "finished"
        keep = []
        for t in g.get("tasks", []):
            tid_, s = str(t.get("id")), (state.get(str(t.get("id"))) or {}).get("s")
            if not t.get("added"):
                t["added"], changed = now, True
            why = GONE.get(s)
            item, qty = (t.get("item") or "").lower(), int(t.get("qty") or 0)
            if not why and item and qty and s not in ("skip",):
                if t.get("kind") == "buy":
                    got = sum(int(b.get("qty", 0)) for b in buys if str(b.get("id")) == tid_ and not b.get("dry"))
                    if got >= qty:
                        why = f"bought {got}"
                elif g.get("section") in ("Sell", "Flip"):
                    since = t["added"]
                    listed = sum(int(r["quantity"]) for r in listings
                                 if r["item"].lower() == item and (r.get("first_seen") or "") >= since
                                 and (not g.get("guild") or r["guild"] == g["guild"]))
                    gone = sum(int(v.get("quantity", 0)) for v in sold.values()
                               if (v.get("item") or "").lower() == item and (v.get("sale_time") or "") >= since)
                    if listed + gone >= qty:
                        why = f"listed {listed}" + (f", sold {gone}" if gone else "")
            if why:
                dropped.append(f"{t.get('text') or t.get('item') or tid_} ({why})")
                changed = True
            else:
                keep.append(t)
        g["tasks"] = keep
    if changed:
        plan["groups"] = [g for g in plan.get("groups", []) if g.get("tasks")]
        json.dump(plan, open(plan_path, "w"), indent=1)
    return dropped


def _round_price(x):
    return int(round(x / 50) * 50) if x >= 1000 else (int(round(x / 5) * 5) if x >= 100 else max(1, int(round(x))))


def assess(live, server, items, sold=None, plan=None, listings=None):
    """Intel on each item the player sent to the coach: one verdict (sell / keep / hold) with a target
    price worked out from the market, the player's own sales and their plan. Buying advice is added
    as a second line because intent is unknown."""
    if not items:
        return []
    sys.path.insert(0, HERE)
    from tcc_export import Market
    try:
        mk = Market(os.path.join(live, "AddOns"), server)
    except Exception:
        return items
    sold = list((sold or {}).values())
    plan = plan or {}
    keep_names = {t["item"].lower() for t in plan.get("stock", []) if t.get("item")}
    for g in plan.get("groups", []):
        if g.get("section") == "Crafting" or "keep" in (g.get("name", "") + g.get("where", "")).lower():
            keep_names |= {(t.get("item") or "").lower() for t in g.get("tasks", []) if t.get("item")}
    my_listed = {}
    for r in listings or []:
        my_listed.setdefault(r["item"].lower(), []).append(r)

    out, seen = [], set()
    for it in sorted(items, key=lambda i: -int(i.get("t", 0))):
        name = it.get("name", "")
        if name.lower() in seen:            # one card per item, newest send wins
            continue
        seen.add(name.lower())
        s = mk.by_name(name) or {}
        sa = float(s.get("SA") or s.get("A") or 0)
        se, ec, ask = int(s.get("SE") or 0), int(s.get("EC") or 0), float(s.get("A") or 0)
        count = int(it.get("count") or 1)
        card = dict(it, sale_avg=round(sa, 1), sales_month=se, listed=ec, value=round(sa * count))
        if not sa:
            card.update(verdict="ASK", headline="no market data: ask your coach",
                        selling="TTC has no sales for this item, so there is nothing to price it from.",
                        buying="No price history to judge a deal.")
            out.append(card); continue

        # 1. supply pressure: months of listings at the current sales rate
        months = ec / se if se else 99
        factor = 1.05 if months < 0.5 else 1.0 if months < 1.5 else 0.95 if months < 3 else 0.90
        target = sa * factor
        basis = [f"sale average {round(sa):,}", f"{months:.1f} months of supply ({ec:,} listed, {se:,} sold/month)"]
        # 2. what this player actually got for it
        mine = sorted(float(r["unit_gold"]) for r in sold if r.get("item", "").lower() == name.lower())
        days = sorted(float(r["days_to_sell"]) for r in sold if r.get("item", "").lower() == name.lower()
                      and r.get("days_to_sell") is not None)
        if len(mine) >= 2:
            med = mine[len(mine) // 2]
            target = (target + med) / 2
            basis.append(f"your {len(mine)} sales at ~{round(med):,}")
        # 3. never above the typical asking price, never far under what sells
        if ask and target > ask:
            target = ask
        target = _round_price(max(target, sa * 0.85))
        net = round(target * count * 0.92)
        if len(days) >= 2:
            eta = f"you sold these in ~{days[len(days) // 2]:.0f} days before"
        else:
            eta = "should sell within days" if months < 0.5 else "about a week" if months < 1.5 else "1-3 weeks"
        conf = "high" if se >= 100 else "medium" if se >= 20 else "low"

        listed_now = my_listed.get(name.lower())
        if name.lower() in keep_names:
            verdict, head = "KEEP", f"KEEP: your plan uses it (market ~{round(sa):,} each)"
            why = "It is in your crafting plan or stock targets. Sell only the surplus."
        elif round(sa * count) < 1000:
            verdict, head = "KEEP", f"KEEP or use: ~{round(sa * count):,} for all {count}, not worth a trader slot"
            why = "A slot is worth more listing something bigger. Use it, keep it, or vendor it."
        elif se < 20:
            verdict, head = "HOLD", f"HOLD: thin market, list at {target:,} only with a spare slot"
            why = f"Only {se} sales a month, so the average is shaky and it may sit for weeks."
        else:
            verdict, head = "SELL", f"SELL at {target:,} each (~{net:,} net for {count}) - {eta}"
            why = ("Priced a little under the average to beat the queue of listings." if factor < 1 else
                   "Priced a little over the average: buyers have few listings to choose from." if factor > 1 else
                   "Priced at what buyers actually pay.")
        if listed_now:
            r = listed_now[0]
            why += f" You already list it at {round(float(r['unit_gold'])):,} in {r['guild']}."
        cap = _round_price(sa * 0.8)
        buying = (f"Flip only under {cap:,} each (80% of the average); it moves fast." if se >= 100 and months < 1.5 else
                  f"For your own use, pay up to ~{_round_price(sa * 0.95):,}; too slow or crowded to flip.")
        card.update(verdict=verdict, target=target, confidence=conf, ask_gap=round((ask / sa - 1) * 100) if ask else 0,
                    headline=f"{head} [{conf} confidence]",
                    selling=f"{why} Based on: " + "; ".join(basis) + ".", buying=buying)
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
    plan = json.load(open(plan_path)) if os.path.exists(plan_path) else {}
    summary["inbox"] = assess(live, summary.get("server") or "EU", summary["inbox"],
                              state.get("sold", {}), plan, listings)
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
        all_buys = coach_buys(live, 0)
        dropped = tidy_plan(plan_path, coach_state(live), listings, state.get("sold", {}), all_buys,
                            datetime.now().strftime("%Y-%m-%d %H:%M"))
        if dropped:
            print(f"  Plan tidy: {len(dropped)} finished task(s) cleared: " + "; ".join(dropped[:10]))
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
