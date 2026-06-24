# Borsa Middleware — Proje Planı

## Gereksinimler (odev_gereksinim.md'den)

| # | Gereksinim | Zorunlu |
|---|---|---|
| 1 | Güvenlik: hassas verileri anonimleştirme (kredi kartı, TCKN, e-posta vb.) | Evet |
| 2 | Zenginleştirme: gönderici id, transaction no, hata-kritik durumu, mesaj, debug etiketleri | Evet |
| 3 | Performans/Filtreleme: INFO ve WARNING logları işleme almama | Evet |
| 4 | Biçim özelleştirme: sysadmin→HTML, cybersec→CSV, webdev→JSON | Evet |
| 5 | En az 2 tasarım kalıbı | Evet |
| 6 | Tüm senaryolara ait log verisi üretimi | Evet |
| 7 | Yüksek sayıda veri ile performans aralığı ölçümü | Evet |

---

## Teknoloji Kararları

| Karar | Seçim | Gerekçe |
|---|---|---|
| Dil | Python 3.11+ (her iki modül) | Tek dil, zengin stdlib, regex/CSV/HTML kolaylığı |
| İletişim | HTTP REST — `POST /logs` (batch) | Windows Docker Desktop'ta sorunsuz; anlatımı kolay |
| Tasarım Kalıbı 1 | Chain of Responsibility | Pipeline iş akışına birebir: her işleme adımı ayrı halka |
| Tasarım Kalıbı 2 | Strategy | Çıktı formatı (HTML/CSV/JSON) rol'e göre çalışma zamanında seçilir |
| Ham log formatı | JSON | Alan bazlı parse; regex senaryoları hem `message` içi hem alan bazlı |
| Anonimleştirme | stdlib `re` — kısmi maskeleme (son 4 görünür) | Bağımlılıksız; iz sürülebilir PCI-DSS benzeri format |
| Performans | 1 k / 10 k / 100 k log — throughput + latency + docker stats | Ölçeklenme eğrisini gösterir |

---

## Klasör Yapısı

```
borsa-middleware/
├── data-gen/
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── main.py
│   ├── generator.py        # log üretimi + faker senaryoları
│   └── sender.py           # HTTP istemci (batch gönderim)
├── middleware/
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── main.py
│   ├── app.py              # Flask — POST /logs endpoint
│   ├── models/
│   │   └── log_record.py   # dataclass — ortak veri modeli
│   ├── pipeline/
│   │   ├── handler.py      # abstract Handler (CoR arayüzü)
│   │   ├── filter_handler.py   # FilterHandler — INFO/WARNING'i durdurur
│   │   ├── anonymizer.py   # AnonymizeHandler
│   │   └── enricher.py     # EnrichHandler
│   └── formatters/
│       ├── base.py         # FormatStrategy arayüzü
│       ├── html_formatter.py
│       ├── csv_formatter.py
│       └── json_formatter.py
├── tests/
│   ├── perf_test.py        # performans koşusu — uçtan-uca HTTP (1k/10k/100k)
│   └── test_anonymize.py   # negatif test — çıktıda ham hassas veri arama
├── docker-compose.yml
└── docs/
    ├── odev_gereksinim.md
    ├── proje-plan.md
    └── odev-rapor.md
```

---

## Pipeline İş Akışı

```
Gelen log (JSON)
      │
      ▼
┌─────────────────┐
│  FilterHandler  │  INFO veya WARNING → zinciri durdur (işleme alma)
└────────┬────────┘  CRITICAL / ERROR / DEBUG → devam
         │
         ▼
┌──────────────────────┐
│  AnonymizeHandler    │  TCKN, kredi kartı, e-posta, telefon, IBAN maskele
└────────┬─────────────┘
         │
         ▼
┌──────────────────────┐
│  EnrichHandler       │  is_critical, enriched_tags, processed_at, pipeline_version ekle
└────────┬─────────────┘
         │
         ▼
  FormatStrategy (rol bazlı)
  ┌──────┬──────┬──────┐
  │ HTML │ CSV  │ JSON │
  └──────┴──────┴──────┘
 sysadmin cybersec webdev
```

---

## Aşamalar

