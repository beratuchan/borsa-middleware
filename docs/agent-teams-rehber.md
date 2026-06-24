# Agent Teams Referans Rehberi

> Birden fazla Claude Code oturumunu takım olarak koordine et — paylaşımlı görev listesi, ajanlar arası mesajlaşma ve merkezi yönetimle.

**Kaynak:** https://code.claude.com/docs/en/agent-teams  
**Claude Code:** v2.1.32 veya üzeri gerekli (`claude --version` ile kontrol et)

---

## Aktifleştirme

Agent teams varsayılan olarak kapalıdır. `.claude/settings.local.json` dosyasına şunu ekle (bu projede zaten yapıldı):

```json
{
  "env": {
    "CLAUDE_CODE_EXPERIMENTAL_AGENT_TEAMS": "1"
  }
}
```

---

## Ne Zaman Kullanılır?

### Güçlü Kullanım Senaryoları
| Senaryo | Neden Uygun |
|---|---|
| Araştırma ve inceleme | Birden fazla ajan farklı açıları aynı anda araştırır |
| Yeni modül/özellik geliştirme | Her ajan ayrı bir parçaya sahip olur, çakışma olmaz |
| Rakip hipotezlerle hata ayıklama | Ajanlar paralel teoriler test eder, daha hızlı kök neden bulunur |
| Katmanlar arası koordinasyon | Frontend, backend ve testler farklı ajanlara atanır |

### Kullanma — Bunlarda Tek Oturum Daha İyi
- Sıralı görevler (birbirine bağımlı adımlar)
- Aynı dosyaya yapılacak düzenlemeler
- Çok sayıda bağımlılığı olan işler
- Basit, odaklı görevler

---

## Agent Teams vs Subagents

```
SUBAGENTS:          AGENT TEAMS:
                    
Ana Ajan            Takım Lideri
   |                    |
   ├── Subagent 1    ┌──┼──┐
   ├── Subagent 2    │  │  │
   └── Subagent 3   T1  T2  T3
   (sadece sonuç     │  │  │
    döner)           └──┴──┘
                   (birbirleriyle
                    konuşabilir)
```

