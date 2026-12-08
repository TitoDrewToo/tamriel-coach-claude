#!/usr/bin/env python3
"""
Build the coach's Tasks.lua from a check.

  - LISTINGS section is automatic, from check_summary.json: what is on your traders,
    sales so far, and the above-market items (relist near the sale average when they expire).
  - Every other section comes from coach_plan.json, which Claude writes by hand:
      {"message": "...", "sectionNotes": {...}, "groups": [{"section": "Flip", "name": ..., "tasks": [...]}]}
    A hand-written group in the Listings section is kept too (it is placed after the automatic ones).

Task ids stay stable between checks so your ticks in game carry over.

Buy tasks the addon can act on at a guild store (approved buys, v1.7+) need, in a group with "guild":
    {"id": "...", "kind": "buy", "item": "Kuta", "qty": 20, "price": 100, "avg": 110, "approved": false}
  price = target per item, avg = TTC sale average (for the never-above-average rule).
  "approved": true only when the player said so in chat; otherwise they approve in game.
  "quality": 1-5 (5 = gold) when the same name comes in several qualities (glyphs, gear):
  the store then only buys that quality. Without it, a cheap purple glyph matches a gold one.

Group flags: "standing": true keeps a group's tasks across checks (a tick means "have it" or
"stored", not "finished"); "reset": "daily" makes a routine whose ticks clear in game at the
daily reset ("resetHourUTC", default 3 for EU, 10 for NA). Groups with "keep" in the name are
standing too.

Finished tasks leave the plan on each check (tcc_check.py tidy): ticked Done, Clear or
Never-suggest-again, buy tasks the store filled, and sell tasks whose item was listed or sold after
the task was added ("added" is stamped on first sight).

Usage: python3 tcc_coach.py <work folder> <AddOns/CoachClaude folder>
"""
import hashlib, json, os, sys
from datetime import datetime

SECTIONS = ["Crafting", "Buy", "Sell", "Listings", "Flip", "Intel"]
DEFAULT_NOTES = {
    "Intel": "Items you sent to Coach (right-click > Send to Coach): what they're worth and how they move.",
    "Crafting": "Writs and stock targets.",
    "Buy": "Buys worth making. Flip leads live on the dashboard: TCC - Market > Fast flips to check.",
    "Sell": "Things to list or vendor.",
    "Listings": "What is on your traders now. Hold prices unless a note says otherwise.",
    "Flip": "Items bought to resell.",
}


def lua(v, ind=0):
    pad = "  " * ind
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, (int, float)):
        return str(int(v)) if float(v).is_integer() else str(v)
    if isinstance(v, str):
        return '"' + v.replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ") + '"'
    if isinstance(v, list):
        if not v:
            return "{}"
        if all(isinstance(x, str) for x in v):
            return "{ " + ", ".join(lua(x) for x in v) + " }"
        return "{\n" + "".join(f"{pad}  {lua(x, ind + 1)},\n" for x in v) + pad + "}"
    if isinstance(v, dict):
        flat = all(not isinstance(x, (dict, list)) for x in v.values())
        if flat and len(v) <= 8:
            return "{ " + ", ".join(f"{k} = {lua(x)}" for k, x in v.items()) + " }"
        return "{\n" + "".join(f"{pad}  {k} = {lua(x, ind + 1)},\n" for k, x in v.items()) + pad + "}"
    raise TypeError(type(v))


def tid(*parts):
    return "a-" + hashlib.sha1("|".join(map(str, parts)).encode()).hexdigest()[:8]


def utc_offset():
    """Local offset as +8 or -5:30, unambiguous unlike zone abbreviations (IST is India, Ireland and Israel)."""
    off = datetime.now().astimezone().utcoffset().total_seconds() / 60
    sign = "+" if off >= 0 else "-"
    h, m = divmod(int(abs(off)), 60)
    return f"{sign}{h}" + (f":{m:02d}" if m else "")


def n(x):
    return f"{int(round(float(x))):,}"


