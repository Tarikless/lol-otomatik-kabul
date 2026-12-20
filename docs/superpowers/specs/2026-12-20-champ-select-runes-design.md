# Otomatik ban, seçim ve rünler — Tasarım

## Amaç
Sıraya girip uzaklaşan oyuncunun şampiyon seçiminde de bilgisayar başında olması gerekmesin:
ban otomatik atılsın, koridoruna göre tercih ettiği şampiyon gösterilsin ve süre bitmeden kilitlensin,
o şampiyon için kaydettiği rün sayfası yüklensin. Rün sayfaları elle ya da op.gg'deki en popüler
3 sayfadan seçilerek, oyuna girmeden ayarlanır.

Uygulama arkadaşlara exe olarak dağıtılıyor: tüm ayarlar pencereden yapılabilmeli, kod düzenlemek gerekmemeli.

## Hedefler
- **Ayarlar (oyuna girmeden):** her koridor (Üst, Orman, Orta, Alt, Destek) için öncelik sırasıyla
  3 şampiyon; 3 şampiyonluk ban listesi; listedeki her şampiyon için bir rün sayfası.
- **Dört ayrı aç/kapa:** Otomatik kabul (mevcut), Otomatik ban, Otomatik seçim, Rünleri ayarla.
- **Ban:** ban sırası gelince (2 sn bekleyip, kullanıcı araya girebilsin diye) listedeki ilk uygun şampiyonu banlar.
  Uygun = banlanabilir, zaten banlı değil, takım arkadaşının gösterdiği/seçtiği değil.
- **Seçim:** şampiyon seçimi başlar başlamaz atanan koridorun listesindeki ilk uygun şampiyonun üzerine gelir
  (hover; takım görür). Uygun = sahip olunan/seçilebilir, banlı değil, başkası tarafından alınmamış/gösterilmemiş.
  Durum değişirse (banlandı, alındı) bir sonraki tercihe geçer. Kendi seçim sırası geldiğinde
  **süre bitimine kadar bekler**, son ~2 saniyede kilitler.
- **Elle müdahale:** kullanıcı istemcide kendisi başka bir şampiyonun üzerine gelir, kilitler ya da banlarsa
  uygulama o seçim aşamasında o eyleme bir daha dokunmaz.
- **Rünler:** gösterilen şampiyon değiştiğinde o şampiyonun kayıtlı rün sayfası istemciye yüklenir ("Otomatik: <ad>").
- **op.gg önerileri:** Rünler ekranında "Önerileri getir" → o şampiyon + koridor için op.gg'deki en çok
  kullanılan 3 rün sayfası, oynanma ve kazanma oranıyla gösterilir; kullanıcı birini seçer, kaydedilir,
  sonra istenirse elle değiştirilir. Maç sırasında op.gg'ye otomatik istek atılmaz.
- Ayarlar kalıcı: `%APPDATA%\LoLOtomatikKabul\ayarlar.json`.

## Hedef dışı
- Sihirdar büyüleri, eşya setleri, ARAM/Arena gibi seçim/ban olmayan modlarda herhangi bir işlem.
- Rün önerisinin maç sırasında otomatik seçilmesi (öneriyi her zaman kullanıcı seçer).

## Anti-hedefler (çalışsa bile başarısızlık sayılır)
- Kullanıcının kendi rün sayfalarını silmek veya değiştirmek. Uygulama yalnızca adı "Otomatik:" ile
  başlayan kendi sayfasını siler/yeniden oluşturur; sayfa sınırı doluysa ve kendi sayfası yoksa
  hiçbir şeyi silmez, durum satırında "Rün sayfası için yer yok" der.
- Listede olmayan bir şampiyonu kilitlemek veya banlamak.
- Kullanıcı elle bir şey yaptıktan sonra onun üzerine yazmak.
- Süre dolmasına (dodge) yol açmak: uygun tercih kalmadıysa hover'ı bırakır, kullanıcıya haber verir,
  rastgele bir şampiyon kilitlemez.
