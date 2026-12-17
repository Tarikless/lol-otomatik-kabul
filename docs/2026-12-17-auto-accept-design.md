# LoL Otomatik Kabul — Tasarım

## Amaç
Kullanıcı sıraya girip bilgisayardan uzaklaşabilsin; maç bulununca "Kabul Et" otomatik onaylansın.

## Hedefler
- Windows'ta çift tıklanınca açılan küçük pencere (tkinter).
- "Otomatik kabul: AÇIK/KAPALI" düğmesi + durum satırı.
- İstemci kapalıysa bekler, açılınca kendiliğinden bağlanır; istemci kapanınca tekrar beklemeye döner.
- Maç bulununca ~2-3 sn gecikmeyle kabul (kullanıcı önce reddedebilsin).
- Python ile yazılır, PyInstaller ile tek .exe paketlenir (Python gerektirmeyen dağıtım).

## Hedef dışı
- Şampiyon seçme/ban, oyun içi her şey.

## Anti-hedef
- Oyun dosyasına/hafızasına dokunmak. Sadece istemcinin yerel LCU API'si kullanılır.

## Yaklaşım
LCU API: `lockfile` (format `name:pid:port:password:protocol`) okunur, `https://127.0.0.1:<port>`'a
`riot:<password>` Basic auth ile bağlanılır (self-signed sertifika → doğrulama kapalı, sadece localhost).
Her ~1 sn `GET /lol-gameflow/v1/gameflow-phase`; `ReadyCheck` ise `GET /lol-matchmaking/v1/ready-check`,
`playerResponse == "None"` ise gecikmeden sonra `POST /lol-matchmaking/v1/ready-check/accept`.
Lockfile bulma: çalışan `LeagueClientUx.exe` sürecinin komut satırından `--app-port`/`--remoting-auth-token`
(psutil), yedek olarak bilinen kurulum yolu `C:\Riot Games\League of Legends\lockfile`.

Değerlendirilen alternatifler: WebSocket olay aboneliği (daha anlık ama ek bağımlılık ve karmaşıklık; 1 sn
yoklama bu iş için yeterli), komut satırı scripti (arkadaşlara dağıtım için uygun değil).
