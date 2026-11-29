# Vega Finans Projesi: Veri Akışı, ETL, Modeller ve Uygulama Rehberi

Bu belge, kayıtların kaynak sistemlerden web ekranlarına kadar izlediği yolu ve projede
kullanılan analitik/ML yöntemlerini kodun mevcut davranışına göre açıklar. Model
çıktıları karar veya finansal tavsiye değil, analist incelemesini destekleyen sinyallerdir.
Bu rehber proje kökünde tutulur. RAG indeksleyicisi varsayılan olarak yalnızca `docs/`
klasöründeki Markdown dosyalarını alır; bu teknik rehber RAG indeksine dahil değildir.

## 1. Mimarinin kısa özeti

```text
MySQL ─┐
       ├─> kaynak kolonlarını eşleştir ─> birleştir ─> temizle/doğrula/tekilleştir
REST ──┘                                                    │
                                                            ├─> SQLite veri ambarı
Gider CSV/Excel ─┐                                          │    (dim_* / fact_*)
Gider REST ──────┴─> gider kolonlarını eşleştir ─> temizle ─┘
                                                                  │
                                             ┌────────────────────┴──────────────┐
                                             │                                   │
                                       FastAPI servisleri                 ML servisleri
                                             │                                   │
                                             └──────── Dashboard / AI Analist ───┘

Markdown şirket dokümanları ─> bölümleme ─> embedding ─> ChromaDB ─> RAG Analisti
```

Başlıca çalışma alanları:

- `scripts/`: kaynak okuma, normalizasyon, veri temizleme, ETL, sentetik örnek veri,
  SQL analisti ve RAG doküman indeksleme.
- `api/`: FastAPI uygulaması, web sayfaları, endpoint'ler ve ambar servisleri.
- `ml/`: anomali, churn proxy, müşteri segmentasyonu ve aylık tahmin servisleri.
- `dashboard/web/`: tarayıcı arayüzü ve API çağrıları.
- `data/processed/veri_ambari.db`: varsayılan SQLite veri ambarı.
- `docs/`: RAG için kullanılan örnek şirket dokümanları. `scripts/ingest.py`
  varsayılan olarak buradaki Markdown dosyalarını indeksler.
- `proje_veri_akisi_etl_modeller_ve_uygulama_rehberi.md`: bu teknik rehber.
- `rag/vectorstore/`: kalıcı ChromaDB doküman vektör deposu.

## 2. Veriler nereden geliyor?

ETL tanımları `scripts/build_data_warehouse.py` ve `scripts/data_sources.py` içindedir.
Bağlantı bilgileri `.env`/ortam değişkenlerinden okunur; gerçek sırlar bu belgede
gösterilmez.

| Veri kümesi | Kaynak | Kaynak alanlarının standart hale getirilmesi |
|---|---|---|
| Müşteriler | MySQL `customers`; tanımlıysa `VEGA_API_CUSTOMERS_URL` | `customer_id`, `full_name`, `email`, `phone`, `city`, `segment`, `registration_date` |
| Hesaplar | MySQL `accounts`; tanımlıysa `VEGA_API_ACCOUNTS_URL` | `account_id`, `customer_id`, `account_type`, `balance`, `opened_date`, `status` |
| İşlemler | MySQL `transactions`; tanımlıysa `VEGA_API_TRANSACTIONS_URL` | `transaction_id`, `account_id`, `tx_date`, `amount`, `tx_type`, `channel`, `description` |
| Giderler | `VEGA_EXPENSE_CSV` ile seçilen CSV ve yapılandırılmışsa `VEGA_API_EXPENSES_URL` | Tarih, departman, kategori, tutar, açıklama, onaylayan ve kaynak doğrulama bayrakları |

Gider ETL girdisi `VEGA_EXPENSE_CSV` ile gösterilen CSV'dir; örnek kurulumda
`data/processed/expense_report_clean.csv` kullanılır. Ham Excel temizleyici önceki
demo kaynağına aitti ve çalıştırıldığında yalnızca eski kullanım uyarısı verir; yeni
sentetik kaynak üreticisi CSV'yi üretir. Gider REST URL'si yapılandırılırsa REST
kayıtları CSV kayıtlarıyla birleştirilir; yapılandırılmazsa CSV yeterlidir.

Kaynak değişkenleri:

