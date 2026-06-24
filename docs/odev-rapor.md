# CENG302 Dönem Sonu Ödevi — Borsa Data Middleware

**Öğrenci:** talhaberat20@gmail.com  
**Konu:** Borsa kuruluşu için Docker tabanlı ara katman yazılımı (Data Middleware)

---

## Proje Ekibi

Bu proje, Claude Code Agent Teams altyapısıyla koordine edilen beş yapay zeka ajanından oluşan bir ekip tarafından geliştirilmiştir.

| Ajan | Rol | Sorumluluklar |
|---|---|---|
| **Team Leader** *(Claude Sonnet 4.6)* | Takım Lideri | Proje planlaması, aşama koordinasyonu, teknik kararlar, API uyumsuzlukları ve kritik hata düzeltmeleri |
| **Research-Report-Agent** *(Claude)* | Araştırma ve Raporlama | Teknoloji stack araştırması, tasarım kalıbı seçimi, regex tasarımı; bu raporun yazılması |
| **data-gen-agent** *(Claude)* | Veri Üretici Geliştirici | `data-gen/` modülü: SensitiveDataFactory, MessageComposer, LogGenerator, LogSender; `tests/perf_test.py` |
| **middleware-dev** *(Claude)* | Middleware Geliştirici | `middleware/` modülü: CoR pipeline (filter/anonymizer/enricher), Strategy formatters (HTML/CSV/JSON), app.py |
| **QA-Performance-Agent** *(Claude)* | Kalite Güvence | Her aşamada kod incelemesi, SOLID denetimi, regex trace, hata tespiti, test komutları hazırlama |

**Çalışma yöntemi:** Her aşamada data-gen-agent ve middleware-dev paralel görev aldı. Her aşama sonunda QA-Performance-Agent kodu inceleyip onayladı; kullanıcı testi sonrası Research-Report-Agent bu raporu güncelledi. Döngü — hata tespiti → düzeltme → tekrar QA — tüm kriterler sağlanana kadar devam etti.

---

## 1. Projeye Genel Bakış

Bu proje, bir borsa kuruluşunun ürettiği ham log verilerini işleyen bir **ara katman (middleware) servisi** ile bu servisi besleyen bir **veri üretici (data-gen) modülünden** oluşur. Her iki modül de Docker container olarak paketlenmiş ve HTTP üzerinden haberleşecek şekilde tasarlanmıştır.

### Sistem Mimarisi

```
┌─────────────────────┐         HTTP POST /logs        ┌──────────────────────────────┐
│      data-gen       │  ──────────────────────────►  │         middleware            │
│                     │                               │                              │
│  Borsa logları      │                               │  Filter → Anonymize → Enrich │
│  üretir ve iletir   │                               │  + Format (HTML/CSV/JSON)    │
└─────────────────────┘                               └──────────────────────────────┘
       Docker container                                        Docker container
                         └──────── borsa-net ────────┘
```

**Middleware'in işleme akışı:**

```
Gelen log (JSON)
      │
      ▼
┌─────────────────┐
│  FilterHandler  │  INFO/WARNING → durdur (işleme alma)
└────────┬────────┘  CRITICAL/ERROR/DEBUG → devam
         ▼
┌──────────────────────┐
│  AnonymizeHandler    │  TCKN, kart, e-posta, telefon, IBAN maskele
└────────┬─────────────┘
         ▼
┌──────────────────────┐
│  EnrichHandler       │  is_critical, enriched_tags, processed_at ekle
└────────┬─────────────┘
         ▼
  FormatStrategy (X-Role başlığına göre)
  ┌──────────┬──────────┬──────────┐
  │   HTML   │   CSV    │   JSON   │
  └──────────┴──────────┴──────────┘
   sysadmin   cybersec   webdev
```

### Teknoloji Kararları

| Konu | Seçim | Gerekçe |
|---|---|---|
| Dil | Python 3.11 (her iki modül) | Tek dil, zengin stdlib (regex, csv, json, html), kolay sunum |
| İletişim | HTTP REST (`POST /logs`, batch) | Windows Docker Desktop'ta sorunsuz; DNS çözümlemesi kolay |
| Sunucu | Gunicorn (tek worker) | Production sınıfı WSGI; tek worker global sayaç doğruluğunu korur |
| Ham log formatı | JSON | Alan bazlı anonimleştirme/zenginleştirme için güvenilir |
| Anonimleştirme | stdlib `re` (compiled patterns) | Bağımlılıksız; derleme tek seferlik, tekrarlı maliyet yok |

