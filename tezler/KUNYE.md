# Tez arşivi künyesi

Arşiv eğitim seviyesi, yıl ve tez kimliğiyle düzenlenir. `python -m thesiscreator katalog` kayıtların künye özetini verir. `ara` yalnız tez künyelerinden başlıkları ve anahtar kelimeleri karşılaştırır.

- [Lisans](lisans/KUNYE.md)
- [Yüksek lisans](yuksek-lisans/KUNYE.md)
- [Doktora](doktora/KUNYE.md)

`tezler/<seviye>/<yıl>/KUNYE.md` ilk kayıtla oluşur. Tez klasöründeki `KUNYE.json` kimliği, başlığı, bölümü, düzeyi, yılı, etiketleri ve girildiğinde kurumu, tez dilini, kısa kapsamı ve benzer kayıt kararını içerir. Katalog aşama özetini `durum.json` üzerinden bulur. Bu işlemler tez metnini ve kaynak dosyalarını açmaz.