Her aşama tamamlandığında proje çalışır ve test edilebilir durumdadır.
Her aşamada: data-gen-agent + middleware-dev görev alır → QA-Performance-Agent doğrular → kullanıcı onaylar → Research-Report-Agent raporu günceller.

---

### Aşama 1 — Proje İskeleti + data-gen Modülü

**Sorumlu:** data-gen-agent (asıl uygulama) + middleware-dev (dummy endpoint iskeleti)

**Teslim edilecekler:**

`docker-compose.yml`
- `data-gen` ve `middleware` servisleri
- Ortak Docker network (`borsa-net`)
- middleware `8000` portunu dışa açar; data-gen `http://middleware:8000` adresine gönderir

`data-gen/`
- `Dockerfile` — python:3.11-slim tabanlı
- `requirements.txt` — `faker`, `requests`
- `generator.py`: `faker` ile tüm hassas veri senaryoları
  - Log seviyeleri: DEBUG, INFO, WARNING, ERROR, CRITICAL
  - Hassas alanlar: TCKN (11 hane, ilk hane≠0), kredi kartı (16 hane), e-posta, TR telefon, IBAN
  - Her logda: `sender_id` (SVC-XXXX), `transaction_no` (TX-XXXXXXX)
- `sender.py`: batch HTTP POST, yeniden deneme mantığı
- `main.py`: yapılandırılabilir `BATCH_SIZE`, `TOTAL_LOGS`, `DELAY_MS` (env üzerinden)

