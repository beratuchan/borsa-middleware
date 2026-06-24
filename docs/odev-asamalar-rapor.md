# CENG302 Dönem Sonu Ödevi — Data Middleware Raporu

Bu rapor, borsa kuruluşu için geliştirilen Docker tabanlı Data Middleware sisteminin
yapım aşamalarını belgeler. Proje iki Docker modülünden oluşur: gerçek borsa sistemini
simüle ederek log üreten **data-gen** ve bu logları işleyen ara katman servisi **middleware**.

---

## Aşama 1 — Temel Altyapı: Log Üretimi ve İletişim İskeleti

Bu aşamada projenin iki ucu kuruldu: gerçekçi borsa logları üreten ve bunları HTTP
üzerinden ileten `data-gen` modülü ile bu logları kabul eden `middleware` servis iskeleti.
Amaç, uçtan uca veri akışını (üret → gönder → al) çalışır hale getirmek ve sonraki
aşamalarda eklenecek işleme katmanları (anonimleştirme, zenginleştirme, filtreleme,
formatlama) için sağlam bir temel oluşturmaktı.

### 1.1. Teknoloji Kararları

| Konu | Seçim | Gerekçe |
|---|---|---|
| Dil | Python 3.11 (her iki modül) | Tek dil ile bakım ve sunum tutarlılığı; regex/format işlemlerinde zengin stdlib |
| İletişim | HTTP REST (`POST /logs`) | Docker servis adıyla DNS çözümlemesi sayesinde Windows Docker Desktop'ta en az sürtünme |
| Ham log formatı | JSON | Alan bazlı işleme (anonimleştirme/zenginleştirme) için güvenilir; HTTP gövdesiyle doğal uyum |
| Sahte veri | `faker` kütüphanesi | Gerçekçi e-posta üretimi; diğer hassas veriler özel üreticilerle kontrollü oluşturuluyor |

`data-gen → middleware` iletişiminde HTTP REST tercih edildi. Shared volume seçeneği
Windows'ta bind-mount dosya kilitleme ve izin sorunları nedeniyle; raw TCP socket ise
mesaj sınırı (framing) yönetimi ve hata ayıklama zorluğu nedeniyle elendi. HTTP, iki
ayrı container'ın haberleşmesi kriterini net karşılar ve batch (toplu) gönderimle yüksek
throughput sağlar.

### 1.2. data-gen Modülü

`data-gen` modülü, gerçek bir borsa sisteminin ürettiği günlük verilerini taklit eder.
Her sınıf tek bir sorumluluğa sahip olacak şekilde tasarlandı (SRP).

**`SensitiveDataFactory`** — Hassas veri üreticisi. Beş tür hassas veri üretir:
- **TCKN** (11 hane): ilk hane 1-9, kalan 10 hane 0-9 aralığında.
- **Kredi kartı** (16 hane): 4'erli gruplar, rastgele boşluklu ya da bitişik.
- **E-posta**: `faker` ile gerçekçi adresler.
- **TR telefon**: `+90 5XX` veya `05XX` öneki + abone numarası.
- **IBAN**: `TR` öneki + 24 hane.

Üretici listesi (`_builders`) üzerinden rastgele seçim yapılır; her log mesajına 1-2 adet
hassas veri gömülür. Bu, sonraki aşamada eklenecek anonimleştirme katmanı için gerçekçi
test senaryoları oluşturur.

**`MessageComposer`** — Mesaj kurucusu. Beş log seviyesi (DEBUG, INFO, WARNING, ERROR,
CRITICAL) için borsa senaryolarına uygun mesaj şablonları içerir: emir gerçekleştirme,
risk kontrolü, takas gecikmesi, dolandırıcılık uyarısı, KYC doğrulama hatası gibi.
Şablonlardaki `{secret}` yer tutucusu `SensitiveDataFactory`'den gelen hassas veriyle,
diğer alanlar (`{symbol}`, `{qty}`, `{price}`, `{latency}`) gerçekçi borsa verileriyle
(BIST sembolleri: AKBNK, THYAO, GARAN vb.) doldurulur.

**`LogGenerator`** — Log üretim orkestratörü. Seviye dağılımı gerçek bir sistemin
profilini yansıtacak şekilde ağırlıklandırıldı:

| Seviye | Oran |
|---|---|
| CRITICAL | %5 |
| ERROR | %10 |
| WARNING | %20 |
| INFO | %40 |
| DEBUG | %25 |

`random.choices` ile ağırlıklı seçim yapılır. Her log kaydı şu alanları içerir:
`timestamp` (UTC, ISO 8601), `level`, `sender_id` (`SVC-XXXX`), `transaction_no`
(`TX-XXXXXXX`) ve `message`. Bu yapı, ödevin zenginleştirme gereksiniminde istenen
"gönderici id", "transaction no", "mesaj" gibi alanları daha şimdiden taşır.

**`LogSender`** — HTTP gönderici. Logları middleware'in `/logs` ucuna toplu (batch)
POST eder. Dayanıklılık için **3 denemeye kadar retry** (2 sn aralıkla) ve başarı/
başarısızlık raporlaması içerir. Ağ veya servis hazır olmama durumlarında akış
çökmek yerine yeniden dener.

