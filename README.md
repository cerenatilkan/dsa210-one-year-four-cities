# One year, four cities, one me

Bir yıl içinde dört farklı şehirde yaşadım: **Istanbul → Leoben → Stockholm → Manisa → Istanbul**.
Bu proje, bu durumu bir **natural experiment** olarak kullanıyor: kişi aynı (ben), değişen tek büyük
şey şehir. Soru şu: *Yaşadığım şehir günlük hareketimi (adım) ve harcama alışkanlıklarımı değiştiriyor mu?*

## Veri kaynakları

| Kaynak | Dönem | Ne içeriyor | Not |
|---|---|---|---|
| Garanti (TRY) | Oca–Kas 2026 | kart harcaması, FAST transferleri, banka etiketleri | Türkiye günleri + online abonelikler |
| TEB EUR hesabı | Şub–Ağu 2026 | Avusturya kart harcamaları, Helsinki/Tallinn | **merchant (dükkan) adı yok**, sadece tutar + saat |
| TEB TRY hesabı | May–Eyl 2026 | Budapeşte gezisi (TL hesaptan) | merchant adı kısaltılmış |
| Wise SEK / EUR / TRY | Tem–Eki 2026 | Stockholm kart harcamaları, kira | merchant adı + şehir var |
| Apple Health | Eki 2025–Kas 2026 | adım, yürüme mesafesi, kat | tek kaynak (iPhone), çift sayım yok |
| Open-Meteo archive | Eki 2025–Kas 2026 | günlük sıcaklık, yağış, güneşlenme, gün uzunluğu (4 ana şehir) | `data/raw/weather/`, şehir başına CSV |
| ECB reference rates | 2025–2026 | EUR/TRY, EUR/SEK, EUR/HUF … | 30 Eki 2026 sonrası son kur ileri taşındı |

## Klasör yapısı

```
data/raw/         orijinal export'lar (GitHub'a KONULMAZ, .gitignore)
data/interim/     ayrıştırılmış ama şehir/kur eklenmemiş tablo (.gitignore)
data/processed/   analiz tabloları (anonimleştirilmiş)
  transactions.csv  her satır bir işlem
  daily.csv         her satır bir gün: şehir + adım + harcama
src/
  extract_health.py     Apple Health XML -> saatlik adım/mesafe (UTC)
  parse_transactions.py banka/Wise dosyaları -> tek işlem tablosu
  timeline.py           hangi gün hangi şehirdeydim (kanıtıyla birlikte)
  build_dataset.py      kur çevrimi, kategori, şehir, günlük tablo
```

Çalıştırma sırası:
```
python src/extract_health.py "path/to/dışa aktarılan.xml"
python src/parse_transactions.py
python src/build_dataset.py
```

## Döviz kuru (FX) yöntemi

- **Kaynak:** Avrupa Merkez Bankası (ECB) *euro foreign exchange reference rates*, günlük.
  Dosya: `data/raw/fx/eurofxref-hist.csv` (ECB'nin resmi `eurofxref-hist` dosyası; açık
  `CurrencyConverter` Python paketinin içinde dağıtılan kopyadan alındı).
- **Hangi kur:** Her işlem, **kendi tarihindeki** ECB kuruyla çevrildi (o günün kuru, ortalama değil).
  ECB hafta sonu ve tatillerde kur yayınlamadığı için bu günlerde bir önceki iş gününün kuru kullanıldı.
  Dosyadaki son kur 30 Ekim 2026; 31 Ekim – 21 Kasım 2026 işlemleri bu son kurla çevrildi.
- **Formül:** ECB kurları "1 EUR = x birim" şeklinde. `amount_eur = amount / kur(para birimi, tarih)`,
  `amount_try = amount_eur × EUR/TRY(tarih)`. Her satırda kullanılan oran `fx_eur_per_unit` sütununda duruyor.
- **Dönem boyunca kur aralığı (Eki 2025 – Kas 2026):**
  EUR/TRY 48.32 → 56.49 · EUR/SEK 10.52 – 11.33 · EUR/CZK 24.08 – 24.56 · EUR/HUF 349.5 – 396.4
- **Neden EUR ana birim:** TRY bu dönemde EUR'ya karşı ~%17 değer kaybetti; TRY ile karşılaştırma
  enflasyonu "daha çok harcama" gibi gösterirdi.
- **Not:** Bu, bankanın uyguladığı kur değil, piyasa referans kurudur. Bankaların gerçek kuru (TEB döviz
  satışı, Wise dönüşümü, kambiyo vergisi) birkaç % farklı olabilir; ödenen ücretler ayrıca `fees_taxes`
  kategorisinde tutuluyor.

## Önemli kararlar (neden böyle yaptım)

