# UCI Online Retail veri kümesi

## Kaynak ve lisans

Uygulama, Chen tarafından yayımlanan [UCI Online Retail](https://archive.ics.uci.edu/dataset/352/online+retail)
veri kümesini kullanır. Kalıcı başvuru: DOI `10.24432/C5BW33`. Lisans:
Creative Commons Attribution 4.0 International (CC BY 4.0). Yeniden paylaşım ve
uyarlamada kaynak atfı korunmalıdır:

> Chen, D. (2015). Online Retail [Dataset]. UCI Machine Learning Repository.
> https://doi.org/10.24432/C5BW33.

Veri, Birleşik Krallık merkezli çevrimiçi perakendecinin 1 Aralık 2010–9 Aralık 2011
arasındaki fatura kalemlerini içerir. Kaynakta 541.909 satır, ürün kodu, miktar,
fatura zamanı, GBP birim fiyatı, pseudonim CustomerID ve ülke bulunur. Bu bir
bankacılık veri kümesi, güncel ticari veri veya temsili tüketici örneklemi değildir.

## Ambar modeli

- `dim_customer`: kaynak CustomerID ve ülke. Kaynakta CustomerID yoksa yeni müşteri
  uydurulmaz.
- `dim_product`: kaynak StockCode ve ürün açıklaması.
- `dim_invoice`: kaynak fatura numarası/tarihi, varsa CustomerID, ülke ve iptal
  göstergesi. `C` ile başlayan faturalar iptal olarak işaretlenir.
- `fact_sales_line`: bir fatura-ürün satırı; miktar, birim fiyat ve miktar × fiyat
  tutarı GBP cinsindendir. Negatif miktar ve iade satırları korunur.
- `dataset_metadata`: DOI, lisans, atıf, kaynak dosya özeti ve içe aktarma bilgisi.

Ad, e-posta ve telefon alanları kaynakta yoktur. CustomerID pseudonim olsa da yeniden
tanımlama riski olabileceğinden erişim kontrollü tutulmalıdır. Kaynak dosya ve ambar
Git'e eklenmez.
