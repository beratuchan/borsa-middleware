# Borsa Middleware — CENG302 Dönem Sonu Ödevi

Bir borsa kuruluşu için tasarlanmış veri ara katman (middleware) yazılımı.  
İki Docker modülünden oluşur: **data-gen** (log üretici) ve **middleware** (işleyici).

---

## Mimari Genel Bakış

```
┌─────────────┐   HTTP POST /logs   ┌──────────────────────────────────────────────┐
│  data-gen   │ ──────────────────► │              middleware                       │
│ (log üretici│                     │  FilterHandler → AnonymizeHandler → Enrich   │
│  Docker)    │                     │  Handler (Chain of Responsibility)            │
└─────────────┘                     │           │                                   │
                                    │     Rol tabanlı formatter (Strategy)          │
                                    │  sysadmin→HTML | cybersec→CSV | webdev→JSON   │
                                    └──────────────────────────────────────────────┘
```

### Kullanılan Tasarım Kalıpları

| Kalıp | Sınıf | Amaç |
|---|---|---|
| **Chain of Responsibility** | `FilterHandler → AnonymizeHandler → EnrichHandler` | Log kayıtları sırayla işlenir; her halka geçirmek ya da durdurmak kararını verir |
| **Strategy** | `FormatStrategy`, `HtmlFormatter`, `CsvFormatter`, `JsonFormatter` | Rol başlığına göre çıktı formatı dinamik olarak seçilir |

---

## Gereksinimler

