# Vega Veri ve Analitik Platformu

FastAPI tabanlı bir demo veri platformu. Proje; veri ambarı/ETL betikleri, analitik API'leri, gösterge paneli, anomali-kayıp tahmini-segmentasyon servisleri ve dokümanlardan bilgi getirme (RAG) bileşenlerini bir araya getirir. İçerik ve mimari ayrıntıları `proje_veri_akisi_etl_modeller_ve_uygulama_rehberi.md` dosyasında bulunur.

## Hızlı başlangıç

Gereksinimler: Docker ve Docker Compose.

```bash
cp .env.example .env
docker compose up --build
```

Servis varsayılan olarak `http://localhost:8000` adresinde başlar. Sağlık kontrolü `http://localhost:8000/health`, API belgeleri ise `/docs` yolundadır. İlk çalıştırmada görüntü/ML bağımlılıkları ve model dosyaları nedeniyle imaj oluşturma uzun sürebilir.

## Önemli klasörler

- `api/`: FastAPI uygulaması, rota ve servisler
- `dashboard/`: tarayıcı arayüzü
- `ml/`: tahmin, anomali, segmentasyon ve churn bileşenleri
- `scripts/`: veri üretimi, temizleme, ambar ve RAG yardımcıları
- `docs/`: demo kurumsal prosedür ve rapor örnekleri
- `data/`, `rag/vectorstore/`: yerel/generasyon verileri ve vektör deposu

`.env`, `.env.auth`, sanal ortam, yerel veritabanı, ham veri ve vektör deposu Git'e eklenmemelidir. `.gitignore` bunları dışarıda tutar. Örnek finansal kayıtlar ve dokümanların içeriğini herkese açık paylaşmadan önce doğrulayın; gerçek müşteri/çalışan verisi kullanmayın. Bu bir demo/öğrenme projesidir; üretim finans sistemi olarak değerlendirilmemelidir.
