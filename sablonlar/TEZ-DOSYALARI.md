# Tez kayıtları şablonu

Aşağıdaki başlıkları gerektiği aşamada tezin klasörüne kopyala ve gerçek bilgilerle doldur. Yönteme uygulanmayan ölçüt için gerekçe ve eşdeğer kanıt belirt.

## kapsam.md

- Düzey, kurum/enstitü, bölüm, tez dili, takvim ve danışman beklentisi
- Problem, soru, amaç ve katkı. En yakın çalışmayı belirt ve tezin onun üzerine ne eklediğini açıkla.
- Kapsam, kavramlar, sınırlılıklar, tez türü ve iş akışı tercihi
- Alternatif konular, yakın künye taraması, ilk literatür bulguları ve öğrenci kararı
- Teslimde sınanacak numaralı ölçütler

## protokol.md

- Soru–veri–yöntem–analiz eşleşmesi, alternatifler ve gerekçeli desen seçimi
- Literatür kapsamı, dahil etme/dışlama, karşılaştırma ve sentez yöntemi
- Veri/korpus kaynağı, örnekleme, erişim, pilot, toplama ve analiz planı
- Etik izin karar mercii, onam, veri yönetimi ve lisans
- Geçerlik, sınırlılıklar, sapma kaydı, takvim
- Kılavuz sürümü ve bağlantısı, atıf stili, Word şablonu, yapay zekâ beyanı

## arama-gunlugu.md ve kaynaklar.tsv

Arama günlüğünde arama kimliği, tarih, veritabanı, tam sorgu, filtre, toplam sonuç, tekilleştirme ve eleme nedenlerini belirt. Kaynak dosyasının sütunları sekmeyle ayrılır.

```text
kaynak_id	yazar	yil	baslik	yayin	doi_veya_url	erisim_tarihi	durum	yontem	ana_bulgu	sinir
```

Durum için `tam_metin`, `ozet`, `erişilemiyor`, `elenen` gibi açık bir değer yaz. Doğrulanmış bibliyografya ve kullanılan konumu `iddia-kanit.tsv` ile eşleştir.

## analiz.md ve iddia-kanit.tsv

Yalnız yapılmış araştırma adımlarını, veri/korpus sürümünü, temizlik, kod, parametre, yeniden üretim komutu ve sonuç tablolarını kaydet. Ön kayıt, pilot ve sapmaları işaretle. Ham veri gerekiyorsa erişimi kontrollü konumunu yaz. Matris sütunları:

```text
iddia_id	bolum	iddia	kaynak_veya_analiz_id	konum	destek_siniri	durum
```

## kanit.json

[Yayımlanmış veri şablonu](kanit.json) `--yayinlanmis-veri` ile açılan kayıtlar içindir. Boş alanları şu kurallara göre doldur.

| Alan | İçerik |
| --- | --- |
| `surum` ve `analiz_id` | Yeni kayıtlarda sürüm 2 ve `iddia-kanit.tsv` içindeki bu hesap setine ait kimlik. İddia matrisi, kayıtlı kaynak kimliklerini veya bu analiz kimliğini kullanır. |
| `arastirma_sorusu` | Onaylanan araştırma sorusu. Word girişine otomatik eklenir. |
| `ana_yillar` | Küçükten büyüğe sıralı en az iki yıl. Dönem farkı listedeki ardışık iki yıl arasında hesaplanır. |
| `ayri_bultenler` | Her öğede `yil`, `kaynak_id`, `konum` ve `gerekce`. Bu yılların kendi içindeki grup farkları hesaplanır. Liste gerektiğinde boş olabilir. |
| `grup_secimi` | `gerekce`, `sinir` ve dayanakları gösteren `kaynak_idleri`. |
| `literatur_katkisi` | En yakın yayının `kaynak_id` değeri, `onceki_calisma` açıklaması ve bu tezin `eklenen` katkısı. |
| `gostergeler` | Gösterge başına benzersiz `id`, `ad`, ölçülen olguyu ve referans süresini belirten `tanim` ve oranın hesaplandığı grubu belirten `payda`. Yöntemde her oranın bülten konumu da gösterilir. |
| `oranlar` | Her yıl ve gösterge için bir `yil`, `gosterge_id`, `deger`, `kaynak_id` ve `konum` kaydı. Yüzdeyi `"73,7"` veya `"73.7"` gibi en çok altı ondalık basamaklı metin olarak gir. Özet bülten ile ayrıntılı tablo birlikte varsa sayıyı aynı tanım ve referans süresini taşıyan satırla çapraz kontrol et. `konum` alanında tablo ve satır/sütun adını belirt. |
| `farklar` | Hesap başına `ad`, `eksilen` ve `cikan`. Son iki alan, çıkarma işleminde kullanılacak gösterge kimlikleridir. Grup farkı yoksa liste boş kalabilir. |
| `sayisal_iddialar` | Her kayıt için matristen `iddia_id`, `yil` ve `gosterge_id` ya da `fark_adi`. Matris satırı bu kaydın `analiz_id` değerine bağlı olmalı. `onceki_yil` varsa iki yıl ana listedeki ardışık öğeler olmalı. Ayrı bülten için yalnız o yılın oranı veya grup farkı kullanılabilir. |

