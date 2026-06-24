# Proje Notları — Bilinen Sorunlar ve Çözümler

## Windows'ta `localhost` Çalışmıyor, `127.0.0.1` Çalışıyor

**Sorun:**
```
curl http://localhost:8000/health
→ curl: (56) Recv failure: Connection was reset
```

**Çalışan:**
```
curl http://127.0.0.1:8000/health
→ {"status":"ok"}
```

**Sebebi:**
Windows 10/11'de `localhost` DNS çözümlemesi bazen IPv6 adresine (`::1`) yönlendirilir.
Docker Desktop ise portları varsayılan olarak IPv4 üzerinden (`0.0.0.0:8000`) bağlar.
`::1` → `0.0.0.0` uyuşmazlığı bağlantının sıfırlanmasına (Connection reset) yol açar.

**Kural:** Bu projede tüm `curl` komutlarında `localhost` yerine `127.0.0.1` kullan.

```cmd
curl http://127.0.0.1:8000/health
curl http://127.0.0.1:8000/stats
curl -X POST http://127.0.0.1:8000/logs ...
```

---

## Container İçinden Test

Dışarıdan erişim olmasa bile container içinden test edilebilir:
```cmd
docker exec borsa-middleware-middleware-1 python -c "import urllib.request; print(urllib.request.urlopen('http://localhost:8000/health').read())"
```

---

## Performans Testinde `filtered: 0` Neden Normal?

`python tests/perf_test.py` çalıştırıldığında `GET /stats` çıktısı `filtered: 0` gösterir.

**Sebebi:** `perf_test.py` kasıtlı olarak yalnızca **CRITICAL, ERROR, DEBUG** loglar üretir.
`FilterHandler` sadece **INFO ve WARNING** seviyelerini durdurur.
Bu 3 seviyenin hiçbiri filtreden düşmez → `filtered: 0` beklenen ve doğru davranıştır.

**Filtrelemeyi canlı görmek için:**
```cmd
docker-compose up --build
```
data-gen INFO ve WARNING da üretir, bu durumda stats'ta `filtered > 0` görünür.

**Not:** Perf testi maksimum middleware kapasitesini ölçmek için tüm logları filtreden geçirecek şekilde tasarlanmıştır — filtreden düşen loglar pipeline'a girmez ve ölçümü gizler.

---

## docker-compose — Yararlı Komutlar

```cmd
docker-compose up --build          # build edip başlat (ön plan)
docker-compose up --build -d       # arka planda çalıştır
docker-compose logs middleware      # middleware loglarını gör
docker-compose logs data-gen        # data-gen loglarını gör
docker-compose down                 # durdur ve container'ları kaldır
docker ps                           # çalışan container'ları listele
docker stats                        # CPU/RAM kullanımını izle (performans testi)
```