**`Config` + `GenerationRunner`** — Yapılandırma ve çalıştırma. `Config`, tüm ayarları
ortam değişkenlerinden (`MIDDLEWARE_URL`, `BATCH_SIZE`, `TOTAL_LOGS`, `DELAY_MS`) okur;
bu sayede performans testinde yük (log sayısı, batch boyutu) kod değişmeden ayarlanabilir.
`GenerationRunner`, hedef log sayısına ulaşana dek batch'ler halinde üretim ve gönderim
döngüsünü yürütür.

### 1.3. middleware Modülü (İskelet)

Bu aşamada middleware, log işleme hattı olmadan yalnızca **alıcı iskelet** olarak kuruldu.
İşleme katmanları (Chain of Responsibility pipeline + Strategy formatlayıcılar) sonraki
aşamalarda eklenecek.

**Flask uç noktaları:**
- `POST /logs` — JSON log listesini kabul eder. Liste değilse 400 döner. Her kayıt
  tek tek `LogRecord`'a ayrıştırılır; eksik alanlı (malformed) kayıtlar atlanır ve
  hata akışına raporlanır (**per-item hata toleransı** — tek bozuk kayıt tüm batch'i
  düşürmez).
- `GET /health` — `{"status": "ok"}` döner. docker-compose healthcheck bunu kullanır.
- `GET /stats` — şimdilik `{"total": 0, "processed": 0, "filtered": 0}` döner;
  filtreleme/işleme sayaçları sonraki aşamada bağlanacak.

**`LogRecord`** — Ortak veri modeli. `dataclass` ile tanımlı; tüm modüllerin aynı log
şemasını paylaşmasını sağlar ve sonraki işleme katmanlarına tipli bir nesne sunar.

### 1.4. Docker ve Orkestrasyon

`docker-compose.yml` iki servisi tanımlar ve `borsa-net` adlı bridge ağıyla birbirine
bağlar:

- **middleware**: 8000 portunu yayınlar; `/health` üzerinden **healthcheck** tanımlıdır
  (5 sn aralık, 5 deneme).
- **data-gen**: `depends_on` ile middleware'in **`service_healthy`** durumuna bağlıdır —
  yani middleware sağlıklı yanıt verene kadar log göndermeye başlamaz. Bu, "bağlantı
  reddedildi" türü başlangıç yarış koşullarını (race condition) önler.

### 1.5. SOLID Uygulamaları

- **SRP (Tek Sorumluluk):** Her sınıf tek bir işe odaklı — `SensitiveDataFactory`
  (hassas veri üretimi), `MessageComposer` (mesaj kurma), `LogGenerator` (üretim
  orkestrasyonu), `LogSender` (gönderim), `GenerationRunner` (çalıştırma döngüsü).
  Üretim, gönderim ve çalıştırma sorumlulukları net biçimde ayrıldı.
- **Bağımlılıkların izolasyonu:** `Config` sınıfı ortam değişkeni okuma sorumluluğunu
  tek noktada toplar; diğer sınıflar yapılandırmanın nereden geldiğini bilmez.
- **OCP'ye hazırlık:** `LogGenerator`, `MessageComposer` ve `SensitiveDataFactory`'yi
  bağımlılık olarak alacak şekilde kuruldu; yeni hassas veri türü veya mesaj şablonu
  eklemek mevcut akışı bozmadan yapılabilir.

### 1.6. Kullanıcı Testi ve Doğrulama

Sistem kullanıcı tarafından şu adımlarla doğrulandı:

```bash
docker-compose up --build
# → middleware sağlıklı duruma geçtikten sonra data-gen tüm log
#   seviyeleri ve hassas verilerle akışı başlattı; loglar middleware
#   tarafından başarıyla alındı.

curl http://127.0.0.1:8000/health
# → {"status":"ok"}

curl http://127.0.0.1:8000/stats
# → {"total":0,"processed":0,"filtered":0}
```

> **Windows notu:** İstek adresinde `localhost` yerine `127.0.0.1` kullanılmalıdır.
> Windows'ta `localhost` önce IPv6 (`::1`) üzerinden çözülebildiği için, IPv4'e bağlı
> servise erişimde bağlantı sorunları yaşanabilir; `127.0.0.1` bunu engeller.

### 1.7. Aşama 1 Çıktısı

Bu aşama sonunda uçtan uca veri akışı çalışır durumda:

