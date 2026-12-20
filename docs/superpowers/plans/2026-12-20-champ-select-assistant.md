# Şampiyon seçimi asistanı — Uygulama planı

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Mevcut otomatik kabul uygulamasını; otomatik ban/hover/son-an kilit, rün+büyü yükleme, op.gg rün önerileri, build/counter/uyum panelleri olan, iki dilli, siyah-kırmızı temalı bir şampiyon seçimi asistanına çevirmek.

**Architecture:** Saf mantık modülleri (ayarlar, op.gg ayrıştırıcı, seçim kararları) istemciden bağımsız ve test edilir; G/Ç (LCU, Data Dragon, op.gg HTTP) ince sarmalayıcılarda; tkinter penceresi arka plan iş parçacığından gelen durum anlık görüntülerini çizer.

**Tech Stack:** Python 3.12, tkinter, urllib, Pillow, psutil, pytest, PyInstaller.

**Spec:** `docs/superpowers/specs/2026-12-20-champ-select-runes-design.md`

## Global Constraints
- Dil: arayüz metinlerinin hepsi `i18n.py`'den, `tr` ve `en`; oyun verisi Data Dragon `tr_TR`/`en_US`.
- Renkler: `#000000`, `#0a0a0a`, `#141414`, `#0f0f0f`, `#262626`, vurgu `#8b1e2b`, çizgi `#b3303f`, metin `#f0e6d2`, ikincil `#a09b8c`.
- Rün sayfası adı öneki `"LoL Auto: "`; başka sayfalara asla dokunulmaz.
- Ban gecikmesi 2.0 sn; kilit eşiği kalan ≤ 2.0 sn; kabul gecikmesi 2.5 sn; counter en az 200 maç; op.gg önbelleği 6 saat.
- Ayarlar `%APPDATA%\LoLOtomatikKabul\settings.json` (APPDATA yoksa `~/.lol-otomatik-kabul/`).
- Yeni bağımlılık yalnızca Pillow.

## Review Focus
1. op.gg sayfası değişti / ağ yok → öneri panelleri "alınamadı" der, otomatik işlemler çalışır (opgg testleri: bozuk HTML → `OpggError`).
2. Kullanıcının listesindeki 3 şampiyon da banlı/alınmış → hover bırakılır, kilitlenmez, durum metni söyler (champselect testi).
3. Kullanıcı istemcide elle başka şampiyon gösterdi → uygulama üzerine yazmaz (champselect testi).
4. Rün sayfası sınırı dolu ve kendi sayfamız yok → hiçbir sayfa silinmez (runes testi).
5. Bozuk/eski ayar dosyası → varsayılanlarla açılır, eksik anahtarlar tamamlanır (settings testi).

---

### Task 1: LCU gövdeli istek, ayarlar, metinler
**Files:** Modify `lcu.py`; Create `settings.py`, `i18n.py`; Test `tests/test_lcu.py`, `tests/test_settings.py`, `tests/test_i18n.py`
**Interfaces — Produces:**
- `LcuClient.request(method: str, path: str, body: object | None = None) -> tuple[int, object | None]` (body JSON, `Content-Type: application/json`).
- `settings.Settings` (dataclass): `lang="tr"`, `toggles={"accept","ban","pick","runes","spells": True}`, `flash_key="D"`, `picks: dict[str, list[int]]` (koridor → 3 şampiyon id; koridorlar `top,jungle,middle,bottom,utility`), `bans: list[int]`, `fallback_lane="middle"`, `runes: dict[str, dict]` (şampiyon id str → `{"primaryStyleId","subStyleId","selectedPerkIds"[9]}`).
- `settings.load(path=None) -> Settings`, `settings.save(s, path=None)`, `settings.default_path() -> Path`.
- `i18n.t(key: str, lang: str, **kw) -> str`; `i18n.LANES` sırası.
- [ ] Testler: gövde JSON olarak gider; `load` bozuk JSON'da varsayılan döner; eksik anahtarlar tamamlanır; `save`→`load` gidiş-dönüş; her `tr` anahtarının `en` karşılığı var.
- [ ] Uygula, testleri geçir, commit.

### Task 2: Data Dragon oyun verisi
**Files:** Create `gamedata.py`; Test `tests/test_gamedata.py`
**Interfaces — Produces:** `GameData(cache_dir: Path, lang: str, fetch=urlopen_json)`, `.load()` (sürüm + `champion.json`, `runesReforged.json`, `summoner.json`, `item.json`; diskte önbellek, ağ yoksa önbellekten), `.champions -> list[Champ(id:int, key:str alias, name:str)]`, `.champ_by_id`, `.champ_by_alias`, `.styles -> list[Style(id,name,icon,keystones:list[Perk],rows:list[list[Perk]])]`, `.perk(id)->Perk(id,name,icon)`, `.shards` (sabit 3×3 id: `[[5008,5005,5007],[5008,5010,5001],[5011,5013,5001]]`), `.spell(id)->Spell(id,key,name,icon)`, `.item(id)->Item(id,name,icon)`, `.icon_path(kind, file) -> Path` (indirip önbelleğe alır).
- [ ] Testler sahte `fetch` ile: önbellekten okuma, ağ hatasında önbellek, alias→id.
- [ ] Uygula, commit.