- MySQL: `VEGA_MYSQL_USER`, `VEGA_MYSQL_PASSWORD`, `VEGA_MYSQL_HOST`,
  `VEGA_MYSQL_PORT`, `VEGA_MYSQL_DATABASE` (uygun `MYSQL_*` adları da desteklenir).
- REST: yukarıdaki kaynak URL'leri ve isteğe bağlı `VEGA_SOURCE_API_TOKEN`.
- Gider dosyası: `VEGA_EXPENSE_CSV`; varsayılan dosya
  `data/processed/expense_report_clean.csv`.
- API kaynak fixture'ı: `VEGA_SYNTHETIC_API_DATA`; varsayılan dosya
  `data/source_api/synthetic_sources.json`.
- Ambar: `VEGA_WAREHOUSE_PATH`; varsayılan
  `data/processed/veri_ambari.db`.

REST yanıtı doğrudan bir JSON listesi olabileceği gibi `data`, `items`, `results` ya
da `records` içinde liste taşıyan bir nesne de olabilir. Diğer yanıt şekilleri hata
olarak ele alınır. CSV/Excel ve REST kolon adları, `data_sources.py` içindeki alias
eşleştirmeleriyle ortak adlara çevrilir.

### Sentetik veri kaynaklarının yeri

`api/routes/synthetic_sources.py`, demo REST kaynakları sunar. Ayrıca
`scripts/generate_synthetic_sources.py` sentetik kayıtları ambar yerine kaynak
katmanlarına yazar: müşteri kohortunun yarısı ve ona bağlı hesap/işlemler MySQL'e,
kalanı API'nin JSON tabanlı kaynağına; giderler CSV'ye gider. API'den sunulan kayıtlar
`data/source_api/synthetic_sources.json` dosyasında tutulur. Varsayılan üretim boyutu
2.000 müşteri, 2.500 hesap, 10.000 işlem ve 329 giderdir; seed varsayılanı
`20261007`'dir. Bu komut mevcut demo MySQL tablolarını ve gider CSV'sini değiştirmeden
önce `data/processed/source_backups/` altında yedekler; açık
`--replace-existing` seçeneği gereklidir. API müşteri kohortuyla ilişkili hesap ve
işlemleri aynı kaynakta tutar, böylece iki kaynakta da müşteri-hesap-işlem ilişkisi
bozulmaz. Önceki MySQL tabloları JSON.GZ; CSV, API fixture'ı, MySQL seed dump'ı ve
varsa ham gider çalışma kitabı ayrı kopyalar halinde saklanır.

Yeni kaynak kayıtlarını ambarla eşitlemek için kaynak API sunucusu çalışırken önce
`python -m scripts.generate_synthetic_sources --replace-existing`, ardından
`python -m scripts.build_data_warehouse --rebuild-clean` çalıştırılır. ETL, risk
inceleme geçmişini kaynak satırlarını filtrelemek için kullanmaz. Eski
`generate_synthetic_customers.py` ve
`generate_synthetic_financial_activity.py` araçları artık üretim yapmayan legacy
uyarı betikleridir. Yeni kaynak akışında sentetik veri üretimi için
`generate_synthetic_sources.py` kullanılmalıdır.

## 3. ETL adım adım

ETL'nin ana uygulaması `scripts/build_data_warehouse.py`; alan kontrolü ve
tekilleştirme `scripts/data_cleaning.py` içindedir.

1. **Yapılandırmayı yükle:** Proje `.env` dosyası yüklenir; MySQL, REST, gider dosyası
   ve ambar yolları belirlenir.
2. **Kaynak bağlantılarını kur:** MySQL parolası yoksa MySQL atlanır. Müşteri, hesap
   ve işlem tablolarının her biri için MySQL kaynağı veya ilgili REST URL'si
   sağlanmalıdır. MySQL etkinse beklenen MySQL tabloları da mevcut olmalıdır. İki
   kaynak da kullanılıyorsa MySQL kayıtları önce, REST kayıtları sonra birleştirilir.
3. **Müşteri, hesap ve işlem kaynaklarını oku:** Kaynak tablo adları `customers`,
   `accounts` ve `transactions`; her biri için beklenen anahtar alanı ayrıca kontrol
   edilir.
4. **Giderleri oku:** Yerel CSV/Excel ve yapılandırılmış gider REST kaynağı bir araya
   getirilir. Bu akışta yeni `gider_id` değerleri satır sırasına göre üretilir.
