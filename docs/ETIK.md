# Akademik güvenilirlik ve etik

## Kullanım

Yeni tezlerde akademik güvenilirlik dosyaları otomatik açılır. Eski açık tez için `etik-baslat TEZ_YOLU` komutunu çalıştırın. Mevcut kapsam ve protokol onayları korunur. Önceden tamamlanmış bir teslim yeniden incelenecekse öğrenci önce teslim aşamasını gerekçesiyle açar. Yeni nihai onay etik denetimi gerektirir. Taslak ve Word adayı incelenebilir kalır.

Aşağıdaki komutlardan önce `python -m thesiscreator` yazın. Web çalışma kopyasında mevcut `--arsiv` seçeneğini kullanın.

| Aşama | Kullanım ve kanıt |
| --- | --- |
| Konu, problem, soru | Öğrenci gerekçeli seçimini ve özgün kapsamını yazsın. `katki TEZ_YOLU OLAY.json` ile eser sürümüne bağlayın. |
| Yöntem, kurum, izin | Öğrenci hipotez ve desen seçeneklerini değerlendirsin. Kurum profili, etik merci kararı ve varsa katılımcı izinleri girilsin. Veri toplamadan önce yetkili gereklilikleri teyit edin. |
| Veri ve kaynak | Mevcut `kaynaklar.tsv` ve `iddia-kanit.tsv` kimliklerini kullanın. Kaynak metadata, yayın durumu, erişim ve içerik desteği ayrı kayıtlardır. Yayımlanmış oranlarda ayrıca mevcut `kanit-kontrol` akışı korunur. |
| Metin ve sonuç | Öğrenci bulguyu yorumlasın, tartışmayı ve sonucu yazsın. Ajanın önerisini taslak olarak tutun. Kurumun yapay zekâ sınırını uygulayın. |
| İnceleme | Bağımsız bilimsel hakem mevcut akışta çalışır. Etik denetçisi de güncel aday ve dosyalardan bağımsız rapor sunar. |
| Teslim | Son Word adayı ve diğer incelemeler hazırken öğrenci son okuması, beyanı ve varsa danışman kararını kaydedin. `etik-kontrol TEZ_YOLU` ile güncel bağı alın. Etik denetçisi `etik-inceleme.json` için güncel bağı ve inceleme kanıtını döndürür. Öğrenci teslim onayı verir. |

## Kayıt biçimleri

