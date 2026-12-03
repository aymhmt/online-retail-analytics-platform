# RetailLens: Veri Akışı, Modeller ve Uygulama Rehberi

Bu rehber, uygulamanın UCI Online Retail kaynağından dashboard ve analitik uçlarına
uzanan mevcut veri akışını açıklar. Veri 2010–2011 dönemi Birleşik Krallık e-ticaret
işlemleridir; banka müşteri/işlem verisi ya da güncel pazar ölçümü değildir.

## Mimari

```text
UCI Online Retail arşivi
        │
        ├─ indir / XLSX şemasını doğrula / normalize et
        │
        └─ geçici SQLite dosyası → foreign-key doğrulamalı yıldız şema
                                      │
                        ┌─────────────┴──────────────┐
                        │                            │
                 FastAPI analitiği              Retail ML servisleri
                        │                            │
                        └──────── Dashboard / AI analist

docs/retail/*.md → bölümleme → embedding → retail ChromaDB → RAG analisti
API istekleri → ayrı operasyonel SQLite günlük veritabanı
```

`api/services/warehouse.py` analitik ambarı salt-okunur açar. Platform istek günlükleri
`RETAIL_PLATFORM_DB_PATH` üzerinden ayrı tutulur. Uygulama, kaynak arşivi veya ambarı
otomatik olarak silmez.

## Kaynak, lisans ve gizlilik