5. **Standartlaştır ve metinleri temizle:** Alan adları, boş değer işaretleri ve
   kategori adları normalize edilir. Örneğin `active`/`inactive` ve İngilizce hesap
   türleri Türkçe standart değerlere eşlenebilir.
6. **Değerleri dönüştür:** Tutarlar sayıya, tarihler ISO biçimine çevrilir. E-posta
   küçük harfe ve telefon yalnızca rakamlardan oluşan normalize edilmiş biçime
   getirilir. Zorunlu alanı eksik/bozuk satırlar reddedilir.
7. **Referans ilişkilerini doğrula:** Önce temiz müşteri ID'leri çıkarılır; hesaplardaki
   `customer_id` bunlara göre kontrol edilir. Sonra temiz hesap ID'leri çıkarılır;
   işlemlerdeki `account_id` bunlara göre kontrol edilir. Geçersiz/yetim referans
   içeren satırlar reddedilir.
8. **Tekrarlanan anahtarı tekilleştir:** Birleşik girdide aynı anahtar birden fazla
   kez varsa son gelen satır tutulur, önceki satır `duplicate_key_superseded` olarak
   reddedilmiş kayıt listesine eklenir. Kaynak sırası nedeniyle aynı kimlik için hem
   MySQL hem REST kaydı gelirse, normal akışta REST satırı son geldiği için kazanır.
9. **Eksikleri doldur:** Hesap türü/durumu, müşteri şehir/segmenti gibi belirli
    kategorik boşluklar `Belirtilmemiş` ile doldurulur. İsteğe bağlı, ayrıştırılamayan
    bazı alanlar reddetme sebebi değil; temizlenip boş bırakılabilir.
10. **Boyut ve olgu tablolarını hazırla:** Kaynak alanları ambar alanlarına çevrilir;
    gider departmanları için kararlı `departman_id` üretilir.
11. **SQLite'a yaz:** Önce geçici staging tabloları oluşturulur; sonra tek transaction
    içinde hedef tablolar güncellenir. Normal akışta `dim_musteri`, `dim_hesap` ve
    `fact_islem` tam kaynak görüntüsü olarak yenilenir. `dim_departman` ve `fact_gider`
    staging/upsert yoluyla yazılır. Analitik snapshot tabloları gerektiğinde
    temizlenir.
12. **ID'leri veritabanında da koru:** Müşteri, hesap ve işlem anahtarlarına benzersiz
    indeksler uygulanır. Aynı ID'nin iki farklı kaydı veritabanına giremez.
13. **Sonucu kaydet:** ETL çalışma kaydı (`etl_job_runs`) başlatılır ve başarılı/başarısız
    durumu, süre, okunan/işlenen/reddedilen satır adetleri ve ayrıntılar yazılır.
    Reddedilen satırlar için kimlik değerinin kendisi değil, hash ve hata kodları
    `etl_cleaning_rejections` tablosuna kaydedilir.

### ETL'yi çalıştırma

Proje kökünden:

```bash
python -m scripts.build_data_warehouse
```

Temiz tam yeniden kurulum öncesinde otomatik SQLite yedeği almak için:

```bash
python -m scripts.build_data_warehouse --rebuild-clean
```

Mevcut kayıtlardaki yinelenen anahtarları, ETL çalıştırmadan ve önce yedek alarak
gidermek için:

```bash
python -m scripts.build_data_warehouse --deduplicate-existing
```

`--deduplicate-existing` aynı anahtardaki satırlardan en büyük `rowid` değerine sahip
son kaydı tutar; müşteri, hesap ve işlem tablolarına benzersiz indeks koyar. Bu işlem
öncesinde yedek oluşturur ve model değerlendirme snapshot'larını geçersiz kılar.
`--rebuild-clean` ise tüm beş analitik tabloyu kaynaklardan baştan kurar; gerekli
kaynaklardan biri erişilemiyorsa işlem başarısız olur. Bu seçenekler, beklenen etkisi
anlaşılmadan canlı ambar üzerinde çalıştırılmamalıdır.

## 4. Veri ambarı: kayıtlar, anahtarlar ve ilişkiler

Ambar dosyası varsayılan olarak `data/processed/veri_ambari.db` konumundadır.
`api/services/warehouse.py` bağlantıyı salt-okunur açar; yalnızca yazma gerektiren
ETL/yönetim/snapshot akışları yazma bağlantısı kullanır.