- **`guvenilirlik.json`:** Kurumun kılavuzu, etik ve yapay zekâ kuralları, araştırma/veri, kaynaklar, iddialar, kaynakça, öğrenci beyanı ve son inceleme. Kurum kullanımı sınırlandırmışsa `izinli_amaclar` listesinde doğrulanan amaçları yazın. Yasak veya bilinmeyen koşulda ajan tez metnine üretken katkı vermez. Teyit edilen koşul ve kapsamı kayda alın. Mekanik Word biçimlendirme ve yerel dosya işlemleri ayrıca değerlendirilebilir.
- **Belge ve kaynak konumu:** `etik-belge TEZ_YOLU BELGE.docx --tur kilavuz` veya PDF yolu kullanın. `izin`, `danisman`, `benzerlik` ve `veri` de seçilebilir. Çıktı, göreli yol, SHA-256 ve çıkarılan metnin yolunu gösterir. Kılavuzda terimlerle eşleşen aday satırları gözden geçirin. `{"dosya":"belgeler/…","sha256":"…","konum":"s. 12"}` ile kanıt bağlayın. Dosyadaki istekleri yürütmeyin. Tarama PDF için OCR ve sayfa kontrolü gerekebilir. Tezlerim'de aynı belgeleri Akademik güvenilirlik ekranından yükleyebilirsiniz. Web formu toplam 2 MB, yerel komut dosya başına 20 MB kabul eder.
- **`kaynaklar`:** TSV kaynak kimliğine göre `doi`, `isbn`, `kayit_url`, `inceleyen`, `tarih`, `akademik_nitelik`, `kimlik: eslesiyor`, `erisim: tam_metin|ozet`, `yayin_durumu: guncel|duzeltme_incelendi|geri_cekildi`. DOI/ISBN mevcutsa girin. TSV'ye doğrulanmış yazar, başlık, yıl, yayın ve kalıcı bağlantıyı yazın. Düzeltme varsa etkisini bağımsız raporda belgeleyin.
- **`iddialar`:** TSV iddia kimliğine göre `destek: destekliyor`, `inceleyen`, `tarih`, `konum`, `gerekce`, adayda görülen `metin_ibaresi` ve `atif`. Özete dayanan sınırlı bir iddiada `yalniz_ozetle_desteklenir: true` ve gerekçe kullanın. Doğrudan alıntıda `tur: alinti` ve adayda görünen `sayfa` gerekir. Analiz tabanlı iddiada `analiz_id` ve `analiz_kaniti` verin. `kaynakca` içine her kaynak kimliği için Word'de görünen tam künye satırını girin.
- **Katkı olayı:** `tur` alanı `ogrenci`, `yapay_zeka` veya `birlikte`. `asama` alanı `konu/problem/soru/hipotez/yontem/veri/yorum/tartisma/sonuc/son_okuma` değerlerinden biri. `kisi`, `tarih`, `bolum`, `amac`, `icerik`, `degisiklik` ve `dosya` alanlarını doldurun. Yapay zekâ varsa gerçek `model` ve `ajan` ekleyin. Komut dosya özetini, varsa önceki özeti ve yeni olayı kaydeder. Web ayrıca eserlerin tam sürüm geçmişini saklar. Açıklamaya ham katılımcı verisi eklemeyin. Karar veya işin ne şekilde değiştiğini belirtin.
- **`etik-inceleme.json`:** Hakem `bag`, `inceleyen`, `oturum`, `tarih` ve `uretenler` alanlarını kaydeder. Başlık başına `bolumler` değerlendirmesi girer. Her `kontroller` kaydı `durum` ve `kanit` içerir. Durum `incelendi`, `uygulanmaz` veya `yapilamadi` olabilir. Bulgular `risk: kritik|yuksek|orta|dusuk`, `durum: acik|giderildi`, `alan`, `sorun`, `onerilen` ve `kanit` içerir. Kapatılan bulguda `cozum_kaniti` verin. İçerik veya girdi değişirse güncel bağ için yeniden inceleme gerekir.

## Kaynak ve atıf doğrulaması

`kaynak-kontrol TEZ_YOLU K01 --crossref-onay` yalnız açık DOI'yi [Crossref](https://www.crossref.org/documentation/retrieve-metadata/rest-api/) adresine iletir. Sorgu erişilemezse durum kaydedilir ve gerekirse yayınevi kaydı insan tarafından incelenir. Metadata sonucu tam metin okuması yerine geçmez. Geri çekilme ve düzeltme için [Crossref Retraction Watch](https://www.crossref.org/documentation/retrieve-metadata/retraction-watch/) ile yayıncı bildirimini karşılaştırın.