---

## 2. Veri Üretici: data-gen Modülü

`data-gen`, gerçek bir borsa sistemini simüle eden log verisi üretir ve middleware'e toplu (batch) olarak iletir. Modül dört ana sınıftan oluşur; her sınıf tek bir sorumluluğa sahiptir (SRP).

### SensitiveDataFactory

Beş tür hassas veri üretir:

| Veri türü | Format | Üretim yöntemi |
|---|---|---|
| TCKN | 11 hane, ilk hane 1-9 | Kontrollü `randint` |
| Kredi kartı | 16 hane, boşluklu veya bitişik | 4'erli gruplar |
| E-posta | gerçekçi format | `faker` kütüphanesi |
| TR telefon | `+90 5XX...` veya `05XX...` | Önek + abone numarası |
| IBAN | `TR` + 24 hane | Sabit önek + rastgele |

Her log mesajına 1-2 adet rastgele hassas veri gömülür; bu, anonimleştirme katmanının gerçekçi yük altında test edilmesini sağlar.

### MessageComposer

Beş log seviyesi için borsa senaryolarına uygun mesaj şablonları içerir: emir gerçekleştirme, risk kontrolü, takas gecikmesi, dolandırıcılık uyarısı, KYC hatası. BIST sembolleri (AKBNK, THYAO, GARAN vb.) gerçekçi bağlam katar.

### LogGenerator

Gerçek bir üretim sisteminin log profilini yansıtan ağırlıklı dağılım:

| Seviye | Oran |
|---|---|
| CRITICAL | %5 |
| ERROR | %10 |
| WARNING | %20 |
| INFO | %40 |
| DEBUG | %25 |

Her log: `timestamp` (UTC ISO-8601), `level`, `sender_id` (SVC-XXXX), `transaction_no` (TX-XXXXXXX), `message`.

### LogSender + Config + GenerationRunner

- **`LogSender`**: Batch HTTP POST, 3 deneme retry (2s aralık), başarı/başarısızlık raporlaması.
- **`Config`**: Tüm ayarları env değişkenlerinden okur (`MIDDLEWARE_URL`, `BATCH_SIZE`, `TOTAL_LOGS`, `DELAY_MS`).
- **`GenerationRunner`**: Hedef log sayısına ulaşana dek batch döngüsü yürütür.

---

## 3. Middleware Modülü

Middleware, dört işlevsel gereksinimi tek bir HTTP servisi üzerinde gerçekleştirir. Flask + Gunicorn ile çalışır; işleme hattı modül yüklenirken bir kez kurulur, her istekte yeniden oluşturulmaz.

### 3.1. Güvenlik: Anonimleştirme

`pipeline/anonymizer.py` — `AnonymizeHandler`, gelen logun `message` alanındaki hassas verileri maskeleyerek anonimleştirir. `sender_id` ve `transaction_no` **kasıtlı olarak korunur** — bunlar izlenebilir kimliklerdir, hassas veri değildir.

**Maskeleme sırası: IBAN → Kart → TCKN → E-posta → Telefon**

Sıra önemlidir: IBAN (TR + 24 hane), kart ve TCKN pattern'larıyla çakışabilir; daha spesifik desen önce çalışarak yanlış eşleşmeyi önler.

| Veri türü | Ham örnek | Maskelenmiş çıktı |
|---|---|---|
| TCKN | `12345678901` | `*******8901` |
| Kredi kartı | `4532 0151 1283 0366` | `**** **** **** 0366` |
| E-posta | `user@example.com` | `***@***.***` |
| Telefon (+90) | `+90 5331234567` | `+90 5** *** 45 67` |
| Telefon (0) | `05331234567` | `+90 5** *** 45 67` |
| IBAN | `TR330006100519786457841326` | `TR** **** **** **** **** **26` |

Tüm regex desenleri `re.compile()` ile **sınıf düzeyinde sabit** olarak tanımlanmıştır — her istekte yeniden derlenmezler (performans). Yeni hassas veri türü eklemek = yeni `_mask_*` metodu + yeni `re.compile` sabiti (OCP).

