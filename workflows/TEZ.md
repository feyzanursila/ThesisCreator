# Tez iş akışı

## İlk görüşme ve kayıt

Önce katalogdan açık ve tamamlanmış çalışmaları bul. Yeni tez için önceden yanıtlanmış maddeleri yeniden sorma. İlk mesajda 3–4 yüksek etkili soruyla eğitim seviyesi, üniversite ve bölüm, hazır konu veya ilgi alanı, teslim süresi ve tez dili bilgisini al. Veri erişimi, danışman yönlendirmesi, resmî kılavuz ve yapay zekâ kullanım kuralları eksikse ikinci turda sor. Hazır konu varsa kapsamı değerlendir ve yalnız ilerlemeyi etkileyen kararları sor.

Her aday başlık ve anahtar kelimeyle tüm katalogda ara. Konu seçeneklerini araştırma sorusu, katkı, veri erişimi, yöntem, etik yük ve teslim süresiyle karşılaştır. Ön tarama yapılabiliyorsa 2–3 doğrulanabilir kaynakla ilk izlenimi sınırla. Katalog benzerliği olası çakışmayı gösterir. Özgünlük ayrıca literatürle değerlendirilir.

Yakın eşleşmede başlığı, yıl/seviye, durum ve benzerlik nedenini göster. Mevcut çalışmaya dönme, soruyu sınırlandırma veya yeni çalışma açma seçeneklerini sun ve birini gerekçelendir. Öğrenci aynı konuda yeni çalışma isterse eşleşen kimlikleri `--benzer` ile tek tek geçir ve `--gerekce` ile gerçek kararını yaz. Sessizlik onay sayılmaz.

```text
python -m thesiscreator yeni --seviye yuksek-lisans --yil 2026 --baslik "Uzaktan ekiplerde yazılı geri bildirim" --bolum "İşletme" --etiket "geri bildirim"
python -m thesiscreator durum "tezler/yuksek-lisans/2026/tez-kimligi"
```

`yeni` komutunun döndürdüğü yolu kullan. Öğrencinin bildirdiği kurumu, dili ve kısa kapsamı `--kurum`, `--dil` ve `--ozet` ile künyeye koy. Başlangıçta künye, aşama kaydı ve taslak biçim profili oluşur. Her aşamanın belgelerini [tez dosyaları şablonundan](../sablonlar/TEZ-DOSYALARI.md) oluştur.

## Aşamalar

| Sıra ve sahibi | İş ve inceleme ölçütü | Dosya ve öğrenci kararı |
| --- | --- | --- |
| **konu** · konu analisti | Araştırma sorusu, hedef, kapsam, katkı, takvim ve başarı ölçütü. Lisans için ölçülü soru, yüksek lisans için gerekçeli katkı, doktora için alanla ilişkilendirilmiş özgün katkı. | `kapsam.md`. Öğrenci konu, sınır ve tez türünü seçer. |
| **protokol** · yöntem danışmanı | Araştırma deseni ve uygulanabilir alternatifi, veri erişimi, analiz, pilot, etik ve kurum biçimini karşılaştır ve tanımla. | `protokol.md`, `bicim.json`. Öğrenci planı onaylar. Gerçek katılımcı toplama ilgili yetkili onay ve izin kaydedilene kadar bekler. |
| **kanit** · literatür araştırmacısı ve yöntem danışmanı | Literatürü tara ve karşılaştır, veri toplama koşullarını uygula, analizi yeniden üretilebilir kayda geçir, iddiaları kanıtla eşleştir. | `arama-gunlugu.md`, `kaynaklar.tsv`, `analiz.md`, `iddia-kanit.tsv`. Öğrenci kanıt setini ve sınırlılıkları onaylar. |
| **inceleme** · öğrenci, yazım destek ajanı ve bağımsız hakem | Öğrenci bölümleri yazar. Ajan kurumun izin verdiği desteği ve Word biçimlendirmesini sağlar. Hakem araştırma sorusu, yöntem, kaynaklar, bulgular, katkı ve sınırlılıkları inceler. | `tez.json`, `tez-aday.docx`, `inceleme.md`. Öğrenci bulguların nasıl ele alınacağını ve çözümlerini onaylar. Aday değişirse hakem etkilenen içeriği tekrar inceler. |
| **teslim** · teslim doğrulayıcısı | Kriter bazlı kanıtı, kurum biçimini, Word alanlarını, tüm sayfaları ve dosyanın içeriğini kontrol et. | `dogrulama.md`, `tez-aday.docx`. Öğrenci teslim kararını verir. `teslim` Word dosyasını adaya birebir eşler. |

Yeni teslimlerde [akademik güvenilirlik kayıtları](../docs/ETIK.md) zorunludur. Mevcut aşamalar aynı kalır. Öğrenci tez metnini ve değerlendirmesini üretir, yazım ajanı öneri ve biçim desteği verir. Son aday, öğrenci son okuması ve diğer incelemeler hazır olunca bağımsız etik oturumu güncel bağı denetler. Kritik bulgular nihai onayı durdururken taslak çalışması sürer.

**Rehberli akışta** koordinatör üretim rollerini sırayla üstlenebilir. **Ayrı oturumlu akışta** her uzman kendi aşamasının dosyalarını alır. Doktora, katılımcı araştırması, karma desen ve kapsamlı analiz için ayrı oturumları öner. Hakem ve doğrulayıcı iki seçenek için de üreticiden bağımsız çalışır. Aşama dosyaları yöntem türüne uyarlanır. Örneğin kuramsal tezde analiz kaydı metin korpusu ve çözümleme izi sağlar.

