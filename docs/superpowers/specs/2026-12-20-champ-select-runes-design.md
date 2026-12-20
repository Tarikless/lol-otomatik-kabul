# Şampiyon seçimi asistanı — Tasarım (v2)

Onaylı demo: https://claude.ai/artifact/9XoX3cNJRZM3YgDCdJtNab (kullanıcının "demo yeterli" dediği hali).

## Amaç
Sıraya girip uzaklaşan oyuncunun şampiyon seçiminde de bilgisayar başında olması gerekmesin; başındayken de
op.gg'ye ayrıca bakmadan doğru seçimi yapabilsin. Uygulama arkadaşlara ve GitHub'da herkese açık dağıtılır:
her şey pencereden ayarlanır, Türkçe ve İngilizce kullanılabilir.

## Hedefler
### Otomatik işlemler (her biri ayrı aç/kapa, varsayılan AÇIK)
1. **Otomatik kabul** (mevcut): 2,5 sn bekleyip kabul.
2. **Otomatik ban:** ban sırası gelince 2 sn bekleyip ban listesindeki (3) ilk uygun şampiyonu banlar.
   Uygun = banlanabilir, zaten banlı değil, takım arkadaşı göstermiyor/seçmemiş.
3. **Otomatik seçim:** seçim başlar başlamaz atanan koridorun listesindeki (3) ilk uygun şampiyonu **gösterir (hover)**;
   durum değişirse (banlandı/alındı) sıradakine geçer; kendi sırası gelince **süre bitimine kadar bekler, kalan ≤ 2 sn'de kilitler**.
   Uygun = sahip olunan (seçilebilir), banlı değil, kimse almamış/göstermiyor.
4. **Rünleri ayarla:** gösterilen şampiyon değişince o şampiyon için kaydedilmiş rün sayfası istemciye yüklenir.
5. **Sihirdar büyülerini ayarla:** gösterilen şampiyonun op.gg build'indeki büyüler yüklenir; **Sıçra tuşu D/F** ayarına göre yerleşir.

### Seçim ekranında bilgi panelleri (sadece gösterir, otomatik seçimi DEĞİŞTİRMEZ)
- **Build:** gösterilen şampiyon için op.gg'de en çok kazandıran build: büyüler, başlangıç eşyaları, sırayla 3 ana eşya +
  çizme, geç oyun seçenekleri (3), yetenek önceliği, kazanma oranı ve maç sayısı.
