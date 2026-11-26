# Tez için Word yazım standardı

## Kurum biçimi

Protokol aşamasında danışmanın veya enstitünün güncel resmî kılavuzunu ve varsa zorunlu Word şablonunu iste. Kaynak bağlantısını, erişim tarihini, sürümü ve birim kapsamını yaz. `bicim.json` içindeki `kilavuz` alanına kaynak, `kilavuz_surumu` alanına sürüm veya belge tarihi, `durum` alanına profil kararını gir. Kılavuz yoksa biçim taslak kalır. Kurumun koşullarını teslim kontrolünde doğrula.

Hazır taslak A4, Times New Roman 12 pt, 1,5 satır aralığı, 1,25 cm ilk satır ve 6 pt paragraf sonrası boşluk kullanır. Sol kenar 3,5 cm, diğer kenarlar 2,5 cm'dir. Kapakta sayfa numarası yoktur. Ön bölüm küçük Roma rakamı, ana bölüm 1'den başlayan Arap rakamı kullanır. Bunlar değiştirilebilir başlangıç değerleridir.

## Word üretimi

`tez.json` için [girdi örneğini](../sablonlar/tez.json) ve [araştırma kayıtlarını](../sablonlar/TEZ-DOSYALARI.md) kullan. Kapak, ön bölümler, 1–3 düzeyli başlıklar, metin, tablo, şekil ve kaynakça desteklenir. İtalik veya kalın gerekli metni `parcalar` olarak ver. Tablo başlıkları ve şekil açıklamaları numaralı Word alanlarıdır. Şekil dosyasını tez klasöründe tut ve alternatif metnini yaz. Atıfları kontrol edilmiş bibliyografyadan, kurumun biçiminde yaz.

Öz, yabancı dilde özet, içindekiler, liste ve ekleri kurumun sırasına göre düzenle. Ek listeler, çapraz başvurular, gerçek dipnotlar, denklemler, cilt payları, farklı kapaklar veya özel sayfa düzenleri için kurumun Word şablonunu kullanıp ilgili özellikleri Word'de tamamla. Aday dosyanın adı `tez-aday.docx` olmalıdır. Biçim veya dil farkında Word profili, bölüm başlıkları, kapak ve alan etiketleri birlikte uyarlanır.

Yayımlanmış veri akışında `aday` kapaktaki dönem etiketlerini, bulgu tablolarını, grafikleri, hesap eklerini ve kimlikli sayısal iddiaları onaylı `kanit.json` dosyasından üretir. Kurum şablonuna aktarırken gövde metnini, tabloyu, kaynak bağlantısını ve grafiklerin sırasını ve içeriğini koru. Word’de şekilleri sıkıştırma veya alternatif metinlerini değiştirme. İçerik düzenlemesi gerektiğinde kaynağı güncelle ve adayı yeniden üret.

`aday-kontrol` kapağın başlığını ve belge gövdesindeki metni, bağlantıları, tablo hücrelerini ve görselleri beklenen adayla karşılaştırır. İçindekilerin alan sonucu ve tablo/şekil numaralarının güncellenmesi içerik farkı sayılmaz. Sayfa düzeni, yazı biçimi, üstbilgi, altbilgi ve görsel erişilebilirlik ayrı teslim kontrolünde ele alınır.

Kendi düzenlenebilir örneğinizi üretmek için `python -m thesiscreator sablon ornek-tez.docx` çalıştırın. Ayrıca [hazır Word şablonu](../sablonlar/tez-sablonu.docx) temel yerleşimi gösterir. Köşeli parantezli alanlar örnek yer tutuculardır.

## Teslim doğrulaması

Word'de içindekilerin tamamını güncelle. Tüm metin alanlarını, şekil ve tablo alanlarını, gerekiyorsa üstbilgi ve altbilgi alanlarını da güncelle. Ön ve ana bölüm numaralarını, başlık seviyelerini, atıf ve kaynak eşleşmesini, bölüm başlangıçlarını, sayfa taşmalarını, tablo/şekil açıklamalarını, ekleri, kişisel veri ve erişilebilirliği kontrol et. Aday Word'ü aç, yazdırma düzeninde veya PDF/PNG önizlemesinde her sayfayı gözden geçir. Tez metninde yer tutucu, açık inceleme kaydı veya izlenen değişiklik bırakma.

Doğrulayıcı `dogrulama.md` dosyasına her ölçütü, dayandığı kılavuz konumunu, aday sayfasını ve sonucu yazar. Yayımlanmış veri akışında [dogrulama.json](../sablonlar/dogrulama.json) dosyasını da doldurur. Dosya özeti, kılavuz kaynağı, sayfa kapsamı ve ölçüt kanıtları teslim onayında kontrol edilir. Önizleme kopyaları çalışma amaçlıdır. Öğrenci onayından sonra `teslim` komutu incelenmiş Word dosyasını teslim klasörüne kopyalar.