- **Şehir ataması (`timeline.py`)**: Her günün şehri banka izlerinden çıkarıldı. Örneğin Garanti'deki
  *yurt dışı çıkış harcı* (15 Şub, 17 May, 2 Tem) Türkiye'den ayrıldığım günleri gösteriyor; Wise'daki
  Arlanda havalimanı harcaması (5 Eyl) Stockholm'den dönüşü. Her satırda `confidence` ve `evidence` var.
- **`base` vs `city`**: `base` o dönemin ana şehri (analizdeki "grup"), `city` o gün gerçekte nerede
  olduğum. Gezi (`trip`), Türkiye ziyareti (`home_visit`) ve yolculuk (`travel`) günleri ayrı işaretli;
  ana testlerde bunlar çıkarılabilir.
- **Saat dilimi**: Apple Health tüm saatleri export anındaki +03:00 ile yazıyor. Adımlar önce UTC'ye,
  sonra o gün bulunduğum şehrin yerel saatine çevrildi; böylece "gün" gerçekten yerel gün.
- **Para birimi**: Ana birim **EUR** (TRY bu yıl hızla değer kaybettiği için TRY ile karşılaştırma yanıltır).
  Her işlemde `amount_eur` ve `amount_try` var, ikisi de o günün ECB kuruyla.
- **`is_everyday`**: Günlük yaşam harcaması (yemek, market, ulaşım, alışveriş…). Kira, uçak bileti,
  abonelik, büyük tek seferlik ödemeler ve online alışverişler hariç; çünkü bunlar şehirle ilgili
  günlük davranışı değil, planlamayı yansıtıyor.
- **Gizlilik**: Kişilere yapılan transferlerde isimler `person (masked)` ile değiştirildi; IBAN ve
  hesap numaraları processed dosyalarda yok.

## Bilinen eksikler (limitations)

1. **Nakit harcamalar** genelde hiçbir veride yok.
2. **Prag gezisi** (13–15 Mart) babamın kartıyla/nakitle ödendi; bankada iz yok. Harcamalar telefon
   notlarımdan elle girildi (`data/raw/manual/prague_notes.csv`, CZK, `source = manual_notes`).
3. **Konaklama (kira/yurt) karşılaştırılamaz**: Leoben ve Stockholm yurt ücretlerinin çoğunu babam
   doğrudan ödedi. Wise'da sadece bir UNITY Kista ödemesi var (aylık ~7.000 SEK). Bu yüzden `housing`
   günlük harcama (`is_everyday`) analizine girmiyor.
4. **Manisa = aile evi**: Manisa günlerinde (ve Türkiye ziyaretlerinde) harcamaları çoğunlukla ailem
   yaptı. `daily.csv`'deki `spending_reliable = False` bu günleri işaretliyor; harcama testlerinde çıkarılır,
   adım testlerinde kalır.
5. Garanti'den Wise'a kartla yapılan büyük yüklemeler (Moka United üzerinden 74k / 30k / 20k / 5k TL)
   kendi hesabıma transfer sayıldı (`internal`); yoksa aynı para iki kez sayılırdı.
6. **TEB EUR export'unda merchant adı yok** → Leoben harcamalarının ~%96'sı kategorisiz.
   Bu yüzden kategori karşılaştırması (chi-square) Leoben için şimdilik yapılamıyor.
7. Türkiye'de bazı ödemeler QR/FAST ile maskelenmiş işletme adlarına gidiyor → `unknown_masked_merchant`.
8. Bolt (taksi/scooter) Tallinn merkezli bir şirket, faturada "Tallinn" yazıyor ama yolculuk Stockholm'de; bu satırlar `flag` ile işaretli.
9. Ekim–Aralık 2025 için banka verisi yok; bu dönem sadece adım için baseline.
10. Tutar grupları (`amount_bin`) kısmen ülkelerin **fiyat seviyesini** yansıtır (Stockholm pahalı):
    "daha büyük alışveriş" her zaman "daha çok tüketim" demek değil.
11. Saatler: Garanti/TEB saatleri Türkiye sunucu saati → şehrin yerel saatine çevrildi. Wise saatleri
    zaten yerel (5 Eylül Arlanda 11:00 + Sabiha Gökçen 17:18 TR saati ancak böyle tutuyor).
12. **İlk haftalar**: Stockholm'deki ilk hafta (3–9 Tem) bir arkadaşım ziyaretteydi ve iki kişilik
    harcadım, üstüne yurt alışverişi yaptım; Leoben'in ilk haftası (17–23 Şub) da yerleşme dönemi.
    Bu günler `spend_note` ile işaretli ve harcama testlerinde çıkarılıyor (`spending_reliable = False`).
13. **Geziler** (Graz, Viyana, Venedik, Barselona, Madrid, Bratislava, Salzburg, Münih, Maribor…)
    kendi listemden `timeline.py` → `TRIPS` içinde; `day_type = trip`. Ana şehir karşılaştırmasında
    sadece `day_type = base` günleri kullanılıyor, geziler ayrı bir grup olarak inceleniyor.