- **Eşleşme (counter):** karşı koridorun şampiyonu seçilince (koridoru tahmini: o şampiyonun op.gg'de en çok oynandığı koridor)
  ona karşı en iyi 5 şampiyon, senin kazanma oranın (100 − op.gg'deki rakip oranı) ve maç sayısıyla. En az 200 maç.
  Senin listendekiler "Listende" etiketiyle işaretlenir.
- **Uyum:** ikili ortağın seçtiği şampiyonla en iyi kazanan 5 şampiyon (senin koridorunda). Ortak: Alt↔Destek, Üst/Orta → Orman,
  Orman → Orta.
- Panellerdeki **"Göster"** o şampiyonu hover eder; bu **elle seçim** sayılır (aşağıdaki kural).

### Elle müdahale
Kullanıcı istemcide kendisi hover/kilit/ban yaparsa ya da "Göster"e basarsa, uygulama o eylemde kendi sıralamasına dönmez.
Kilitleme (otomatik seçim açıksa) yine süre sonunda yapılır; rün/büyü yeni şampiyona göre yüklenir.

### Ayarlar ekranları
- **Şampiyonlar:** 5 koridor × 3 şampiyon + 3 ban; her koridor kendi renginde (Üst turuncu, Orman yeşil, Orta mor, Alt sarı,
  Destek turkuaz, Ban kırmızı). Kutulara **yazarak arama** (eşleşen ilk 6, başı tutanlar önce; Enter ilk sonucu, Esc kapatır).
  Her şampiyonun yanında ana rün simgeli rün düğmesi → Rünler ekranı.
  "Rol atanmazsa" koridor seçimi (varsayılan Orta).
- **Rünler:** şampiyon seçimi; **op.gg önerileri**: "Önerileri getir" → o şampiyon+koridor için en çok oynanan 3 sayfa
  (oynanma/kazanma oranı, ana rün ve ikincil ağaç simgeleriyle); "Bunu seç" kaydeder; ardından elle düzenleme
  (ağaç, ana rün, 3 satır, ikincil ağaçtan farklı satırlardan 2, 3 istatistik parçası). Simgeli, seçili olan ağacın renginde
  parlar, seçilmeyenler soluk.
- **Genel:** dil (Türkçe/English), Sıçra tuşu (D/F).
- Ayarlar kalıcı: `%APPDATA%\LoLOtomatikKabul\settings.json`.

### Görünüm
Siyah tema; arka plan `#000000`/`#0a0a0a`, paneller `#141414`/`#0f0f0f`, kenarlık `#262626`; vurgu koyu kırmızı `#8b1e2b`
(üstünde beyaz), çizgi vurgusu `#b3303f`; metin `#f0e6d2`, ikincil `#a09b8c`. Rün ağacı renkleri: İsabet `#c8aa6e`,
Hâkimiyet `#d44242`, Büyücülük `#9faafc`, Azim `#a1d586`, İlham `#49aab9`.

### İki dil
Arayüzün tüm metinleri Türkçe ve İngilizce; oyun verisi (şampiyon/rün/eşya/büyü adları) seçilen dilde (Data Dragon `tr_TR`/`en_US`).
README iki dilde (`README.md` İngilizce + Türkçe bölüm ya da `README.tr.md`).

## Hedef dışı
- Eşya setini istemciye yazmak (ileride eklenebilir), ARAM/Arena vb. seçimsiz modlarda işlem, oyun içi her şey.

## Anti-hedefler
- Kullanıcının rün sayfalarına izinsiz dokunmak. Güncelleme (kullanıcı kararı, 2026-12-20): varsayılan olarak rünler
  **seçili sayfanın üzerine** yazılır; Ana ekrandaki ayarla kapatılınca yalnızca "LoL Auto:" sayfası kullanılır ve
  yer yoksa hiçbir şey silinmez.
- Listede olmayan şampiyonu kendi kendine kilitlemek/banlamak (elle "Göster" dışında).
- Elle yapılan bir eylemin üzerine yazmak. Süre dolmasına (dodge) yol açmak: uygun tercih yoksa haber verir, rastgele kilitlemez.
- op.gg'ye aşırı istek: istekler önbelleğe alınır (6 saat), sadece ihtiyaç anında ve kullanıcı eylemiyle/seçim sırasında yapılır.
- Oyun dosyasına/hafızasına dokunmak (sadece yerel LCU API'si).

## Kısıtlar ve veri kaynakları
- Python 3.12 + tkinter, PyInstaller tek exe. Yeni bağımlılık: **Pillow** (simgeleri boyutlamak için).
- **LCU (istemci):** gameflow, ready-check (mevcut); `GET /lol-champ-select/v1/session` (myTeam, theirTeam, actions, timer);
  `PATCH /lol-champ-select/v1/session/actions/{id}` `{"championId"}` (hover); `POST .../actions/{id}/complete` (kilit/ban);
  `/lol-champ-select/v1/pickable-champion-ids`, `/bannable-champion-ids`; büyüler
  `PATCH /lol-champ-select/v1/session/my-selection` `{"spell1Id","spell2Id"}`; rünler `/lol-perks/v1/pages` GET/POST/DELETE.
  `LcuClient.request` JSON gövde gönderebilir hale gelir.
- **Data Dragon (Riot'un herkese açık CDN'i):** sürüm, şampiyon/rün/büyü/eşya listeleri ve simgeleri; diske önbelleğe alınır.
  Böylece istemci kapalıyken de ayarlar yapılabilir. Kimlikler LCU ile aynıdır.
- **op.gg:** resmi API yok. Sayfaların içindeki Next.js veri akışı (`self.__next_f`) okunur:
  - `/lol/champions/{key}/runes/{pos}` → `rune_pages[].builds[]` (play, win_rate, `importClientData` = istemciye hazır rün sayfası).
  - `/lol/champions/{key}/build/{pos}` → büyüler (`metaType: spell`), eşya tabloları (`starter_items_N`, `core_items_N`,
    `boots_N`, `depth_4/5/6_item_N`), yetenek önceliği (`metaType: skill`).
  - `/lol/champions/{key}/counters/{pos}` → `[{play, win, win_rate (o şampiyonun oranı), champion.key}]`.
  - `/lol/champions/{key}/synergies` → `synergy-section-*-{pos}` blokları.
  `key` = Riot alias'ının küçük harfi (doğrulandı). Ayrıştırıcı `opgg.py`'de, testleri kaydedilmiş gerçek sayfalarla
  (`tests/fixtures/*.html.gz`). op.gg değişirse sadece öneri panelleri "alınamadı" der; otomatik işlemler çalışmaya devam eder.
- Yoklama: normalde 1 sn, şampiyon seçiminde 0,5 sn.
- Ağ işleri (Data Dragon, op.gg) pencereyi dondurmamak için arka plan iş parçacığında.

## Yaklaşımlar (kararlar)
- Rün önerisi kaynağı: op.gg (kullanıcı seçti); 3 öneri gösterilir, kullanıcı seçer.
- Kilit zamanı: süre sonu (kullanıcı); hover hemen.
- Counter/uyum/build: sadece gösterilir (kullanıcı); otomatik seçimi değiştirmez.
- Oyun verisi: Data Dragon (istemci kapalıyken de çalışsın diye) — benim kararım.
- Görünüm: demo (kullanıcı onayladı).

## Kod yapısı
- `lcu.py` gövdeli istek · `settings.py` ayarlar · `i18n.py` metinler (tr/en) · `gamedata.py` Data Dragon + önbellek + simgeler ·
  `opgg.py` op.gg ayrıştırıcı + önbellek · `champselect.py` saf karar mantığı (oturum JSON + ayarlar → eylemler) ·
  `runes.py` rün sayfası yükleme · `accepter.py` döngü (kabul + seçim) · `app.py`/`ui/` pencere.

## Benim kararlarım
- Ban gecikmesi 2 sn; kilit eşiği ≤ 2 sn; counter için en az 200 maç; op.gg önbelleği 6 saat.
- Rün sayfası adı "LoL Auto: <şampiyon>".
- Rün ayarlanmamış şampiyon için rün sayfasına dokunulmaz (ileride "op.gg'nin 1. sayfasını kullan" seçeneği eklenebilir).
- Riot'un hayran projesi bildirimi ("isn't endorsed by Riot Games…") README'de ve pencerenin altında.