| Tablo | Tür | Anahtar | Temel alanlar ve kullanım |
|---|---|---|---|
| `dim_musteri` | Boyut | `musteri_id` | Ad, e-posta, telefon, şehir, segment ve kayıt tarihi |
| `dim_hesap` | Boyut | `hesap_id` | `musteri_id`, hesap türü, bakiye, açılış tarihi ve durum |
| `dim_departman` | Boyut | `departman_id` | Gider raporlamasında kullanılan departman adı |
| `fact_islem` | Olgu | `islem_id` | `hesap_id`, tarih, tutar, tür, kanal ve açıklama |
| `fact_gider` | Olgu | `gider_id` | `departman_id`, tarih, kategori, tutar, açıklama, onaylayan ve geçerlilik bayrakları |

İlişkiler:

```text
dim_musteri (1) ─── (N) dim_hesap (1) ─── (N) fact_islem
dim_departman (1) ─── (N) fact_gider
```

İşlemden müşteriye ulaşmak için `fact_islem.hesap_id` önce `dim_hesap.hesap_id` ile,
ardından `dim_hesap.musteri_id` `dim_musteri.musteri_id` ile eşleştirilir.
Gider tablolarında analiz için tutar ve tarih geçerlilik bayrakları `1` olmalıdır.

Risk yönetimi `dim_musteri` ve `fact_islem` üzerine durum/not/inceleyen/tarih gibi
kolonlar ekleyebilir. Risk durumu inceleme geçmişi `risk_reviews` içinde tutulur.
Model sonuçları ayrı snapshot tablolarındadır:

- `transaction_anomaly_assessments`: işlem başına değerlendirme ve JSON sonucu.
- `churn_customer_assessments`, `churn_assessment_metadata`: müşteri puanları ve
  kohort/model özet bilgisi.

Tablo sayıları ve güncel kayıt durumu sabit bir dokümantasyon değeri değildir; kaynak
yükleme ve ETL yenilemeleriyle değişebilir. Güncel tablo
sayıları web panelindeki **Data Warehouse** ekranında ve `/api/data-warehouse`
endpoint'inde görüntülenir. Kaynakların ETL'ye giden yapılandırma durumu
`/api/data-sources` endpoint'inde bulunur.

## 5. Temizlik ve veri kalitesi

`api/services/data_quality.py`, ambarın beş analitik tablosunu denetler ve aşağıdakileri
raporlar:

- eksik değerler ve yinelenen anahtarlar;
- e-posta/telefon, tarih ve sayısal tutar biçimleri;
- müşteri-hesap, hesap-işlem ve departman-gider referansları;
- segment, hesap türü/durumu, işlem türü/kanal gibi tanınan değer kümeleri;
- hesap bakiyesi ve işlem tutarı için IQR (çeyrekler arası aralık) dışında kalan
  uç değerler.

Uç değer istatistiksel kalite sinyalidir; kendi başına hatalı kayıt veya dolandırıcılık
kanıtı değildir. ETL reddetme nedenleri `scripts/data_cleaning.py` içindeki kodlardır:
zorunlu alan/tarih/tutar sorunları, referans yetimleri, boş satır, kaynak doğrulama
bayrağı başarısızlığı ve tekrarlanan anahtarın eski kopyası.

## 6. API ve web ekranı veriyi nasıl alıyor?

FastAPI uygulaması `api/main.py` içinde başlatılır. Route modülleri `/api` altında
analytics, AI, ML, operasyon ve yönetim servislerini yayınlar. Web arayüzü HTML
şablonları `api/templates/`, sayfa davranışları `dashboard/web/app.js` içindedir.

| İşlev | Başlıca endpoint / servis | Örnek ekran |
|---|---|---|
| KPI ve iş grafikleri | `/api/analytics/*` | Genel bakış, Transactions, Expenses, Portfolio |
| Müşteri arama ve Customer 360 | `/api/customers`, `/api/customers/{id}/360` | Customers |
| Hesap arama | `/api/accounts` | Accounts |
| Anomali | `/api/ml/transactions/anomalies` | İşlem anomalileri |
| Segmentasyon | `/api/ml/segments` | Customer Segmentation (`/segments`) |
| Churn proxy | `/api/ml/churn` | Churn |
| Aylık öngörü | `/api/ml/forecast` | Forecast |
| Kalite, ETL çalışmaları ve istek logları | `/api/data-quality`, `/api/etl/runs`, `/api/logs` | Data Quality, ETL Jobs, Logs |
| AI Analist | `/api/ai/chat`, `/api/ai/sql`, `/api/ai/documents` | AI Analist |