- [Docker Desktop](https://www.docker.com/products/docker-desktop/) (Docker Compose dahil)
- Python 3.11+ (sadece testler ve performans ölçümü için)

---

## Projeyi Ayağa Kaldırma

### 1. Tüm servisleri derle ve başlat

```powershell
docker-compose up --build
```

> `data-gen` konteyneri, `middleware` sağlıklı (`/health` endpoint'i 200 döndürene) kadar bekler.  
> Başarılı çalıştırmada terminalde şuna benzer çıktı görürsünüz:
> ```
> Sent batch of 50 logs (total: 50/500)
> Sent batch of 50 logs (total: 100/500)
> ...
> ```

### 2. Arka planda çalıştır (detached mod)

```powershell
docker-compose up --build -d
```

### 3. Logları izle

```powershell
# Tüm servisler
docker-compose logs -f

# Sadece middleware
docker-compose logs -f middleware

# Sadece data-gen
docker-compose logs -f data-gen
```

### 4. Servisleri durdur ve temizle

```powershell
docker-compose down
```

---

## Endpoint'ler

| Metod | URL | Açıklama |
|---|---|---|
| `GET` | `/health` | Servis sağlık kontrolü |
| `GET` | `/stats` | İşlenen/filtrelenen log sayıları |
| `POST` | `/logs` | Log gönderimi (JSON liste) |

### Rol tabanlı format seçimi

`X-Role` başlığı ile çıktı formatı belirlenir:

| `X-Role` | Format | Content-Type |
|---|---|---|
| `sysadmin` | HTML tablosu | `text/html` |
| `cybersec` | CSV | `text/csv` |
| `webdev` | JSON | `application/json` |
| *(belirtilmezse)* | JSON | `application/json` |

---

## Gereksinimlerin Manuel Testi (curl)

> Testleri çalıştırmadan önce middleware'in ayakta olması gerekir:
> ```powershell
> docker-compose up --build -d
> ```

### Gereksinim 1 — Güvenlik: Hassas veri anonimleştirme

```powershell
# TCKN maskeleme
curl -s -X POST http://127.0.0.1:8000/logs `
  -H "Content-Type: application/json" `
  -d '[{"timestamp":"2026-01-01T00:00:00Z","level":"ERROR","sender_id":"SVC-01","transaction_no":"TX-001","message":"Musteri TCKN: 12345678901 islem yapti"}]'

# Kredi karti maskeleme
curl -s -X POST http://127.0.0.1:8000/logs `
  -H "Content-Type: application/json" `
  -d '[{"timestamp":"2026-01-01T00:00:00Z","level":"ERROR","sender_id":"SVC-01","transaction_no":"TX-002","message":"Kart: 4532015112830366 onaylandi"}]'

# E-posta maskeleme
curl -s -X POST http://127.0.0.1:8000/logs `
  -H "Content-Type: application/json" `
  -d '[{"timestamp":"2026-01-01T00:00:00Z","level":"CRITICAL","sender_id":"SVC-01","transaction_no":"TX-003","message":"Kullanici test.user@example.com giris yapti"}]'

# IBAN maskeleme
curl -s -X POST http://127.0.0.1:8000/logs `
  -H "Content-Type: application/json" `
  -d '[{"timestamp":"2026-01-01T00:00:00Z","level":"ERROR","sender_id":"SVC-01","transaction_no":"TX-004","message":"IBAN: TR330006100519786457841326 transfer alindi"}]'

# Telefon maskeleme
curl -s -X POST http://127.0.0.1:8000/logs `
  -H "Content-Type: application/json" `
  -d '[{"timestamp":"2026-01-01T00:00:00Z","level":"ERROR","sender_id":"SVC-01","transaction_no":"TX-005","message":"Telefon: 05331234567 kayit edildi"}]'
```

Beklenen: çıktıda ham veri yerine `*******1234`, `**** **** **** 0366`, `***@***.***`, `TR** **** ...` gibi maskeli değerler görünür.

### Gereksinim 2 — Zenginleştirme: Etiket ekleme

```powershell
curl -s -X POST http://127.0.0.1:8000/logs `
  -H "Content-Type: application/json" `
  -d '[{"timestamp":"2026-01-01T00:00:00Z","level":"CRITICAL","sender_id":"SVC-42","transaction_no":"TX-99999","message":"Kritik islem hatasi"}]'
```

Beklenen: JSON çıktısında `enriched_tags`, `is_critical`, `processed_at`, `pipeline_version` alanları dolu gelir.  
Örnek: `"enriched_tags": ["critical","high-priority","needs-immediate-alert","sender:SVC-42","tx:TX-99999"]`

### Gereksinim 3 — Performans: INFO/WARNING filtreleme

```powershell
# INFO logu — filtrelenmeli (boş/kısa yanıt)
curl -s -X POST http://127.0.0.1:8000/logs `
  -H "Content-Type: application/json" `
  -d '[{"timestamp":"2026-01-01T00:00:00Z","level":"INFO","sender_id":"SVC-01","transaction_no":"TX-010","message":"Bu log filtrelenmeli"}]'

# WARNING logu — filtrelenmeli
curl -s -X POST http://127.0.0.1:8000/logs `
  -H "Content-Type: application/json" `
  -d '[{"timestamp":"2026-01-01T00:00:00Z","level":"WARNING","sender_id":"SVC-01","transaction_no":"TX-011","message":"Bu da filtrelenmeli"}]'

# Istatistikleri kontrol et — filtered sayisi artmali
curl -s http://127.0.0.1:8000/stats
```

### Gereksinim 4 — Biçim özelleştirme (rol tabanlı format)

```powershell
# System Admin → HTML çikti
curl -s -X POST http://127.0.0.1:8000/logs `
  -H "Content-Type: application/json" `
  -H "X-Role: sysadmin" `
  -d '[{"timestamp":"2026-01-01T00:00:00Z","level":"ERROR","sender_id":"SVC-10","transaction_no":"TX-100","message":"Sysadmin gorunum testi"}]'

# Cybersec → CSV cikti
curl -s -X POST http://127.0.0.1:8000/logs `
  -H "Content-Type: application/json" `
  -H "X-Role: cybersec" `
  -d '[{"timestamp":"2026-01-01T00:00:00Z","level":"CRITICAL","sender_id":"SVC-20","transaction_no":"TX-200","message":"Guvenlik ihlali tespit edildi"}]'

# Web Dev → JSON cikti
curl -s -X POST http://127.0.0.1:8000/logs `
  -H "Content-Type: application/json" `
  -H "X-Role: webdev" `
  -d '[{"timestamp":"2026-01-01T00:00:00Z","level":"DEBUG","sender_id":"SVC-30","transaction_no":"TX-300","message":"Debug log"}]'
```

---

## Otomatik Testler

### Anonimleştirme testi (Python)

TCKN, kredi kartı, e-posta, telefon, IBAN için anonimleştirme doğrulaması:

```powershell
python tests/test_anonymize.py
```

Beklenen çıktı:
```
PASS [TCKN] maskelendi: 'TCKN tespiti: 12345678901 hesap sahibi'
PASS [Kredi karti] maskelendi: 'Kart: 4532015112830366 onaylandi'
...
Sonuc: 8 PASS / 0 FAIL
```

> Not: Bu test Docker loglarını okuyarak çalışır; middleware'in `docker-compose up -d` ile ayakta olması gerekir.

---

## Performans Testi

Ara katmanın 1.000 / 10.000 / 100.000 log yüklerini ne kadar sürede işlediğini ölçer:

```powershell
python tests/perf_test.py
```

Örnek çıktı:
```
=== Performans Testi ===
Middleware: http://127.0.0.1:8000

| Yuk     | Sure    | Throughput  | Ort. Latency |
|---------|---------|-------------|--------------|
| 1.000   |  0.45s |     2222 log/s |   0.45 ms |
| 10.000  |  3.21s |     3115 log/s |   0.32 ms |
| 100.000 | 29.87s |     3347 log/s |   0.30 ms |

Son stats: total=..., processed=..., filtered=...
```

### Ortam değişkenleriyle yük ayarlama

`docker-compose.yml` içindeki `data-gen` servisinde aşağıdaki değişkenler ayarlanabilir:

| Değişken | Varsayılan | Açıklama |
|---|---|---|
| `BATCH_SIZE` | `50` | Tek seferde gönderilecek log sayısı |
| `TOTAL_LOGS` | `500` | Toplam gönderilecek log sayısı |
| `DELAY_MS` | `100` | Batch'ler arası bekleme süresi (ms) |

Örnek — yüksek yük testi için:
```powershell
$env:BATCH_SIZE=500; $env:TOTAL_LOGS=50000; docker-compose up --build
```

---

## Proje Yapısı

```
borsa-middleware/
├── docker-compose.yml
├── middleware/
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── main.py               # Giriş noktası
│   ├── app.py                # Flask uygulaması, route'lar
│   ├── models/
│   │   └── log_record.py     # LogRecord veri modeli
│   ├── pipeline/
│   │   ├── handler.py        # Soyut Handler (Chain of Responsibility)
│   │   ├── filter_handler.py # INFO/WARNING filtresi
│   │   ├── anonymizer.py     # Hassas veri maskeleme
│   │   └── enricher.py       # Etiket ve meta veri ekleme
│   └── formatters/
│       ├── base.py           # Soyut FormatStrategy (Strategy Pattern)
│       ├── html_formatter.py # sysadmin → HTML
│       ├── csv_formatter.py  # cybersec → CSV
│       └── json_formatter.py # webdev → JSON
├── data-gen/
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── main.py               # Üretici runner
│   ├── generator.py          # Log üretici
│   └── sender.py             # HTTP gönderici
└── tests/
    ├── test_anonymize.py     # Anonimleştirme doğrulama testleri
    └── perf_test.py          # Performans ölçüm testleri
```
