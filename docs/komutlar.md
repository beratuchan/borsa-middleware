# Komutlar — Hızlı Kopyala (CMD)

> Tüm komutlar `cmd.exe` üzerinde çalışır.

---

## Hazırlık

Servisi sıfırdan derleyip ayağa kaldırır, sağlık kontrolü ve istatistik sorgusunu çalıştırır.

```cmd
docker-compose down
docker-compose build --no-cache middleware
docker-compose up -d
curl.exe http://127.0.0.1:8000/health
docker-compose stop data-gen
curl.exe -X POST http://127.0.0.1:8000/reset
curl.exe http://127.0.0.1:8000/stats
```

---

## Gereksinim 1 — Anonimleştirme

Log içindeki kart numarası, TCKN, IBAN ve telefon gibi hassas verilerin maskelendiğini doğrular.

```cmd
curl.exe -X POST http://127.0.0.1:8000/logs -H "Content-Type: application/json" -H "X-Role: sysadmin" -d "[{\"timestamp\":\"2026-01-01T00:00:00Z\",\"level\":\"ERROR\",\"sender_id\":\"SVC-0001\",\"transaction_no\":\"TX-1234567\",\"message\":\"Kart 4532 0151 1283 0366 ile islem gerceklestirildi, TCKN 34567890123\"}]"
```

```cmd
curl.exe -X POST http://127.0.0.1:8000/logs -H "Content-Type: application/json" -H "X-Role: sysadmin" -d "[{\"timestamp\":\"2026-01-01T00:00:00Z\",\"level\":\"CRITICAL\",\"sender_id\":\"SVC-0002\",\"transaction_no\":\"TX-9999999\",\"message\":\"IBAN TR330006100519786457841326 ve telefon +90 5331234567 goruldu\"}]"
```

---

## Gereksinim 2 — Zenginleştirme

CRITICAL seviyeli loglara otomatik olarak severity skoru ve aksiyon önerisi eklendiğini doğrular.

```cmd
curl.exe -X POST http://127.0.0.1:8000/logs -H "Content-Type: application/json" -H "X-Role: webdev" -d "[{\"timestamp\":\"2026-01-01T00:00:00Z\",\"level\":\"CRITICAL\",\"sender_id\":\"SVC-0003\",\"transaction_no\":\"TX-0000001\",\"message\":\"Risk limiti asimi tespit edildi\"}]"
```

---

## Gereksinim 3 — Filtreleme

Rol başlığı olmayan isteklerden gelen INFO loglarının sisteme alınmadan düşürüldüğünü doğrular.

```cmd
curl.exe -X POST http://127.0.0.1:8000/logs -H "Content-Type: application/json" -d "[{\"timestamp\":\"2026-01-01T00:00:00Z\",\"level\":\"INFO\",\"sender_id\":\"SVC-0004\",\"transaction_no\":\"TX-0000002\",\"message\":\"Rutin islem tamamlandi\"}]"
```

```cmd
curl.exe http://127.0.0.1:8000/stats
```

---

## Gereksinim 4 — Biçim Özelleştirme

Aynı logun farklı roller (sysadmin, cybersec, webdev) tarafından farklı çıktı formatlarında alındığını doğrular.

```cmd
curl.exe -X POST http://127.0.0.1:8000/logs -H "Content-Type: application/json" -H "X-Role: sysadmin" -d "[{\"timestamp\":\"2026-01-01T00:00:00Z\",\"level\":\"ERROR\",\"sender_id\":\"SVC-0005\",\"transaction_no\":\"TX-0000003\",\"message\":\"Takas gecikmesi tespit edildi, kart 4532015112830366\"}]"
```

```cmd
curl.exe -X POST http://127.0.0.1:8000/logs -H "Content-Type: application/json" -H "X-Role: cybersec" -d "[{\"timestamp\":\"2026-01-01T00:00:00Z\",\"level\":\"ERROR\",\"sender_id\":\"SVC-0005\",\"transaction_no\":\"TX-0000003\",\"message\":\"Takas gecikmesi tespit edildi, kart 4532015112830366\"}]"
```

```cmd
curl.exe -X POST http://127.0.0.1:8000/logs -H "Content-Type: application/json" -H "X-Role: webdev" -d "[{\"timestamp\":\"2026-01-01T00:00:00Z\",\"level\":\"ERROR\",\"sender_id\":\"SVC-0005\",\"transaction_no\":\"TX-0000003\",\"message\":\"Takas gecikmesi tespit edildi, kart 4532015112830366\"}]"
```

---

## Performans Testi

Middleware'i yeniden derleyip perf_test.py ile yük altındaki gecikme ve throughput metriklerini ölçer.

```cmd
docker-compose up --build -d middleware
curl.exe http://127.0.0.1:8000/health
python tests/perf_test.py
curl.exe http://127.0.0.1:8000/stats
```