API sayfalama ve limitleri route'larda doğrulanır. Uygulama JWT kimlik doğrulama
etkinleştirilmişse Bearer token ve role göre API erişimini kontrol eder; kapalı demo
modunda erişim farklıdır. Risk endpoint'leri müşteri ve işlem inceleme durumlarını
günceller; kayıt silme ve hesap kapatma API'leri sunulmaz.
JWT doğrulaması uygulama middleware'inde yapılır; token oluşturma ve çözümleme
`api/services/auth.py` içindedir.

## 7. Modeller ve neden bu yöntemler kullanılıyor?

Bu servisler dışarıdan eğitilmiş model dosyası yüklemez. Hesaplamalar API isteği
sırasında veya önceden hesaplanmış değerlendirme snapshot'larından yapılır:
segmentasyon ve tahmin istek başına hesaplanır; anomali ve churn sonuçları ambar
snapshot'larında saklanıp yenileme/eksik snapshot durumunda güncellenir. Çıktılar
analitik amaçlıdır; tek başına karar veya finansal tavsiye değildir.

### 7.1 İşlem anomalisi — Isolation Forest + kurallar

Kod: `ml/anomaly/service.py`; API: `/api/ml/transactions/anomalies`.

1. Sayısal işlem tutarları okunur ve hesap/müşteri alanlarıyla zenginleştirilir.
   Yinelenen işlem ID'leri değerlendirmeye bir kez alınır.
2. En az 20 kayıt olmalıdır. Isolation Forest yalnızca `tutar` kullanır; 200 ağaç,
   `contamination=0.05` ve sabit `random_state=42` ile kurulur. `contamination`,
   modelin yaklaşık %5 oranında sapma adayı işaretlemesini beklediği ayardır; tek
   başına nihai risk yüzdesi değildir.
3. Kurallar mutlak tutarın dağılımın %99 yüzdeliğine ulaşmasını, hesap-gün işlem
   sıklığının belirlenen eşiğe ulaşmasını ve saat bilgisinin mevcut olduğu gece
   aralığını değerlendirir. Günlük sıklık eşiği en az 5 veya gözlenen günlük
   sıklıkların %95 yüzdeliğidir. 00:00 saatli kayıtlar tarih alanında saat
   belirtilmemesinden kaynaklanabileceği için gece kuralını tetiklemez.
4. Sapma etiketi veya en az bir kuralı bulunan kayıt aday listesine girer. Puan
   formülü: `0,65 × normalize edilmiş model sapma puanı + 0,35 × kural yoğunluğu`.
   Kural yoğunluğu en fazla üç ayrı nedeni 0..1 aralığında ölçekler.
5. `>= 0,70` yüksek, `>= 0,40` orta, altı düşük risk olur. Web ekranı yalnızca yüksek
   riskli kayıtları gösterir; özet diğer adayları ayrıca sayabilir.
6. İlk değerlendirmeler snapshot olarak saklanır; sonraki taramalarda mevcut
   işlemlerin puanı değişmez. Yeni işlem ETL yüklemesi snapshot'ı temizler ve
   sonraki taramada tekrar hesaplama yapılmasını sağlar.

**Seçim gerekçesi:** Isolation Forest, etiketi olmayan işlem akışında çok boyutlu
dağılım varsayımına bağlı bir sınıflandırıcı yerine gözetimsiz sapma sinyali verir.
Bu uygulamada yalnız tutar özelliği vardır; bu nedenle saat/sıklık/tutar iş kuralları
ayrıca eklenmiştir. Modelin bu sınırlı girdisi, tek başına fraud modeli olduğu
anlamına gelmez.

### 7.2 Churn — lojistik regresyon üzerinde inaktivite proxy'si

Kod: `ml/churn/service.py`; API: `/api/ml/churn`.

1. Her müşteri için hesap sayısı, aktif hesap ve toplam bakiye toplanır. İşlemlerden
   en güncel tarih belirlenir.
2. En güncel tarihten 90 gün geriye gidilerek gözlem kesimi belirlenir. Bu kesimden
   önceki 180 gün, geçmiş özellik penceresidir. Kesimden en güncel tarihe kadar
   işlem olmaması `inactive_proxy` etiketi (1) oluşturur.
