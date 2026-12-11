# ThesisCreator

Konu seçiminden Word teslimine kadar bir akademik araştırma projesini yönetmek için Codex çalışma alanı. Lisans, yüksek lisans ve doktora tezlerine uyarlanır. Öğrenci araştırma kararlarını verir. Ajanlar seçenekleri karşılaştırır, işi üretir, kanıtları inceler ve ilerlemeyi dosyalara kaydeder.

## İlk tez

Python 3.11 veya üzeri bir ortamda:

```text
python -m pip install -r requirements.txt
python -m thesiscreator check
```

Codex'te bu klasörü açın ve **“$tez-baslat. Alanımı ve ilgi alanlarımı sorarak başlayalım.”** yazın. Mevcut bir çalışmayı sürdürmek için **“$tez-devam. Açık tezleri künyelerinden listele.”** yazın. Beceriler erişilemiyorsa aynı istekle `AGENTS.md` dosyasını belirtin. İnceleme veya doğrulama aşamasında **$tez-incele** komutunu temiz bir oturumda kullanabilirsiniz.

İlk görüşmede düzey, kurum, bölüm, tez dili, teslim tarihi, ilgi alanı, veri erişimi ve kurumun yazım kılavuzu sorulur. Ajan uygun konuları özgün katkı, kaynak ve veri erişimi, etik yük, süre ve yöntem açısından karşılaştırıp önerisini gerekçelendirir.

[Akademik güvenilirlik rehberi](docs/ETIK.md) kaynak ve atıf, öğrenci katkısı, yapay zekâ beyanı, etik izin ve bağımsız son incelemeyi açıklar. Yeni tezlerde kayıtlar hazır açılır. Eski açık tezlerde `etik-baslat` kullanılır. [Tasarım analizi](docs/ETIK-TASARIM.md) mevcut kontrollerin nasıl genişletildiğini açıklar.

## VS Code çalışma alanı

Projeyi VS Code'da [ThesisCreator.code-workspace](ThesisCreator.code-workspace) ile açın. Komut paletinde **Tasks: Run Task** seçeneğinden şu görevleri çalıştırabilirsiniz:

- **ThesisCreator: Testleri çalıştır** tam çalışma alanı kontrolünü başlatır.
- **ThesisCreator: Kanıt girdilerini kontrol et** yayımlanmış veri girdilerini onay öncesinde denetler ve dönemleri özetler.
- **ThesisCreator: Word adayını kontrol et** belirtilen tez klasöründeki Word adayını kaynak dosyalarıyla karşılaştırır.
- **ThesisCreator: GitHub main dalına gönder** yerel `main` dalında değişiklikler commit edilmişse tam testleri çalıştırır ve test edilen commit'i `origin/main` dalına gönderir.

Görevler için `python` (3.11+) ve `git` komutlarının VS Code ortamında kullanılabilir olması gerekir. Gönderme görevi Git'in mevcut GitHub oturumunu kullanır.

## Klasörler ve komutlar

| Yer | İçerik |
| --- | --- |
| [tezler/](tezler/KUNYE.md) | Katalog, seviye künyeleri ve açılan tezlerin yıl klasörleri |
| [workflows/](workflows/TEZ.md) | Aşamalar, görüşme, dosya devri ve onaylar |
| [docs/](docs/ROLLER.md) | Ajan rolleri, araştırma ve Word standartları |
| [sablonlar/](sablonlar/TEZ-DOSYALARI.md) | Araştırma kayıtları, biçim profili ve Word girdisi |
| [Referans analizi](docs/REFERANS-ANALIZI.md) | ANEW arşivinin analizi ve tez sürecine uyarlaması |

```text
python -m thesiscreator katalog
python -m thesiscreator ara "Okul aidiyeti" --etiket "liseye geçiş" --bolum "Eğitim Bilimleri"
python -m thesiscreator kanit-kontrol "tez-yolu"
python -m thesiscreator aday-kontrol "tez-yolu"
python -m thesiscreator --help
```

`yeni` ile açılan çalışma `tezler/<seviye>/<yıl>/<tez-kimliği>` altında yaşar. `durum` sıradaki aşamayı gösterir. `aday` düzenlenebilir Word dosyası hazırlar. Aşamalar için `onayla` kullanılır. `teslim` onaylanan Word adayının aynısını `cikti/tez.docx` olarak kopyalar.

`aday-kontrol` Word dosyasını yazmadan metin, tablo, bağlantı ve görsel farklarını gösterir. Yayımlanmış oranlarla dönem karşılaştırması için `yeni --yayinlanmis-veri` kullanın. Bu akışta Word, onaylı kanıttan dönem sonuçlarını, hesap eklerini ve metne bağlanan sayısal iddiaları üretir. İnceleme ve teslim doğrulaması aynı adayın dosya özetine bağlanır. [Yayımlanmış veri iş akışı](workflows/TEZ.md#yayımlanmış-oranlarla-dönem-karşılaştırması)

Yıl klasörleri ve içerikleri Git dışında tutulur. Başka bir bilgisayara geçerken tez klasörlerini erişimi kontrollü bir yedekten geri yükleyin.

## Tezlerim web modülü

Tek sunucuda hesaplara ait tezleri listelemek, düzenlemek, sürüm geçmişini görmek ve eski klasörleri aktarmak için [Tezlerim kurulum ve işletim kılavuzunu](docs/TEZLERIM.md) kullanın. Modül aynı katalog ve aşama kurallarını kullanır. Var olan komut satırı çalışma alanı da doğrudan kullanılabilir.