- Oyun dosyalarına/hafızasına dokunmak (mevcut kural sürer: sadece yerel LCU API'si).

## Kısıtlar
- Python + tkinter, PyInstaller ile tek exe (mevcut yapı). Yeni bağımlılık eklenmez; HTTP için `urllib`.
- İstemci API'si (LCU) üzerinden:
  - Oturum: `GET /lol-champ-select/v1/session` (localPlayerCellId, myTeam[].assignedPosition/championId/
    championPickIntent, actions[][] {id, actorCellId, type, isInProgress, completed, championId}, bans, timer).
  - Hover: `PATCH /lol-champ-select/v1/session/actions/{id}` `{"championId": X}`;
    kilit/ban: `POST /lol-champ-select/v1/session/actions/{id}/complete`.
  - Seçilebilir/banlanabilir: `/lol-champ-select/v1/pickable-champion-ids`, `/bannable-champion-ids`.
  - Şampiyon adları (istemci dilinde): `/lol-game-data/assets/v1/champion-summary.json`.
  - Rünler: `/lol-perks/v1/styles`, `/lol-perks/v1/perks` (adlar), `/lol-perks/v1/pages` (GET/POST/DELETE).
- `LcuClient.request` JSON gövde gönderebilecek şekilde genişletilir (PATCH/POST/PUT).
- Şampiyon seçiminde yoklama sıklığı 1 sn → 0,5 sn (son saniyede kilitleme için).
- op.gg'nin resmi bir API'si yok; sitenin kendi kullandığı belgelenmemiş adres kullanılır. Bozulabilir,
  bu yüzden ayrı bir modülde (`opgg.py`) tutulur, hata olursa sadece "Öneriler alınamadı" denir.
  Geliştirme ortamında op.gg'ye erişim yoksa yanıt biçimi kullanıcının bilgisayarında doğrulanır.
- Şampiyonlar ve rünler ayarlarda **ID** ile saklanır, adlar istemciden okunur. İstemci kapalıyken
  ayar ekranı son okunan listeyi (önbellek dosyası) kullanır; hiç okunmadıysa "LoL'u bir kez aç" der.

## Yaklaşımlar
- **Rün kaynağı:** (1) op.gg belgelenmemiş adres — seçildi: anahtar/sunucu gerektirmez, güncel;
  bozulabilir ve sitenin kurallarına aykırı olabilir (kullanıcı bunu bilerek seçti). (2) Riot API ile
  kendi istatistiğimiz — API anahtarı ve sunucu gerektirir, arkadaş arası uygulama için ağır.
  (3) Sadece elle — elle ayar yine var, op.gg buna ek.
- **Öneri seçimi:** 3 öneri gösterilir, kullanıcı seçer (kullanıcının kararı); otomatik en popüler değil.
- **Kilitleme zamanı:** süre sonu (kullanıcının kararı); hover hemen.
- **Arayüz:** demodaki 3 sekme (Ana ekran / Şampiyonlar / Rünler) tkinter `ttk.Notebook` ile.
- **Renkler (kullanıcının kararı):** siyah tema; arka plan `#000000`/`#0a0a0a`, paneller `#141414`,
  kenarlıklar `#262626`; vurgu koyu yeşil `#1f7a4d` (üstünde beyaz yazı), çizgi/kenar vurgusu `#2e9e63`;
  metin `#f0e6d2`, ikincil metin `#a09b8c`. Mevcut mavi/turkuaz renkler kaldırılır.

## Yapı (kod)
- `lcu.py`: `request(method, path, body=None)`.
- `settings.py`: ayarların okunması/yazılması, varsayılanlar, önbellek.
- `champselect.py`: saf karar mantığı — oturum JSON'u + ayarlar → yapılacak eylemler (hover/kilit/ban/rün).
  Zaman ve istemci dışarıdan verilir; testler sahte oturum JSON'larıyla yazılır.
- `runes.py`: kayıtlı sayfayı istemciye yükleme (kendi sayfasını bul/sil/oluştur).
- `opgg.py`: şampiyon + koridor → en çok kullanılan 3 sayfa (perk ID'leri, oynanma/kazanma oranı).
- `accepter.py`: `ChampSelect` aşamasında `champselect`'i çağırır; durum metinleri buradan.
- `app.py`: üç sekmeli pencere.

## Kurucuya bırakılan / benim kararlarım
- Rol atanmayan modlarda (normal blind) kullanılacak koridor: ayarlarda "Rol atanmazsa" seçimi, varsayılan Orta.
- Ban gecikmesi 2 sn; kilit eşiği kalan süre ≤ 2 sn.
- op.gg bölge/rütbe parametreleri: varsayılan (genel, tüm bölgeler); ayarlanabilir yapılmaz.
- Varsayılan rün (hiç ayarlanmamış şampiyon için): rün sayfasına dokunulmaz.
