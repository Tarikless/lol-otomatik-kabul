# LoL Auto Accept — champion select assistant

**[Türkçe](README.tr.md)** · English

Queue up and walk away. When a match is found, this small Windows app accepts it for you,
bans and picks in champion select, sets your runes and summoner spells — and while you're at
the keyboard it shows op.gg's best build, counters and synergies for your champion, and the
game state while you play.

![Main screen](docs/screenshots/main_en.png)

## What it does
### Champion select
| | |
|---|---|
| **Auto accept** | Accepts the ready check after 2.5 s (you can still decline in that time). |
| **Auto ban** | Waits for the real ban phase (not the planning phase), then after 2 s bans the first available champion from your 3-champion ban list. Skips champions already banned or shown by a teammate. If the client hasn't registered the ban, it tries again. |
| **Auto pick** | As soon as champ select starts it **shows (hovers)** the first available champion from your 3 picks for your assigned lane, so your team sees it. If it gets banned or taken it moves to the next one. On your turn it **waits until the timer almost runs out and locks in at the last 2 seconds**. If you pick something yourself, it stays out of the way. |
| **Runes** | When a champion is shown, its runes go straight into the client: the page you saved for that champion, or if you haven't saved one, op.gg's most played page for your lane. Change the page on the Runes tab during champ select and the client is updated at once. By default it writes onto your **selected rune page** (a switch on the main screen turns this off; then it only uses its own `LoL Auto: <champion>` page). |
| **Summoner spells** | Sets the spells of op.gg's highest win rate build, with Flash on the key you choose (D or F). |
| **Build panel** | Starter items, core items in order, boots, late game options and skill order from op.gg. |
| **Matchup panel** | Once your lane opponent picks, the 5 champions with the best win rate against them (from op.gg). "Show" hovers that champion. |
| **Synergy panel** | The 5 champions that win most with your duo partner (bot ↔ support, top/mid → jungle, jungle → mid). |

### In game
| | |
|---|---|
| **Game panel** | Game time, team kills and the **estimated gold difference** between the teams. |
| **Build** | Your champion's op.gg build stays on screen; the items you already own are ticked ✔. |

The gold difference comes from Riot's local Live Client Data API. That API doesn't show the enemy's unspent gold, so the difference is calculated from the value of the items both teams hold — close to the real number, but not exact.

![In game](docs/screenshots/game_en.png)

Every automatic action has its own on/off switch. The panels only suggest: they never change your auto pick order.

### Setting it up
![Champions](docs/screenshots/champs_en.png)

On the **Champions** tab pick 3 champions per lane in order of priority and 3 bans — click a box and type to search.

![Runes](docs/screenshots/runes_en.png)

On the **Runes** tab pick any champion (or type one in *Any other champion*). op.gg's 3 most played rune pages for that lane load by themselves: press *Use this* or click runes in the editor — every click is saved. *Clear runes* goes back to op.gg's page.

## Download
Get `LoLOtomatikKabul.exe` from the [Releases](../../releases) page and double-click it. No install needed.

> Windows may say "Windows protected your PC" because the exe isn't signed: **More info → Run anyway**.
> If League runs as administrator, run this app as administrator too.

You can open it before or after the League client; it connects by itself.

## How it works / is it safe?
- Champion select actions use the **local API the League client opens on your PC** (LCU); the in-game panel uses the game's local **Live Client Data API**. It never touches game files or memory.
- Game data (champions, runes, items, icons) comes from Riot's public **Data Dragon** CDN and is cached.
- op.gg has no public API: suggestions, builds, counters and synergies are read from op.gg's web pages and cached for 6 hours. If op.gg changes its site, only those parts stop working; the automatic actions keep running.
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
- **Something didn't happen in champ select** (no lock, no ban, runes not set): send `%APPDATA%\LoLOtomatikKabul\log.txt` — it lists every request the app sent to the client and the answer, and why it didn't ban.
- **Suggestions say "Couldn't load from op.gg"**: check your internet connection; op.gg may also have changed its pages.

---
LoL Auto Accept isn't endorsed by Riot Games and doesn't reflect the views or opinions of Riot Games or anyone officially involved in producing or managing Riot Games properties. Riot Games, and all associated properties are trademarks or registered trademarks of Riot Games, Inc. Not affiliated with op.gg.
