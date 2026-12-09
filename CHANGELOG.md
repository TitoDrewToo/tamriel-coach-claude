# Changelog

## 1.7.5 (2026-12-09)
- **Leaner inventory updates:** the game now filters item events before they reach Coach (only real item changes, not durability, charges or dyes).
- **Code clean-up from the ESOUI review:** direct calls to documented game functions instead of defensive wrappers and existence checks; the two remaining guarded calls say why they are guarded.
- **Quality checks:** every push runs a Lua 5.1 syntax check and luacheck on the addon, and lint plus unit tests on the Python scripts (GitHub Actions).
- No change to how Coach looks or what it does.

## 1.7.4 (2026-12-08)
- **Fixed:** "Send to Coach" no longer breaks the game's own Destroy option in the inventory menu. The menu entry now goes through **LibCustomMenu** (optional; most players already have it). Without it, point at an item and type `/coach send`.
- **Clear vs Never:** right-click a task to **Clear** it (hide for now; the coach may suggest it again) or **Never suggest again**.
- **Daily routines:** plan groups marked `"reset": "daily"` (writs, dailies) untick themselves at the daily reset (EU by default; NA via `resetHourUTC`).
- **Standing lists:** groups marked `"standing": true` (or with "keep" in the name) stay across checks; a tick means "have it", not "finished".
- **Tidier plans:** each check clears finished tasks: done, cleared, buys the store filled, and sell tasks you have since listed or sold.
- **Quality-aware buys:** a buy task can set `"quality"` (1-5), so a cheap purple glyph is never bought for a gold one.
- **Sticker book:** Coach saves which set pieces you have collected (once per login, or `/coach sets`), so your coach can plan around them.
- **Smoother in combat:** the window no longer refreshes on every hit (gear durability changes are ignored; refreshes wait until combat ends).
- **Intel cards:** a verdict and target price for each item you send, with the reasoning on hover.

## 1.7.2 (2026-11-29)
- **Send to Coach:** right-click an item in your bags or bank. Your next plan shows an intel card in the new **Intel** tab: how fast it moves, what it's worth, whether listings are over or under what actually sells, and what to do if you're selling or buying.
- Fixed: the check now reports Coach's store purchases (it was reading the wrong saved file).
- **Stock targets:** add `"stock": [{"item": "Rubedite Ingot", "min": 100}]` to your plan (or ask Claude). Anything below target shows in a "Low stock" group in Crafting.
- **Writs:** Coach saves your active crafting writs, so a check can spot missing materials and suggest buys.
- **Resizable window:** drag an edge or corner; width and rows per page are remembered.
- Long rows end in "..." instead of being cut off; hover to read them in full.
- README: step-by-step guide for the free plan (attach files, copy-paste prompts, keep `tcc_state.zip`).

## 1.7.1 (2026-11-28)
- A stack already offered as a close match is no longer offered again as "more stock" (or as a partial), even when the store has several identical stacks.
- Screenshots in the README.

## 1.7.0 (2026-11-28), approved buys
- Approve buy tasks (click until `[A]`, or Claude marks them when you say so in chat).
- When you open a guild store, approved buys for that guild run inside your rules: exact matches are bought, everything else becomes a decision row (close match, bigger stack, partial, over your price rule, rejected by gold rule, also here). Left-click buys, right-click skips.
- Settings tab: dry run (on by default), check on open, automatic buying, confirm each automatic buy, price tolerance, close-match size, never above the sale average, gold cap per visit, keep at least, other guilds' items.
- Decision rows are checked again before buying: a listing that sold or changed price is never bought.
- "Cheaper per item in a bigger stack" hint after an exact buy.
- Every purchase, decision and store search is saved; `tcc_check.py` reports purchases since the last check.
- `/coach settings`, `/coach run`, `/coach dry`.

## 1.6.0 (2026-11-28), first public release
- Tabbed coach window: All, Crafting, Buy, Sell, Listings, Flip, with open-task counts and a note on hover.
- Section colours, larger section headers, bold group names; folds are remembered.
- Partial ticks: "bought some, need alternatives" (buy) and "listed some, keeping the rest" (sell).
- Hover tooltips with what you hold, what's needed and the coach's notes; rows stay short.
- `tcc_check.py`: one-command check with listings vs market, sales log with time to sell, flip leads.
- `tcc_coach.py`: automatic Listings section; other sections from `coach_plan.json`.
- Works on EU and NA, any game language, any time zone.