`middleware/` — sadece iskelet (Aşama 2'de doldurulacak)
- `Dockerfile`, `requirements.txt` (flask)
- `app.py`: `POST /logs` endpoint — gelen logu konsola yazar, 200 döner
- `models/log_record.py`: ham log dataclass

**Test kriteri:**
```bash
docker-compose up --build
# data-gen konteyneri log üretir ve middleware'e gönderir
# docker-compose logs data-gen  → "Sent batch of N logs"
# docker-compose logs middleware → ham JSON log satırları görünür
```

**QA kontrol noktaları:**
- Tüm hassas veri senaryoları üretiliyor mu? (TCKN, kredi kartı, e-posta, telefon, IBAN)
- `sender_id` ve `transaction_no` her logda mevcut mu?
- Log seviyeleri dağılımı gerçekçi mi? (CRITICAL/ERROR < WARNING < INFO/DEBUG)
- Docker ağı düzgün kurulmuş mu?
- SRP: `generator.py` sadece üretir; `sender.py` sadece gönderir

---

### Aşama 2 — middleware Pipeline (Chain of Responsibility)

**Sorumlu:** middleware-dev

**Teslim edilecekler:**

`middleware/pipeline/handler.py`
- Abstract `Handler`: `set_next(handler) -> Handler` + `handle(log) -> Optional[LogRecord]`

`middleware/pipeline/filter_handler.py` — `FilterHandler(Handler)`
- Level ∈ {INFO, WARNING} → `None` döner (işlemi durdurur)
- Level ∈ {DEBUG, ERROR, CRITICAL} → zincirde bir sonraki handler'a geçer

`middleware/pipeline/anonymizer.py` — `AnonymizeHandler(Handler)`
- stdlib `re` ile maskeleme:
  - TCKN: `\b[1-9]\d{10}\b` → son 4 görünür: `*******XXXX`
  - Kredi kartı: `\b\d{4}[ -]?\d{4}[ -]?\d{4}[ -]?\d{4}\b` → `**** **** **** XXXX`
  - E-posta: `j***@***.com`
  - TR telefon: son 4 görünür
  - IBAN: `TR** **** ... **XX`
- Hem `message` alanında hem ayrı alanlarda çalışır

`middleware/pipeline/enricher.py` — `EnrichHandler(Handler)`
- `is_critical`: level ∈ {ERROR, CRITICAL} → `True`
- `enriched_tags`: level bazlı etiket listesi
- `processed_at`: ISO-8601 zaman damgası
- `pipeline_version`: `"v1.0"`

**Pipeline sırası:** `FilterHandler → AnonymizeHandler → EnrichHandler`

`middleware/app.py` — güncelleme
- Logu `LogRecord`'a dönüştür → zinciri çalıştır → `None` ise filtrelendi sayacını artır
- İşlenmiş logu konsola JSON olarak yaz
- `GET /stats` endpoint (zorunlu): `{"total": N, "processed": N, "filtered": N}` — filtrelemenin kanıtı

**Test kriteri:**
```bash
docker-compose up --build
docker-compose logs middleware
# INFO ve WARNING logları konsola düşmemeli (filtrelendi)
# CRITICAL/ERROR/DEBUG loglarında:
#   - Hassas veriler maskelenmiş
#   - is_critical, enriched_tags, processed_at alanları eklenmiş
#   - Orijinal sender_id ve transaction_no korunmuş
```

**QA kontrol noktaları:**
- INFO/WARNING logları gerçekten durduruluyor mu?
- Hiçbir hassas veri maskesiz geçiyor mu?
- Zenginleştirme alanları tüm geçen loglarda mevcut mu?
- OCP: Yeni handler eklemek mevcut handler'ları değiştirmiyor mu?
- SRP: Her handler tek sorumluluk taşıyor mu?

---

### Aşama 3 — Format Çıktıları (Strategy Pattern)

**Sorumlu:** middleware-dev

**Teslim edilecekler:**

`middleware/formatters/base.py`
- `FormatStrategy` abstract class: tek metot `format(log: dict) -> str`

`middleware/formatters/html_formatter.py` — `HtmlFormatter(FormatStrategy)`
- Tablo tabanlı HTML; CRITICAL/ERROR satırları kırmızı arka plan

`middleware/formatters/csv_formatter.py` — `CsvFormatter(FormatStrategy)`
- stdlib `csv`; header: `timestamp,level,sender_id,transaction_no,is_critical,message`

`middleware/formatters/json_formatter.py` — `JsonFormatter(FormatStrategy)`
- stdlib `json`; düzenli JSON çıktı

`middleware/app.py` — güncelleme
- `X-Role` header'ından rol okunur: `sysadmin | cybersec | webdev`
- `ROLE_FORMATTER_MAP = {"sysadmin": HtmlFormatter, "cybersec": CsvFormatter, "webdev": JsonFormatter}`
- Doğru `Content-Type` set edilir; varsayılan: `webdev` → JSON

**Test kriteri:**
```bash
# middleware çalışırken:
curl -X POST http://localhost:8000/logs \
  -H "Content-Type: application/json" \
  -H "X-Role: sysadmin" \
  -d '[{"level":"ERROR","sender_id":"SVC-01","transaction_no":"TX-001","message":"test"}]'
# → HTML tablo çıktısı

curl ... -H "X-Role: cybersec"   # → CSV satırı
curl ... -H "X-Role: webdev"    # → JSON çıktı
```

**QA kontrol noktaları:**
- Her 3 format doğru üretiyor mu? `Content-Type` header doğru mu?
- Yeni format eklemek `app.py`'yi değiştirmeyi gerektiriyor mu? (OCP ihlali?)
- LSP: Her formatter `FormatStrategy` yerine geçebiliyor mu?
- ISP: `FormatStrategy` tek `format()` metodundan fazlasını zorluyor mu?

---

### Aşama 4 — Performans Testi

**Sorumlu:** data-gen-agent (yük üretimi) + middleware-dev (metrik toplama)

**Teslim edilecekler:**

`tests/perf_test.py` — uçtan-uca HTTP performans testi
- Middleware'e doğrudan `POST /logs` HTTP isteği atar (data-gen'e bağımlı değil)
- 3 koşu: 1.000 / 10.000 / 100.000 log
- `time.perf_counter()` ile toplam süre ölçümü; throughput ve ortalama latency hesaplanır
- Her koşu sonunda `GET /stats` ile işlenen/filtrelenen log sayısını doğrular
- Tablo çıktısı: `| Yük | Süre | Throughput (log/s) | Ort. Latency (ms) | İşlenen | Filtrelenen |`

`tests/test_anonymize.py` — anonimleştirme negatif testi
- Bilinen TCKN, kredi kartı, e-posta, TR telefon, IBAN içeren logları `POST /logs` ile gönderir
- Yanıtta ham (maskesiz) hassas verinin bulunmadığını regex ile doğrular
- Tüm 5 senaryo için ayrı assert: TCKN, kredi kartı, e-posta, TR telefon, IBAN

