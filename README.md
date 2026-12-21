# phd-track

Spor analitiği (futbol/basketbol/voleybol analitiği, spor veri bilimi) alanında
açılan doktora ilanlarını ve doktora çalışmasına bağlı iş ilanlarını (örn. "First
Stage Researcher" profilindeki araştırmacı pozisyonları) her gün otomatik tarar.

**Kapsam ülkeleri:** Hollanda, İspanya, Portekiz, İngiltere, Fransa, İtalya, Belçika,
İrlanda. Diğer ülkeler (İskandinavya, İsviçre dahil) kapsam dışı —
`scripts/common.py`'daki `ALLOWED_COUNTRIES` listesinde tutulur ve çok-ülkeli
kaynaklarda (euraxess) bu listeye göre filtrelenir. Tek-ülkeli kaynaklar
(jobs.ac.uk, TU Eindhoven, KU Leuven, AcademicTransfer) zaten kapsam ülkesine
özgü.

## Kaynaklar (8 aktif)

| Kaynak                                         | Script                         | Yöntem                                    |
| ---------------------------------------------- | ------------------------------ | ------------------------------------------ |
| euraxess.ec.europa.eu                          | `scrape_euraxess.py`         | düz HTTP (statik HTML), ülke filtresiyle |
| jobs.ac.uk (İngiltere — Exeter, Loughborough, Sheffield Hallam, Heriot-Watt, Cardiff Met, St Andrews, UCD Dublin dahil tüm ülke) | `scrape_jobsacuk.py` | düz HTTP (statik HTML) |
| jobs.tue.nl (Eindhoven, Hollanda)              | `scrape_tue.py`              | Playwright (JS SPA)                        |
| academictransfer.com (Hollanda, Tilburg dahil) | `scrape_academictransfer.py` | Playwright (JS SPA)                        |
| kuleuven.be/personeel/jobsite (Belçika)       | `scrape_kuleuven.py`         | Playwright (JS SPA)                        |
| dhm.euromov.eu (EuroMov, Montpellier, Fransa)  | `scrape_euromov.py`         | düz HTTP (statik HTML)                    |
| werkenbij.rug.nl (Groningen, Hollanda)         | `scrape_rug.py`              | düz HTTP (statik HTML)                    |
| ugent.be/en/work/scientific (Gent, Belçika)   | `scrape_ugent.py`            | düz HTTP (statik HTML), liste+detay sayfası |

euraxess, jobs.ac.uk, euromov, rug ve ugent ilan verisini doğrudan HTML'de
döndürüyor (düz `requests` yeterli). TU Eindhoven, KU Leuven ve
AcademicTransfer ilan listesini tarayıcı içinde JavaScript ile dolduruyor;
bunlar için `common.fetch_rendered_html` headless Chromium ile sayfayı açıp
render edilmiş HTML'i alıyor, sonra normal şekilde parse ediliyor.

Not: Exeter, Loughborough, Sheffield Hallam, Heriot-Watt ve Cardiff
Metropolitan üniversitelerinin ilanları doğrudan jobs.ac.uk'ta çıktığı
doğrulandı (her biri için `keywords=<üniversite adı>` araması gerçek sonuç
döndürdü) — bu yüzden ayrı bir scraper yazılmadı, jobs.ac.uk zaten kapsıyor.

## Nasıl çalışır

- Her kaynağın filtre mantığı: başlık/açıklamada spor terimi (`sport`,
  `football`, `basketball`, ...) **ve** PhD/doktora göstergesi (`phd`,
  `doctoral`, veya euraxess'te "First Stage Researcher (R1)" araştırmacı
  profili) birlikte geçmeli. Bazı kaynaklarda ayrıca analitik/veri terimi
  aranıyor (`scripts/common.py`'daki `SPORT_TERMS`, `PHD_TERMS`,
  `ANALYTICS_TERMS`, `contains_any_term`).
  - `contains_any_term` kelime-sınırlı eşleşme yapar — düz substring araması
    "transport" gibi kelimelerde "sport" yanlış eşleşmesi yaratıyordu, bu
    yüzden düzeltildi.
  - `is_allowed_country` ile sadece kapsam ülkelerindeki ilanlar geçer (şu an
    sadece euraxess'te kullanılıyor, çünkü o tek çok-ülkeli kaynak).
- `scripts/run_all.py` tüm kaynak scriptlerini sırayla çalıştırır, eski sonuç
  dosyalarını temizler. GitHub Actions ve manuel çalıştırma bunu kullanır.
- Her kaynağın daha önce gördüğü ilanlar `data/seen_<kaynak>.json` içinde
  tutulur, böylece her gün sadece yeni ilanlar raporlanır.
- Yeni ilanlar bulunduğu gün `results/YYYY-MM-DD.md` dosyasına (tüm kaynaklar
  aynı dosyaya) yazılır. Sadece son 7 günün dosyası tutulur, daha eskiler
  otomatik silinir.
- `.github/workflows/daily-scan.yml` bunu her gün 07:00 UTC'de otomatik
  çalıştırıp (Playwright + Chromium kurulumu dahil) sonuçları repoya commit'ler.

### Kurum keşfi (`ORGANISATIONS.md`)

Hangi okul/laboratuvarların kapsam ülkelerinde aktif olarak spor analitiği PhD
ilanı açtığını elle araştırmak yerine, her scraper gerçek bir eşleşme
bulduğunda o ilanın kurumunu `scripts/common.record_organisation` ile
`data/organisations.json`'a kaydediyor (kaynak, ülke, ilk/son görülme tarihi,
örnek ilan başlıkları dahil). `run_all.py` her çalıştırmanın sonunda
`write_organisations_report()` ile bunu ülkeye göre gruplanmış, okunabilir
`ORGANISATIONS.md` dosyasına yazıyor. Yani bu dosya elle tutulan bir liste
değil — zamanla kendiliğinden büyüyen, kanıta dayalı bir kayıt.

## Manuel çalıştırma

```bash
pip install -r requirements.txt
playwright install chromium   # Playwright tabanlı kaynaklar için gerekli
python scripts/run_all.py
```



Yukarıdakiler için pratik alternatif: [Google Alerts](https://www.google.com/alerts)
üzerinden "sports analytics phd", "football analytics phd", kurum adı + "PhD"
gibi terimlere abone olmak.

Bazı kaynakların (euraxess, kuleuven vb.) taraması gevşek olduğu için alakasız
sonuçlar (yanlış pozitif) raporlanabilir; bu bir ön-filtre, nihai karar insan
gözüyle verilir.

## Baktığımız ama scrape edemediğimiz siteler

Daha önce araştırmayla bulduğumuz okullardan bazıları için ilan sayfası
bulundu/incelendi ama otomatik taramaya uygun değil. Nedenleri:

| Kurum | Sayfa | Sorun |
|---|---|---|
| Queen's University Belfast (İngiltere) | `qub.ac.uk/about/Jobs/` | Düz `requests` ile 403 dönüyor; Cloudflare/bot koruması mı yoksa sade UA engeli mi netleşmedi, aşmaya çalışılmadı |
| Liverpool John Moores University (İngiltere) | `ljmu.ac.uk/.../find-a-phd` | Sayfa "Powered by FindAPhD" diyor — liste kendi sitesinde değil, findaphd.com'un gömülü widget'ı; o yüzden findaphd.com'u aşmadan bu kaynağı da scrape edemeyiz |
| Université Rennes 2 / DIGISPORT (Fransa) | `digisport.univ-rennes2.fr` | TLS sertifika hatası (sertifika `univ-rennes.fr` için verilmiş, farklı domain) — doğru URL'yi bulmadan erişilemiyor |
| INESC TEC (Porto, Portekiz) | `inesctec.pt/en/join-us/phd-students` | JS SPA, bot korumalı değil, Playwright ile render ediliyor; ama 137 sayfalık genel bir liste ve URL üzerinden anahtar kelimeyle filtrelenemiyor — her gün 137 sayfayı taramak pratik değil |
| ISMAI / Universidade da Maia (Portekiz) | `umaia.pt` | Statik sayfa ama doktora ilanı akışı yok, sadece personel kadro ilanları ve araştırma bursu duyuruları var |
| Universidad Rey Juan Carlos (İspanya) | `urjc.es` | Doktora programları sayfası var ama somut ilan listesi yok; araştırma personeli duyuruları ayrı, PDF bazlı |
| Universidade da Coruña (İspanya) | `udc.gal` | Doktora sayfasında ilan listesi bulunamadı |
| University of Liège (Belçika) | `uliege.be` / `recherche.uliege.be` | "Job offers" linkleri hep genel tanıtım sayfasına çıkıyor, gerçek bir ilan listesi/tablosu bulunamadı — muhtemelen ayrı bir e-recruitment sistemi var ama URL'si tespit edilemedi |

Bu sekizi için de pratik çözüm Google Alerts — yukarıdaki genel öneri burada
da geçerli. INESC TEC ve QUB ileride tekrar bakılabilir: INESC TEC'te gerçek
bir arama/filtre URL'si bulunursa, QUB'da 403'ün bot koruması mı basit bir
engel mi olduğu netleşirse otomatik scraper eklenebilir. Liège için doğru
ilan sayfası URL'si bulunursa kolayca scraper eklenebilir (Ghent'te benzer
yapı statik çıktı).

## Yeni kaynak ekleme

1. Hedef ülke `scripts/common.py`'daki `ALLOWED_COUNTRIES` kapsamında mı kontrol et.
2. Hedef sitenin arama/ilan sayfasını `requests` ile çek, HTML'de gerçek ilan
   verisi var mı kontrol et.
3. Yoksa (JS SPA ise) `common.fetch_rendered_html(url)` ile Playwright
   üzerinden render edilmiş HTML'i al, aynı şekilde kontrol et.
4. Çalışıyorsa `scripts/scrape_<kaynak>.py` oluştur, `scripts/common.py`'daki
   terim listelerini ve yardımcı fonksiyonları kullan.
5. `scripts/run_all.py`'deki `SCRIPTS` listesine ekle.