Veri: [UCI Online Retail](https://archive.ics.uci.edu/dataset/352/online+retail),
DOI `10.24432/C5BW33`, CC BY 4.0.

Atıf: Chen, D. (2015). *Online Retail* [Dataset]. UCI Machine Learning Repository.
https://doi.org/10.24432/C5BW33.

Kaynakta 541.909 fatura kalemi, ürün kodu/açıklaması, miktar, fatura tarihi, GBP birim
fiyatı, ülke ve bazı satırlarda pseudonim CustomerID bulunur. Ad, e-posta veya telefon
sağlanmaz. CustomerID olmayan satırlara yapay kimlik verilmez. Pseudonim kimlikleri
yine de erişim kontrollü veri olarak ele alın.

## Veri ambarı ve ETL

İçe aktarıcı `scripts/import_online_retail_benchmark.py` resmî ZIP arşivini indirir,
XLSX üyesini doğrular, kaynak kolonlarını normalize eder ve net satır tutarını miktar
× birim fiyat olarak hesaplar. Tamamlanmış veritabanı aynı dizindeki geçici dosyaya
yazılır ve başarılı transaction sonrasında hedefe taşınır.

| Tablo | Anahtar ve amaç |
|---|---|
| `dim_customer` | Kaynak CustomerID ve ülke; kimliği olmayan kayıt dahil edilmez. |
| `dim_product` | Kaynak ürün/StockCode ve ilk kaynak açıklaması. |
| `dim_invoice` | Fatura numarası, varsa müşteri, tarih, ülke ve iptal göstergesi. |
| `fact_sales_line` | Fatura ve ürün ilişkisi; miktar, birim fiyatı ve GBP satır tutarı. |
| `dataset_metadata` | Kaynak URL, DOI, lisans, atıf, arşiv SHA-256 ve kapsam sayıları. |

İlişkiler: `fact_sales_line.invoice_no → dim_invoice.invoice_no`,
`fact_sales_line.product_id → dim_product.product_id`,
`dim_invoice.customer_id → dim_customer.customer_id`. Kaynakta `C` ile başlayan fatura
numaraları iptal olarak işaretlenir. İptal olmayan faturadaki negatif satırlar
korunarak iade etkisi taşır.

Varsayılan dosyalar:

- Arşiv: `data/public_datasets/online_retail.zip` (`RETAIL_ARCHIVE`)
- Ambar: `data/processed/online_retail_benchmark.db`
  (`RETAIL_WAREHOUSE_PATH`)
- Platform logları: `data/processed/platform_logs.db`
  (`RETAIL_PLATFORM_DB_PATH`)

Ortam değişkenleri `.env.example` içinde listelenir. Eski genel finans değişkenleri
retail ambarı için kullanılmaz. Docker ile ilk kurulum komutları [README](./README.md)
dosyasındadır.

## Analitik tanımları

- **Net satış:** İptal olmayan faturaların `line_total_gbp` toplamı. Negatif iadeler
  toplamdan düşülür; muhasebeleştirilmiş gelir anlamına gelmez.
- **Brüt satış:** İptal olmayan faturadaki pozitif satır tutarlarının toplamı.
- **İade:** İptal olmayan faturadaki negatif miktar/satır tutarı.
- **Sipariş:** İptal olmayan benzersiz fatura numarası.
- **Müşteri recency:** Son alışveriş ile veri setinin son gözlem tarihi `2011-12-09`
  arasındaki gün farkı. Bugünün tarihine göre ölçülmez.

## ML yöntemleri ve sınırlamalar

### İnaktivite

Son alışveriş tarihi ve minimum sipariş geçmişiyle tarihsel inaktivite önceliği üretilir.
90 gün eşiği bir operasyonel sinyaldir; kaynakta churn etiketi veya kapanma tarihi
olmadığından churn sınıflandırıcısı, terk olasılığı ya da gerçek müşteri kaybı sonucu
olarak yorumlanamaz.

### RFM segmentasyonu

Recency, iptal olmayan sipariş sayısı ve net GBP satışına log dönüşümü/ölçekleme
uygulanır. K-Means küme adedi silhouette puanıyla seçilir. Segmentler keşifsel
gruplardır; küme profilleri ortalama recency, sipariş ve net satış ile tanımlayıcı
etiketler alır. Ambar dosyası değişene kadar hesaplanan segment sonuçları süreç
belleğinde yeniden kullanılır; nedensel açıklama veya iş kararı değildir.

### Satış satırı sapmaları

Isolation Forest imzalı log dönüşümlü miktar, birim fiyatı ve satır tutarı özelliklerini
kullanır. Tüm gözlem dönemine yayılan deterministik örnekten iptal olmayan en fazla
25.000 satır kullanılır; sonuçlar ambar sürümü başına önbelleğe alınır. Adaylar
%2 inceleme eşiğiyle listelenir; skor olasılık, sonuç sahtecilik veya veri hatası
kararı değildir.

### Aylık tahmin

Net GBP satış, sipariş sayısı ve satılan adet için son tamamlanmış aya kadar aylık seri
kullanılır. Son ay kaynak gözlem tarihine göre tamamlanmamışsa eğitim dışı bırakılır.
Son 36 aya kadar veriyle `last_value`, üç aylık hareketli ortalama ve doğrusal trend
genişleyen pencere backtestinde karşılaştırılır; en düşük MAE model seçilir. Tahmin
aralığı verilmez. Veri dönemi 2010–2011 olduğundan sonuçlar güncel piyasa tahmini
değildir.

## Dashboard ve API

FastAPI `api/main.py` üzerinden `/`, `/sales`, `/customers`, `/products`, `/activity`,
`/segments`, `/anomalies`, `/forecast`, `/data-quality`, `/lineage`, `/catalog`,
`/data-sources`, `/data-warehouse`, `/system-health`, `/logs` ve `/analyst` sayfalarını
sunar. JSON uçlarının OpenAPI tanımı `/docs` altındadır. Başlıca analitik grupları:

- `/api/analytics/*`: KPI, aylık satış, ürün/ülke özeti ve faturalar.
- `/api/customers`, `/api/products`: sayfalı arama ve profil.
- `/api/ml/*`: tarihsel aktivite, RFM, sapma adayları ve tahmin.
- `/api/data-quality`, `/api/catalog`, `/api/lineage`, `/api/data-sources`,
  `/api/data-warehouse`: retail veri yönetişimi.
- `/api/ai/chat`: kural tabanlı intent yönlendirme; gerektiğinde salt-okunur SQL veya
  yalnızca `docs/retail/` içeriğine dayalı RAG.

SQL analisti yalnızca tek bir `SELECT`/`WITH` sorgusuna izin verir, SQLite veritabanını
salt-okunur açar, sorgu süresini ve sonuç satırı sayısını sınırlar.

## Doküman RAG

İndeksleyici varsayılan olarak `docs/retail/` Markdown belgelerini okur. Vektör dizini
`rag/retail_vectorstore/`, koleksiyon `retaillens_docs` olur. İndeks oluşturmak için
proje ortamında `python -m scripts.ingest` çalıştırılır. Kaynak arşivi/ambar yerine
UCI veri tanımı ve analitik sınırlamalar belgeleri indekslenir; eski finans demo
politikaları bu RAG kapsamına dahil değildir. Gemini API anahtarı yalnızca AI uçları
kullanılacaksa yapılandırılır.