## Devir ve onay

Aşama sonunda çıktı yolunu, kanıtı, belirsizliği, önerilen çözümü ve sıradaki karar sahibini yaz. Bekleyen kararda yalnız o kararı sor. Bağımsız ajanlara yazarın sohbeti yerine dosyaları ver. Öğrenci açıkça onay verdiğinde kişi ve tarihi kaydet.

```text
python -m thesiscreator onayla "tez-yolu" konu --kisi "Öğrenci adı" --tarih 2026-11-23
python -m thesiscreator aday "tez-yolu"
python -m thesiscreator teslim "tez-yolu"
```

Onay doğru sırada girilir. Aşama dosyaları dolu olmalıdır. Komut dosya özetlerini kaydeder. Onaylı dosya değişirse ilerleme durur ve `gerial "tez-yolu" <aşama> --gerekce "…"` ile o aşama ve sonraki onaylar gerekçeleriyle geçmişe taşınır. Önceki `cikti/tez.docx` dosyası yeniden onaylanmış teslim oluşturulana kadar önceki sürümdür.

Kurum zorunlu Word şablonu veriyorsa aday doğrudan o şablonda hazırlanabilir. Komutla dosya üretmek yerine bu dosyayı `tez-aday.docx` olarak kaydet. `tez.json` metnin kaynak sürümünü, `inceleme.md` kurum şablonunda uygulanan işlemleri gösterir. Üniversiteye teslim ve yükleme kararını öğrenci verir.

## Yayımlanmış oranlarla dönem karşılaştırması

Bu desende yeni tez açarken `yeni` komutuna `--yayinlanmis-veri` ekle. Komut `kanit.json`, `inceleme.json` ve `dogrulama.json` için boş çalışma şablonları açar. Aşamalar aynı sırayla ilerler.

1. Konu aşamasında en yakın çalışmayı ve tezin ona ne eklediğini yaz. Protokolde karşılaştırma kuralını ve ayrı raporlamayı gerektiren durumları tanımla.
2. Kanıt aşamasında `kanit.json` dosyasını kaynak ve analiz kayıtlarıyla birlikte doldur. Sürüm 2 için araştırma sorusunu, her göstergenin tanımını ve paydasını, her oranın kaynak satırını ve tam kaynak künyelerini doğrula. `kanit-kontrol` ile girdi denetimini çalıştır. Bülten özeti ile ayrıntılı tablonun tanım ve referans süresi eşleşmesini asıl yayından kontrol et. Yıl, kaynak veya karşılaştırılabilirlik kararı belirsizse o bülteni gerekçesiyle ayrı göster. Gerekçe tablo ve şekil altında görünür. Metinde kullanacağın oran ve farkları sayısal iddia kimliklerine bağla. `onayla kanit` bu dosyayı da onaylanan kayıtlar arasına alır. [Araştırma standardı](../docs/ARASTIRMA.md#yayımlanmış-oranların-doğrulanması)
3. `tez.json` içine üç kanıt bloğunu ve metindeki sayısal iddia kimliklerini yerleştir. `aday` kapakta dönemleri belirtir, ana karşılaştırma ile ayrı bültenlerin tablo ve grafiklerini üretir ve kaynaklarla formülleri eklere yazar. Kimlikli iddiaların dönem ve değerini kanıt kaydından alır. Elle yazılan yüzdeleri kontrol için işaretler. Aday biçimlendirildikten sonra Word alanlarını güncelle. [Alanlar ve örnekler](../sablonlar/TEZ-DOSYALARI.md#kanitjson)
4. `python -m thesiscreator aday-kontrol "tez-yolu"` komutunu çalıştır. Komut dosya özetiyle birlikte kaynak metne göre eklenen, eksilen veya değişen gövde içeriğini ve bağlantıları bildirir. İçerik farkında çıkış kodu 1'dir. Komut dosya ve onay kaydı yazmaz. Hakem son adayı inceler, bulgularını `inceleme.md` dosyasına ve ölçütlerini `inceleme.json` dosyasına yazar. `onayla inceleme` adayın dosya özetini ve içerik eşleşmesini yeniden denetler. Akademik yeterlilik kararı bağımsız hakeme, aşama onayı öğrenciye aittir.
5. Teslim doğrulayıcısı aynı adayı her sayfasıyla inceler. `dogrulama.md` raporuna ek olarak `dogrulama.json` dosyasına kılavuz kaynağını ve sürümünü, incelenen sayfaları, ölçüt kanıtlarını ve adayın dosya özetini yazar. `onayla teslim` yapılandırılmış raporu denetler. Devam eden önceki bir kayıtta şablon eksikse tez klasörüne kopyala. Onaylı biçim profilinde kılavuz sürümü eksikse protokol aşamasında tamamla. [Teslim doğrulama şablonu](../sablonlar/dogrulama.json)

Bu akışla açılan kayıtlar yalnız etkin onayları saklar. Bir kanıt dosyası değiştiğinde `gerial` ile etkilenen aşamayı aç ve gereken onayları yeniden al.

Sürüm 1 kayıtları kendi sözleşmesiyle açılabilir. Yeni yöntem ayrıntılarını ve görsel notlarını mevcut bir kayda eklemek için kanıt aşamasını aç, sürüm 2 alanlarını doldur ve inceleme şablonunu güncelle. Kanıt onayından sonra Word adayını yeniden üret.