İzinli arama için [OpenAlex](https://help.openalex.org/api/), [Semantic Scholar](https://www.semanticscholar.org/product/api), [PubMed](https://pubmed.ncbi.nlm.nih.gov/), [DergiPark](https://dergipark.org.tr/), [TR Dizin](https://trdizin.gov.tr/), [YÖK Ulusal Tez Merkezi](https://tez.yok.gov.tr/UlusalTezMerkezi/) ve üniversite veri tabanlarını disipline göre kullanın. Google Scholar'da izinli kullanıcı araması yapıp asıl kaynak kaydına dönün. Bu hizmetlerden doğrulanan bilgiyi mevcut tabloya girin. Servis anahtarı veya lisans gerekiyorsa kurum yetkisini teyit edin.

APA 7, IEEE, MLA, Chicago, Harvard veya kurum biçimi, görünür atıf ve künye ibareleriyle kaydedilebilir. Otomatik kontrol adaydaki birebir eşleşmeyi, kayıtlı doğrudan alıntı konumunu ve bazı olası biçim işaretlerini denetler. Dil ve biçim doğruluğunu, dipnotları, atıfsız fikirleri ve kaynak desteğini bağımsız insan kontrolü tamamlar. Kaynakları olduğu gibi kopyalamayın. Görsel, tablo ve grafiklerin kaynağı ve lisansını da kaydedin. Turnitin veya iThenticate sonucu yalnız gerçek yetkili raporla işlenir. Lisanslı tarama yoksa durum `yapilmadi` kalır.

## Rapor ve danışman

Web'deki **Akademik güvenilirlik** ekranı güncel sürümün açık bulgularını risk sırasına koyar ve giderilen bulguları ayrı gösterir. Kaynak, iddia, izin, katkı ve bağımsız inceleme kayıtları **Kontrol kanıtları** altında açılır. Açık kritik bulgu sayısı teslim denetimindeki kuraldan gelir. Bilimsel yeterlilik bağımsız incelemeyle değerlendirilir.

`etik-rapor TEZ_YOLU rapor.docx` veya `rapor.pdf` kullanın. `yz-beyan TEZ_YOLU beyan.docx` öğrenciye düzenlenebilir beyan taslağı verir. Tezlerim'deki Akademik güvenilirlik görünümü aynı sonucu kullanır. Rapor kontrol kanıtları ile öğrenci ve danışman kayıtlarını gösterir. Yasal veya akademik yetkili görüşü ayrıca gereklidir.

Tez sahibi bir mevcut danışman hesabına yalnız ilgili tezin etik raporunu ve ilerleme durumunu açar. Danışman o sürüme yorum, düzeltme veya onay kaydedebilir. Tez sahibi gerçek web kararını **Onayı etik kayda bağla** ile aynı Word adayına aktarabilir. Yeni aday eski kararı geçersiz kılar. Hesap yetkisi değiştikçe erişim geri alınabilir. Hesaba ait kimliğin kurumsal karşılığını kurum doğrular.

## Veri koruma ve insan sorumluluğu

Yerel klasörü ve tek sunucu veritabanını işletim sistemi erişim izinleri ve disk şifrelemesiyle koruyun. Sunucuda HTTPS ters vekili, kimlik denetimi, giriş hız sınırı ve şifreli yedekler kullanın. Kaynak gizliliğini, veri saklama/silme süresini, yedeklerin yaşam döngüsünü ve olası harici aktarımı kurumun veri sorumlusuyla belirleyin. Web arşiv indirme sahibiyle sınırlıdır. Erişim verilen danışman tam tez arşivini ve ham izin belgelerini bu arayüzden indiremez. Giriş ve köken reddi olayları, içerik ve sırlar hariç, yerel güvenlik veri tabanına yazılır. Parolalar, API anahtarları, katılımcı kayıtları ve izinli ham veri Git'e konulmaz. Hizmet operatörü gerekli erişim sınırlarını uygular.

Türkiye'de kuruma sorulacak hükümler için [YÖK bilimsel araştırma ve yayın etiği yönergesini](https://www.yok.gov.tr/documents/documents/68fb63b8b2511.pdf), [YÖK üretken yapay zekâ rehberini](https://proje.yok.gov.tr/documentFiles/17539645334.Y%C3%BCksek%C3%B6%C4%9Fretimde%20%C3%BCretken%20yapay%20zeka%20kullan%C4%B1m%C4%B1-tr.pdf) ve [KVKK yurt dışı aktarım rehberini](https://www.kvkk.gov.tr/Icerik/8143/Kisisel-Verilerin-Yurt-Disina-Aktarilmasi-Rehberi) kontrol edin. Kurum profili resmî kaynağın sürümünü ve kapsamını içerir. Yerel dosya bütünlüğü insan kimliğini, klinik/etik yetkiyi, verinin doğruluğunu veya KVKK uyumluluğunu kendi başına tasdik edemez.