**CSV formül enjeksiyonu koruması:** CSV formatter'da `_sanitize()` metodu, `=`, `+`, `-`, `@` ile başlayan hücre değerlerine `'` (tek tırnak) önek ekler. Bu, maskelenmiş telefon numarasının (`+90 5** ...`) Excel/LibreOffice'te formül olarak çalıştırılmasını engeller.

**HTML XSS koruması:** HTML formatter'da tüm hücre değerleri `html.escape()` ile kaçırılır.

### 3.2. Zenginleştirme

`pipeline/enricher.py` — `EnrichHandler`, filtreden geçen loglara mikroservisler için ek bilgi ekler:

| Alan | Değer | Açıklama |
|---|---|---|
| `is_critical` | `True`/`False` | Seviye ERROR veya CRITICAL ise True |
| `enriched_tags` | `["critical", "high-priority", ...]` | Seviye bazlı etiket listesi |
| `processed_at` | UTC ISO-8601 | İşlenme zaman damgası |
| `pipeline_version` | `"v1.0"` | İzlenebilirlik için sürüm |

### 3.3. Filtreleme (Performans)

`pipeline/filter_handler.py` — `FilterHandler`, INFO ve WARNING seviyelerindeki logları **pipeline'ın ilk adımında** durdurur. Bu loglar anonimleştirme ve zenginleştirme maliyetine girmez. Filtre sonucu `None` döndürerek zinciri keser; istatistik sayacında `_filtered` artırılır.

Filtre neden ilk sırada? Önemsiz loglar en başta elenerek gereksiz işlem maliyeti sıfıra indirilir — bu hem CPU hem de latency açısından doğru tasarımdır.

### 3.4. Biçim Özelleştirme

`POST /logs` isteğindeki `X-Role` başlığı, çıktı formatını belirler:

| Rol | Format | Content-Type |
|---|---|---|
| `sysadmin` | HTML tablo (kırmızı satır CRITICAL/ERROR için) | `text/html; charset=utf-8` |
| `cybersec` | CSV (başlık satırı dahil, formül korumalı) | `text/csv; charset=utf-8` |
| `webdev` | JSON dizi | `application/json` |
| *(yok/tanımsız)* | JSON (güvenli varsayılan) | `application/json` |

### 3.5. İstatistik Sayaçları

`GET /stats` uç noktası anlık sayaçları döndürür:

```json
{"total": 111000, "processed": 111000, "filtered": 0}
```

- `total`: Hatta giren toplam kayıt (malformed kayıtlar dahil değil)
- `processed`: Filtreden geçip işlenen kayıt
- `filtered`: INFO/WARNING olduğu için durdurulan kayıt

`POST /reset` uç noktası tüm sayaçları sıfırlar:

```json
{"status": "reset"}
```

Container yeniden başlatmadan sayaçları temizlemek gerektiğinde kullanılır (örn. sunum veya test öncesi temiz başlangıç).

---

## 4. Tasarım Kalıpları

### 4.1. Chain of Responsibility (Sorumluluk Zinciri)

**Nerede:** `middleware/pipeline/`  
**Ne zaman:** Middleware, logu Filter → Anonymize → Enrich sırasıyla işler.

#### Sınıf Hiyerarşisi

```
Handler (ABC)                      ← middleware/pipeline/handler.py
├── set_next(handler) → Handler    ← fluent zincirleme için self döndürür
├── _pass_to_next(log) → Optional  ← sonraki halka varsa ilet, yoksa logu geri ver
└── handle(log) [abstract]
          ▲
          │ miras
    ┌─────┴──────┬──────────────────┐
    │            │                  │
FilterHandler  AnonymizeHandler  EnrichHandler
handle():      handle():         handle():
  level in       message'ı         is_critical,
  DROPPED?       maskele           enriched_tags,
  → None         → next            processed_at
  değilse                          ekle → next
  → next
```

#### Zincir Kurulumu ve Akış

```
app.py                      pipeline/
  │                              │
  │  _filter.set_next(_anon)     │
  │         .set_next(_enrich)   │
  │                              │
  ▼                              ▼
_pipeline ──► FilterHandler ──► AnonymizeHandler ──► EnrichHandler ──► LogRecord
  (tek giriş)    │                                                        (çıkış)
                 │ INFO/WARNING
                 ▼
               None  ←── zincir burada kesilir, downstream çalışmaz
```

Her işlem adımı bağımsız bir "halka"dır. Her halka logu işler ve zincirde bir sonrakine geçirip geçirmeyeceğine kendisi karar verir. İstemci (`app.py`) yalnızca zincirin ilk halkasını (`_pipeline`) bilir; kaç halka olduğunu, sırasını ve içeriğini bilmez.

```python
# Zincir modül düzeyinde tek sefer kurulur
_filter = FilterHandler()
_anon = AnonymizeHandler()
_enrich = EnrichHandler()
_filter.set_next(_anon).set_next(_enrich)
_pipeline: Handler = _filter