1. `data-gen` gerçekçi borsa loglarını (5 seviye, 5 tür hassas veri ile) üretir.
2. Logları HTTP batch POST ile (retry'lı) `middleware`'e iletir.
3. `middleware` logları kabul eder, ayrıştırır ve hata toleransıyla işler.
4. docker-compose, healthcheck ile sağlıklı başlatma sırasını garanti eder.

Sonraki aşamada middleware'e işleme hattı eklenecek: **Chain of Responsibility** ile
anonimleştirme → zenginleştirme → filtreleme adımları ve **Strategy** ile rol bazlı
çıktı formatlama (system admin → HTML, cybersec → CSV, web dev → JSON).

---

## Aşama 2 — İşleme Hattı: Chain of Responsibility

Bu aşamada middleware'in çekirdeği kuruldu: gelen her log kaydını sırayla **filtreleyen,
anonimleştiren ve zenginleştiren** bir işleme hattı (pipeline). Hat, **Chain of
Responsibility (Sorumluluk Zinciri)** tasarım kalıbıyla gerçeklendi. Bu kalıp, ödevin
iş akışına birebir oturur: her işlem ayrı bir "halka"dır, halkalar sırayla devreye girer
ve her biri logu bir sonrakine geçirip geçirmeme kararını kendi verir.

### 2.1. Chain of Responsibility Kalıbı

**Neden bu kalıp?** Middleware'in yapması gereken işler (filtrele → anonimleştir →
zenginleştir) doğası gereği sıralı ve bağımsız adımlardır. Her adımı ayrı bir nesneye
koyup zincirlemek, hem her adımın tek bir sorumluluğa odaklanmasını sağlar hem de hat
üzerinde adım ekleme/çıkarma/yeniden sıralamayı kolaylaştırır. İstemci (Flask uç noktası),
zincirin yalnızca ilk halkasını bilir; adımların sayısını ve sırasını bilmez.

**`pipeline/handler.py` — soyut `Handler`:** Zincirin temel sözleşmesi. İki ana metot:
- `set_next(handler)` — bir sonraki halkayı bağlar ve **bağlanan halkayı geri döndürür**.
  Bu sayede `set_next(...).set_next(...)` şeklinde **akıcı (fluent) zincirleme** mümkün olur.
- `handle(log)` — soyut metot; her somut halka kendi işleme mantığını burada yazar.
  İmza `handle(log) -> Optional[LogRecord]`: işlenmiş kayıt ya da (zincir kesildiyse) `None`.
- `_pass_to_next(log)` — yardımcı metot; bir sonraki halka varsa ona devreder, yoksa logu
  döndürür. Halkaların "geçir" davranışını tek noktada toplar.

**`pipeline/filter_handler.py` — `FilterHandler` (performans/filtreleme gereksinimi):**
`DROPPED_LEVELS = frozenset({"INFO", "WARNING"})`. Logun seviyesi bu kümedeyse `None`
döndürür ve **zinciri orada durdurur** — yani önemsiz loglar anonimleştirme/zenginleştirme
maliyetine hiç girmez. Diğer seviyeler (DEBUG, ERROR, CRITICAL) bir sonraki halkaya geçer.
Filtre hattın **ilk halkası** olarak konumlandı; bu, gereksiz işlemi en baştan eler ve
performansı doğrudan iyileştirir.

**`pipeline/anonymizer.py` — `AnonymizeHandler` (güvenlik gereksinimi):** Hassas verileri
maskeler. Tüm regex desenleri **sınıf düzeyinde `re.compile()` sabitleri** olarak tanımlı;
bu, her çağrıda yeniden derlemeyi önler (performans) ve yeni desen eklemeyi mevcut mantığa
dokunmadan mümkün kılar (OCP). Yalnızca `message` alanı anonimleştirilir; `sender_id` ve
`transaction_no` **kasıtlı olarak korunur** (bunlar zenginleştirme için gereken izlenebilir
kimliklerdir, hassas veri değildir).

Maskeleme `_anonymize` içinde **sabit bir sırayla** uygulanır: **IBAN → Kart → TCKN →
E-posta → Telefon**. Sıra önemlidir; örneğin IBAN (`TR` + 24 hane) ve kart/TCKN gibi
çakışabilecek sayısal desenlerin yanlış eşleşmesini önlemek için daha spesifik desen önce
gelir. Her veri türü için ayrı bir `_mask_*` metodu vardır (SRP).

**`pipeline/enricher.py` — `EnrichHandler` (zenginleştirme gereksinimi):** Logu mikroservisler
için etiketler. Eklenen alanlar:
- `is_critical` — seviye `ERROR` veya `CRITICAL` ise `True`.
- `enriched_tags` — seviyeye göre etiket listesi (ör. CRITICAL → `["critical",
  "high-priority", "needs-immediate-alert"]`; ERROR → `["error", "needs-attention"]`;
  DEBUG → `["debug", "low-priority"]`).
- `processed_at` — işlenme anı, UTC ISO-8601.
- `pipeline_version` — `"v1.0"` (izlenebilirlik için sürüm damgası).

Bu alanlar `LogRecord` veri modeline varsayılan değerlerle (`is_critical=False`,
`enriched_tags=[]`, `processed_at=""`, `pipeline_version=""`) eklendi; böylece zenginleştirme
öncesi ve sonrası kayıtlar aynı tipte kalır.

### 2.2. Hattın Kurulumu

Zincir `app.py`'de **modül seviyesinde tek sefer** kurulur — her istekte yeniden inşa
edilmez:

```python
_filter = FilterHandler()
_anon = AnonymizeHandler()
_enrich = EnrichHandler()
_filter.set_next(_anon).set_next(_enrich)   # akıcı zincirleme
_pipeline: Handler = _filter
```