### Task 3: op.gg ayrıştırıcı
**Files:** Create `opgg.py`; Test `tests/test_opgg.py` (fixtures `tests/fixtures/opgg_*.html.gz`, Darius top / Jinx sinerji)
**Interfaces — Produces:** `OpggError`; `rsc_text(html)->str`; `Opgg(fetch_html=..., ttl=6*3600)` ve
`.rune_pages(alias, pos) -> list[RunePage(primary, sub, perks:list[int], play:int, win_rate:float)]` (en çok oynanan 3),
`.build(alias, pos) -> Build(spells:list[int], starter:list[int], core:list[int], boots:int|None, late:list[int], skills:list[str], win_rate:float, play:int)`,
`.counters(alias, pos, min_games=200) -> list[Matchup(alias, my_win_rate, play)]` (5 tane, benim oranım = 100 − sayfa oranı, büyükten küçüğe),
`.synergies(alias, my_pos) -> list[Matchup]` (5), `.main_position(alias) -> str`. op.gg konumları: `top,jungle,mid,adc,support`.
- [ ] Testler: Darius top rünlerinde ilk sayfa oynanması 14782 ve perk listesi 9 eleman; build büyüleri `[4, 6]`, başlangıçta 1055 var, çekirdekte 6631; counters ilk sırada Warwick (oranım ≈ 57.57); Jinx sinerji `support` ilk 5'te Thresh; bozuk HTML → `OpggError`.
- [ ] Uygula, commit.

### Task 4: Seçim kararları (saf mantık)
**Files:** Create `champselect.py`; Test `tests/test_champselect.py`
**Interfaces — Consumes:** `Settings`. **Produces:** `Planner()` (eylem başına durum: elle müdahale, son hover), `Planner.step(session: dict, settings: Settings, pickable: set[int], bannable: set[int], now: float) -> list[Action]`; `Action(kind: "hover"|"lock"|"ban_hover"|"ban_lock", action_id:int, champion_id:int)`; `Planner.status -> str` anahtarı (i18n); `Planner.shown_champion -> int|None`; `my_lane(session, settings) -> str`; `enemy_laner(session, lane, main_pos: Callable) -> int|None`; `duo_partner(session, lane) -> int|None`; `Planner.manual(champion_id)`.
- [ ] Testler (sahte oturum JSON'ları): ilk uygun hover; banlı 1. tercih → 2.; takım arkadaşının gösterdiği atlanır; kilit sadece `isInProgress` ve kalan ≤ 2 sn; ban 2 sn sonra; elle farklı hover → dokunmaz; uygun yok → eylem yok + durum; toggle kapalı → eylem yok.
- [ ] Uygula, commit.

### Task 5: Rün ve büyü yükleme
**Files:** Create `runes.py`; Test `tests/test_runes.py`
**Interfaces — Produces:** `apply_runes(client, page: dict, champion_name: str) -> str` (durum anahtarı), `apply_spells(client, spells: list[int], flash_key: str) -> None` (Sıçra=4, D→spell1).
- [ ] Testler: kendi "LoL Auto:" sayfası silinip yenisi `current: true` ile oluşur; sınır dolu ve kendi sayfa yok → hiçbir DELETE yok; Sıçra F → spell2Id=4.
- [ ] Uygula, commit.

### Task 6: Döngü entegrasyonu
**Files:** Modify `accepter.py`; Test `tests/test_accepter.py`
**Interfaces — Produces:** `Assistant(settings, find, make_client, clock, opgg, gamedata)`, `.tick() -> Snapshot(status:str, phase:str, shown:int|None, lane:str|None, enemy:int|None, partner:int|None)`; seçimde `Planner` eylemlerini uygular, gösterilen şampiyon değişince `apply_runes`/`apply_spells` (toggle'lara göre), `.manual_pick(champion_id)`. Mevcut kabul testleri değişmeden geçer.
- [ ] Testler: ChampSelect'te hover isteği gider; gösterilen şampiyon değişince rün POST'u bir kez.
- [ ] Uygula, commit.

### Task 7: Pencere
**Files:** Rewrite `app.py`; Create `ui/theme.py`, `ui/widgets.py` (arama kutusu, simge önbelleği), `ui/main_tab.py`, `ui/champs_tab.py`, `ui/runes_tab.py`
- Demo düzeni: başlık + dil seçici + 3 sekme; Ana ekran (5 aç/kapa, Sıçra D/F, durum, Build paneli; seçimde Eşleşme+Uyum panelleri "Göster" ile); Şampiyonlar (renkli koridor kartları, yazarak arama, rün düğmesi, ban, rol atanmazsa); Rünler (öneriler + düzenleyici, simgeler).
- op.gg/Data Dragon çağrıları `threading.Thread` ile; sonuç `root.after` ile.
- [ ] Xvfb altında sahte istemciyle açılıp ekran görüntüsü alınır; hata yok.
- [ ] Commit.

### Task 8: Dağıtım
**Files:** `requirements.txt` (+Pillow), `build.bat`, `.github/workflows/build.yml`, `README.md` (EN), `README.tr.md` (TR), Riot bildirimi.
- [ ] Testler yerelde geçer; dal itilir; PR açılır ve birleştirilir; `v2.0.0` etiketi → Windows'ta test + exe sürümü.
- [ ] Depo herkese açık yapılır.
