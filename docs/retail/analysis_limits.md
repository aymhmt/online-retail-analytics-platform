# Analiz tanımları ve sınırlar

- **Net satış:** iptal olmayan faturaların `line_total_gbp` toplamı. Negatif satırlar
  net tutardan düşülür. Bu, muhasebeleştirilmiş gelir veya güncel finansal performans
  değildir.
- **İade ve iptal:** `C` ile başlayan iptal faturaları satış analizlerinden dışlanır.
  İptal olmayan faturadaki negatif satırlar ürün iadesi/geri ödeme etkisi olarak
  korunur ve ayrıca raporlanır.
- **Müşteri aktivitesi:** recency, son alışveriş tarihinden kaynaktaki son gözlem
  tarihine (`2011-12-09`) göre hesaplanır; bugünün tarihine göre hesaplanmaz. 90 günlük
  eşik yalnızca tarihsel inaktivite öncelik sinyalidir.
- **Churn:** kaynakta müşteri kapanış/terk etiketi yoktur. Aktivite skoru veya RFM
  kümesi churn olasılığı, terk edilmiş müşteri veya doğrulanmış churn sonucu değildir.
- **RFM segmentasyonu:** recency, iptal olmayan fatura sayısı ve net GBP satışına
  uygulanan keşifsel K-Means gruplamasıdır. Segment açıklamaları küme ortalamalarını
  özetler; nedensel veya iş kararı değildir. Sonuçlar ambar dosyası değişene kadar
  uygulama sürecinde önbelleğe alınır.
- **Satış sapmaları:** Isolation Forest tüm gözlem dönemine yayılan deterministik
  örnekten en fazla 25.000 satır üzerinde eğitilir. %2 eşiği yalnızca inceleme
  kuyruğunu sınırlar; model skoru olasılık, adaylar da sahtecilik ya da hata kararı değildir.
- **Tahmin:** aylık seri için baz modeller genişleyen pencere backtestinde MAE ile
  karşılaştırılır. Kaynağın son ayı tamamlanmadığından eğitimden çıkarılır. Sonuçlar
  2010–2011 dönemine aittir, ambar sürümü başına uygulama sürecinde önbelleğe alınır
  ve bugünkü pazar tahmini olarak kullanılamaz.
- **Kapsam:** kaynak müşteri ID'si olmayan satırlar satış/ürün analizinde kalır; müşteri
  davranış metriklerine zorla bağlanmaz.