3. Özellikler: kesime kadarki toplam işlem geçmişi; son geçmiş penceresindeki işlem
   sayısı; o penceredeki mutlak tutarların brüt toplamı ve ortalaması; aktif hesap
   sayısı; mevcut toplam bakiye.
4. Veri kümesinde en az 20 müşteri ve iki sınıfta da en az iki kayıt varsa,
   `StandardScaler` ve `LogisticRegression(class_weight="balanced")` pipeline'ı
   eğitilir. Değerlendirme için sabit seed ile sınıflandırılmış %25 holdout ayrılır;
   accuracy, precision, recall, F1 ve ROC-AUC hesaplanır. Katsayılar özellik etkisi
   olarak raporlanır.
5. Sınıflar yetersizse model eğitilmez; proxy etiketleri olasılık yerine kullanılır
   ve model adı `rule_based_inactivity_proxy` olur. Bu, veri az olduğunda
   modelin daha iyi olduğu anlamına gelmez; yanıtın bu fallback'i açıkça belirtmesi
   gerekir.
6. Puan **%70'ten büyükse** yüksek risk, `%50` dahil ve üzeriyse orta, daha düşükse
   düşük risk sayılır. Tam `%70` yüksek değildir. Web tablosu yalnızca `>0,70`
   müşterileri listeler.
7. Puanlar ilk skorlamada ambar snapshot'ına yazılır. Diğer müşterilerin puanları
   tekrar eğitim yapılarak değiştirilmez. Ambar ETL yenilemesi snapshot'ı geçersiz
   kılar.

**Önemli sınırlama:** Etiket gerçek müşteri kaybı veya sözleşme kapanışı değil,
   yalnızca gözlem döneminde işlem yapılmaması proxy'sidir. Dolayısıyla ekranın adı
   churn olsa da gerçek churn etiketiyle doğrulanmış tahmin olarak yorumlanmamalıdır.
   Hesap sayısı ve bakiye gibi değişkenler mevcut anlık görüntüdür; geçmişe ait
   tarihsel snapshot oldukları garanti edilmez.

### 7.3 Müşteri segmentasyonu — K-Means

Kod: `ml/segmentation/service.py`; API: `/api/ml/segments`; web sayfası:
`/segments` (Customer Segmentation).

- Müşteri bazında işlem sayısı, mutlak tutarların toplamı, toplam bakiye ve aktif
  hesap sayısı oluşturulur.
- Büyük ölçek farklarını hafifletmek için özelliklere `log1p`, ardından
  `StandardScaler` uygulanır.
- K-Means, varsayılan 4 (izin verilen aralık 2..6) küme ve sabit seed ile çalışır;
  `n_init=10` farklı başlangıçlarla daha kararlı en iyi kümeyi arar.
- Algoritmanın verdiği küme numaraları iş etiketi değildir. Kod küme ortalamalarına
  bakarak “High Value”, “Active”, “At Risk” ve “Low Activity” adlarını verir. Bu adlar
  sezgisel özetlerdir; resmi müşteri sınıfları değildir.

**Seçim gerekçesi:** Önceden etiketlenmiş müşteri grubu olmadığı için gözetimsiz
segmentasyon kullanılır. K-Means sayısal davranış özelliklerinde anlaşılır merkezler
üretir; log dönüşümü bakiye/hacim gibi çarpık ölçeklerin etkisini sınırlar.
Küme adlandırma adımı iş sezgisine bağlı olduğu için sonuçlar yeni veride değişebilir.

### 7.4 Aylık tahmin — doğrusal regresyon veya hareketli ortalama

Kod: `ml/forecasting/service.py`; API: `/api/ml/forecast`.

- Üç metrik üretilebilir: mutlak işlem hacmi, pozitif işlem tutarı gelir proxy'si,
  geçerli gider toplamı.
- En az 6 aylık veri gerekir; en fazla son 36 ay kullanılır.
- Son 1..3 ay holdout test verisi olur. Doğrusal regresyon ile üç aylık hareketli
  ortalama MAE, RMSE ve MAPE metrikleriyle karşılaştırılır; **holdout MAE'si en düşük**
  aday gelecek tahmini için seçilir.
- Tahmin ufku 1..12 aydır. Negatif öngörü değerleri sıfıra indirilir.

