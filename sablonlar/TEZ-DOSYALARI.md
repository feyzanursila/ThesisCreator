# Tez kayıtları şablonu

Aşağıdaki başlıkları gerektiği aşamada tezin klasörüne kopyala ve gerçek bilgilerle doldur. Yönteme uygulanmayan ölçüt için gerekçe ve eşdeğer kanıt belirt.

## kapsam.md

- Düzey, kurum/enstitü, bölüm, tez dili, takvim ve danışman beklentisi
- Problem, soru, amaç ve katkı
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

## tez.json

[Örnek girdi](tez.json) ve [Word standardına](../docs/WORD.md) göre çalış. `paragraf` ve `kaynak` blokları `metin` veya `parcalar` dizisi alır. Parçada `metin`, isteğe bağlı `italik` ve `kalin` vardır. `altbaslik` düzey 2 veya 3 alır. `tablo` başlık, sütun ve satır dizisi alır. `sekil` için `dosya`, `baslik`, `alternatif_metin` ve isteğe bağlı `genislik_cm` verilir.

## inceleme.md

Hakem, oturum ve aday sürümünü yaz. Her bulguda önem, tez konumu, kanıt, etkisi ve önerilen çözüm yer alsın. Öğrenci `düzelt`, `gerekçeyle kapat` veya `araştır` kararını verir. Düzeltme kanıtı ve yeniden inceleme kaydı aynı bulguya bağlanır. Açık ciddi bulguları teslim aşamasından önce çöz.

## dogrulama.md

Doğrulayıcı, oturum, tarih ve aday dosyasını belirt. Her ölçüt için kılavuz veya protokol maddesi, aday sayfası, gözlem veya komut, sonuç ve kalan engeli yaz. Güncellenen Word alanları ile görsel olarak incelenen sayfa aralığını kaydet.