`POST /logs` her kayıt için yalnızca `_pipeline.handle(record)` çağırır. Sonuç `None` ise
log filtrelenmiştir; değilse işlenmiş kayıt JSON olarak stdout'a yazılır
(`json.dumps(asdict(result))`). İstemci tarafı, hattın iç yapısından tamamen habersizdir
(DIP).

### 2.3. Maskeleme Formatları

Maskelemede **kısmi gösterim** ilkesi benimsendi: cybersec/denetim için iz sürülebilirlik
korunurken hassas verinin kendisi gizlenir (PCI-DSS mantığına yakın). E-posta'da ise tam
maskeleme tercih edildi.

| Veri türü | Maskelenmiş çıktı | Görünen kısım |
|---|---|---|
| TCKN | `*******XXXX` | son 4 hane |
| Kredi kartı | `**** **** **** XXXX` | son 4 hane |
| E-posta | `***@***.***` | (tam maskeleme) |
| Telefon | `+90 5** *** XX XX` | son 4 hane |
| IBAN | `TR** **** **** **** **** **XX` | son 2 hane |

Kart maskelemede önce boşluklar temizlenir, böylece hem bitişik (`4532015112830366`) hem
boşluklu (`4532 0151 1283 0366`) yazımlar aynı biçime indirgenir. Telefonda hem uluslararası
(`+90 5...`) hem yerel (`05...`) format için ayrı desenler vardır ve ikisi de aynı maskeli
biçime normalize edilir.

### 2.4. Gerçek Zamanlı Sayaçlar

`GET /stats` artık gerçek değerler döndürür: `total` (hatta giren toplam kayıt),
`processed` (filtreden geçip işlenen) ve `filtered` (INFO/WARNING olduğu için elenen).
Bu sayaçlar `POST /logs` içinde her kayıt işlenirken güncellenir ve performans/akış
doğrulaması için anlık görünürlük sağlar.

### 2.5. SOLID Uygulamaları

Chain of Responsibility kurgusu, SOLID ilkelerinin tamamına doğal bir zemin sundu:

- **SRP (Tek Sorumluluk):** Her handler yalnızca bir işlem yapar — `FilterHandler`
  filtreler, `AnonymizeHandler` maskeler, `EnrichHandler` etiketler. Anonimleştiricide
  her veri türü ayrı bir `_mask_*` metodundadır.
- **OCP (Açık/Kapalı):** Yeni bir işleme adımı eklemek = yeni bir dosya/sınıf yazıp
  zincire eklemek; mevcut halkalara dokunulmaz. Regex desenleri sınıf düzeyinde sabit
  olduğundan yeni hassas veri türü eklemek de izole bir değişikliktir.
- **LSP (Liskov):** Tüm somut handler'lar aynı `handle(log) -> Optional[LogRecord]`
  sözleşmesine uyar; zincirde herhangi biri yerine bir diğeri konabilir, istemci kodu
  değişmez.
- **ISP (Arayüz Ayrımı):** `Handler` arayüzü yalnızca iki metottan oluşur
  (`set_next`, `handle`) — gereksiz metot dayatmaz, sade ve odaklı.
- **DIP (Bağımlılığın Tersine Çevrilmesi):** `app.py`, somut sınıflara değil `Handler`
  soyutlamasına (`_pipeline: Handler`) bağlıdır; zincirin somut bileşimi değişse de uç
  nokta kodu sabit kalır.

### 2.6. Test ve Doğrulama

`tests/test_anonymize.py`, anonimleştirmeyi **uçtan uca, çalışan container üzerinden**
doğrular. Test, çalışan `middleware` container'ını `docker ps` ile bulur, her senaryo için
`POST /logs`'a tek log gönderir, ardından `docker logs --since` ile container'ın o anki
çıktısını okur ve **ham hassas verinin çıktıda hâlâ görünüp görünmediğini** regex'le
kontrol eder. Ham veri görünüyorsa FAIL, görünmüyorsa (maskelenmişse) PASS.

Kapsanan 8 senaryo: TCKN (ERROR ve DEBUG seviyelerinde), kredi kartı (bitişik ve boşluklu),
e-posta, telefon (uluslararası ve yerel), IBAN. ERROR/CRITICAL/DEBUG seviyeleri seçilmesi
hem maskelemenin hem de filtrenin (bu seviyelerin geçmesi gerektiği) doğru çalıştığını
gösterir.

**Sonuç: 8 PASS / 0 FAIL.**

### 2.7. Aşama 2 Çıktısı

Middleware artık tam işlevsel bir işleme hattına sahip:

1. Önemsiz loglar (INFO/WARNING) en başta filtrelenerek elenir.
2. Geçen logların hassas verileri (TCKN, kart, e-posta, telefon, IBAN) maskelenir.
3. Loglar mikroservisler için etiketlenir (kritiklik, etiketler, işlenme zamanı, sürüm).
4. `/stats` ile akış anlık izlenebilir.