def main(work, coach_dir):
    s = json.load(open(os.path.join(work, "check_summary.json")))
    plan_path = os.path.join(work, "coach_plan.json")
    plan = json.load(open(plan_path)) if os.path.exists(plan_path) else {}

    guilds = ", ".join(f"{g.replace('The ', '')} {v['listings']}" for g, v in s["by_guild"].items())
    biggest = sorted(s["new_sales"], key=lambda r: -r["total_gold"])[:3]
    sold_note = (f"Since last check: {len(s['new_sales'])} sales, ~{n(s['new_sales_net'])} net"
                 + (" (" + ", ".join(f"{r['item']} {n(r['total_gold'])}" for r in biggest) + ")" if biggest else "")
                 + f". Since tracking began: {s['sales_total']} sales, ~{n(s['sales_total_net'])} net")
    auto = [{
        "section": "Listings",
        "name": f"On your traders: {s['listings']} listings, ~{n(s['asking'] / 1000)}k",
        "where": f"{guilds}. {s['likely_to_sell']} likely to sell (~{n(s['likely_net'])} net). Full table: dashboard > TCC - My Listings",
        "tasks": [{"id": "auto-listings", "text": "Let listings run - tell Claude when things sell", "note": sold_note}],
    }]
    if s["above_market"]:
        tasks = []
        for r in s["above_market"]:
            qty = int(r["quantity"])
            label = r["item"] + (f" x{qty}" if qty > 1 else "") + f" @ {n(r['unit_gold'])}"
            tasks.append({"id": tid(r["item"], r["guild"], r["unit_gold"]), "text": label,
                          "note": f"Sale avg ~{n(r['market_sale_avg_gold'])} ({r['market_sales_30d']} sales a month). Relist near it when this expires"})
        auto.append({"section": "Listings", "name": "Above market - relist lower when they expire",
                     "where": "Priced over what buyers actually pay (TTC sale average). No action now", "tasks": tasks})

    inbox = s.get("inbox") or []
    if inbox:
        tasks = []
        for i in inbox:
            nums = (f"{i['sales_month']:,} sales a month, {i['listed']:,} listed, you have {i.get('count', 1):,}"
                    if i.get("sale_avg") else f"You have {i.get('count', 1):,}")
            tasks.append({"id": tid("inbox", i.get("name"), i.get("t")), "item": i.get("name"), "qty": i.get("count"),
                          "text": f"{i.get('name')}: {i.get('headline', '')}",
                          "note": f"{nums}.\nWhy: {i.get('selling', '')}\nIf buying: {i.get('buying', '')}\nTick it when you're done with it."})
        auto.append({"section": "Intel", "name": "Sent to Coach",
                     "where": "Items you sent to the coach: a verdict and target price each. Hover a row for the reasoning", "tasks": tasks})

    low = s.get("stock_low") or []
    if low:
        auto.append({"section": "Crafting", "name": f"Low stock - {len(low)} below your targets",
                     "where": "Targets come from your plan (\"stock\"). Restock by refining, farming or an approved buy",
                     "tasks": [{"id": tid("stock", r["item"]), "item": r["item"], "qty": r["min"] - r["have"],
                                "text": f"{r['item']}: {n(r['have'])} of {n(r['min'])}",
                                "note": f"Short by {n(r['min'] - r['have'])}. Ask Claude for a buy task if you'd rather buy than farm"}
                               for r in low]})

    hand = plan.get("groups", [])
    for g in hand:
        for t in g.get("tasks", []):
            if t.get("kind") == "buy" and g.get("guild") and not all(t.get(k) for k in ("item", "qty", "price")):
                print(f"  note: buy task {t.get('id')} in '{g.get('name')}' lacks item/qty/price - the store can't act on it")
    groups = auto + hand
    notes = dict(DEFAULT_NOTES, **plan.get("sectionNotes", {}))
    message = plan.get("message") or (f"{len(s['new_sales'])} new sales (~{n(s['new_sales_net'])} net). "
                                      f"{s['listings']} listings, ~{n(s['asking'] / 1000)}k asking.")
    tasks_lua = ("-- Written by your coach. Overwritten on each plan update; your ticks live in SavedVariables.\n"
                 "CoachClaude_Tasks = " + lua({
                     "generated": f"Plan {datetime.now().astimezone().strftime('%Y-%m-%d %H:%M')} (UTC{utc_offset()})",
                     "message": message,
                     "sections": SECTIONS,
                     "sectionNotes": notes,
                     "groups": groups,
                 }) + "\n")
    os.makedirs(coach_dir, exist_ok=True)
    open(os.path.join(coach_dir, "Tasks.lua"), "w", encoding="utf-8").write(tasks_lua)
    print(f"  Coach: {sum(len(g['tasks']) for g in groups)} tasks in {len(groups)} groups -> {os.path.join(coach_dir, 'Tasks.lua')}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
