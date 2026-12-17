# LoL Otomatik Kabul

Maç bulununca League of Legends'taki "Kabul Et" penceresini senin yerine onaylar.
Sıraya gir, kalk, kahveni al.

- Oyuna veya oyun dosyalarına dokunmaz. Sadece LoL istemcisinin kendi bilgisayarında açtığı
  yerel API'yi kullanır (Blitz/Porofessor'un kullandığı yöntem).
- Maç bulununca **2.5 saniye** bekler, sonra kabul eder: istersen o arada kendin reddedebilirsin.
- Şampiyon seçmez, ban atmaz; sadece kabul eder.
- İstemciden önce de açabilirsin; LoL açılınca kendiliğinden bağlanır.

## Kullanım (exe)
`LoLOtomatikKabul.exe`'ye çift tıkla. Pencerede "Otomatik kabul: AÇIK" yazıyorsa hazırdır.
Düğmeye basarak kapatıp açabilirsin.

> Windows ilk açılışta "Windows kişisel bilgisayarınızı korudu" diyebilir (imzasız exe olduğu için):
> **Ek bilgi → Yine de çalıştır**.

## exe'yi oluşturmak (bir kere, Windows'ta)
1. [Python](https://www.python.org/downloads/) kur — kurarken **"Add python.exe to PATH"** kutusunu işaretle.
2. Bu klasörde `build.bat`'a çift tıkla.
3. `dist\LoLOtomatikKabul.exe` oluşur; arkadaşlarına sadece bu dosyayı gönder.

## Python ile doğrudan çalıştırmak
```
pip install -r requirements.txt
python app.py
```

## Sorun giderme
- **Sürekli "İstemci bekleniyor…"**: LoL istemcisi açık mı? LoL'u standart dışı bir yere kurduysan,
  `LOL_LOCKFILE` ortam değişkenini `...\League of Legends\lockfile` yoluna ayarla.
- LoL yönetici olarak çalışıyorsa bu uygulamayı da yönetici olarak aç.

## Geliştirici
`python -m pytest` — testler (`tests/`), mantık `accepter.py`, bağlantı `lcu.py`, pencere `app.py`.