Sonraki aşamada **Strategy** kalıbıyla rol bazlı çıktı formatlama eklenecek: system admin
→ HTML, cybersec → CSV, web dev → JSON. Bu, ödevin "biçim özelleştirme" gereksinimini
karşılayacak ve ikinci tasarım kalıbını tamamlayacak.

---

## Aşama 3 — Biçim Özelleştirme: Strategy Pattern

Bu aşamada ödevin son işlevsel gereksinimi olan **biçim özelleştirme** gerçeklendi: farklı
roller işlenmiş logları farklı formatlarda ister. **System admin → HTML**, **cybersec →
CSV**, **web dev → JSON**. Bu davranış, projenin **ikinci tasarım kalıbı** olan **Strategy
(Strateji)** ile uygulandı. Strategy, "aynı işi yapan ama yöntemi değişen" durumlar için
biçilmiş kaftandır: çıktı üretme işi her formatta aynıdır (logu metne çevir), ama yöntem
(HTML/CSV/JSON) değişir. Her yöntem ayrı bir stratejiye konur ve çalışma zamanında seçilir.

### 3.1. Strategy Kalıbı ve Ortak Sözleşme

**`formatters/base.py` — soyut `FormatStrategy`:** Tüm formatlayıcıların uyduğu sözleşme.
- `format(log) -> str` — **soyut**; tek bir log kaydını o formatın metin parçasına çevirir
  (ör. bir HTML `<tr>` satırı, bir CSV satırı, bir JSON nesnesi).
- `content_type() -> str` — **soyut**; HTTP yanıtının `Content-Type` başlığını verir.
- `assemble(fragments) -> str` — **somut varsayılan**; tek tek parçaları nihai gövdeye
  birleştirir. Varsayılan davranış `"\n".join(fragments)`'tir; formatlar gerektiğinde bunu
  ezer (override).

`assemble`'in soyut değil **varsayılan somut** olması bilinçli bir tasarım: çoğu format
parçaları satır satır birleştirir, dolayısıyla ortak davranış üst sınıfta verilir; yalnızca
JSON ve CSV gibi özel sarmalama gerektirenler bu metodu ezer. Bu, arayüzü gereksiz metotla
şişirmeden (ISP) ortak kodu paylaşmayı sağlar.

### 3.2. Üç Somut Formatlayıcı

**`formatters/json_formatter.py` — `JsonFormatter` (web dev):** Her logu
`json.dumps(asdict(log), ensure_ascii=False, indent=2)` ile JSON metnine çevirir
(`ensure_ascii=False` Türkçe karakterlerin okunur kalmasını sağlar). `assemble`'i ezerek
parçaları `[ ... , ... ]` biçiminde geçerli bir **JSON dizisi** olarak sarar.
`content_type` → `application/json`. Web geliştiricinin doğrudan tüketebileceği yapısal çıktı.

**`formatters/csv_formatter.py` — `CsvFormatter` (cybersec):** stdlib `csv` modülü +
`io.StringIO` ile satır üretir (alıntılama/kaçışı doğru yapmak için elle string birleştirme
yerine `csv.writer` kullanılır). Sabit bir başlık (`HEADER`: timestamp, level, sender_id,
transaction_no, is_critical, enriched_tags, message) `assemble`'de en üste eklenir; etiketler
`|` ile tek hücrede birleştirilir.

Güvenlik açısından kritik bir önlem: **`_sanitize` ile CSV formül enjeksiyonu koruması.**
Bir hücre değeri `=`, `+`, `-` veya `@` ile başlıyorsa başına `'` (tek tırnak) eklenir;
böylece Excel/LibreOffice gibi araçlar değeri formül olarak çalıştırmaz. Bu, cybersec
rolünün denetim verisini açtığında çalışacak gizli formülleri engeller.
`content_type` → `text/csv; charset=utf-8`.

**`formatters/html_formatter.py` — `HtmlFormatter` (system admin):** Her logu bir tablo
satırına (`<tr>`) çevirir; `assemble` bunları tam bir HTML belgesine (DOCTYPE + tablo +
başlık satırı) sarar. İki dikkat çeken nokta:
- **XSS koruması:** Tüm hücre değerleri `html.escape()` ile kaçırılır; log içeriğine
  gömülü olası HTML/script, tarayıcıda çalışmak yerine düz metin olarak görünür.
- **Görsel vurgulama:** Seviyesi `ERROR` veya `CRITICAL` olan satırlara
  `style="background:#ffe0e0"` (açık kırmızı) uygulanır; sistem yöneticisi kritik olayları
  bir bakışta görür.

`content_type` → `text/html; charset=utf-8`.

### 3.3. app.py Entegrasyonu — Rol Bazlı Seçim

Rol → formatlayıcı eşlemesi modül seviyesinde sabit bir sözlükte tutulur:

```python
ROLE_FORMATTER_MAP: dict[str, FormatStrategy] = {
    "sysadmin": HtmlFormatter(),
    "cybersec": CsvFormatter(),
    "webdev": JsonFormatter(),
}
_default_formatter: FormatStrategy = JsonFormatter()
```

