#!/usr/bin/env python3
"""
TCC market views: my listings vs market, my sales with time to sell, and
opportunities (fast flips, squeeze alerts). Reads the same files as
tcc_export.py and keeps a first-seen record per listing, because TTC does not
store when a listing was posted.

Usage: python tcc_market_views.py <ESO live folder> <output folder> [state.json]
"""
import csv, json, os, sys, time
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tcc_export import Market, read_var, day, stamp, FEE, TZ, guild_label, ttc_site  # noqa: E402

SLIGHTLY_HIGH = 1.15    # up to 15% over the sale average
FLIP_MIN_LOW = 0.30     # ignore "lowest listings" under 30% of the sale average (outliers)
MAX_OPPS = 40
LIKELY_MIN_SALES = 10   # sales in TTC's ~30-day window to count as "sells often"
FLIP_BUY_CAP = 0.80     # never pay more than 80% of the sale average
FLIP_MIN_SALES = 15
SQUEEZE_RATIO = 1.5     # lowest listing 50%+ above the sale average


def num(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def fmt_age(days):
    if days is None:
        return ""
    h = days * 24
    return f"{int(h)}h" if h < 48 else f"{days:.1f}d"


def main(live, out, state_path):
    os.makedirs(out, exist_ok=True)
    sv, addons = os.path.join(live, "SavedVariables"), os.path.join(live, "AddOns")
    now = time.time()
    today = day(now)
    state = json.load(open(state_path)) if os.path.exists(state_path) else {}
    first_seen = state.setdefault("listing_first_seen", {})
    # listings already matched to a sale; TTC's trader snapshot can keep showing them until the next visit
    sold_uids = set(state.setdefault("sold_listing_uids", []))

    ttc = read_var(os.path.join(sv, "TamrielTradeCentre.lua"), "TamrielTradeCentreVars")
    account = next(iter(ttc["Default"]))
    aw = ttc["Default"][account]["$AccountWide"]
    server = "EU" if len(json.dumps(aw.get("EUData", {}))) >= len(json.dumps(aw.get("NAData", {}))) else "NA"
    mk = Market(addons, server)
    mk.server = server
    data = aw[server + "Data"]
    seller = account.lstrip("@")

    # ---- my listings vs market ----
    rows, live_uids = [], set()
    for guild, g in data.get("Guilds", {}).items():
        gname = guild_label(guild)
        seen_at = g.get("LastUpdate", now)
        for e in g.get("Entries", {}).values():
            uid = str(e.get("UID", ""))
            if uid in sold_uids:
                continue
            q = max(int(e.get("Amount", 1)), 1)
            tot = int(e.get("TotalPrice", 0))
            unit = tot / q
            live_uids.add(uid)
            fs = first_seen.setdefault(uid, {"ts": seen_at, "item": e.get("Name", ""), "guild": gname,
                                             "qty": q, "price": tot})
            days_listed = max(0.0, (now - fs["ts"]) / 86400)
            m = mk.by_id(e.get("ID"), e.get("QualityID")) or {}
            low, avg_list = num(m.get("N")), num(m.get("A"))
            sale_avg, sales = num(m.get("SA")), int(m.get("SE") or 0)
            gap_low = unit - low if low else None
            gap_sale = unit - sale_avg if sale_avg else None
            # Status is judged against what buyers actually pay (sale average). TTC's
            # lowest listing is the single cheapest listing on the whole server and
            # is often an outlier, so it is shown for context only.
            if not sale_avg:
                status = "No market data"
            elif unit <= sale_avg:
                status = "Priced to sell"
            elif unit <= sale_avg * SLIGHTLY_HIGH:
                status = "Slightly high"
            else:
                status = "Above market"
            likely = bool(sale_avg and unit <= sale_avg and sales >= LIKELY_MIN_SALES)
            rows.append({
                "_uid": uid,
                "snapshot_date": today, "guild": gname, "item": e.get("Name", ""),
                "quantity": q, "unit_gold": round(unit, 2), "list_price_gold": tot,
                "first_seen": stamp(fs["ts"]), "days_listed": round(days_listed, 2),
                "listed_for": fmt_age(days_listed),
                "market_low_gold": round(low, 2) if low else "",
                "market_avg_listing_gold": round(avg_list, 2) if avg_list else "",
                "market_sale_avg_gold": round(sale_avg, 2) if sale_avg else "",
                "market_listings": m.get("EC", "") or "",
                "market_sales_30d": sales or "",
                "gap_vs_avg_listing_gold": round(unit - avg_list) if avg_list else "",
                "gap_vs_avg_listing_pct": round((unit / avg_list - 1) * 100, 1) if avg_list else "",
                "gap_vs_low_gold": round(gap_low) if gap_low is not None else "",
                "gap_vs_low_pct": round(gap_low / low * 100, 1) if gap_low is not None else "",
                "gap_vs_sale_avg_gold": round(gap_sale) if gap_sale is not None else "",
                "gap_vs_sale_avg_pct": round(gap_sale / sale_avg * 100, 1) if gap_sale is not None else "",
                "status": status,
                "is_above_market": 1 if status == "Above market" else 0,
                "above_market_gold": tot if status == "Above market" else 0,
                "likely_to_sell": 1 if likely else 0,
                "expected_net_gold": round(tot * FEE),
                "likely_net_gold": round(tot * FEE) if likely else 0,
            })
    rows.sort(key=lambda r: (r["gap_vs_sale_avg_pct"] if r["gap_vs_sale_avg_pct"] != "" else -1e9), reverse=True)

    # ---- my sales, with time to sell where the listing was tracked ----
    sold_log = state.setdefault("sold", {})
    matched = set(sold_uids)
    for guild, g in data.get("SaleHistoryEntries", {}).get("Guilds", {}).items():
        gname = guild_label(guild)
        for s_name, entries in g.get("PlayerListings", {}).items():
            if s_name.lstrip("@") != seller:
                continue
            for e in entries.values():
                uid = str(e.get("UID", ""))
                if uid in sold_log:
                    continue
                q = max(int(e.get("Amount", 1)), 1)
                tot = int(e.get("TotalPrice", 0))
                # match the tracked listing: same item, guild, qty and price, not live any more
                # TTC's listing snapshot only refreshes at the trader, so a sold listing can still look live.
                cands = [k for k, v in first_seen.items()
                         if v["item"] == e.get("Name") and v["guild"] == gname and v["qty"] == q and v["price"] == tot
                         and v["ts"] <= e["SaleTime"] and k not in matched]
                match = min(cands, key=lambda k: first_seen[k]["ts"]) if cands else None
                m = mk.by_id(e.get("ID"), e.get("QualityID")) or {}
                sa = num(m.get("SA"))
                tts = (e["SaleTime"] - first_seen[match]["ts"]) / 86400 if match else None
                sold_log[uid] = {
                    "sale_time": stamp(e["SaleTime"]), "sale_date": day(e["SaleTime"]), "guild": gname,
                    "item": e.get("Name", ""), "quantity": q, "total_gold": tot, "net_gold": round(tot * FEE),
                    "unit_gold": round(tot / q, 2),
                    "vs_sale_avg_pct": round((tot / q / sa - 1) * 100, 1) if sa else "",
                    "listed_since": stamp(first_seen[match]["ts"]) if match else "",
                    "days_to_sell": round(max(tts, 0), 2) if tts is not None else "",
                    "time_to_sell": fmt_age(max(tts, 0)) if tts is not None else "not tracked",
                }
                if match:
                    matched.add(match)
                    sold_uids.add(match)
    sold = sorted(sold_log.values(), key=lambda r: r["sale_time"], reverse=True)
    state["sold_listing_uids"] = sorted(sold_uids)
    # a listing that already sold is not active, even if TTC's trader snapshot still shows it
    rows = [r for r in rows if r.pop("_uid") not in sold_uids]
    rows.sort(key=lambda r: (r["gap_vs_sale_avg_pct"] if r["gap_vs_sale_avg_pct"] != "" else -1e9), reverse=True)
    for uid in sold_uids:
        first_seen.pop(uid, None)

    # drop first-seen entries for listings that vanished without a sale (cancelled/expired)
    for k in [k for k in first_seen if k not in live_uids and now - first_seen[k]["ts"] > 35 * 86400]:
        first_seen.pop(k)

    # ---- opportunities: items traded in my guilds ----
    seen, opps = set(), []
    for guild, g in data.get("SaleHistoryEntries", {}).get("Guilds", {}).items():
        for entries in g.get("PlayerListings", {}).values():
            for e in entries.values():
                key = (e.get("ID"), e.get("QualityID"))
                if key in seen:
                    continue
                seen.add(key)
                m = mk.by_id(*key) or {}
                low, sa, sales = num(m.get("N")), num(m.get("SA")), int(m.get("SE") or 0)
                if not (low and sa) or sales < 5:
                    continue
                cap = sa * FLIP_BUY_CAP
                margin = sa * FEE - low
                kind = ""
                if sa * FLIP_MIN_LOW <= low <= cap and sales >= FLIP_MIN_SALES and margin > 0:
                    kind = "Fast flip"
                elif low >= sa * SQUEEZE_RATIO:
                    kind = "Squeeze alert"
                if not kind:
                    continue
                opps.append({
                    "snapshot_date": today, "item": e.get("Name", ""), "signal": kind,
                    "market_low_gold": round(low, 2), "market_sale_avg_gold": round(sa, 2),
                    "buy_cap_gold": round(cap), "market_sales_30d": sales,
                    "market_listings": m.get("EC", "") or "",
                    "margin_per_unit_gold": round(margin) if kind == "Fast flip" else "",
                    "margin_pct": round(margin / low * 100, 1) if kind == "Fast flip" else "",
                    "low_vs_sale_avg_pct": round((low / sa - 1) * 100, 1),
                    "flip_score": round(margin * min(sales, 100)) if kind == "Fast flip" else 0,
                })
    opps.sort(key=lambda r: (r["signal"] != "Fast flip", -r["flip_score"], -r["low_vs_sale_avg_pct"]))
    flips = [o for o in opps if o["signal"] == "Fast flip"][:MAX_OPPS]
    opps = flips + [o for o in opps if o["signal"] != "Fast flip"][:MAX_OPPS]

    stamp_s = datetime.fromtimestamp(now, TZ).strftime("%Y%m%d-%H%M")
    def write(name, rs):
        if not rs:
            return None
        p = os.path.join(out, f"{name}_{stamp_s}.csv")
        with open(p, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(rs[0].keys()))
            w.writeheader(); w.writerows(rs[:950])
        return p
    paths = {"listings_vs_market": write("listings_vs_market", rows),
             "my_sales": write("my_sales", sold),
             "opportunities": write("opportunities", opps)}
    json.dump(state, open(state_path, "w"), indent=1)
    print(json.dumps({"server": server, "ttc_site": ttc_site(server), "paths": paths, "listings": len(rows), "sold": len(sold), "opportunities": len(opps),
                      "price_table": stamp(mk.updated) if mk.updated else "unknown"}, indent=1))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else os.path.join(sys.argv[2], "market_state.json"))
