# LoL Auto Accept — champion select assistant

**[Türkçe](README.tr.md)** · English

Queue up and walk away. When a match is found, this small Windows app accepts it for you,
bans and picks in champion select, sets your runes and summoner spells — and while you're at
the keyboard it shows op.gg's best build, counters and synergies for your champion.

![Main screen](docs/screenshots/main_en.png)

## What it does
| | |
|---|---|
| **Auto accept** | Accepts the ready check after 2.5 s (you can still decline in that time). |
| **Auto ban** | On your ban turn, waits 2 s, then bans the first available champion from your 3-champion ban list. Skips champions a teammate is showing or that are already banned. |
| **Auto pick** | As soon as champ select starts it **shows (hovers)** the first available champion from your 3 picks for the lane you were assigned, so your team sees it. If it gets banned or taken it moves to the next one. On your turn it **waits until the timer almost runs out and locks in at the last 2 seconds**. If you pick something yourself, it stays out of the way. |
| **Runes** | Loads the rune page you saved for the shown champion (as a page called `LoL Auto: <champion>`). Your own rune pages are never touched. |
| **Summoner spells** | Sets the spells of op.gg's highest win rate build, with Flash on the key you choose (D or F). |
| **Build panel** | Starter items, core items in order, boots, late game options and skill order from op.gg. |
| **Matchup panel** | Once your lane opponent picks, the 5 champions with the best win rate against them (from op.gg). "Show" hovers that champion. |
| **In-game panel** | While you play: game time, team kills and the estimated gold difference (from the value of the items both teams hold, via Riot's local Live Client Data API), plus your champion's build with the items you already own ticked. |
| **Synergy panel** | The 5 champions that win most with your duo partner (bot ↔ support, top/mid → jungle, jungle → mid). |

Every automatic action has its own on/off switch. The panels only suggest: they never change your auto pick order.

![Champions](docs/screenshots/champs_en.png)
![Runes](docs/screenshots/runes_en.png)

On the **Runes** tab press *Get suggestions* to see the 3 most played rune pages for that champion and lane on op.gg, pick one, then tweak it if you like.

## Download
Get `LoLOtomatikKabul.exe` from the [Releases](../../releases) page and double-click it. No install needed.

> Windows may say "Windows protected your PC" because the exe isn't signed: **More info → Run anyway**.
> If League runs as administrator, run this app as administrator too.

You can open it before or after the League client; it connects by itself.

## How it works / is it safe?
- It only uses the **local API the League client itself opens on your PC** (the same one Blitz/Porofessor use). It never touches game files or memory.
- Game data (champions, runes, items, icons) comes from Riot's public **Data Dragon** CDN and is cached.
- op.gg has no public API: suggestions are read from op.gg's web pages, cached for 6 hours. If op.gg changes its site, only the suggestion panels stop working; the automatic actions keep running.
- Automating champion select is a grey area in Riot's third-party rules. Use at your own risk.

## Build it yourself
```
pip install -r requirements.txt
python app.py
```
Single exe on Windows: double-click `build.bat` (needs [Python](https://www.python.org/downloads/) with "Add python.exe to PATH"). The exe ends up in `dist\`.

Tests: `python -m pytest`. Settings live in `%APPDATA%\LoLOtomatikKabul\settings.json`.

## Troubleshooting
- **Stuck on "Waiting for the client…"**: is the League client open? If League is installed somewhere unusual, set the `LOL_LOCKFILE` environment variable to `...\League of Legends\lockfile`.
- **Something didn't happen in champ select** (no lock, no ban, runes not set): send us `%APPDATA%\LoLOtomatikKabul\log.txt` — it lists every request the app sent to the client and the answer.
- **Suggestions say "Couldn't load from op.gg"**: check your internet connection; op.gg may also have changed its pages.

---
LoL Auto Accept isn't endorsed by Riot Games and doesn't reflect the views or opinions of Riot Games or anyone officially involved in producing or managing Riot Games properties. Riot Games, and all associated properties are trademarks or registered trademarks of Riot Games, Inc. Not affiliated with op.gg.