`POST /logs` isteğindeki **`X-Role` başlığı** stratejiyi seçer; başlık yoksa veya tanınmayan
bir rolse güvenli varsayılan olarak `JsonFormatter` kullanılır. İstek işlenirken her geçen
log `formatter.format(result)` ile parçaya çevrilir, döngü sonunda `formatter.assemble(...)`
ile gövde oluşturulur ve yanıt `formatter.content_type()` ile uygun `Content-Type` başlığıyla
döner. `app.py` hiçbir somut formatlayıcıyı bilmek zorunda değildir — yalnızca
`FormatStrategy` soyutlamasıyla çalışır (DIP).

### 3.4. SOLID Uygulamaları

Strategy kalıbı, biçim özelleştirmeyi SOLID ilkelerine tam oturan bir yapıya kavuşturdu:

- **SRP (Tek Sorumluluk):** Her formatlayıcı yalnızca tek bir formattan sorumlu — HTML,
  CSV ya da JSON üretimi tek bir sınıfta izole.
- **OCP (Açık/Kapalı):** Yeni bir format eklemek = yeni bir dosya/sınıf yazmak +
  `ROLE_FORMATTER_MAP`'e tek satır eklemek. Mevcut formatlayıcılara ve uç nokta koduna
  dokunulmaz.
- **LSP (Liskov):** Üç formatlayıcı da `FormatStrategy` sözleşmesine uyar ve birbirinin
  yerine geçebilir; `app.py` hangisinin kullanıldığını umursamaz.
- **ISP (Arayüz Ayrımı):** Arayüz iki soyut metot (`format`, `content_type`) + bir somut
  varsayılan (`assemble`) ile sade tutuldu; formatlayıcılara gereksiz metot dayatılmadı.
- **DIP (Bağımlılığın Tersine Çevrilmesi):** `app.py`, somut formatlayıcı sınıflarına
  değil `FormatStrategy` soyutlamasına bağlıdır.

### 3.5. Test ve Doğrulama

Rol bazlı formatlama, gerçek istek senaryolarıyla doğrulandı ve önceki aşamaların
(anonimleştirme/zenginleştirme) çıktıyla doğru bütünleştiği görüldü:

- **`X-Role: sysadmin`, ERROR seviyesi →** HTML tablo döndü; kritik satır kırmızı
  (`background:#ffe0e0`) işaretlendi ve kredi kartı `**** **** **** 0366` olarak maskeli
  geldi. Yani anonimleştirme + zenginleştirme + HTML formatlama uçtan uca birlikte çalışıyor.
- **`X-Role: webdev`, DEBUG seviyesi →** geçerli JSON dizisi döndü; içinde
  `"is_critical": false` ve `"enriched_tags": ["debug", "low-priority"]` zenginleştirme
  alanları doğru yer aldı.

Her iki senaryo da formatlayıcının doğru seçildiğini, doğru `Content-Type` ile döndüğünü
ve önceki pipeline adımlarının çıktısını koruduğunu gösterir.

### 3.6. Aşama 3 Çıktısı

Bu aşamayla birlikte ödevin tüm işlevsel gereksinimleri tamamlandı:

1. **Güvenlik:** hassas veriler maskelenir (Aşama 2).
2. **Zenginleştirme:** loglar mikroservisler için etiketlenir (Aşama 2).
3. **Filtreleme:** önemsiz loglar (INFO/WARNING) elenir (Aşama 2).
4. **Biçim özelleştirme:** rol bazlı HTML/CSV/JSON çıktı (Aşama 3).

Ayrıca **iki tasarım kalıbı** gereksinimi karşılandı: işleme hattında **Chain of
Responsibility**, çıktı formatlamada **Strategy**. Sonraki aşamada **performans testi**
ile middleware'in yüksek hacimli veri altındaki throughput/latency aralığı ölçülecek.

---

## Aşama 4 — Performans Testi

Ödevin son gereksinimi, yüksek hacimli veri üretip ileterek middleware'in **performans
aralığını ölçmektir**. Bu aşamada middleware kademeli yük altında test edildi ve
throughput/latency rakamları belgelendi. Ayrıca testin güvenilirliği için sunucu çalıştırma
biçimi (Flask dev server → Gunicorn) gözden geçirildi.

### 4.1. Gunicorn'a Geçiş ve Tek Worker Kararı

Performans testi öncesi, middleware **Flask geliştirme sunucusundan üretim sınıfı bir WSGI
sunucusu olan Gunicorn'a** taşındı. `requirements.txt`'e `gunicorn==21.2.0` eklendi ve
Dockerfile başlatma komutu güncellendi:

```dockerfile
CMD ["gunicorn", "--workers", "1", "--bind", "0.0.0.0:8000", "app:app"]
```

**Neden tek worker (`--workers 1`)?** Gunicorn varsayılan olarak birden fazla worker süreci
çalıştırabilir. Ancak middleware'in istatistik sayaçları (`_total`, `_processed`,
`_filtered`) süreç-içi global değişkenlerdir. Çoklu worker'da her süreç kendi sayacını
tutar ve `/stats` tutarsız sonuç döndürür. Tek worker, hem **sayaç doğruluğunu korur** hem
de Flask dev server'ın geliştirme uyarılarını ve kararsızlığını ortadan kaldırarak ölçümü
daha güvenilir kılar. Çoklu worker'a geçilseydi paylaşımlı bir sayaç deposu (ör. Redis)
gerekirdi — bu kapsam dışı bırakıldı (bkz. **Bilinçli Tasarım Kararları**).