# Her istek için tek çağrı
result = _pipeline.handle(record)   # None → filtrelendi, LogRecord → işlendi
```

**`set_next()` bağlanan handler'ı döndürür** → `a.set_next(b).set_next(c)` şeklinde akıcı (fluent) zincirleme mümkün.

**SOLID bağlantısı:**
- SRP: FilterHandler filtreler, AnonymizeHandler maskeler, EnrichHandler etiketler — her biri tek iş.
- OCP: Yeni adım = yeni dosya + `set_next` satırı; mevcut halkalar dokunulmaz.
- LSP: Tüm handler'lar `handle(log) -> Optional[LogRecord]` sözleşmesine uyar.
- DIP: `app.py`, soyut `Handler`'a bağlı, somut sınıflara değil.

### 4.2. Strategy (Strateji)

**Nerede:** `middleware/formatters/`  
**Ne zaman:** Çıktı formatı (`X-Role` başlığına göre) çalışma zamanında seçilir.

#### Sınıf Hiyerarşisi

```
FormatStrategy (ABC)               ← middleware/formatters/base.py
├── format(log) → str  [abstract]  ← tek log → format parçası
├── content_type() → str [abstract] ← HTTP Content-Type başlığı
└── assemble(fragments) → str      ← parçaları nihai gövdeye birleştirir
          ▲
          │ miras
    ┌─────┴───────┬──────────────────┐
    │             │                  │
HtmlFormatter  CsvFormatter    JsonFormatter
format():      format():        format():
  <tr> satırı   CSV satırı       JSON objesi
content_type:  content_type:    content_type:
  text/html     text/csv         application/json
assemble():    assemble():      assemble():
  HTML belge    başlık + satırlar  [...] dizi sarmalama
  çerçevesi     (formül korumalı)
```

#### Çalışma Zamanı Strateji Seçimi

```
HTTP İsteği
    │
    │  X-Role: sysadmin / cybersec / webdev / (yok)
    ▼
ROLE_FORMATTER_MAP.get(role, _default_formatter)
    │
    ├── "sysadmin"  ──►  HtmlFormatter  ──►  text/html
    ├── "cybersec"  ──►  CsvFormatter   ──►  text/csv
    ├── "webdev"    ──►  JsonFormatter  ──►  application/json
    └── (tanımsız)  ──►  JsonFormatter  ──►  application/json (güvenli varsayılan)
                              │
                              ▼
                    app.py yalnızca şunu bilir:
                    formatter.format(log)
                    formatter.assemble(fragments)
                    formatter.content_type()
