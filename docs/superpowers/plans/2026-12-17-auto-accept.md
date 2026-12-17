# LoL Otomatik Kabul Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Maç bulununca LoL istemcisinde "Kabul Et"i otomatik onaylayan küçük Windows uygulaması.
**Architecture:** `lcu.py` bağlantı bilgisini bulur ve LCU'ya HTTPS isteği atar; `accepter.py` saf durum makinesi (her `tick()` bir yoklama); `app.py` tkinter penceresi, arka plan iş parçacığında `tick()` çağırır.
**Tech Stack:** Python 3.10+, stdlib (urllib, ssl, tkinter), psutil, PyInstaller, pytest.
**Spec:** docs/2026-12-17-auto-accept-design.md

## Global Constraints
- Yalnızca 127.0.0.1 üzerindeki LCU API; oyun dosyası/hafızası yok.
- Kabul gecikmesi varsayılan 2.5 sn. Yoklama aralığı 1 sn.
- Arayüz metinleri Türkçe.

## Review Focus
- İstemci açıkken kapanırsa → hata vermeden "İstemci bekleniyor…"a dönmeli (test: accepter, bağlantı hatası).
- Kullanıcı gecikme içinde reddederse → kabul isteği gönderilmemeli (test: playerResponse Declined).
- Kabul bir kez gönderildikten sonra aynı ready-check için tekrar gönderilmemeli (test).
- Otomatik kabul KAPALI iken maç bulunursa → kabul gönderilmemeli (test).
- Lockfile bozuk/eksik alanlı → None, çökme yok (test).

---

### Task 1: lcu.py — bağlantı bilgisi ve istemci
Interfaces — Produces: `Credentials(port:int, password:str)`, `parse_lockfile(text)->Credentials|None`,
`parse_cmdline(args:list[str])->Credentials|None`, `find_credentials()->Credentials|None`,
`LcuClient(creds, timeout=2.0, host="127.0.0.1").request(method, path)->(int, object|None)`; ağ hatasında `LcuError`.
Tests: tests/test_lcu.py (parse'lar, gerçek self-signed HTTPS sahte sunucuya karşı Basic auth + JSON).

### Task 2: accepter.py — durum makinesi
Interfaces — Consumes Task 1. Produces: `AutoAccepter(find=find_credentials, make_client=LcuClient, delay=2.5, clock=time.monotonic)`,
`.enabled: bool`, `.tick()->str` (Türkçe durum metni).
Tests: tests/test_accepter.py (Review Focus maddeleri + gecikme sonrası tek POST /lol-matchmaking/v1/ready-check/accept).

### Task 3: app.py + paketleme
tkinter penceresi (AÇIK/KAPALI düğmesi, durum satırı, sayaç), `build.bat` (PyInstaller --onefile --windowed), README.md (Türkçe).
Doğrulama: import + tick döngüsü başsız çalıştırılarak; GUI kullanıcı Windows'ta dener.