Örnek satır biçimleri aşağıdadır. Yayınları ve oranları araştırma dosyalarından doğrula.

```json
{"yil": 2024, "gosterge_id": "grup-a", "deger": "73,7", "kaynak_id": "K01", "konum": "Tablo 2, üçüncü satır"}
```

Çok sütunlu tablolar ve birden fazla kullanım dönemi için göstergeye `referans_suresi`, oranlarına `konum` yerine `kaynak_konumu` ekle. Aynı tabloda birden fazla yıl varsa sütun adında yılı da belirt.

```json
{"id": "grup-a", "ad": "Grup A kullanım oranı", "tanim": "Dönemde kullanan bireylerin oranı", "payda": "Grup A’daki tüm bireyler", "referans_suresi": "Son üç ay"}
```

```json
{"yil": 2024, "gosterge_id": "grup-a", "deger": "73,7", "kaynak_id": "K01", "kaynak_konumu": {"tablo": "Tablo 2", "satir": "Son üç ay içinde", "sutun": "2024 Grup A", "referans_suresi": "Son üç ay"}}
```

`kanit-kontrol` kayıtlı sürelerin eşleşmesini ve her kaynak hücresinin tek bir orana bağlanmasını denetler. Değeri ve satır bilgisini asıl yayından doğrula.

Kaynağı okurken `kaynak_konumu` içine isteğe bağlı `yil` ve `yayimlanan_deger` alanlarını da kaydet. Denetim, bu alanları analize girilen yıl ve değerle karşılaştırır. `73,7` ile `73.70` aynı değeri belirtir. Kaynak hücresindeki değeri yayından doğrudan aktar. Bu kontrol iki kayıt arasındaki uyuşmazlığı yakalar.

```json
{"ad": "Grup farkı", "eksilen": "grup-a", "cikan": "grup-b"}
```

Yapılandırılmış kayıtta kullanılan kaynaklar `kaynaklar.tsv` içinde `tam_metin` durumuyla ve kullanılabilir HTTP, HTTPS veya DOI bağlantısıyla yer alır. Sürüm 2, kullanılan kaynakların yazarını, yılını, başlığını ve yayın bilgisini zorunlu tutar ve bunlardan bağlantılı Kaynakça üretir. Bültenin sayı ve yayım tarihini `yayin` alanına yaz. Ayrı bülten gerekçesinde bültenin gösterdiği dönemle metaverideki dönemi birlikte belirt. Gerekçe tablo ve şeklin altında görünür.

## tez.json

[Örnek girdi](tez.json) ve [Word standardına](../docs/WORD.md) göre çalış. `paragraf` ve `kaynak` blokları `metin` veya `parcalar` dizisi alır. Parçada `metin`, isteğe bağlı `italik` ve `kalin` vardır. `altbaslik` düzey 2 veya 3 alır. `tablo` başlık, sütun ve satır dizisi alır. `sekil` için `dosya`, `baslik`, `alternatif_metin` ve isteğe bağlı `genislik_cm` verilir.

Yayımlanmış veri akışında `kapak.baslik` alanına dönem eki olmadan tez başlığını yaz. Sırasıyla literatür, yöntem ve bulgular bölümlerine aşağıdaki öğeleri birer kez ekle. Bulgular bölümündeki görseller ve tablolar bu kayıt üzerinden oluşturulur. Tartışma ve diğer bölümlerin metni yazar girdisi olarak hazırlanır.

