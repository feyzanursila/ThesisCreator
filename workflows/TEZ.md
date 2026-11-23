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
| **inceleme** · tez yazarı ve bağımsız hakem | Bölümleri üret, Word adayını hazırla ve alanlarını güncelle. Hakem araştırma sorusu, yöntem, kaynaklar, bulgular, katkı ve sınırlılıkları inceler. | `tez.json`, `tez-aday.docx`, `inceleme.md`. Öğrenci bulguların nasıl ele alınacağını ve çözümlerini onaylar. Aday değişirse hakem etkilenen içeriği tekrar inceler. |
| **teslim** · teslim doğrulayıcısı | Kriter bazlı kanıtı, kurum biçimini, Word alanlarını, tüm sayfaları ve dosyanın içeriğini kontrol et. | `dogrulama.md`, `tez-aday.docx`. Öğrenci teslim kararını verir. `teslim` Word dosyasını adaya birebir eşler. |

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
