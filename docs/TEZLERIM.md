# Tezlerim

Web ana menüsünde **Tezlerim** bağlantısı hesabın çalışma alanını açar. Başlık ve etiket araması, durum ve tamamlanma filtreleri, ilerleme ve **Devam et** bağlantısı burada yer alır. Devam ekranındaki çalışma dosyaları sıradaki aşamaya göre sıralanır. Düzenleyici değişiklikleri kısa bir beklemeden sonra sunucuya kaydeder. İki cihaz aynı sürümü düzenlerse kayıt durur ve güncel sunucu metni karşılaştırma için gösterilir. Önceki sürümü geri yüklemek yeni bir kayıt oluşturur. Çöp kutusundaki tezler geri yüklenebilir veya açık onayla tüm sürümleriyle silinebilir.

**Sürümü incele** bağlantısı seçilen çalışma dosyasının eski ve güncel metnini yan yana açar. İnceleme sırasında güncel sürüm değişmez. Seçilen sürümde Word çıktısı varsa o sürümün Word dosyası, dönüştürücü yapılandırılmışsa PDF karşılığı da indirilebilir.

## Yerel çalıştırma

Veritabanı ve yedekler için erişimi kısıtlanmış, Git dışındaki bir dizin kullanın. Aşağıdaki örnekte yerel deneme veritabanı Git tarafından yok sayılan mevcut `.build` dizinindedir.

```powershell
New-Item -ItemType Directory -Force .build
python -m thesiscreator.library_cli --db .build/tezlerim.sqlite hesap ogrenci
python -m thesiscreator.library_cli --db .build/tezlerim.sqlite sun --local --origin http://127.0.0.1:8080
```

Tarayıcıda [yerel giriş ekranını](http://127.0.0.1:8080) açın. Hesap yetkili sunucu operatörü tarafından oluşturulur ve parola etkileşimli girilir.

## Tek sunucuda yayınlama

Sunucu bağımlılıklarını `python -m pip install -r requirements-web.txt` ile kurun. `sun --origin https://tez.example` komutunu ayrı bir hizmet hesabıyla çalıştırın. Uygulama yalnız geri döngü arayüzünü dinler. HTTPS ters vekilini bu porta bağlayın. Giriş isteklerine hız sınırı uygulayın ve günlüklerden istek gövdeleri ile çerezleri çıkarın. Veritabanı ve işlem geçici dizini için hizmet hesabına özel izinler verin. Disk şifreleme ve düzenli, şifreli yedek kopyalar kullanın. Her cihaz aynı HTTPS adresi ve hesapla çalışır.

PDF için `sun` komutuna `--soffice <çalıştırılabilir-dosya>` ekleyin. Windows'ta LibreOffice'in `program/soffice.com` komut satırı çalıştırıcısını kullanın. İncelenecek belgelerdeki yazı tiplerini dönüştürme ortamına yükleyin ve dönüştürücü işleminin ağ erişimini sunucu ortamında kısıtlayın. Araç her dönüşümde geçici bir profil kullanır. Bir taslak aday mevcutsa dışa aktarma taslak olarak gösterilir. Geçerli teslim onayı varsa Word indirme onaylı baytları kullanır. PDF, seçili Word sürümünün dönüşümüdür.

## Eski tezleri aktarma

Her doğrulanmış hesap için, yalnız o hesaba ait klasörleri içeren bir arşiv kökü seçin. Karışık bir arşiv varsa kullanıcıya ait tezleri aynı seviye/yıl/tez kimliği dizilimiyle özel bir çalışma alanına kopyalayın. Öğrenci kimliğini künye, başlık veya klasör adından çıkarmayın. Aktarım planındaki hesap ve dosya listesini uygulamadan önce kontrol edin.

```powershell
python -m thesiscreator.library_cli --db .build/tezlerim.sqlite aktarim-planla ogrenci tezler .build/aktarim.json
python -m thesiscreator.library_cli --db .build/tezlerim.sqlite aktar .build/aktarim.json
```

Plan her tezdeki dosyaların SHA-256 özetini ve boş dizinleri kaydeder. Aktarım kaynak, kopya ve kaydedilen sürüm içeriklerini karşılaştırır. Aynı kaynak yolu ve içerikle tekrar çalıştırma aynı kaydı döndürür. Hatalı klasörler raporda görünür. Aktarılan tezler veya hesaba bağlı sürümler kaynak klasörleri değiştirmez. Eski künyede doğrulanmış tarihler bulunmadığında ekran **Bilinmiyor** gösterir. İlk sürüm zamanı aktarım tarihidir.

## Codex ve ANEW çalışması

Yetkili operatör, tez sahibi ve web adresindeki tez kimliğiyle özel çalışma kopyası çıkarabilir. Komut tez yolunu ve taban sürümü bildirir. Codex, öğrenci ve bağımsız inceleme oturumları ilgili aşama dosyalarını bu kopyada işler. Çalışma dizinini Git dışında ve erişim kontrollü tutun.

```powershell
python -m thesiscreator.library_cli --db .build/tezlerim.sqlite cikar ogrenci TEZ_KIMLIGI .build/calisma
python -m thesiscreator --arsiv .build/calisma durum TAM_TEZ_YOLU
python -m thesiscreator.library_cli --db .build/tezlerim.sqlite isle ogrenci TEZ_KIMLIGI TAM_TEZ_YOLU TABAN_SURUM
```

Diğer aşama komutları da aynı `--arsiv` seçeneğini kullanır. Öğrenci onayı, bağımsız inceleme, aday denetimi ve teslim mevcut komut ve belgelerle yürütülür. Taban sürüm değiştiyse işleme komutu çakışma bildirir ve çalışma kopyası elde kalır. Yeni taban sürümle karşılaştırıp birleştirdikten sonra kaydedin.

## Yedek ve geri dönüş

`python -m thesiscreator.library_cli --db .build/tezlerim.sqlite yedekle YENI_YEDEK_YOLU` canlı SQLite yedeği alır ve veritabanı bütünlüğünü denetler. Tez içerikleri ve sürüm işaretçileri aynı veritabanındadır. Yedeği şifreli depoya taşıyın. Geri yüklemeyi önce ayrı bir dizinde deneyin ve hesap, dosya özeti ile sürüm geçmişini doğrulayın. Çöp kutusundan kalıcı silme canlı veritabanı kayıtlarına uygulanır. Eski yedekler kendi saklama süresi boyunca şifreli olarak muhafaza edilir.
