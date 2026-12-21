# Tamriel Coach Claude

[![CI](https://github.com/TitoDrewToo/tamriel-coach-claude/actions/workflows/ci.yml/badge.svg)](https://github.com/TitoDrewToo/tamriel-coach-claude/actions/workflows/ci.yml)

**Free and open source.** An Elder Scrolls Online addon that turns your trading data into a daily plan inside the game: what to list and at what price, what to hold, what to craft, and what's worth buying. New in 1.7: buys you approve are made for you when you open the guild store, inside rules you set.

Claude reads your saved game data (from Tamriel Trade Centre and Inventory Insight) and writes your plan. The **Coach Claude** addon shows it in game as a tabbed checklist. Your ticks go back to Claude on the next "check".

**Download:** [ESOUI](https://www.esoui.com/downloads/info5130-TamrielCoachClaude.html) (or Minion: search "Tamriel Coach Claude") · [GitHub releases](https://github.com/TitoDrewToo/tamriel-coach-claude/releases/latest) (addon + Claude skill)

![Coach Claude at a guild trader: an approved buy made (dry run), a close match and an over-price decision](docs/images/coach-at-trader.jpg)

```
Claude  --writes-->  AddOns/CoachClaude/Tasks.lua  --/reloadui-->  in-game checklist
   ^                                                                      |
   +---- "check" <-- SavedVariables (your ticks, sales, inventory) <------+
```

## What the coach does for you

TCC is more than a checklist or an auto-buyer. The coaching happens in your chat with Claude:

- **Reads the market for you:** compares your listings against real sale averages (not one-off cheap listings) and tells you what's priced right, what's overpriced and what's likely to sell.
- **Plans your trading:** what to sell, at what price, and at which guild trader. It also tells you **where to go to buy**, with the trader and zone, when items you need are listed below your target price.
- **Spots opportunities:** flips worth making, materials worth stocking, and items not worth a trader slot.
- **Works toward longer goals:** stock targets for crafting materials, writ material planning, and building gold over time instead of one-off sales.
- **Item intel:** "Send to Coach" on any item gives you a card covering its price movement, value, supply and what to do if you're selling or buying.
- **Safe buying, only if you approve:** dry run on by default, spending caps, never above the average sale price. Nothing is bought without your say.

### Your coach, your way

There's no fixed menu of strategies. The coaching is between you and your own Claude, so it fits how *you* play. Tell it your goals ("keep 200 Rosin in stock", "focus on furnishing mats", "never sell my alchemy plants", "plan for 1M gold by spring") and it adapts the plan to you. It's tailored to the player, not the developer.

## How it runs

**TCC is free.** It works best with **Claude Pro**, for both setup and daily use.

| | What you need | What you get |
|---|---|---|
| **The addon** | Nothing: free, install like any addon | The coach window and your plan in game |
| **The coach** | Any Claude plan, including Free | Attach your saved files, paste the check prompt, download your new plan. See [On the free plan](#on-the-free-plan-copy-and-paste). Large trading histories (TTC's file can approach 1 MB) are smoother on Claude Pro |
| **Best experience: Claude Pro** | The Claude desktop app connected to your ESO folder | Claude sets everything up for you, and every check is one word: "check" |
| **Optional upgrade: the analyzer** | AVIntelligence Smart Storage (free trial) | Dashboards of your trading, built by Claude (see below) |

Works on PC and Mac, EU and NA megaservers. The scripts detect your server, your game language and your time zone.

## What you get in game

- **Tabs:** All, Crafting, Buy, Sell, Listings, Flip, each with a count of open tasks.
- **Short rows, details on hover:** prices, sale averages, where to list, why.
- **Live progress:** "have N" and "N moved" counts from your bags and bank.
- **Your choices stick:** left-click = done; right-click = partial ("bought some, need alternatives" or "listed some, keeping the rest as stock"), skip, clear (hide for now) or never suggest again. Claude respects them next time.
- **Automatic Listings section:** what is on your traders, sales since your last check, and listings priced above what buyers actually pay.
- **Approved buys (1.7):** approve a buy task, open that guild's store, and Coach buys it inside your rules. See below.
- **Send to Coach:** right-click any item in your bags or bank → "Send to Coach" (needs LibCustomMenu; without it, point at the item and type `/coach send`). Your next plan shows an intel card in the **Intel** tab: how fast it moves, what it's worth, and what to do if you're selling or buying.
- **Stock targets:** tell Claude "keep at least 100 Rubedite Ingot". Anything below target shows under Crafting as "Low stock".
- **Writs:** your active crafting writs are saved, so a check can tell you what's missing before you craft.
- **Resizable window:** drag an edge or corner; long rows end in "..." and show in full on hover.

## Setup

### Quick start (Claude does it)

1. Add the skill to Claude: upload `tamriel-coach-skill.zip` from the [latest release](../../releases) in Claude's skills settings.
2. In the **Claude desktop app** (Claude Pro recommended), connect your ESO folder (`Documents/Elder Scrolls Online/live`) to the chat.
3. Tell Claude **"set me up for Tamriel Coach"**. It installs Coach Claude and the scripts, checks for the addons it needs and tells you what's missing.
4. In game: enable the addons, follow the **Start** tab, `/reloadui`, then tell Claude **"check"**.

### Manual setup

1. **Required addons** (easiest with [Minion](https://www.esoui.com/minion/), the official addon manager):
   - **Tamriel Trade Centre**, plus the **TTC Client** from tamrieltradecentre.com so prices update daily
   - **Inventory Insight**
   - the libraries they ask for (LibAddonMenu-2.0, LibCustomMenu, LibAsync, LibMediaProvider)
2. **Coach Claude:** copy `addon/CoachClaude` into `Documents/Elder Scrolls Online/live/AddOns/`
   (Windows with OneDrive: `OneDrive/Documents/...`).
3. **Scripts (optional but recommended):** copy `scripts/` into `Documents/TCC/`. They need Python 3.
4. **Claude skill:** upload `tamriel-coach-skill.zip` in Claude's skills settings, so your Claude knows the files, the plan format and the pricing rules.
5. In game: character screen → **Add-Ons** → enable Coach Claude, TTC and Inventory Insight.

### On the free plan (copy and paste)

The free plan works: it supports skills and lets Claude run code and create files. You attach your saved files and copy one file back yourself. Usage limits are tighter than on Pro, so **start a new chat for each check**.

**One-time setup**
1. In Claude: **Settings → Capabilities** → turn on **Code execution and file creation**.
2. **Customize → Skills** → upload `tamriel-coach-skill.zip` (from the [latest release](https://github.com/TitoDrewToo/tamriel-coach-claude/releases/latest)).
3. Install the addon: unzip `CoachClaude-x.y.z.zip` into `Documents/Elder Scrolls Online/live/AddOns/`, then enable Coach Claude, Tamriel Trade Centre and Inventory Insight in game.
4. Make a folder for your coach files, for example `Documents/TCC`. Claude gives you a `tcc_state.zip` after every check; keep the latest one there.
5. In a new chat, attach the files listed under "Every check" (no `tcc_state.zip` yet) and paste:

   > Set me up for Tamriel Coach. I play on the EU server (or NA), my time zone is UTC+8 (change to yours). My guilds are: Guild One, Guild Two. Make my first plan from the attached files and give me Tasks.lua and tcc_state.zip to download.

**Every check** (new chat each time)
1. In game: visit your guild stores and bank, then `/reloadui`.
2. Attach:
   - from `live/SavedVariables/`: `CoachClaude.lua` (ticks, purchases, writs), `TamrielTradeCentre.lua` (your listings and sales), `IIfA.lua` (inventory)
   - from `live/AddOns/TamrielTradeCentre/`: `PriceTableEU.lua` (or `PriceTableNA.lua`) and `ItemLookUpTable_EN.lua` (or your language)
   - your latest `tcc_state.zip` (sales log and the coach's notes from last time)
3. Paste:

   > Check. Tamriel Coach daily check for my attached files. Report sales, anything needing attention, and give me the new Tasks.lua and tcc_state.zip.

4. Save `Tasks.lua` into `live/AddOns/CoachClaude/` (replace the old one) and the new `tcc_state.zip` into your coach folder, then `/reloadui`.

To approve buys in chat, add for example: *"Approve the Rosin buy."* Without that, nothing is pre-approved; you approve in game.

`tcc_state.zip` is what lets each new chat carry on: it holds the sales log (TTC drops old sales from its own file) and the plan notes that keep your task ids and ticks lined up. If you lose it, the next check still works but starts the sales log again.

## Daily loop

1. Play: open your bank and your guild stores now and then, so the addons record data.
2. `/reloadui` (or log out). The game saves addon data only then.
3. Tell Claude **"check"**. It reads your data and writes a new plan.
4. `/reloadui` again. The new plan appears in game.
5. Approve the buys you want (click a buy task until it shows `[A]`), then visit the store.

## Approved buys at the guild store

<img src="docs/images/coach-store-window.jpg" alt="The STORE block: would buy, close match, over your price rule" width="480" align="right">

Like Dolgubon's Lazy Writ Crafter at a crafting station: nothing happens until **you** open a guild store. Then Coach checks only the buy tasks **you approved** for that guild, one search every few seconds, and acts only **inside your rules**.

- **Exact match inside your rules** (the quantity you planned, at or under your ceiling): bought automatically.
- **Anything else becomes a decision row**, with the math on hover. Left-click buys it, right-click skips it:
  - **Close match:** a stack within ±10% of your quantity at your price. Accepting it completes the task.
  - **Good deal, more stock:** a bigger stack that is cheaper or equal per item, with what the extras are worth.
  - **Partial / fill from several stacks:** part of what you need now, the rest later.
  - **Over your price rule:** the cheapest listing above your ceiling, with how much over plan it is.
  - **Rejected by gold rule:** inside your price rule but over your gold cap or keep-at-least.
  - **Also here:** an item you planned for another guild, found at this store inside your rules (never bought automatically).
- Before buying a decision row, Coach checks the store again: if the listing sold or changed price, nothing is bought.
- Every purchase and every decision (offered, accepted, skipped) is saved for your coach.

### Settings (top right of the Coach window)

| Setting | Default | What it does |
|---|---|---|
| Dry run | **On** | Logs "would buy", spends nothing. Turn it off when you're ready |
| Check approved items when I open the store | On | Off: nothing is searched until you click "check" |
| Buy exact matches automatically | On | Off: even a perfect match waits for your click |
| Ask me to confirm each automatic buy | Off | On: ESO's confirm box opens for every automatic buy |
| Price tolerance per item | 5g | Ceiling = your target + this |
| Close-match stack size | ±10% | How near a stack must be to count as a close match |
| Never pay above the sale average | On | Caps the ceiling at the sale average in your plan |
| Gold cap per store visit | 20,000 | Automatic buys stop at this total |
| Always keep at least | Off | Never lets an automatic buy take your gold below this |
| Also check items planned for other guilds | On | Shows them as "Also here" decisions |

Change a setting with left-click (up) or right-click (down). Changes apply at once.

<br clear="right">

## The scripts

| Script | What it does |
|---|---|
| `tcc_check.py` | The whole check in one command: listings vs market, your sales with time to sell, flip leads, a short report, and the new plan |
| `tcc_coach.py` | Builds `Tasks.lua`: the Listings section automatically, the rest from `coach_plan.json` (Claude's judgment calls) |
| `tcc_market_views.py` | Listings vs market, sales log, opportunities (CSV) |
| `tcc_export.py` | Full CSV exports: sales, listings, inventory value, gold log, market watch |

Run `python3 tcc_check.py` with no arguments; it finds your ESO folder and keeps its files in `Documents/TCC`.

## Optional upgrade: the analyzer

The in-game plan tells you what to do today. The analyzer shows you how your trading is going over time.

With the **[AVIntelligence Smart Storage](https://www.avintph.com)** connector added to Claude, your Claude sends each check's results to Smart Storage and builds your dashboards for you:

- **My listings vs market:** every listing against what buyers actually pay, how long it has been up, and what to relist lower
- **Expected sales:** what is likely to sell and the gold it should bring in
- **Sold, with time to sell:** what moves fast and what sits
- **Market and flip leads:** what trades in your guilds and what is listed under its usual price

Ask Claude in plain words ("show me my listings against the market", "add a chart of my sales by guild") and it builds or changes the dashboard. Your data stays in your own account.

The analyzer has a free trial; after that it is part of a Smart Storage plan (Pro, or a Day Pass for a single day). See [avintph.com](https://www.avintph.com) for current plans. **TCC itself stays free and works fully without it.**

## Good to know

- **You stay in charge.** Claude never acts in game: it only reads the data ESO saves for every addon and writes your plan. The addon never moves your character or visits a store. It acts only while you have a guild store open, only on buys you approved, and only inside your rules. Dry run is on until you turn it off, and you can switch automatic buying off entirely.
- Prices come from Tamriel Trade Centre's price table. Claude judges them by what buyers actually pay (the sale average), not by the cheapest listing, which is often an outlier.
- Updates reach the game only on `/reloadui`: ESO addons can't connect to the internet.
- Feedback and issues are welcome in this repo.

## Development

- `addon/CoachClaude/`: the addon (Lua 5.1, ESO API). Globals: the `CoachClaude` namespace, `CoachClaude_Tasks` (the plan file the coach writes) and `CoachClaude_SV` (SavedVariables).
- `scripts/`: the check and plan scripts (Python 3, standard library only).
- `skill/tamriel-coach/`: the Claude skill.

Checks run on every push (GitHub Actions) and locally:

```
luacheck addon/CoachClaude
python -m pyflakes scripts tests
python -m unittest discover -s tests
```

## Support

TCC is free and always will be: every feature, for everyone. If it has helped you price a listing, catch a bargain or finish your writs faster, you can leave a tip at **[ko-fi.com/titodrew](https://ko-fi.com/titodrew)**. No perks, no paywalls, just thanks; tips keep the updates coming.

## License

MIT, see [LICENSE](LICENSE). Tamriel Trade Centre, Inventory Insight and the libraries belong to their authors and are not included here.

The Elder Scrolls Online is a trademark of ZeniMax Media. This project is not affiliated with or endorsed by ZeniMax, Bethesda or Tamriel Trade Centre.
