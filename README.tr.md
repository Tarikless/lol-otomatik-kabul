# LoL Otomatik Kabul — şampiyon seçimi asistanı

Türkçe · **[English](README.md)**

Sıraya gir, kalk, kahveni al. Maç bulununca bu küçük Windows uygulaması maçı senin yerine kabul eder,
şampiyon seçiminde ban atar ve şampiyonunu seçer, rünlerini ve sihirdar büyülerini ayarlar. Başındayken de
şampiyonun için op.gg'deki en iyi build'i, rakibine karşı en iyi şampiyonları ve takım arkadaşınla uyumlu
şampiyonları, oyun sırasında da oyunun durumunu gösterir.

![Ana ekran](docs/screenshots/main_tr.png)

## Neler yapar
### Şampiyon seçimi
| | |
|---|---|
| **Otomatik kabul** | Maç bulununca 2,5 sn bekleyip kabul eder (o arada istersen reddedebilirsin). |
| **Otomatik ban** | Planlama aşamasını değil asıl ban aşamasını bekler, 2 sn sonra 3 şampiyonluk ban listendeki ilk uygun şampiyonu banlar. Zaten banlı ya da takım arkadaşının gösterdiği şampiyonu atlar. İstemci banı işlemediyse tekrar dener. |
| **Otomatik seçim** | Seçim başlar başlamaz atanan koridorundaki 3 şampiyondan ilk uygun olanı **gösterir (hover)**, takımın görür. Banlanır ya da alınırsa sıradakine geçer. Sıra sana gelince **süre bitimine kadar bekler, son 2 saniyede kilitler**. Sen elle seçersen karışmaz. |
| **Rünler** | Şampiyon gösterilince rünleri doğrudan istemciye yazılır: o şampiyon için kaydettiğin sayfa, kaydın yoksa op.gg'de o koridorda en çok oynanan sayfa. Seçim sırasında Rünler sekmesinde sayfayı değiştirirsen istemci hemen güncellenir. Varsayılan olarak **seçili rün sayfanın üzerine** yazar (Ana ekrandaki düğmeyle kapatılabilir; o zaman sadece kendi `LoL Auto: <şampiyon>` sayfasını kullanır). |
| **Sihirdar büyüleri** | op.gg'de en çok kazandıran build'in büyülerini, Sıçra seçtiğin tuşta (D ya da F) olacak şekilde ayarlar. |
| **Build paneli** | op.gg'den başlangıç eşyaları, sırayla ana eşyalar, çizme, geç oyun seçenekleri ve yetenek sırası. |
| **Eşleşme paneli** | Koridor rakibin seçince ona karşı en yüksek kazanma oranına sahip 5 şampiyon (op.gg). "Göster" o şampiyonun üzerine gelir. |
| **Uyum paneli** | İkili ortağınla en çok kazanan 5 şampiyon (alt ↔ destek, üst/orta → orman, orman → orta). |

### Oyun sırasında
| | |
|---|---|
| **Oyun paneli** | Oyun süresi, takımların öldürme sayısı ve iki takım arasındaki **tahmini gold farkı**. |
| **Build** | Şampiyonunun op.gg build'i ekranda kalır; aldığın eşyalar ✔ ile işaretlenir. |

Gold farkı Riot'un yerel Live Client Data API'sinden gelir. Bu API rakiplerin harcanmamış altınını göstermez; fark iki takımın üzerindeki eşyaların değerinden hesaplanır. Gerçeğe yakındır ama birebir değildir.

![Oyun sırasında](docs/screenshots/game_tr.png)

Her otomatik işlemin kendi aç/kapa düğmesi var. Paneller sadece öneri gösterir, otomatik seçim sıralamanı değiştirmez.

### Ayarlamak
![Şampiyonlar](docs/screenshots/champs_tr.png)

**Şampiyonlar** sekmesinde her koridor için öncelik sırasıyla 3 şampiyon ve 3 ban seç; kutuya tıklayıp yazarak arayabilirsin.

![Rünler](docs/screenshots/runes_tr.png)

**Rünler** sekmesinde herhangi bir şampiyonu seç (ya da *Başka bir şampiyon* kutusuna yaz). op.gg'de o koridorda en çok oynanan 3 rün sayfası kendiliğinden gelir: *Bunu seç*'e bas ya da düzenleyicide rünlere tıkla, her tıklama kaydedilir. *Rünü sil* op.gg'nin sayfasına geri döndürür.

## İndir
[Releases](../../releases) sayfasından `LoLOtomatikKabul.exe`'yi indir ve çift tıkla. Kurulum gerekmez.

> Windows "Windows kişisel bilgisayarınızı korudu" diyebilir (imzasız exe olduğu için): **Ek bilgi → Yine de çalıştır**.
> LoL yönetici olarak çalışıyorsa bu uygulamayı da yönetici olarak aç.

LoL istemcisinden önce de sonra da açabilirsin, kendiliğinden bağlanır.

## Nasıl çalışır, güvenli mi?
- Şampiyon seçimi işlemleri **LoL istemcisinin bilgisayarında açtığı yerel API** (LCU) ile, oyun içi panel oyunun yerel **Live Client Data API**'si ile çalışır. Oyun dosyalarına ya da hafızasına dokunmaz.
- Oyun verisi (şampiyon, rün, eşya, simgeler) Riot'un herkese açık **Data Dragon** sunucusundan gelir ve önbelleğe alınır.
- op.gg'nin herkese açık bir API'si yok: öneriler, build, counter ve uyum op.gg'nin web sayfalarından okunur ve 6 saat önbellekte tutulur. op.gg sitesini değiştirirse sadece bu kısımlar çalışmaz; otomatik işlemler devam eder.
- Şampiyon seçimini otomatikleştirmek Riot'un üçüncü taraf kurallarında gri bir alan. Kullanım sorumluluğu sana ait.

## Kendin derle
```
pip install -r requirements.txt
python app.py
```
Windows'ta tek exe: `build.bat`'a çift tıkla ([Python](https://www.python.org/downloads/) gerekir, kurarken "Add python.exe to PATH" işaretle). Exe `dist\` klasörüne çıkar.

Testler: `python -m pytest`. Ayarlar `%APPDATA%\LoLOtomatikKabul\settings.json` dosyasında.

## Sorun giderme
- **Sürekli "İstemci bekleniyor…"**: LoL istemcisi açık mı? LoL'u standart dışı bir yere kurduysan `LOL_LOCKFILE` ortam değişkenini `...\League of Legends\lockfile` yoluna ayarla.
- **Şampiyon seçiminde bir şey olmadı** (kilitlemedi, banlamadı, rün yüklenmedi): `%APPDATA%\LoLOtomatikKabul\log.txt` dosyasını gönder; uygulamanın istemciye gönderdiği her isteği, cevabını ve neden banlamadığını içerir.
- **Öneriler "op.gg'den alınamadı" diyor**: internet bağlantını kontrol et; op.gg sayfalarını değiştirmiş de olabilir.

---
LoL Otomatik Kabul Riot Games tarafından onaylanmamıştır ve Riot Games'in ya da Riot Games mülklerinin üretiminde veya yönetiminde resmi olarak yer alan kimsenin görüşlerini yansıtmaz. Riot Games ve ilgili tüm mülkler Riot Games, Inc.'in ticari markaları veya tescilli ticari markalarıdır. op.gg ile bağlantılı değildir.