**Seçim gerekçesi:** İki basit baz çizgiyi aynı dönem üzerinde ölçüp daha düşük
mutlak hatalı olanı seçmek, karmaşık ve açıklaması güç zaman serisi modelinden
kaçınır. Mevsimsellik, tatil ve kampanya etkisi ayrıca modellenmediğinden, uzun
ufuklarda tahmin belirsizliği yükselir. Pozitif işlem tutarı “gelir proxy'si”dir;
muhasebeleştirilmiş gelir değildir.

### 7.5 RAG ve doğal dil analisti

Bu bölüm tahmin modeli değil, doküman erişimi ve sorgu arayüzüdür.

- `scripts/ingest.py`, `docs/*.md` dosyalarını başlık/bölüm odaklı parçalara böler.
  Parça üst sınırı 1.500 karakter, örtüşme 150 karakterdir; çok kısa/parçası içeriksiz
  olanlar atlanır. Yeni veya güncellenmiş Markdown'ın aramada görünmesi için ingestion
  komutu ayrıca çalıştırılmalıdır. Proje kökünden `python scripts/ingest.py` komutu
  çalıştırılır ve mevcut Chroma koleksiyonu silinip yeniden oluşturulur.
- `BAAI/bge-m3` embedding modeli metinleri normalize edilmiş vektörlere dönüştürür;
  ChromaDB varsayılan olarak `rag/vectorstore/` altında `vega_finans_docs`
  koleksiyonunda kalıcı saklar. Yol ve koleksiyon `VEGA_VECTOR_DB_DIR` ve
  `VEGA_COLLECTION_NAME` ile değiştirilebilir.
- Soru da embedding'e çevrilir; en yakın 12 parça aranır ve uzaklığı 1,15'ten büyük
  sonuçlar elenir. Kalan doküman bağlamı Gemini'ye gönderilerek Türkçe cevap üretilir.
- SQL analisti doğal dilden tek bir SELECT üretir. `scripts/sql_agent.py`, salt-okunur
  SQLite bağlantısı, SQLite authorizer, SELECT/WITH doğrulaması, 200 satır tavanı ve
  5 saniye sorgu süresi uygular. Sorgu hata verirse bir kez düzeltme denenir.
- `/api/ai/chat` basit niyet kelimeleriyle müşteri, gider, segment, churn, anomali,
  tahmin, doküman veya SQL aracını seçer. `/api/ai/documents` doğrudan doküman
  retrieval akışıdır; `/api/ai/sql` doğrudan SQL analistidir.

Gemini anahtarı yapılandırılmışsa soru ile seçili sorgu/özet veya getirilen doküman
bağlamı harici Gemini servisine gönderilebilir. SQL analistinin model adı
`VEGA_GEMINI_MODEL` ile değiştirilebilir; RAG yanıt üreticisi
`scripts/generator.py` içindeki `MODEL` sabitini kullanır. Gerçek kullanımda bu durum
veri sınıflandırma ve kurumun dış servis politikasına göre değerlendirilmelidir.

## 8. Risk incelemesi ve değerlendirme snapshot'ları

Risk endpoint'leri müşteri ve işlem risk durumunu günceller; fiziksel kayıt silme
ve hesap kapatma dashboard/API işlevi sunulmaz. İnceleme geçmişi `risk_reviews`
tablosunda saklanır, ETL bu geçmişi kaynak satırlarını filtrelemek için kullanmaz.
Anomali/churn snapshot'ları puanların tekrar isteklerde değişmesini önler. Yeni ETL
verisiyle snapshot geçersizleşir ve sonraki analiz isteğinde yeni veri değerlendirilir.

## 9. İşletim ve doğrulama noktaları

1. **Kaynak durumu:** `/api/data-sources`, MySQL, gider dosyası ve REST URL'lerinin
   yapılandırılmış olup olmadığını gösterir; yapılandırılmış olması bağlantının
   başarılı olduğunu garanti etmez.
2. **ETL sonucu:** ETL Jobs sayfası veya `/api/etl/runs`; durum, süre, sayaçlar ve
   detaylar için `etl_job_runs`.
3. **Veri kalitesi:** Data Quality sayfası veya `/api/data-quality`; tablo bazında
   eksik, tekrar, format, referans ve uç değer bulguları.
4. **Ambar:** `/api/data-warehouse` ve `/health`; tablo sayımları, ambar erişimi ve
   sağlık kontrolü.
