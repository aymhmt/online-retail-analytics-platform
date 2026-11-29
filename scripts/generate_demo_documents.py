
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DOCS_DIR = PROJECT_ROOT / "docs"
OLD_GENERATED_PATTERN = "synthetic_activity_report_*.md"

DOCUMENTS = (
    (
        "ethics_and_professional_conduct_rules.md", "POL-IK-001",
        "Etik ve Mesleki Davranış Kuralları", "Politika", "İnsan Kaynakları ve Uyum",
        "Çalışanların, yöneticilerin ve dış hizmet sağlayıcılarla temas eden ekiplerin iş ilişkilerinde uyması gereken dürüstlük, tarafsızlık ve gizlilik ilkelerini tanımlar.",
        "Tüm çalışanlar kuralları işe başlarken okur. Yöneticiler ekip içi uygulamadan, Uyum Birimi danışmanlık ve bildirimlerin değerlendirilmesinden sorumludur.",
        "Müşteri, tedarikçi veya iş ortağıyla ilişkide kişisel çıkar doğurabilecek durum gecikmeden yöneticiye ve Uyum Birimi'ne bildirilir. Hediye ve ağırlama teklifleri makul değer, iş amacı ve kayıt altına alınma koşullarıyla değerlendirilir.",
        "Eğitim katılımı, çıkar çatışması beyanları ve alınan kararlar kontrollü kayıtlarda saklanır. İhlal iddiaları tarafsız incelemeye alınır; misillemeye izin verilmez.",
    ),
    (
        "customer_acceptance_and_remote_onboarding_policy.md", "POL-MUS-002",
        "Müşteri Kabulü ve Uzaktan Müşteri Edindirme Politikası", "Politika", "Müşteri Operasyonları",
        "Yeni müşteri başvurularının tutarlı, izlenebilir ve risk temelli biçimde değerlendirilmesini düzenler.",
        "Müşteri temsilcisi başvuru bilgisini toplar; Operasyon kimlik ve belge kontrollerini yapar; Uyum gerekli durumlarda artırılmış inceleme uygular.",
        "Başvuru alınır, kimlik ve temsil yetkisi doğrulanır, eksik bilgi tamamlanır ve müşteri kabul kararı yetki matrisine göre kaydedilir. Uzaktan edinimde görüntü, doğrulama ve onay adımları işlem günlüğüyle ilişkilendirilir.",
        "Eksik veya çelişkili bilgiyle hesap etkinleştirilmez. İstisnalar gerekçe, karar sahibi ve tarih ile kaydedilir; erişim yalnızca görev için gerekli personelle sınırlandırılır.",
    ),
    (
        "know_your_customer_and_beneficial_owner_procedure.md", "PRC-UYM-003",
        "Müşterini Tanı ve Gerçek Faydalanıcı Tespit Prosedürü", "Prosedür", "Risk ve Uyum",
        "Bireysel ve tüzel kişi müşteriler için kimlik, temsil yetkisi ve gerçek faydalanıcı bilgilerinin toplanma ve doğrulanma adımlarını belirler.",
        "Müşteri Operasyonları belge bütünlüğünü kontrol eder. Uyum, karmaşık ortaklık yapıları ve yüksek risk göstergeleri için ikinci inceleme yapar.",
        "Tüzel kişi dosyasında ticaret sicili, imza yetkisi, ortaklık yapısı ve kontrol sahibi kişiler kaydedilir. Bilgi kaynağı, doğrulama tarihi ve belgenin geçerlilik durumu müşteri dosyasında tutulur.",
        "Belirsiz sahiplik yapısı çözümlenmeden ilişki başlatılmaz. Periyodik gözden geçirme tarihi atanır; değişiklik bildirimi geldiğinde kayıt güncellenir.",
    ),
    (
        "unusual_transaction_review_and_reporting_procedure.md", "PRC-UYM-004",
        "Olağandışı İşlem İnceleme ve Bildirim Prosedürü", "Prosedür", "Risk ve Uyum",
        "İşlem izleme uyarılarının incelenmesi, kararların gerekçelendirilmesi ve gerekli bildirimlerin yetkili kişilerce yürütülmesini düzenler.",
        "İlk incelemeyi vaka analisti yapar; karar ve dış bildirim yetkisi yalnızca mevzuatla yetkilendirilmiş Uyum görevlilerindedir.",
        "Uyarı vaka numarasıyla açılır, müşteri profili ve işlem geçmişi incelenir, ek bilgi gerekiyorsa kontrollü kanaldan toplanır. Analist bulguyu ve önerisini kaydeder; yetkili görevli kapatma veya bildirim kararını verir.",
        "Vaka erişimleri kayıt altındadır. Müşteriye gizlilik kuralını ihlal edecek bilgi verilmez. Bu prosedür tek başına şüpheli işlem kararı veya yasal bildirim anlamına gelmez.",
    ),
    (
        "information_security_policy.md", "POL-BG-005",
        "Bilgi Güvenliği Politikası", "Politika", "Bilgi Teknolojileri ve Güvenlik",
        "Kurumsal bilgi varlıklarının gizliliğini, bütünlüğünü ve erişilebilirliğini korumaya yönelik asgari kontrolleri belirler.",
        "Varlık sahipleri sınıflandırma ve erişim ihtiyacını belirler; BT teknik kontrolleri işletir; çalışanlar şüpheli olayları bildirir.",
        "Bilgiler açık, kurum içi, hassas veya kısıtlı olarak sınıflandırılır. Paylaşım kanalı sınıfa uygun seçilir; taşınabilir ortam ve harici paylaşım için onay aranır.",
        "Yıllık erişim gözden geçirmesi, güvenlik farkındalığı eğitimi, yedekleme doğrulaması ve olay kayıtları kontrol kanıtı olarak saklanır.",
    ),
    (
        "access_authorization_and_authentication_standard.md", "POL-BG-006",
        "Erişim Yetkilendirme ve Kimlik Doğrulama Standardı", "Standart", "Bilgi Teknolojileri",
        "Kurumsal uygulama ve verilere erişimin görev, onay ve asgari yetki ilkelerine göre verilmesini sağlar.",
        "Birim yöneticisi iş ihtiyacını onaylar; sistem sahibi rolü tanımlar; BT erişimi uygular ve talep kaydını kapatır.",
        "Hesaplar kişiye özeldir. Ayrıcalıklı erişim ayrı hesapla kullanılır, çok faktörlü doğrulama desteklenen sistemlerde zorunludur. Görev değişikliği ve işten ayrılma bildirimleri erişim kaldırma sürecini başlatır.",
        "Paylaşılan hesaplar istisna dışında yasaktır. Yetkiler en az altı ayda bir gözden geçirilir; kullanılmayan hesaplar kapatılır ve onay kanıtı saklanır.",
    ),
    (
        "personal_data_processing_and_retention_policy.md", "POL-HUK-007",
        "Kişisel Veri İşleme ve Saklama Politikası", "Politika", "Hukuk ve Uyum",
        "Kişisel verilerin amaçla sınırlı, ölçülü ve yetkili erişimle işlenmesi için kurum içi sorumlulukları tanımlar.",
        "Veri sahibi birim işleme amacını ve erişim rolünü belirler; Hukuk/Uyum bilgilendirme ve saklama gerekliliklerini değerlendirir; BT silme veya anonimleştirme işlemini uygular.",
        "Yeni işleme faaliyeti envantere eklenir. Veri alanları amaç için gerekli düzeyde tutulur; üçüncü taraf paylaşımı sözleşme ve yetki kontrolünden geçer.",
        "Saklama süresi dolan kayıtlar onaylı takvime göre silinir veya anonimleştirilir. İlgili kişi talepleri kayıt numarasıyla izlenir; istisnalar hukuk incelemesine alınır.",
    ),
    (
        "records_management_and_retention_plan.md", "STD-ARS-008",
        "Kurumsal Kayıt Yönetimi ve Saklama Planı", "Standart", "Kurumsal Yönetim",
        "Kurumsal karar, müşteri işlemi, kontrol ve yazışma kayıtlarının tekil, erişilebilir ve izlenebilir biçimde yönetilmesini sağlar.",
        "Belge sahibi içerik ve sınıflandırmadan; arşiv sorumlusu saklama takviminden; BT yedekleme ve bütünlük kontrollerinden sorumludur.",
        "Nihai belgeler onaylı depoya sürüm numarası ve belge koduyla kaydedilir. Taslaklar nihai kayıt gibi işaretlenmez; revizyon geçmişi korunur.",
        "Saklama süresi dolan belgeler otomatik veya kontrollü iş akışıyla imha edilir. İmha listesi ve yetkili onayı denetim için saklanır.",
    ),
    (
        "business_continuity_and_recovery_plan.md", "PLN-BT-009",
        "İş Sürekliliği ve Hizmet Kurtarma Planı", "Plan", "Bilgi Teknolojileri ve Operasyon",
        "Kritik müşteri ve operasyon hizmetlerinin kesinti sırasında önceliklendirilmesini ve kontrollü biçimde yeniden devreye alınmasını açıklar.",
        "İş birimleri kritik süreçleri ve kabul edilebilir kesinti süresini bildirir; BT kurtarma adımlarını yürütür; kriz koordinatörü durum iletişimini yönetir.",
        "Kesinti algılanınca olay seviyesi belirlenir, etkilenen hizmetler ve müşteri etkisi kaydedilir, alternatif çalışma yöntemi devreye alınır. Kurtarma sırası bağımlılık analizine göre uygulanır.",
        "Yedeklerden geri dönüş ve iletişim listeleri yılda en az bir kez masa başı tatbikatla sınanır. Tatbikat bulguları, sorumlu ve hedef tarih ile takip edilir.",
    ),
    (
        "information_security_incident_response_procedure.md", "PRC-BT-010",
        "Bilgi Güvenliği Olay Müdahale Prosedürü", "Prosedür", "Bilgi Teknolojileri ve Güvenlik",
        "Güvenlik olayı şüphesinin alınmasından sınıflandırma, sınırlama, kurtarma ve kapanışa kadar izlenecek iş akışını tanımlar.",
        "Olay koordinatörü vaka sahibi atar; BT teknik inceleme yapar; etkilenen birim iş etkisini değerlendirir; Hukuk ve Uyum gerekli bildirimleri ele alır.",
        "Bildirim merkezi kayıt kanalına alınır, önem seviyesi atanır ve kanıtlar değiştirilmeden korunur. Gerekli hallerde erişim kesilir, sistem izole edilir ve onaylı kurtarma adımı uygulanır.",
        "Olay zaman çizelgesi, kararlar, etkilenen hizmetler ve düzeltici faaliyetler kaydedilir. Kapanış sonrası kök neden ve tekrar önleme çalışması yapılır.",
    ),
    (
        "vendor_and_third_party_services_policy.md", "POL-SAT-011",
        "Tedarikçi ve Dış Hizmet Yönetimi Politikası", "Politika", "Satın Alma ve Uyum",
        "Üçüncü taraf seçimi, risk değerlendirmesi, sözleşme, performans izleme ve hizmet sonlandırma aşamalarını düzenler.",
        "Talep sahibi ihtiyacı tanımlar; Satın Alma teklif ve ticari koşulları koordine eder; Bilgi Güvenliği ve Hukuk ilgili risk incelemelerini yapar.",
        "Kritik hizmet sağlayıcılar hizmet kesintisi, veri erişimi, alt yüklenici kullanımı ve çıkış planı bakımından değerlendirilir. Sözleşme imzalanmadan üretim verisi paylaşılmaz.",
        "Tedarikçi performansı ve açık aksiyonlar dönemsel gözden geçirilir. Yenileme, değişiklik ve çıkış kararları gerekçeleriyle kayıt altına alınır.",
    ),
    (
        "conflict_of_interest_and_independence_policy.md", "POL-UYM-012",
        "Çıkar Çatışması ve Mesleki Bağımsızlık Politikası", "Politika", "Risk ve Uyum",
        "Müşteri çıkarı ile çalışan, yönetici veya şirket çıkarlarının çatışabileceği durumların erken bildirilmesini ve yönetilmesini sağlar.",
        "Çalışan olası çatışmayı bildirir; yönetici geçici önlem alır; Uyum Birimi nihai kontrol ve kayıt sorumluluğunu yürütür.",
        "Çatışma kaydı taraflar, iş ilişkisi, potansiyel etki ve önerilen önlemleri içerir. Gerekli olduğunda görev ayrımı, ikinci onay veya müşteri bilgilendirmesi uygulanır.",
        "Çıkar çatışması beyanları yılda bir ve önemli görev değişikliklerinde yenilenir. Açık kayıtlar sorumlu ve gözden geçirme tarihiyle takip edilir.",
    ),
    (
        "ethics_whistleblowing_and_non_retaliation_procedure.md", "PRC-IK-013",
        "Etik İhbar ve Misilleme Yasağı Prosedürü", "Prosedür", "İnsan Kaynakları ve Uyum",
        "Etik ihlal, usulsüzlük veya kontrol zafiyeti bildirimlerinin gizlilik ve tarafsızlık ilkeleriyle incelenmesini düzenler.",
        "İhbar sorumlusu bildirimi kaydeder; inceleme sahibi bağımsız atanır; İnsan Kaynakları çalışan güvenliği ve misilleme iddialarını takip eder.",
        "Bildirim telefon, e-posta veya kurum içi kanal üzerinden alınır. Acil güvenlik riski varsa ilgili kontrol derhal devreye sokulur; inceleme kapsamı ve kanıtlar vaka dosyasında tutulur.",
        "İhbar sahibinin kimliği yalnızca bilmesi gereken kişilerle paylaşılır. Bildirim nedeniyle misilleme yasaktır; kapanış kararı ve gerekçesi kaydedilir.",
    ),
    (
        "corporate_risk_appetite_statement.md", "RPT-RSK-014",
        "Kurumsal Risk İştahı Beyanı", "Yönetim Beyanı", "Risk Yönetimi",
        "Şirketin stratejik hedeflerini yürütürken kabul ettiği risk sınırlarını ve aşım halinde izlenecek yönetişim sürecini özetler.",
        "Yönetim Kurulu risk iştahını onaylar; Risk Yönetimi göstergeleri izler; birim yöneticileri kendi kontrol alanlarındaki aşımları bildirir.",
        "Kredi, piyasa, likidite, operasyon, bilgi güvenliği ve uyum riskleri için gösterge sahibi, eşik, ölçüm sıklığı ve eskalasyon seviyesi belirlenir.",
        "Eşik aşımı kayıt altına alınır ve risk komitesine sunulur. Düzeltici faaliyet, sorumlu ve kapanış tarihi belirlenmeden risk kaydı kapatılmaz.",
    ),
    (
        "new_product_approval_and_lifecycle_oversight_policy.md", "POL-UR-015",
        "Yeni Ürün Onay ve Yaşam Döngüsü Gözetim Politikası", "Politika", "Ürün Yönetimi ve Uyum",
        "Yeni finansal ürün veya önemli ürün değişikliğinin müşteri ihtiyacı, operasyon kabiliyeti ve kontrol etkisiyle birlikte değerlendirilmesini sağlar.",
        "Ürün sahibi iş gerekçesini sunar; Risk, Uyum, Hukuk, Operasyon ve Teknoloji ekipleri kendi etki alanlarını inceler; yetkili komite kararı verir.",
        "Onay dosyası hedef müşteri grubu, ücret yapısı, risk açıklaması, operasyon akışı, sistem gereksinimi ve çıkış koşulunu içerir. Kritik eksik varsa pilot başlatılmaz.",
        "Piyasaya çıktıktan sonra şikâyet, hata, kullanım ve uygunluk göstergeleri izlenir. Ürün durdurma veya düzeltme kararı kayıt altına alınır.",
    ),
    (
        "investment_suitability_assessment_procedure.md", "PRC-PRT-016",
        "Yatırım Uygunluk ve Yerindelik Değerlendirme Prosedürü", "Prosedür", "Portföy Yönetimi ve Uyum",
        "Ürün veya işlem önerisinin müşteri bilgileri, risk profili ve yatırım amacıyla uyumlu şekilde değerlendirilmesi için asgari adımları tanımlar.",
        "Danışman güncel müşteri bilgilerini kontrol eder; Portföy Yönetimi ürün özelliklerini açıklar; Uyum istisna ve aykırılıkları gözetir.",
        "Öneri öncesi risk profili ve bilgi güncelliği doğrulanır. Ürün karmaşıklığı, vade, likidite ve kayıp ihtimali sade bir dille açıklanır; müşteri kararı kayıt edilir.",
        "Profil ile ürün riski uyuşmadığında işlem akışı durdurulur veya yetkili incelemeye yönlendirilir. Profil değişikliği müşterinin doğrulanmış talebi olmadan yapılmaz.",
    ),
    (
        "customer_complaint_management_procedure.md", "PRC-MUS-017",
        "Müşteri Şikâyeti ve Talep Yönetimi Prosedürü", "Prosedür", "Müşteri Deneyimi",
        "Şikâyet ve taleplerin kanaldan bağımsız kaydedilmesini, sınıflandırılmasını, çözümlenmesini ve müşteriye geri dönüş yapılmasını düzenler.",
        "İlk teması alan çalışan kaydı açar; ilgili süreç sahibi inceleme yapar; Müşteri Deneyimi süre ve kalite takibini yürütür.",
        "Kayıtta tarih, kanal, konu, müşteri beklentisi ve ilişkilendirilen işlem bulunur. Sorumlu birim atanır, inceleme sonucu ve müşteriye verilen yanıt aynı kayda eklenir.",
        "Tekrar eden kök nedenler aylık gözden geçirilir. Süre aşımı eskale edilir; hassas veya güvenlik bağlantılı şikâyetler Uyum ve Bilgi Güvenliği ekiplerine yönlendirilir.",
    ),
    (
        "customer_account_opening_workflow.md", "PRC-OPS-018",
        "Müşteri ve Hesap Açılış İş Akışı", "İş Akışı", "Müşteri Operasyonları",
        "Başvurudan hesabın kullanılabilir hale gelmesine kadar gerekli doğrulama, onay ve sistem kayıtlarını sıralar.",
        "Müşteri temsilcisi başvuruyu alır; Operasyon belge kontrolü yapar; sistem yetkilisi hesap parametrelerini çift kontrol eder.",
        "Başvuru numarası oluşturulur, müşteri kimliği doğrulanır, sözleşme ve bilgilendirme onayları alınır, hesap türü ve ücret koşulları teyit edilir. Eksik alan varsa başvuru beklemeye alınır.",
        "Hesap aktivasyonu için kritik kontrollerin tamamlanmış olması gerekir. Açılış ve değişiklik kayıtları kullanıcı, tarih ve işlem kimliğiyle saklanır.",
    ),
    (
        "payment_transfer_and_payment_operations_procedure.md", "PRC-OPS-019",
        "Para Transferi ve Ödeme Operasyonları Prosedürü", "Prosedür", "Ödeme Operasyonları",
        "Gelen ve giden transferlerin doğrulanması, işlenmesi, bekleyen işlemlerin takibi ve hata yönetimini açıklar.",
        "Operasyon uzmanı işlem kuyruğunu izler; yetkili onaylayıcı istisna ve yüksek riskli işlemleri inceler; Teknoloji ekibi sistem hatalarını yönetir.",
        "Talimat bütünlüğü ve hesap uygunluğu kontrol edilir. İşlem durumları kabul, işleniyor, tamamlandı veya incelemede olarak güncellenir; gecikme eşiği aşılırsa vaka açılır.",
        "Tekrarlı talimat, hatalı alıcı veya mutabakat farkı ikinci kişi kontrolü gerektirir. Müşteriye yalnızca doğrulanmış durum bilgisi verilir.",
    ),
    (
        "end_of_day_reconciliation_and_closing_procedure.md", "PRC-MUH-020",
        "Gün Sonu Mutabakat ve Kapanış Prosedürü", "Prosedür", "Muhasebe ve Operasyon",
        "Günlük işlem kayıtları ile muhasebe ve ödeme sistemi bakiyelerinin tutarlı biçimde karşılaştırılmasını sağlar.",
        "İşlem sahibi kaynak raporları hazırlar; mutabakat uzmanı farkları inceler; kapanış yetkilisi çözülmemiş farkları onaylar veya eskale eder.",
        "Gün sonu dosyaları alınır, toplam ve işlem adetleri karşılaştırılır, farklar sınıflandırılır ve ilgili birime vaka atanır. Düzeltme kaydı ilk işlemle ilişkilendirilir.",
        "Açık farklar yaşlandırma listesinde izlenir. Kapanış raporu hazırlayan ve gözden geçiren kişiyi, zaman damgasını ve istisnaları içerir.",
    ),
    (
        "fees_commissions_and_refunds_standard.md", "STD-MUH-021",
        "Ücret, Komisyon ve İade İşlemleri Standardı", "Standart", "Finans ve Müşteri Operasyonları",
        "Müşteriye uygulanacak ücretlerin onaylı tarife ve ürün koşullarıyla tutarlı hesaplanmasını ve hatalı tahsilatların ele alınmasını düzenler.",
        "Ürün sahibi tarife bilgisini yayımlar; sistem sahibi parametreleri uygular; Operasyon iade taleplerini inceler; Finans mutabakat yapar.",
        "Ücret alınmadan önce müşteri segmenti, ürün ve yürürlük tarihi doğrulanır. İade talebi işlem kanıtı ve gerekçeyle açılır; limit üzeri iadeler ikinci onaya gider.",
        "Tarife değişiklikleri sürüm kontrollüdür. İade ve düzeltmelerin önce/sonra değerleri ve onay zinciri kaydedilir.",
    ),
    (
        "procurement_and_expense_approval_matrix.md", "STD-FIN-022",
        "Satın Alma ve Gider Onay Matrisi", "Standart", "Finans ve Satın Alma",
        "Tedarik, taahhüt ve gider taleplerinin bütçe, yetki ve görevler ayrılığı ilkelerine göre onaylanmasını tanımlar.",
        "Talep sahibi ihtiyacı ve bütçe kodunu belirtir; Satın Alma teklifleri toplar; bütçe sahibi ve yetkili yönetici onay verir.",
        "Sipariş verilmeden önce talep, teklif karşılaştırması ve bütçe uygunluğu dosyalanır. Acil alım istisnası gerekçe ve sonradan gözden geçirme ile kayıt edilir.",
        "Aynı kişi talebi oluşturup tek başına onaylayamaz. Fatura, sipariş ve teslim kanıtı eşleştirilmeden ödeme süreci tamamlanmaz.",
    ),
    (
        "data_management_and_data_quality_standard.md", "STD-VER-023",
        "Veri Yönetimi ve Veri Kalitesi Standardı", "Standart", "Veri Yönetimi Ofisi",
        "Kritik veri alanları için sahiplik, tanım, kalite kuralı ve düzeltme sorumluluğunu belirler.",
        "Veri sahibi iş tanımını onaylar; veri sorumlusu kalite kontrollerini izler; kaynak sistem ekibi hatanın kök nedenini giderir.",
        "Her kritik alan için iş tanımı, kaynak, güncelleme sıklığı ve geçerli değer kümesi katalogda tutulur. Kalite ihlali kayıt numarasıyla atanır ve çözüm süresi izlenir.",
        "Manuel düzeltme kaynak sistemde yapılır ve ambar yenilemesinde doğrulanır. Kural değişiklikleri etki analizi ve sürüm notu gerektirir.",
    ),
    (
        "application_change_management_procedure.md", "PRC-BT-024",
        "Uygulama Değişiklik Yönetimi Prosedürü", "Prosedür", "Bilgi Teknolojileri",
        "Uygulama ve altyapı değişikliklerinin test, onay, devreye alma ve geri dönüş adımlarını kontrol eder.",
        "Talep sahibi değişikliği tanımlar; teknik ekip etki ve risk analizi yapar; hizmet sahibi üretim onayı verir.",
        "Her değişiklik kayıt numarası alır. Kod inceleme, test sonucu, bağımlılık etkisi, dağıtım zamanı ve geri dönüş adımları planlanır; acil değişiklikler sonradan gözden geçirilir.",
        "Üretim erişimi sınırlıdır. Başarısız değişiklikte geri dönüş planı işletilir; kapanışta izleme sonucu ve açık sorunlar kaydedilir.",
    ),
    (
        "release_and_rollback_procedure.md", "PRC-BT-025",
        "Sürüm Yayın ve Geri Dönüş Prosedürü", "Prosedür", "Uygulama Yönetimi",
        "Yazılım sürümlerinin kontrollü, tekrarlanabilir ve izlenebilir biçimde üretim ortamına alınmasını düzenler.",
        "Sürüm sorumlusu paket ve değişiklik listesini hazırlar; test sorumlusu kabul kanıtını verir; operasyon nöbetçisi yayın sonrası izler.",
        "Yayın öncesi sürüm etiketi, veri tabanı geçişi, bakım penceresi ve geri dönüş eşiği doğrulanır. Adım adım kontrol listesi üzerinden dağıtım yapılır.",
        "Üretim sonrası temel iş akışları ve hata oranları izlenir. Eşik aşılırsa yayın durdurulur veya önceki sürüme dönülür; olay ve karar günlüğe yazılır.",
    ),
    (
        "remote_work_and_endpoint_security_policy.md", "POL-IK-026",
        "Uzaktan Çalışma ve Uç Nokta Güvenliği Politikası", "Politika", "İnsan Kaynakları ve Bilgi Teknolojileri",
        "Uzaktan erişimde müşteri ve kurum bilgilerinin korunması için çalışan ve yönetici sorumluluklarını belirler.",
        "Yönetici çalışma düzenini onaylar; BT cihaz ve erişim kontrollerini sağlar; çalışan kurum cihazını güvenli kullanır.",
        "Kurumsal sisteme yalnızca kayıtlı cihaz ve onaylı bağlantı yöntemiyle erişilir. Ekran kilidi, güncel güvenlik yazılımı ve gizli alanlarda görüşme kuralları uygulanır.",
        "Kişisel e-posta veya yetkisiz bulut depolama üzerinden kurum dosyası paylaşılmaz. Kayıp cihaz veya şüpheli erişim derhal olay kanalına bildirilir.",
    ),
    (
        "employee_onboarding_role_change_and_offboarding_checklist.md", "PRC-IK-027",
        "İşe Giriş, Görev Değişikliği ve İşten Ayrılış Kontrol Listesi", "Prosedür", "İnsan Kaynakları",
        "Çalışan yaşam döngüsündeki erişim, ekipman, eğitim ve kayıt adımlarının zamanında tamamlanmasını sağlar.",
        "İnsan Kaynakları olay kaydını başlatır; yönetici görev kapsamını bildirir; BT erişim ve ekipman işlemlerini tamamlar.",
        "İşe girişte sözleşme, gizlilik taahhüdü, zorunlu eğitim ve rol bazlı erişim talebi kontrol edilir. Görev değişikliğinde eski erişimler gözden geçirilir.",
        "İşten ayrılışta erişim sonlandırma zamanı, ekipman teslimi ve açık iş devri kayıt edilir. Tamamlanmayan adımlar ilgili yöneticiye eskale edilir.",
    ),
    (
        "internal_audit_mission_and_operating_charter.md", "CHT-DNT-028",
        "İç Denetim Görev ve Çalışma Esasları", "Şartname", "İç Denetim",
        "İç denetim planlaması, kanıt toplama, bulgu derecelendirme ve takip süreçlerinin bağımsızlığını tanımlar.",
        "İç Denetim Başkanı planı hazırlar; denetçi kanıtı toplar; denetlenen birim yanıt ve aksiyon sahibi atar.",
        "Görev kapsamı ve kriterler açılış toplantısında paylaşılır. Bulgular kanıt, etki ve kök neden ile yazılır; taslak rapor yanıt için ilgili birime iletilir.",
        "Denetçi kendi yürüttüğü süreci tek başına denetlemez. Bulguların kapanışı kanıtla doğrulanır; geciken yüksek riskli aksiyonlar komiteye taşınır.",
    ),
    (
        "customer_communication_and_disclosure_standard.md", "STD-MUS-029",
        "Müşteri İletişim ve Bilgilendirme Standardı", "Standart", "Müşteri Deneyimi",
        "Müşteri iletişiminde açık dil, doğrulanmış bilgi, uygun kanal ve kayıt bütünlüğü için asgari standardı belirler.",
        "İletişimi yapan çalışan doğruluğu kontrol eder; ürün sahibi teknik içeriği onaylar; Müşteri Deneyimi şablonları gözden geçirir.",
        "Ücret, risk, süre veya işlem durumu hakkında kesin ifade kullanılmadan önce güncel kaynak ekranı kontrol edilir. Gecikme varsa tahmini süre değil, doğrulanmış durum paylaşılır.",
        "Şikâyet, talimat ve önemli bilgilendirme kayıtları müşteri dosyasıyla ilişkilendirilir. Yetkisiz yatırım önerisi veya başka müşteri verisi paylaşımı yasaktır.",
    ),
    (
        "report_operations_performance_2026_q1.md", "RPT-OPS-030",
        "Operasyon Performans Raporu — 2026 1. Çeyrek", "Dönemsel Rapor", "Operasyon Yönetimi",
        "Ödeme, transfer, hesap açılışı ve günlük mutabakat akışlarındaki dönemsel kapasite ve hizmet göstergelerini yönetim değerlendirmesi için özetler.",
        "Rapor sahibi Operasyon Yönetimi'dir. Birim sorumluları kaynak sistemden alınan ölçümlerin tanım ve kapsamını doğrular.",
        "Rapor; tamamlanan işlem adedi, bekleme kuyruğu, hata türleri, tekrar işleme ve eskalasyon başlıklarını içerir. Dönem karşılaştırmaları aynı iş günü ve kanal kapsamı kullanılarak yapılır.",
        "Proje demosu için hazırlanmış taslaktır; gerçek üretim ölçümü veya onaylı yönetim raporu değildir. Kesin performans kararı kaynak sistem raporlarıyla doğrulanmalıdır.",
    ),
    (
        "report_customer_experience_2026_q1.md", "RPT-MUS-031",
        "Müşteri Deneyimi ve Şikâyet Eğilimleri — 2026 1. Çeyrek", "Dönemsel Rapor", "Müşteri Deneyimi",
        "Müşteri geri bildirimlerinin konu, kanal, çözüm süresi ve tekrar durumu bakımından nasıl gözden geçirileceğini açıklar.",
        "Müşteri Deneyimi sınıflandırmayı yönetir; süreç sahibi düzeltici aksiyon belirler; Uyum hassas vakaları inceler.",
        "Eğilimler yalnızca aynı sınıflandırma kurallarıyla kaydedilmiş başvurular üzerinden karşılaştırılır. Serbest metin kayıtları konu etiketi ve örneklem sınırı belirtilmeden kesin sıklık göstergesi olarak sunulmaz.",
        "Bu belge proje demosu taslağıdır; gerçek dönem anketi veya müşteri şikâyet istatistiği içermez. Kaynak kayıt olmadan sayısal sonuç yayımlanmaz.",
    ),
    (
        "report_digital_channel_usage_2026_q1.md", "RPT-DGT-032",
        "Dijital Kanal Kullanım Değerlendirmesi — 2026 1. Çeyrek", "Dönemsel Rapor", "Dijital Kanallar",
        "Mobil uygulama ve internet şubesi kullanımını işlem tamamlama, hata, oturum ve destek başvurusu göstergeleriyle ele alır.",
        "Dijital Kanallar ölçüm tanımlarını; Teknoloji olay verisini; Müşteri Deneyimi kullanıcı geri bildirimini sağlar.",
        "Kanal karşılaştırması işlem türü, müşteri segmenti ve dönem kapsamı belirtilerek yapılır. Oturum sayısı tek başına aktif müşteri veya başarı ölçüsü sayılmaz.",
        "Proje demosu taslağıdır; içindeki örnek değerlendirmeler üretim analitiği yerine geçmez. Yayın öncesinde ölçüm kaynağı ve veri kalitesi doğrulanır.",
    ),
    (
        "report_data_warehouse_pilot_status_2026_q1.md", "RPT-VER-033",
        "Merkezi Veri Ambarı Pilot Durum Raporu — 2026 1. Çeyrek", "Proje Durum Raporu", "Veri Yönetimi Ofisi",
        "CRM, muhasebe ve işlem kaynaklarının ortak analitik modelde birleştirilmesine yönelik pilot iş kapsamını, bağımlılıkları ve karar noktalarını özetler.",
        "Proje yöneticisi planı ve riskleri birleştirir; kaynak sistem sahipleri alan eşlemesini onaylar; Bilgi Güvenliği erişim modelini inceler.",
        "Pilot kapsamı müşteri, hesap ve işlem boyutlarını içerir. Kaynak-hedef eşlemesi, yenileme sıklığı, hata kuyruğu ve kabul ölçütleri sürüm kontrollü belgede tutulur.",
        "Bu belge proje demosu taslağıdır; gerçek tamamlanma yüzdesi veya kurul kararı beyan etmez. Canlıya geçiş için veri mutabakatı, yetki testi ve geri dönüş planı gerekir.",
    ),
)


def render_document(document: tuple[str, ...]) -> str:
    filename, code, title, kind, owner, purpose, responsibilities, workflow, controls = document
    return f"""# {title}

**Belge No:** {code}  
**Belge Türü:** {kind}  
**Sahip Birim:** {owner}  
**Sürüm:** 1.0  
**Gözden Geçirme:** Yıllık  
**Durum:** Proje demosu taslağı; kurumsal kullanım öncesi yetkili onayı gerekir.

## Amaç ve Kapsam

{purpose}

## Görev ve Sorumluluklar

{responsibilities}

## Uygulama Esasları

{workflow}

## Kontrol ve Kayıtlar

{controls}


def main() -> None:
    DOCS_DIR.mkdir(parents=True, exist_ok=True)

    for old_document in DOCS_DIR.glob(OLD_GENERATED_PATTERN):
        old_document.unlink()

    for document in DOCUMENTS:
        filename = document[0]
        (DOCS_DIR / filename).write_text(render_document(document), encoding="utf-8")

    markdown_files = list(DOCS_DIR.glob("*.md"))
    print(f"Kurumsal demo belgesi: {len(DOCUMENTS)}")
    print(f"Toplam Markdown belge: {len(markdown_files)}")


if __name__ == "__main__":
    main()