```json
{"tur": "literatur_katkisi"}
```

```json
{"tur": "grup_secimi"}
```

```json
{"tur": "kanit_bulgulari"}
```

Bir sayısal iddia için önce `kanit.json` dosyasındaki `sayisal_iddialar` dizisine hesap bağlantısını gir ve ilgili kimliği `iddia-kanit.tsv` dosyasına kaydet. Aşağıdaki kayıt biçimleri örnektir.

```json
{"iddia_id": "I01", "gosterge_id": "grup-a", "yil": 2025, "onceki_yil": 2024}
```

```json
{"tur": "paragraf", "parcalar": [{"iddia_id": "I01"}, {"metin": " olarak hesaplandı."}]}
```

Word, kimliğin yerine onaylı göstergeyi, dönemi ve yüzde ya da yüzde puan değerini yazar. Sürüm 2'de Ek B, her iddianın kendi hesabını ve Ek A'da bulunan kaynak kimliklerini aynı satıra yazar. Araştırmacı yorumunu ve sınırlılıklarını metinde yazar. Elle yazılan yüzdeler kontrol uyarısı verir.

`kanit-kontrol` komutunu kanıt onayı öncesinde çalıştır. Komut dönemleri, gösterge, oran ve iddia sayılarını bildirir. Girdi denetimi, kaynak içeriğinin akademik doğrulaması için hazırlıktır.

## inceleme.md

Hakem, oturum ve aday sürümünü yaz. Her bulguda önem, tez konumu, kanıt, etkisi ve önerilen çözüm yer alsın. Öğrenci `düzelt`, `gerekçeyle kapat` veya `araştır` kararını verir. Düzeltme kanıtı ve yeniden inceleme kaydı aynı bulguya bağlanır. Açık ciddi bulguları teslim aşamasından önce çöz.

Yayımlanmış veri akışında hakem [inceleme.json şablonunu](inceleme.json) da doldurur. `aday_sha256`, Word alanları güncellenip dosya kaydedildikten sonra hesaplanır. Windows PowerShell’de tez klasöründen `Get-FileHash -LiteralPath 'tez-aday.docx' -Algorithm SHA256` kullanılabilir. Her ölçüt için `konum` alanına sayfa veya bölüm, `kanit` alanına incelemenin dayanağı yazılır. Sürüm 2 kayıtlarında soru ve gösterge tanımı, görsel notları, kaynak künyeleri ve şekil etiketleri de incelenir. Gereken ölçütler `uygun` olduğunda ve `acik_ciddi_bulgular` boş olduğunda öğrenci inceleme onayı verebilir.

`aday-kontrol` elle girilmiş bir yüzdeyi işaretlerse değeri kanıt kimliğine bağla veya hakemin kaynak ve gerekçesini `sayisal_uyari_kararlari` nesnesine yaz. Anahtar olarak komutun bildirdiği konumu aynen kullan. Örneğin `Sonuç / 2. blok`. Sürüm 2 akışında her uyarı için karar kaydı gerekir.

## dogrulama.md

Doğrulayıcı, oturum, tarih ve aday dosyasını belirt. Her ölçüt için kılavuz veya protokol maddesi, aday sayfası, gözlem veya komut, sonuç ve kalan engeli yaz. Güncellenen Word alanları ile görsel olarak incelenen sayfa aralığını kaydet.

## dogrulama.json

Yayımlanmış veri akışında bağımsız doğrulayıcı [yapılandırılmış raporu](dogrulama.json) doldurur. `aday_sha256` alanına incelenen son Word dosyasının özetini yaz. `kilavuz.kaynak` ve `kilavuz.surum` alanlarını onaylı `bicim.json` içindeki `kilavuz` ve `kilavuz_surumu` alanlarıyla eşleştir. Kullanılan bölümü `kilavuz.konum` alanına gir. `incelenen_sayfalar` fiziksel sayfa sırasını kullanır ve `1` ile `sayfa_sayisi` arasındaki her sayfayı içerir. Her ölçütte sonucu, dayanağı, aday sayfasını ve gözlenen kanıtı kaydet. Teslim için dört sonuç `uygun` olmalı ve `acik_bulgular` boş olmalıdır.
