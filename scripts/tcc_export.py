#!/usr/bin/env python3
"""
TCC (Tamriel Coach Claude) - exporter
Reads ESO SavedVariables (Tamriel Trade Centre, Inventory Insight) plus the TTC
price table and writes clean CSVs for analysis / Smart Storage.

Usage:  python tcc_export.py [ESO live folder] [output folder]
  Windows example: python tcc_export.py "%USERPROFILE%\\Documents\\Elder Scrolls Online\\live" "%USERPROFILE%\\Documents\\TCC\\exports"
  With no arguments it looks in the usual Documents / OneDrive Documents locations.
"""
import csv, json, os, re, sys, time
from datetime import datetime, timezone, timedelta

ACCOUNT = None   # auto-detected from your SavedVariables (e.g. "@YourName")
SERVER = None    # auto-detected: "EU" or "NA" (whichever has your data)
TZ = datetime.now().astimezone().tzinfo   # your computer's local time zone
FEE = 0.92                   # ~1% listing + ~7% trader cut -> you keep ~92%
MAX_ROWS = 950               # Smart Storage paid plans accept up to 1,000 rows per sheet

# ---------- Lua table -> Python ----------
def lua_to_obj(text):
    text = text[text.index('{'):]
    text = text[:text.rindex('}') + 1]
    text = re.sub(r'\[("(?:[^"\\]|\\.)*")\]\s*=', r'\1:', text)
    text = re.sub(r'\[(-?\d+(?:\.\d+)?)\]\s*=', r'"\1":', text)
    text = re.sub(r'=\s*nil\b', ': null', text)
    text = re.sub(r',(\s*[}\]])', r'\1', text)
    return json.loads(text)

def read_var(path, var):
    s = open(path, encoding="utf-8", errors="replace").read()
    i = s.index(var)
    return lua_to_obj(s[i:])

def read_assign(path, marker):
    s = open(path, encoding="utf-8", errors="replace").read()
    s = s[s.index(marker) + len(marker):]
    return lua_to_obj(s)

def guild_label(name):
    """TTC stores some guild names without spaces ("TheCozyGoblins"); restore them for display."""
    if " " in name or not re.search(r"[a-z][A-Z]", name):
        return name
    return re.sub(r"(?<=[a-z])(?=[A-Z])", " ", name)


def ttc_site(server):
    """Tamriel Trade Centre website for the player's megaserver (used for live listing lookups)."""
    return "https://us.tamrieltradecentre.com" if server == "NA" else "https://eu.tamrieltradecentre.com"


def day(ts):  return datetime.fromtimestamp(int(ts), TZ).strftime("%Y-%m-%d")
def stamp(ts): return datetime.fromtimestamp(int(ts), TZ).strftime("%Y-%m-%d %H:%M")

# ---------- price table ----------
class Market:
    def __init__(self, addons, server="EU"):
        ttc = os.path.join(addons, "TamrielTradeCentre")
        # The price table must match the player's megaserver (EU and NA prices differ).
        pt_file = f"PriceTable{server}.lua"
        if not os.path.exists(os.path.join(ttc, pt_file)):
            other = "PriceTableNA.lua" if server == "EU" else "PriceTableEU.lua"
            print(f"warning: {pt_file} not found, using {other} - prices will be for the other megaserver", file=sys.stderr)
            pt_file = other
        pt = read_assign(os.path.join(ttc, pt_file), "self.PriceTable=")
        self.data = pt.get("Data", {})
        self.updated = pt.get("TimeStamp")
        # Item names follow the game client's language; English first, else whichever table exists.
        langs = ["EN", "DE", "FR", "ES", "RU", "JP", "ZH"]
        lut = next((f"ItemLookUpTable_{l}.lua" for l in langs if os.path.exists(os.path.join(ttc, f"ItemLookUpTable_{l}.lua"))), "ItemLookUpTable_EN.lua")
        self.lookup = read_assign(os.path.join(ttc, lut), "self.ItemLookUpTable=")

    def _walk(self, node, path=()):
        if isinstance(node, dict) and ("SA" in node or "A" in node):
            yield path, node; return
        if isinstance(node, dict):
            for k, v in node.items():
                yield from self._walk(v, path + (k,))

    def by_id(self, ttc_id, quality=None):
        node = self.data.get(str(ttc_id))
        if not node: return None
        best = None
        for path, s in self._walk(node):
            if quality is not None and path and path[0] == str(quality): return s
            best = best or s
        return best

    def id_for(self, name):
        e = self.lookup.get(name.lower())
        if not e: return None
        return next(iter(e.values()))

    def by_name(self, name, quality=None):
        iid = self.id_for(name)
        return self.by_id(iid, quality) if iid else None

def mkt_fields(s):
    s = s or {}
    sa = s.get("SA") or s.get("A")
    return {
        "market_avg_sale": round(sa, 2) if sa else "",
        "market_sales_count": s.get("SE", "") or "",
        "market_suggested": round(s["S"], 2) if s.get("S") else "",
        "market_min_listing": round(s["N"], 2) if s.get("N") else "",
        "market_listings": s.get("EC", "") or "",
    }