**Test kriteri:**
```bash
# Middleware çalışırken:
python tests/perf_test.py
# | Yük     | Süre  | Throughput | Latency | İşlenen | Filtrelenen |
# | 1.000   | x.xs  | X log/s    | X ms    | X       | X           |
# | 10.000  | x.xs  | X log/s    | X ms    | X       | X           |
# | 100.000 | x.xs  | X log/s    | X ms    | X       | X           |

python tests/test_anonymize.py
# PASS: Tüm hassas veri tipleri maskeli, ham veri çıktıda yok

docker stats   # CPU ve RAM izleme
```

**QA kontrol noktaları:**
- perf_test.py gerçekten HTTP üzerinden middleware'e mi çarpıyor? (saf pipeline değil)
- `GET /stats` sonuçları perf_test sayılarıyla tutarlı mı?
- test_anonymize.py tüm 5 hassas veri türünü test ediyor mu?
- 10.000 log için en az 500 log/s throughput sağlanıyor mu?
- 100k sonrası middleware cevap veriyor mu? (bellek sızıntısı yok mu?)
- Tablo çıktısı video sunumuna uygun formatta mı?

---

## SOLID Kontrol Matrisi

| Prensip | Nasıl Sağlanır |
|---|---|
| SRP | `generator.py` üretir, `sender.py` gönderir; her handler tek işlem; her formatter tek format |
| OCP | Yeni handler = yeni dosya, mevcut dokunulmaz. Yeni formatter = yeni dosya |
| LSP | Tüm `Handler` alt sınıfları `handle()` sözleşmesini bozmuyor; tüm formatter'lar `format()` döndürüyor |
| ISP | `Handler`: `set_next + handle`. `FormatStrategy`: sadece `format`. İnce arayüzler |
| DIP | `app.py` somut sınıflara değil `Handler` ve `FormatStrategy` soyutlamalarına bağlı |

---

## Tasarım Kalıpları (en az 2 — sunum için)

### 1. Chain of Responsibility
- **Nerede:** `middleware/pipeline/`
- **Amaç:** Filter → Anonymize → Enrich adımları bağımsız halkalar
- **Faydası:** Halka ekle/çıkar/sırala — mevcut kodu değiştirme
- **SOLID:** SRP (her halka tek iş) + OCP (yeni halka = yeni dosya)

### 2. Strategy
- **Nerede:** `middleware/formatters/`
- **Amaç:** Çıktı formatı (HTML/CSV/JSON) çalışma zamanında rol'e göre seçilir
- **Faydası:** `if/elif` yığını yok; yeni format = yeni dosya, mevcut kod sıfır değişim
- **SOLID:** OCP + DIP (app somut formatter'a bağımlı değil)

---

## v2 — Geliştirmeler (Harici Eleştiri Sonrası)

### Uygulanan: Gunicorn WSGI Sunucusu
- **Değişiklik:** `middleware/requirements.txt` → `gunicorn==21.2.0` eklendi. `middleware/Dockerfile` CMD → `gunicorn --workers 1 --bind 0.0.0.0:8000 app:app`
- **Neden tek worker:** Multi-worker, global `_total/_processed/_filtered` sayaçlarını bozar (her process kendi sayacını tutar). Tek worker = production sunucu görüntüsü + sayaç doğruluğu korunur.
- **Etkisi:** Daha gerçekçi performans rakamları, Flask dev sunucusunun production uyarısı ortadan kalkar.

### Bilinçli Kapsam Kararları (Değiştirilmedi)
| Eleştiri | Karar | Gerekçe |
|---|---|---|
| Global stats → Redis/DB | Uygulanmadı | Tek instance'ta gereksiz; 3. container performans testini gizler |
| 5 regex → tek regex | Uygulanmadı | Compiled regex mevcut; birleştirme SRP'yi bozar, okunabilirliği düşürür |
| Log kaybı sayacı | Uygulanmadı | Pipeline'a girmeyenler sayılmaz — tutarlı tasarım; developer de kabul etti |
| Async/streaming batch | Uygulanmadı | Senkron tasarım throughput'u net ölçtürür; async = mimariyi baştan yazmak |
