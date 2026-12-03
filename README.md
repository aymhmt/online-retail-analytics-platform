# RetailLens

UCI Online Retail verisinden perakende satış, ürün ve müşteri aktivitesi analitiği.

FastAPI ve SQLite tabanlı bir analitik demo. UCI Online Retail verisi üzerinden
perakende satışları, ürünleri, pseudonim müşteri aktivitelerini ve keşifsel ML
çıktılarını gösterir. Bankacılık, güncel ticari performans veya gerçek churn sistemi
değildir.

## Çalıştırma

Gereksinimler: Docker ve Docker Compose.

```bash
cp .env.example .env
docker compose build
docker compose run --rm retail-lens-api python -m scripts.import_online_retail_benchmark
docker compose up
```

Arayüz: `http://localhost:8000`. Sağlık kontrolü: `/health`; API belgeleri: `/docs`.
Demo giriş ekranı kullanmaz; Docker portu yalnızca yerel makineye bağlanır.
Resmî veri arşivi `data/public_datasets/`, yıldız şema ambarı
`data/processed/online_retail_benchmark.db` altında yerel tutulur. İçe aktarıcıyı
yeniden çalıştırmak ambarı kaynak arşivinden tekrar oluşturur.

Ana veri akışı tek kaynakla sınırlıdır: UCI arşivi doğrulanıp gerekli sekiz satış alanı
yıldız şemaya aktarılır; kişisel müşteri bilgisi veya ek bir API kaynağı alınmaz.
İsteğe bağlı AI/doküman araçları ambarı kurmak için gerekli değildir.

## Veri ve analiz sınırları

- Kaynak: UCI Online Retail, DOI `10.24432/C5BW33`, CC BY 4.0.
- Gözlem dönemi 2010-12-01–2011-12-09; müşteri numaraları pseudonimdir.
- Kaynakta ad, e-posta ve telefon yoktur; eksik müşteri kimlikleri üretilmez.
- İptal faturaları satış KPI'larından çıkar; negatif iade satırları net satıştan
  düşülür.
- Churn etiketi olmadığı için inaktivite yalnızca tarihsel recency sinyalidir.
- RFM ve Isolation Forest modelleri ilk kullanımda eğitilir; pahalı analiz sonuçları
  ambar dosyası değişene kadar süreç belleğinde yeniden kullanılır. Tahmin modeli
  genişleyen pencere backtestinde MAE ile seçilir.
- Tahmin ve sapma adayları eski veri dönemine özgü analitik çıktılardır.

Kaynak atfı, model tanımları ve sınırlamalar için
[perakende veri belgelerine](./docs/retail/) ve [teknik rehbere](./proje_veri_akisi_etl_modeller_ve_uygulama_rehberi.md)
bakın.

## Proje yapısı

- `api/`: FastAPI uçları, retail servisleri ve dashboard şablonları.
- `ml/retail/`: RFM kümeleri, tarihsel inaktivite, Isolation Forest sapma adayları ve
  aylık baz tahmin modelleri.
- `scripts/import_online_retail_benchmark.py`: UCI indirme, doğrulama ve yıldız şema
  aktarımı.
- `scripts/`: UCI içe aktarıcı, salt-okunur SQL analisti ve isteğe bağlı doküman araçları.
- `dashboard/web/`: tarayıcı arayüzü.
- `data/processed/platform_logs.db`: analitik ambarından ayrı operasyonel istek
  kayıtları.

Yerel veri arşivleri, SQLite dosyaları, vektör deposu ve sırlar Git'e eklenmemelidir.
`.gitignore` bu dosyaları dışarıda tutar.