| Özellik | Subagents | Agent Teams |
|---|---|---|
| Bağlam | Kendi context window'u, sonuç ana ajana döner | Kendi context window'u, tamamen bağımsız |
| İletişim | Sadece ana ajana rapor verir | Takım üyeleri doğrudan mesajlaşabilir |
| Koordinasyon | Ana ajan tüm işi yönetir | Paylaşımlı görev listesi, kendi kendine koordinasyon |
| En iyi olduğu yer | Sadece sonucun önemli olduğu odaklı görevler | Tartışma ve işbirliği gerektiren karmaşık işler |
| Token maliyeti | Düşük | Yüksek (her üye ayrı Claude instance'ı) |

**Kural:** Çalışanların birbirleriyle konuşması gerekmiyorsa subagents kullan. Birbirlerinin bulgularını paylaşmaları, sorgulamaları gerekiyorsa agent teams kullan.

---

## İlk Takımı Başlatma

Takım oluşturmak için Claude'a doğal dilde anlat:

```text
CLI geliştiricilerin kod tabanlarındaki TODO yorumlarını takip etmelerine
yardımcı olan bir araç tasarlıyorum. Farklı açılardan keşfetmek için
bir agent team oluştur: biri UX'e odaklanacak, biri teknik mimariye,
biri de şeytan avukatı rolü oynayacak.
```

Claude otomatik olarak:
1. Takımı ve paylaşımlı görev listesini oluşturur
2. Her rol için takım üyelerini başlatır
3. Çalışmayı koordine eder
4. Bitince takımı temizler

---

## Takım Kontrolü

### Görüntüleme Modları

| Mod | Nasıl Çalışır | Gereksinim |
|---|---|---|
| **in-process** (varsayılan) | Tüm üyeler ana terminalde, Shift+Down ile aralarında geçiş | Herhangi bir terminal |
| **split panes** | Her üye kendi bölmesinde, hepsinin çıktısı aynı anda görünür | tmux veya iTerm2 |

```json
// ~/.claude/settings.json
{
  "teammateMode": "in-process"
}
```

Tek seferlik override:
```bash
claude --teammate-mode in-process
```

### Takım Üyesi Sayısı ve Model Belirleme

```text
Bu modülleri paralel olarak yeniden düzenlemek için Sonnet kullanan
4 takım üyesiyle bir takım oluştur.
```

- Takım üyeleri varsayılan olarak liderin modelini miras almaz
- `/config` → **Default teammate model** ile değiştirilir

### Takım Üyeleriyle Doğrudan Konuşma

- **In-process mod:** `Shift+Down` ile takım üyeleri arasında geçiş, mesaj yaz, `Enter` ile görüntüle, `Escape` ile mevcut dönemi kes
- **Split pane mod:** İlgili bölmeye tıkla, doğrudan yaz

### Plan Onayı Zorunlu Kılma

Riskli görevler için:

```text
Kimlik doğrulama modülünü yeniden düzenlemek için bir mimar takım üyesi
başlat. Herhangi bir değişiklik yapmadan önce plan onayı gereksin.
```

Akış: Takım üyesi plan hazırlar → Lider onaylar/reddeder → Onaylanırsa uygular

### Görev Atama ve Sahiplenme

- **Lider atar:** Hangi görevin kime verileceğini söyle
- **Kendi sahiplenme:** Takım üyesi görevi bitince sonraki müsait görevi alır
- Eş zamanlı sahiplenme girişimlerinde dosya kilitleme ile yarış durumu önlenir

### Takımı Kapatma

```text
Araştırmacı takım üyesinden kapanmasını iste
```

```text
Takımı temizle
```

**Uyarı:** Temizliği her zaman lider yapmalı. Takım üyeleri temizlik yapmamalı — yanlış bağlam yüzünden kaynaklar tutarsız kalabilir.

---

## Kancalar (Hooks) ile Kalite Geçitleri

| Hook | Ne Zaman Çalışır | Kullanım |
|---|---|---|
| `TeammateIdle` | Takım üyesi boşa düşmek üzereyken | Kod 2 ile çık → geri bildirim gönder, çalışmaya devam ettir |
| `TaskCreated` | Görev oluşturulurken | Kod 2 ile çık → oluşturmayı engelle ve geri bildirim gönder |
| `TaskCompleted` | Görev tamamlandı işaretlenirken | Kod 2 ile çık → tamamlamayı engelle ve geri bildirim gönder |

---

## Mimari

### Bileşenler

| Bileşen | Rol |
|---|---|
| **Takım Lideri** | Takımı oluşturan, üyeleri başlatan ve koordine eden ana Claude Code oturumu |
| **Takım Üyeleri** | Atanan görevler üzerinde çalışan ayrı Claude Code instance'ları |
| **Görev Listesi** | Takım üyelerinin sahiplenip tamamladığı paylaşımlı iş öğeleri listesi |
| **Posta Kutusu** | Ajanlar arası iletişim sistemi |

### Depolama Konumları

```
~/.claude/teams/{team-name}/config.json   ← Takım yapılandırması
~/.claude/tasks/{team-name}/              ← Görev listesi
```

**Önemli:** `config.json` dosyasını elle düzenleme — her durum güncellemesinde üzerine yazılır. Yeniden kullanılabilir roller için subagent tanımları kullan.

### İletişim Mekanizması

- **Otomatik mesaj iletimi:** Takım üyeleri mesaj gönderdiğinde lider otomatik alır, yoklama gerekmez
- **Boşta bildirimi:** Takım üyesi bitince lidere otomatik bildirim gönderir
- **Paylaşımlı görev listesi:** Tüm ajanlar görev durumunu görebilir ve müsait işi sahiplenebilir
- **Üye mesajlaşması:** İsme göre belirli bir üyeye mesaj gönder; herkese ulaşmak için her alıcıya ayrı mesaj

### Bağlamlar

Her takım üyesi şunları yükler:
- CLAUDE.md dosyaları
- MCP sunucuları
- Skills (beceriler)
- Liderden gelen başlatma istemi

**Yüklemez:** Liderin konuşma geçmişi

### İzinler

- Takım üyeleri liderin izin ayarlarıyla başlar
- Lider `--dangerously-skip-permissions` ile çalışıyorsa tüm üyeler de öyle çalışır
- Başlatma sonrası bireysel üye modları değiştirilebilir

---

## Pratik Örnekler

### Paralel Kod İncelemesi

```text
PR #142'yi incelemek için bir agent team oluştur. Üç inceleyici başlat:
- Biri güvenlik etkilerine odaklanacak
- Biri performans etkisini kontrol edecek
- Biri test kapsamını doğrulayacak
Her birinin bulgularını inceleyip raporlamasını sağla.
```

### Rakip Hipotezlerle Hata Araştırması

```text
Kullanıcılar uygulamanın bağlı kalmak yerine bir mesajdan sonra çıktığını bildiriyor.
Farklı hipotezleri araştırmak için 5 agent takım üyesi başlat. Birbirlerinin
teorilerini çürütmeye çalışarak konuşmalarını sağla — bilimsel bir tartışma gibi.
Ortaya çıkan mutabakat ile bulgular dokümanını güncelle.
```

---

## En İyi Uygulamalar

### 1. Takım Üyelerine Yeterli Bağlam Ver

```text
src/auth/ adresindeki kimlik doğrulama modülünü güvenlik açıkları için
incele. Token işleme, oturum yönetimi ve girdi doğrulamasına odaklan.
Uygulama, httpOnly çerezlerde saklanan JWT token'ları kullanıyor.
Sorunları önem derecesiyle birlikte raporla.
```

### 2. Takım Boyutunu Doğru Seç

- **Başlangıç noktası:** 3-5 takım üyesi (çoğu iş akışı için iyi denge)
- **Kural:** Her takım üyesi başına 5-6 görev
- **Sadece** iş paralel çalışmadan gerçekten fayda sağlıyorsa büyüt
- 3 odaklanmış üye, 5 dağınık üyeden çoğunlukla daha iyi performans gösterir

### 3. Görevleri Doğru Boyutlandır

- **Çok küçük:** Koordinasyon yükü faydayı geçer
- **Çok büyük:** Kontrol noktası olmadan çok uzun çalışır, boşa harcama riski artar
- **Tam uygun:** Net bir çıktı üreten bağımsız birimler (bir fonksiyon, test dosyası veya inceleme)

### 4. Takım Üyelerinin Bitmesini Bekle

```text
Devam etmeden önce takım üyelerinin görevlerini tamamlamasını bekle
```

### 5. Dosya Çakışmalarından Kaçın

Her takım üyesine farklı dosyalar ata — aynı dosyayı düzenleyen iki üye birbirinin üzerine yazar.

### 6. İzle ve Yönlendir

Takımı gözetimsiz çok uzun süre çalıştırma. Takım üyelerinin ilerlemesini kontrol et, işe yaramayan yaklaşımları yönlendir, bulgular geldikçe sentezle.

### 7. Araştırmayla Başla

Agent teams'e yeniysen, kod yazmayı gerektirmeyen görevlerle başla: PR incelemesi, kütüphane araştırması veya hata araştırması. Bu görevler, paralel uygulama koordinasyonunun zorluklarına girmeden paralel keşfin değerini gösterir.

---

## Sorun Giderme

| Sorun | Çözüm |
|---|---|
| Takım üyeleri görünmüyor | In-process modda `Shift+Down` ile geçiş yap; tmux kurulu mu kontrol et (`which tmux`) |
| Çok fazla izin istemi | Takım üyelerini başlatmadan önce [izin ayarlarında](https://code.claude.com/docs/en/permissions) yaygın işlemleri önceden onayla |
| Takım üyeleri hatayla durdu | `Shift+Down` ile çıktısını kontrol et, doğrudan ek talimat ver veya yerine yeni üye başlat |
| Lider iş bitmeden kapanıyor | "Devam et" de; görevleri bitirmeden önce delegasyon yerine kendisi yapmaya başlarsa liderden beklemesini iste |
| Orphan tmux oturumları | `tmux ls` ile listele, `tmux kill-session -t <oturum-adı>` ile kapat |

---

## Bilinen Kısıtlamalar

| Kısıtlama | Detay |
|---|---|
| Session resumption yok | `/resume` ve `/rewind` in-process takım üyelerini geri yüklemez; artık mevcut olmayan üyelere mesaj gönderilirse yeni üyeler başlat |
| Görev durumu gecikebilir | Üyeler bazen görevi tamamlandı işaretlemeyi başaramaz; takılı görünüyorsa manuel güncelle veya liderden dürtmesini iste |
| Kapanma yavaş olabilir | Üyeler mevcut isteği veya araç çağrısını bitirdikten sonra kapanır |
| Bir seferde bir takım | Lider yalnızca bir takım yönetebilir; yenisini oluşturmadan önce mevcut takımı temizle |
| İç içe takım yok | Takım üyeleri kendi takımlarını veya üyelerini başlatamaz; sadece lider yönetir |
| Lider sabittir | Takımı oluşturan oturum ömür boyu liderdir; takım üyesi lider yapılamaz |
| İzinler başlatmada belirlenir | Tüm üyeler liderin izin moduyla başlar; başlatma sonrası değiştirilebilir ama başlatma anında özelleştirilemez |
| Split panes kısıtlı | VS Code entegre terminali, Windows Terminal ve Ghostty'de split pane modu desteklenmez |

---

## Sonraki Adımlar

| Yaklaşım | Ne Zaman Kullan |
|---|---|
| [Subagents](https://code.claude.com/docs/en/sub-agents) | Ajanlar arası koordinasyon gerekmediğinde hafif delegasyon |
| [Git Worktrees](https://code.claude.com/docs/en/worktrees) | Otomatik takım koordinasyonu olmadan birden fazla oturumu kendin çalıştır |

---

*Bu rehber [resmi Claude Code dokümantasyonundan](https://code.claude.com/docs/en/agent-teams) Türkçeye çevrilmiştir.*