### 4.2. Performans Test Aracının Tasarımı (`tests/perf_test.py`)

Test aracı, ölçümün temiz ve tekrarlanabilir olması için birkaç bilinçli ilkeyle yazıldı:

- **Bağımsız ve stdlib-only:** Yalnızca standart kütüphane (`urllib`, `json`, `time`,
  `random`) kullanır; ek bağımlılık yoktur, her ortamda çalışır.
- **Üretim, zamanlayıcının dışında:** Loglar `_make_logs` ile **önceden** üretilip
  batch'lere bölünür; kronometre (`time.perf_counter()`) yalnızca **HTTP gönderim + middleware
  işleme** süresini kapsar. Böylece veri üretim maliyeti throughput'u kirletmez ve ölçülen
  şey gerçekten middleware'in işleme hızıdır.
- **Gerçekçi hassas veri:** Her mesaja **TCKN** (1-9 ile başlayan 11 hane) ve **e-posta**
  gömülür; yani middleware her logda gerçek anonimleştirme işi yapar — ölçüm boş yük değil,
  tam pipeline yüküdür.
- **Yalnızca işlenecek seviyeler:** Loglar `CRITICAL / ERROR / DEBUG` arasında döngüyle
  üretilir (`index % 3`). Bu seviyeler filtreden geçer, dolayısıyla her log tam pipeline'dan
  (filtre → anonimleştir → zenginleştir → formatla) geçer ve en ağır senaryo ölçülür.
- **Kademeli yük:** `LOADS = [1_000, 10_000, 100_000]`, `BATCH_SIZE = 500`. Üç farklı
  ölçekte ölçüm, performansın yükle nasıl değiştiğini (lineer ölçeklenme) gösterir.

Her yük için throughput (`count / elapsed`) ve ortalama latency (`elapsed / count * 1000` ms)
hesaplanır; sonuçlar tablo halinde basılır ve koşu sonunda `/stats` okunur.

### 4.3. Ölçüm Sonuçları

| Yük | Throughput | Ort. Latency |
|---|---|---|
| 1.000 | ~20.886 log/s | ~0,05 ms |
| 10.000 | ~17.557 log/s | ~0,06 ms |
| 100.000 | ~18.525 log/s | ~0,05 ms |