```

Üç somut formatlayıcı (`HtmlFormatter`, `CsvFormatter`, `JsonFormatter`) ortak `FormatStrategy` sözleşmesini uygular. `app.py`, hangi formatlayıcının seçildiğini bilmez — yalnızca `format()`, `assemble()` ve `content_type()` çağırır.

```python
ROLE_FORMATTER_MAP: dict[str, FormatStrategy] = {
    "sysadmin": HtmlFormatter(),
    "cybersec": CsvFormatter(),
    "webdev": JsonFormatter(),
}
formatter = ROLE_FORMATTER_MAP.get(request.headers.get("X-Role", ""), _default_formatter)
body = formatter.assemble([formatter.format(log) for log in processed_logs])
return Response(body, content_type=formatter.content_type())
```

`assemble()` metodunun tasarımı: Her formatlayıcı tek log parçası üretir (`format()`), döngü sonunda parçaları nihai gövdeye toplar (`assemble()`). JSON dizi sarmalama, CSV başlık ekleme, HTML belge oluşturma — her format kendi `assemble()` mantığına sahip. Bu, `app.py`'yi format detaylarından tamamen soyutlar (DIP).

**SOLID bağlantısı:**
- SRP: Her formatlayıcı yalnızca kendi formatından sorumlu.
- OCP: Yeni format = yeni dosya + `ROLE_FORMATTER_MAP`'e bir satır; `app.py` değişmez.
- LSP: Üçü de `FormatStrategy` yerine geçebilir.
- ISP: Arayüz 2 soyut + 1 varsayılan somut metottan oluşur; şişmemiş.

---

## 5. SOLID Prensipleri — Proje Geneli

| Prensip | Uygulama |
|---|---|
| **SRP** | Her sınıf tek sorumluluk: üretim (Generator), gönderim (Sender), çalıştırma (Runner), filtreleme (FilterHandler), maskeleme (AnonymizeHandler), etiketleme (EnrichHandler), format (her Formatter ayrı). `_mask_*` metodları da kendi içinde ayrı. |
| **OCP** | Yeni handler = yeni dosya. Yeni formatter = yeni dosya. Yeni hassas veri türü = yeni `_mask_*` + yeni `re.compile` sabiti. Mevcut kod dokunulmaz. |
| **LSP** | Tüm `Handler` alt sınıfları `handle(log) -> Optional[LogRecord]` sözleşmesine uyar. Tüm `FormatStrategy` alt sınıfları `format(log) -> str` + `content_type() -> str` sözleşmesine uyar. |
| **ISP** | `Handler`: `set_next + handle` (2 metot). `FormatStrategy`: `format + content_type` (zorunlu 2) + `assemble` (varsayılan 1). İnce, odaklı arayüzler. |
| **DIP** | `app.py`: `_pipeline: Handler` (somut handler değil). `app.py`: `ROLE_FORMATTER_MAP: dict[str, FormatStrategy]` (somut formatter değil). Üst seviye modül soyutlamalara bağlı. |

---

## 6. Performans Testi

### Test Tasarımı

`tests/perf_test.py`, middleware'in gerçek HTTP işleme kapasitesini ölçmek için tasarlandı:

- **Bağımsız:** Yalnızca stdlib (`urllib`, `json`, `time`, `random`) — ek bağımlılık yok.
- **Üretim timer dışında:** Log batch'leri `time.perf_counter()` başlamadan önce üretilir; yalnızca HTTP gönderim + middleware işleme süresi ölçülür.
- **Gerçek yük:** Her mesajda TCKN + e-posta → anonimleştirme maliyeti ölçüme dahil.
- **Tam pipeline:** CRITICAL/ERROR/DEBUG seviyeleri → filtreden geçer, anonimleştirme + zenginleştirme + formatlama tam çalışır.

### Sonuçlar (Gunicorn, tek worker)

| Yük | Süre | Throughput | Ort. Latency |
|---|---|---|---|
| 1.000 | 0,05s | **~20.886 log/s** | ~0,05 ms |
| 10.000 | 0,57s | **~17.557 log/s** | ~0,06 ms |
| 100.000 | 5,40s | **~18.525 log/s** | ~0,05 ms |

**Yorum:** Sistem ~17.500–20.900 log/s aralığında çalışır. Throughput, yük arttıkça düşmemekte — aksine hafifçe artmaktadır. Bu, hattın **lineer ölçeklendiğini** ve yük altında birikme yaşamadığını gösterir. Büyük batch'lerde bağlantı kurulum maliyetinin amortismana uğraması, gözlemlenen küçük throughput artışını açıklar.

`stats: total=111000, processed=111000, filtered=0` — test yalnızca filtreden geçen seviyeler ürettiğinden `filtered=0` beklenen ve doğru sonuçtur.

---

## 7. Sistem Çalıştırma

```bash
# Tüm sistem (data-gen + middleware)
docker-compose up --build

# Arka planda çalıştır
docker-compose up --build -d

# Sağlık kontrolü (Windows: localhost yerine 127.0.0.1 kullan)
curl.exe http://127.0.0.1:8000/health
# → {"status":"ok"}

# Anlık istatistikler
curl.exe http://127.0.0.1:8000/stats
# → {"total":N,"processed":N,"filtered":N}

# Sayaçları sıfırla (sunum/test öncesi)
curl.exe -X POST http://127.0.0.1:8000/reset
# → {"status":"reset"}

# Format test — HTML (sysadmin)
curl.exe -X POST http://127.0.0.1:8000/logs \
  -H "Content-Type: application/json" \
  -H "X-Role: sysadmin" \
  -d '[{"timestamp":"2026-01-01T00:00:00Z","level":"ERROR","sender_id":"SVC-1","transaction_no":"TX-1","message":"kart 4532015112830366 islendi"}]'

# Anonimleştirme testi (8 senaryo)
docker-compose up --build -d
python tests/test_anonymize.py

# Performans testi
docker-compose up --build -d middleware
python tests/perf_test.py
```

> **Windows notu:** `localhost` önce IPv6 (`::1`) üzerinden çözülebildiği için Docker port'una ulaşamaz. Her zaman `127.0.0.1` kullanın.