# ---------- writers ----------
def write(path, rows, fields):
    rows = rows[:MAX_ROWS]
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader(); w.writerows(rows)
    return len(rows)

def main(live, out):
    live, out = os.path.expanduser(live), os.path.expanduser(out)
    os.makedirs(out, exist_ok=True)
    sv, addons = os.path.join(live, "SavedVariables"), os.path.join(live, "AddOns")
    report = {}
    now = time.time(); today = day(now)

    global ACCOUNT, SERVER
    ttc = read_var(os.path.join(sv, "TamrielTradeCentre.lua"), "TamrielTradeCentreVars")
    ACCOUNT = ACCOUNT or next(iter(ttc["Default"]))
    aw = ttc["Default"][ACCOUNT]["$AccountWide"]
    if not SERVER:
        def size(k): return len(json.dumps(aw.get(k + "Data", {})))
        SERVER = "EU" if size("EU") >= size("NA") else "NA"
    SELLER = ACCOUNT.lstrip("@")
    mk = Market(addons, SERVER)
    mk.server = SERVER
    eu = aw[SERVER + "Data"]
    report["account"], report["server"], report["ttc_site"] = ACCOUNT, SERVER, ttc_site(SERVER)

    # 1+2. guild sales history (everyone) and my sales
    guild_sales, my_sales = [], []
    for guild, g in eu.get("SaleHistoryEntries", {}).get("Guilds", {}).items():
        for seller, entries in g.get("PlayerListings", {}).items():
            for e in entries.values():
                q = max(int(e.get("Amount", 1)), 1); tot = int(e.get("TotalPrice", 0))
                m = mk.by_id(e.get("ID"), e.get("QualityID"))
                row = {
                    "sale_date": day(e["SaleTime"]), "sale_time": stamp(e["SaleTime"]),
                    "guild": guild_label(guild),
                    "item": e.get("Name", ""), "quality": e.get("QualityID", ""),
                    "quantity": q, "total_gold": tot, "unit_gold": round(tot / q, 2),
                    "is_mine": "yes" if seller.lstrip("@") == SELLER else "no",
                    "uid": e.get("UID", ""),
                }
                row.update(mkt_fields(m))
                guild_sales.append(row)
                if row["is_mine"] == "yes":
                    r = dict(row); r["net_gold"] = round(tot * FEE)
                    sa = m and (m.get("SA") or m.get("A"))
                    r["vs_market_pct"] = round((row["unit_gold"] / sa - 1) * 100, 1) if sa else ""
                    my_sales.append(r)
    guild_sales.sort(key=lambda r: r["sale_time"], reverse=True)
    my_sales.sort(key=lambda r: r["sale_time"], reverse=True)
    mkf = ["market_avg_sale", "market_sales_count", "market_suggested", "market_min_listing", "market_listings"]
    report["tcc_guild_sales.csv"] = write(os.path.join(out, "tcc_guild_sales.csv"), guild_sales,
        ["sale_date", "sale_time", "guild", "item", "quality", "quantity", "total_gold", "unit_gold", "is_mine", "uid"] + mkf)
    report["tcc_my_sales.csv"] = write(os.path.join(out, "tcc_my_sales.csv"), my_sales,
        ["sale_date", "sale_time", "guild", "item", "quality", "quantity", "total_gold", "net_gold", "unit_gold", "vs_market_pct", "uid"] + mkf)

    # 3. my active listings
    listings = []
    for guild, g in eu.get("Guilds", {}).items():
        for e in g.get("Entries", {}).values():
            q = max(int(e.get("Amount", 1)), 1); tot = int(e.get("TotalPrice", 0))
            m = mk.by_id(e.get("ID"), e.get("QualityID"))
            sa = m and (m.get("SA") or m.get("A"))
            row = {"snapshot_date": day(g.get("LastUpdate", now)),
                   "guild": guild_label(guild),
                   "item": e.get("Name", ""), "quality": e.get("QualityID", ""),
                   "quantity": q, "list_price_gold": tot, "unit_gold": round(tot / q, 2),
                   "vs_market_pct": round((tot / q / sa - 1) * 100, 1) if sa else "",
                   "expected_net_gold": round(tot * FEE)}
            row.update(mkt_fields(m)); listings.append(row)
    listings.sort(key=lambda r: r["list_price_gold"], reverse=True)
    report["tcc_my_listings.csv"] = write(os.path.join(out, "tcc_my_listings.csv"), listings,
        ["snapshot_date", "guild", "item", "quality", "quantity", "list_price_gold", "unit_gold", "vs_market_pct", "expected_net_gold"] + mkf)

    # 4+5. inventory valuation and gold log (Inventory Insight)
    iifa = read_var(os.path.join(sv, "IIfA.lua"), "IIFA_DATABASE")[ACCOUNT]["servers"][SERVER]
    bagname = {0: "worn", 1: "backpack", 2: "bank", 5: "craft bag", 6: "bank", 7: "house"}
    agg = {}
    for key, v in iifa.get("DBv3", {}).items():
        for loc, b in v.get("locations", {}).items():
            qty = sum(b.get("bagSlot", {}).values())
            place = bagname.get(b.get("bagID"), "other")
            k = (v.get("itemName", ""), v.get("itemQuality", 1), place)
            agg[k] = agg.get(k, 0) + qty
    inv = []
    for (name, ql, place), qty in agg.items():
        m = mk.by_name(name, (ql or 1) - 1)
        sa = m and (m.get("SA") or m.get("A"))
        se = (m or {}).get("SE", 0) or 0
        row = {"snapshot_date": today, "item": name, "quality": ql, "location": place, "quantity": qty,
               "unit_value_gold": round(sa, 2) if sa else "",
               "total_value_gold": round(sa * qty) if sa else "",
               "price_confidence": "good" if se >= 20 else ("low" if se else "none")}
        row.update(mkt_fields(m)); inv.append(row)
    inv.sort(key=lambda r: r["total_value_gold"] or 0, reverse=True)
    report["tcc_inventory.csv"] = write(os.path.join(out, "tcc_inventory.csv"), inv,
        ["snapshot_date", "item", "quality", "location", "quantity", "unit_value_gold", "total_value_gold", "price_confidence"] + mkf)

    gl_path = os.path.join(out, "tcc_gold_log.csv")
    log = list(csv.DictReader(open(gl_path))) if os.path.exists(gl_path) else []
    for cid, a in iifa.get("assets", {}).items():
        log = [r for r in log if r["snapshot_date"] != today]   # one row per day (latest wins)
        log.append({"snapshot_date": today, "gold": a.get("gold", 0), "tel_var": a.get("tv", 0),
                    "alliance_points": a.get("ap", 0), "writ_vouchers": a.get("wv", 0),
                    "bag_used": a.get("spaceUsed", 0), "bag_max": a.get("spaceMax", 0),
                    "inventory_value_gold": sum(r["total_value_gold"] or 0 for r in inv if r["price_confidence"] == "good")})
    report["tcc_gold_log.csv"] = write(gl_path, sorted(log, key=lambda r: r["snapshot_date"]),
        ["snapshot_date", "gold", "tel_var", "alliance_points", "writ_vouchers", "bag_used", "bag_max", "inventory_value_gold"])

    # 6. market watch: items you hold, sold, list, or that trade in your guilds - ranked by gold turnover
    held_q = {}
    for x in inv: held_q[x["item"]] = held_q.get(x["item"], 0) + x["quantity"]
    rel = {}
    for src, rows in (("traded in my guilds", guild_sales), ("listed by me", listings),
                      ("sold by me", my_sales), ("held", inv)):
        for r in rows:
            if r.get("market_avg_sale") and r.get("market_sales_count"):
                rel[r["item"]] = (src, r)          # later sources win: held > sold > listed > guild
    watch = []
    for name, (src, r) in rel.items():
        sa, se = float(r["market_avg_sale"]), int(r["market_sales_count"])
        held = held_q.get(name, 0)
        watch.append({"snapshot_date": today, "item": name, "relation": src,
                      "avg_sale_gold": round(sa, 2), "sales_count": se,
                      "turnover_score": round(sa * se), "you_hold": held,
                      "your_holding_value_gold": round(sa * held),
                      "listings_now": r.get("market_listings", "")})
    order = {"held": 0, "sold by me": 1, "listed by me": 2, "traded in my guilds": 3}
    watch.sort(key=lambda r: (order[r["relation"]], -r["turnover_score"]))
    report["tcc_market_watch.csv"] = write(os.path.join(out, "tcc_market_watch.csv"), watch,
        ["snapshot_date", "item", "relation", "avg_sale_gold", "sales_count", "turnover_score", "you_hold", "your_holding_value_gold", "listings_now"])

    report["_price_table_updated"] = stamp(mk.updated) if mk.updated else "unknown"
    print(json.dumps(report, indent=1))

def find_live():
    home = os.path.expanduser("~")
    for docs in ("Documents", os.path.join("OneDrive", "Documents"), os.path.join("OneDrive", "Dokumente"), "My Documents"):
        p = os.path.join(home, docs, "Elder Scrolls Online", "live")
        if os.path.isdir(os.path.join(p, "SavedVariables")):
            return p
    sys.exit("Could not find 'Elder Scrolls Online/live'. Pass the folder path as the first argument.")

if __name__ == "__main__":
    live = sys.argv[1] if len(sys.argv) > 1 else find_live()
    out = sys.argv[2] if len(sys.argv) > 2 else os.path.join(os.path.dirname(live.rstrip("/\\")), "..", "TCC", "exports")
    main(live, os.path.normpath(out))
