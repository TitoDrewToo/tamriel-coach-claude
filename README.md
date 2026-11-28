# Tamriel Coach Claude

**Free and open source.** An Elder Scrolls Online addon that turns your trading data into a daily plan inside the game: what to list and at what price, what to hold, what to craft, and what's worth buying.

Claude reads your saved game data (from Tamriel Trade Centre and Inventory Insight) and writes your plan. The **Coach Claude** addon shows it in game as a tabbed checklist. Your ticks go back to Claude on the next "check".

```
Claude  --writes-->  AddOns/CoachClaude/Tasks.lua  --/reloadui-->  in-game checklist
   ^                                                                      |
   +---- "check" <-- SavedVariables (your ticks, sales, inventory) <------+
```

## How it runs

**TCC is free.** It works best with **Claude Pro**, for both setup and daily use.

| | What you need | What you get |
|---|---|---|
| **The addon** | Nothing: free, install like any addon | The coach window and your plan in game |
| **The coach** | Any Claude plan that lets you attach files | Attach your saved files, say "check", get your plan back. Large trading histories (TTC's file can approach 1 MB) work best on Claude Pro |
| **Best experience: Claude Pro** | The Claude desktop app connected to your ESO folder | Claude sets everything up for you, and every check is one word: "check" |
| **Optional upgrade: the analyzer** | AVIntelligence Smart Storage (free trial) | Dashboards of your trading, built by Claude (see below) |

Works on PC and Mac, EU and NA megaservers. The scripts detect your server, your game language and your time zone.

## What you get in game

- **Tabs:** All, Crafting, Buy, Sell, Listings, Flip, each with a count of open tasks.
- **Short rows, details on hover:** prices, sale averages, where to list, why.
- **Live progress:** "have N" and "N moved" counts from your bags and bank.
- **Your choices stick:** left-click = done; right-click = partial ("bought some, need alternatives" or "listed some, keeping the rest as stock"), skip or remove. Claude respects them next time.
- **Automatic Listings section:** what is on your traders, sales since your last check, and listings priced above what buyers actually pay.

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

### Without Claude Pro (any Claude plan that takes attachments)

This works, with more manual steps; if your TTC file is large, Claude Pro handles it more reliably. Attach these when you say "check", and save the `Tasks.lua` Claude gives you into `live/AddOns/CoachClaude/`:

- `live/SavedVariables/CoachClaude.lua`
- `live/SavedVariables/TamrielTradeCentre.lua`
- `live/SavedVariables/IIfA.lua`

## Daily loop

1. Play: open your bank and your guild stores now and then, so the addons record data.
2. `/reloadui` (or log out). The game saves addon data only then.
3. Tell Claude **"check"**. It reads your data and writes a new plan.
4. `/reloadui` again. The new plan appears in game.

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

- **Nothing automates the game.** The addon only reads data ESO saves for every addon, and Claude never acts in game. Buying, listing and crafting stay with you.
- Prices come from Tamriel Trade Centre's price table. Claude judges them by what buyers actually pay (the sale average), not by the cheapest listing, which is often an outlier.
- Updates reach the game only on `/reloadui`: ESO addons can't connect to the internet.
- Feedback and issues are welcome in this repo.

## License

MIT, see [LICENSE](LICENSE). Tamriel Trade Centre, Inventory Insight and the libraries belong to their authors and are not included here.

The Elder Scrolls Online is a trademark of ZeniMax Media. This project is not affiliated with or endorsed by ZeniMax, Bethesda or Tamriel Trade Centre.