5. **Kayıt kaynağı:** Data Lineage ve Data Catalog ekranları; kaynak-dönüşüm-hedef
   açıklamaları ve tablo/kolon sözlüğü. Lineage kayıtları
   `api/services/governance.py` içinde tanımlı eşlemelerdir; satır başına çalışma
   zamanında üretilen bir lineage geçmişi değildir.
6. **Uygulama istekleri:** Logs sayfası; HTTP yanıtı, request ID ve servis süresi.
7. **Test:** Mevcut otomatik testler `tests/test_anomaly_service.py` ve
   `tests/test_synthetic_sources.py` dosyalarındadır; anomali servisi ile sentetik
   kaynak üretimi ve ilişkili ETL davranışlarını kapsar.

Kodda ETL'nin elle/komutla çalıştırma girişi vardır; belirli bir cron, zamanlayıcı
veya otomatik ETL sıklığı bu rehberde varsayılmamıştır. Çalışma ortamında harici
zamanlayıcı varsa tetikleme sıklığı ayrıca o ortamdan doğrulanmalıdır.

## 10. Önemli sınırlamalar ve dikkat edilecekler

- Veri, birleşik kaynaklardan ve sentetik örnek kaynaklardan gelebilir; her satırın
  gerçek üretim finansal kaydı olduğu varsayılmamalıdır.
- ID benzersizliği gerekli, fakat tek başına kaynakların aynı kişiyi/hesabı
  tanımladığını kanıtlamaz. Farklı sistemler aynı sayısal ID'yi kullanıyorsa, doğru
  birleştirme anahtarı kaynak kimliği/namespace veya kalıcı eşleme olmalıdır.
- Kaynak birleşiminde REST son sırada geldiği için eşit ID'de son satır kazanır.
  Bu, tercih edilen iş kuralı doğrulanmadıysa otomatik veri uzlaştırması yerine
  geçici önceliktir.
- `fact_gider.gider_id` gider birleştirme sırasından tekrar üretildiğinden, kaynaklar
  arası kalıcı gider kimliği değildir. Dış sistem/REST ile gider CSV sırası
  değişirse aynı teknik ID farklı gideri temsil edebilir; uzun vadede kaynak gider
  ID'si ve kaynak adı ile bileşik/kalıcı anahtar tercih edilmelidir.
- Müşteri churn etiketi gerçek churn değil; anomali etiketi fraud sonucu değil;
  segment isimleri K-Means merkezlerine verilen sezgisel adlar; tahminler basit
  aylık baz modellerdir.
- Kaynak sistemdeki kayıt değişiklikleri, ambarın tam kaynak görüntüsü olarak
  yenilendiği sonraki ETL çalışmasında yansır. Uygulama üzerinden kayıt silme veya
  geri alma uç noktası sunulmaz; yedekleme/geri yükleme prosedürü ayrıca uygulanmalıdır.

## 11. Kaynak kod haritası

| Konu | Kaynak dosyalar |
|---|---|
| ETL ana akışı ve SQLite staging/yazma | `scripts/build_data_warehouse.py` |
| Sentetik veriyi MySQL/API/CSV kaynaklarına bölme | `scripts/generate_synthetic_sources.py` |
| Kaynak API, dosya okuma ve alias'lar | `scripts/data_sources.py` |
| Alan normalizasyonu, zorunlu alanlar ve tekilleştirme | `scripts/data_cleaning.py` |
| SQLite bağlantısı ve tablo isimleri | `api/services/warehouse.py` |
| Veri kalite kontrolleri | `api/services/data_quality.py` |
| ETL çalışma geçmişi | `api/services/etl_monitoring.py` |
| Anomali puanı ve snapshot | `ml/anomaly/service.py` |
| Churn proxy modeli ve snapshot | `ml/churn/service.py` |
| Müşteri K-Means segmentasyonu | `ml/segmentation/service.py` |
| Aylık baz-model tahminleri | `ml/forecasting/service.py` |
| API route'ları ve sayfalar | `api/routes/`, `api/main.py`, `api/templates/` |
| Web ekranı ve davranışlar | `dashboard/web/app.js`, `dashboard/web/styles.css` |
| Doğal dil SQL güvenlik kontrolleri | `scripts/sql_agent.py` |
| RAG ingestion/retrieval/generation | `scripts/ingest.py`, `scripts/retriever.py`, `scripts/rag_utils.py`, `scripts/generator.py` |
| Anomali ve sentetik kaynak testleri | `tests/test_anomaly_service.py`, `tests/test_synthetic_sources.py` |
