# phd-track

Spor analitiği (futbol/basketbol/voleybol analitiği, spor veri bilimi) alanında
açılan doktora ilanlarını ve doktora çalışmasına bağlı iş ilanlarını (örn. "First
Stage Researcher" profilindeki araştırmacı pozisyonları) her gün otomatik tarar.

## Kaynaklar (8 aktif)

| Kaynak | Script | Yöntem |
|---|---|---|
| euraxess.ec.europa.eu | `scrape_euraxess.py` | düz HTTP (statik HTML) |
| jobs.ac.uk | `scrape_jobsacuk.py` | düz HTTP (statik HTML) |
| jyu.fi (Jyväskylä) | `scrape_jyu.py` | düz HTTP (statik HTML) |
| vacancies.aau.dk (Aalborg) | `scrape_aau.py` | Playwright (JS SPA) |
| jobs.tue.nl (Eindhoven) | `scrape_tue.py` | Playwright (JS SPA) |
| utu.fi (Turku) | `scrape_utu.py` | Playwright (JS SPA, JSON-LD parse) |
| kuleuven.be/personeel/jobsite | `scrape_kuleuven.py` | Playwright (JS SPA) |
| academictransfer.com (Tilburg dahil) | `scrape_academictransfer.py` | Playwright (JS SPA) |

İlk 3 kaynak ilan verisini doğrudan HTML'de döndürüyor. Son 5 kaynak ilan
listesini tarayıcı içinde JavaScript ile dolduruyor; bunlar için
`common.fetch_rendered_html` headless Chromium ile sayfayı açıp render edilmiş
HTML'i alıyor, sonra normal şekilde parse ediliyor.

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
- `scripts/run_all.py` tüm kaynak scriptlerini sırayla çalıştırır, eski sonuç
  dosyalarını temizler. GitHub Actions ve manuel çalıştırma bunu kullanır.
- Her kaynağın daha önce gördüğü ilanlar `data/seen_<kaynak>.json` içinde
  tutulur, böylece her gün sadece yeni ilanlar raporlanır.
- Yeni ilanlar bulunduğu gün `results/YYYY-MM-DD.md` dosyasına (tüm kaynaklar
  aynı dosyaya) yazılır. Sadece son 7 günün dosyası tutulur, daha eskiler
  otomatik silinir.
- `.github/workflows/daily-scan.yml` bunu her gün 07:00 UTC'de otomatik
  çalıştırıp (Playwright + Chromium kurulumu dahil) sonuçları repoya commit'ler.

## Manuel çalıştırma

```bash
pip install -r requirements.txt
playwright install chromium   # Playwright tabanlı kaynaklar için gerekli
python scripts/run_all.py
```

## Hâlâ eklenemeyen kaynaklar

**Bot korumalı (Playwright ile de muhtemelen engellenir):**
- findaphd.com, academicpositions.com, unibs.it, insep.fr

**Doğru URL bulunamadı (manuel araştırma + muhtemelen Playwright gerekir):**
- jobs.ethz.ch (ETH Zürich), uv.es (Valencia), cnr.it / KDDLab Pisa, St Andrews,
  Linköping (liu.se — Playwright ile JobPosting verisi bir DataTable'da,
  deneme yapıldı ama henüz scraper yazılmadı)

Bu kalanlar için pratik alternatif: [Google Alerts](https://www.google.com/alerts)
üzerinden "sports analytics phd", "football analytics phd", kurum adı + "PhD"
gibi terimlere abone olmak.

Bazı kaynakların (euraxess, jyu.fi, kuleuven vb.) taraması gevşek olduğu için
alakasız sonuçlar (yanlış pozitif) raporlanabilir; bu bir ön-filtre, nihai karar
insan gözüyle verilir.

## Yeni kaynak ekleme

1. Hedef sitenin arama/ilan sayfasını `requests` ile çek, HTML'de gerçek ilan
   verisi var mı kontrol et.
2. Yoksa (JS SPA ise) `common.fetch_rendered_html(url)` ile Playwright
   üzerinden render edilmiş HTML'i al, aynı şekilde kontrol et.
3. Çalışıyorsa `scripts/scrape_<kaynak>.py` oluştur, `scripts/common.py`'daki
   terim listelerini ve yardımcı fonksiyonları kullan.
4. `scripts/run_all.py`'deki `SCRIPTS` listesine ekle.