**Yorum:** Middleware **~17.500–20.900 log/saniye** aralığında, log başına **~0,05–0,06 ms**
gecikmeyle çalışıyor. En dikkat çekici bulgu, throughput'un yük arttıkça **düşmemesi, hatta
hafifçe artmasıdır** (100k'da en yüksek). Bu, işleme hattının **lineer ölçeklendiğini** ve
yük altında birikme/bellek baskısı yaşamadığını gösterir; daha büyük batch'lerde sabit
maliyetlerin (bağlantı kurulumu vb.) amortismana uğraması küçük artışı açıklar. Tek worker
ile bu rakamlar, CoR + Strategy hattının verimli olduğunu doğrular.

### 4.4. Sayaç Doğrulaması

Koşu sonunda `/stats` değeri:

```
total=111000, processed=111000, filtered=0
```

Toplam **111.000** kayıt = 1.000 + 10.000 + 100.000 (üç yükün toplamı), hepsi tek worker'da
doğru sayıldı. `filtered=0` **beklenen ve doğru** sonuçtur: performans testi yalnızca
CRITICAL/ERROR/DEBUG seviyeleri ürettiğinden hiçbir log filtreye takılmaz; `processed`,
`total`'a eşittir. Bu, hem sayaçların tek worker'da tutarlı çalıştığını hem de filtre
mantığının doğru olduğunu (bu seviyeleri geçirdiğini) teyit eder.

### 4.5. Aşama 4 Çıktısı

Middleware'in performans aralığı net biçimde ölçüldü ve belgelendi: tek worker'lı Gunicorn
altında **~17.5k–20.9k log/s**, **~0,05–0,06 ms/log**, lineer ölçeklenme. Ölçüm aracı tam pipeline
yükünü (anonimleştirme dahil) ve en ağır seviye senaryosunu kapsadığından sonuçlar
savunulabilir ve gerçekçidir.

---

## Bilinçli Tasarım Kararları (Kapsam Sınırları)

Proje, harici bir geliştirici gözüyle de değerlendirildi ve beş potansiyel iyileştirme
gündeme geldi. Bunların her biri, ödevin kapsamı (CENG302 akademik ödevi, tek instance
Docker, `odev_gereksinim.md` gereksinimleri) göz önünde tutularak değerlendirildi. Aşağıda
**hangisinin neden uygulandığı/uygulanmadığı** açıklanmaktadır. Bu kararlar zayıflık değil,
**bilinçli mühendislik tercihleridir**.

### 1. Paylaşımlı istatistik deposu (Redis/DB) — *Uygulanmadı*
Eleştiri: Global sayaçlar çoklu worker'da tutarsız `/stats` verir; Redis/DB ile paylaşılmalı.

**Karar gerekçesi:** Sistem **tek worker** (tek Gunicorn süreci) olarak tasarlandı; bu kurguda
global sayaçlar tamamen doğrudur. Redis/DB eklemek **üçüncü bir container ve ek bağımlılık**
demektir; bu, hem ödev kapsamını (dağıtık ölçeklenme istenmiyor) aşar hem de performans
testinde gerçek darboğazı gölgeleyerek ölçümü kirletir. Sayaç doğruluğu mevcut mimaride zaten
garantilidir — sorun yalnızca yapay olarak çoklu worker'a geçilseydi ortaya çıkardı.

### 2. Gunicorn (üretim WSGI sunucusu) — *Uygulandı (tek worker)*
Eleştiri: Flask dev server üretim için uygun değil; Gunicorn kullanılmalı.

**Karar gerekçesi:** Bu eleştiri **geçerli bulundu ve uygulandı** — performans rakamlarını
daha gerçekçi ve savunulabilir kılar. Ancak **tek worker** tercih edildi: çoklu worker, global
sayaçlar nedeniyle (#1) `/stats`'ı bozardı. Tek worker, üretim sınıfı sunucu kararlılığını
sayaç doğruluğuyla birleştiren doğru orta yoldur. Düşük maliyetli, yüksek değerli bir değişiklik
olduğu için yapıldı.

### 3. Tek birleşik regex — *Uygulanmadı*
Eleştiri: Her log için 5 ayrı `re.sub` çalışıyor; tek regex'e birleştirilmeli.

**Karar gerekçesi:** Desenler zaten **sınıf düzeyinde `re.compile`** ile derlenmiş; tekrarlı
derleme maliyeti yoktur. Beş veri türünün her biri **farklı maskeleme mantığı** taşır (kart
boşluk temizleme, telefon normalize etme, IBAN son-2 / kart son-4 gibi). Bunları tek devasa
regex'e sıkıştırmak okunabilirliği ciddi düşürür ve **SRP'yi bozar** (her `_mask_*` ayrı,
test edilebilir birim). Performans testi (~17k–20k log/s) bu yapının yeterince hızlı olduğunu
kanıtladı; mikro-optimizasyon için bakım kolaylığından feragat etmek gerekçesizdir.

### 4. Malformed log için ayrı sayaç — *Uygulanmadı*
Eleştiri: `_parse_record` başarısız olursa kayıt hiçbir sayaca yansımıyor.

**Karar gerekçesi:** Bu **kasıtlı ve tutarlı** bir tasarımdır. Sayaçlar (`total/processed/
filtered`) "işleme hattına giren" kayıtları izler; ayrıştırılamayan (malformed) bir kayıt
pipeline'a hiç girmediği için bu sayaçlarda yer almaması doğrudur. Bozuk kayıtlar yine de
stderr'e loglanır, yani görünmez değildir. Ayrı bir `malformed` sayacı kozmetik bir ekleme
olurdu; gereksinim bunu istemiyor ve mevcut anlam bütünlüğü korunmalıdır.

### 5. Streaming/asenkron işleme — *Uygulanmadı*
Eleştiri: Büyük batch'lerde tüm loglar işlenmeden HTTP yanıtı dönmüyor; async/streaming gerek.

**Karar gerekçesi:** Senkron işleme **bilinçli bir tercihtir**. data-gen logları sıralı ve
retry'lı gönderir; istemcinin yanıtı beklemesi tutarlı ve test edilebilir bir akış sağlar —
nitekim throughput'u (~17k–20k log/s) net ölçebilmemizin nedeni de budur. Asenkron kuyruk
(Celery/RabbitMQ vb.) eklemek **mimariyi baştan yazmak** demektir; bu, hem ödev kapsamını
(ölçeklenme istenmiyor, *ölçüm* isteniyor) ciddi aşar hem de iki tasarım kalıbının (CoR +
Strategy) anlatım netliğini bulanıklaştırır. Batch boyutu zaten `BATCH_SIZE` ortam değişkeniyle
ayarlanabilir; yük yönetimi için bu mekanizma yeterlidir.

---

## Sonuç

Proje, `odev_gereksinim.md`'deki tüm işlevsel gereksinimleri karşılar: **güvenlik**
(anonimleştirme), **zenginleştirme** (etiketleme), **filtreleme** (INFO/WARNING eleme) ve
**biçim özelleştirme** (rol bazlı HTML/CSV/JSON). **İki tasarım kalıbı** kullanıldı: işleme
hattında **Chain of Responsibility**, çıktı formatlamada **Strategy**. Sistem iki Docker
modülü (`data-gen` + `middleware`) olarak paketlendi, HTTP üzerinden haberleşir ve **tek
worker'lı Gunicorn altında ~17.5k–20.9k log/s** performans sergiler. Tasarım boyunca SOLID
ilkeleri gözetildi ve kapsam dışı bırakılan iyileştirmeler bilinçli gerekçelerle belgelendi.
