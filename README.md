# ElFare

Tek elinle imleci taşıyabilir, nesne sürükleyebilir, sol veya sağ tıklayabilir, sayfayı kaydırabilir ve fare kontrolüne ara verebilirsin. ElFare, görüntüyü bilgisayarında işleyen ücretsiz bir Linux uygulamasıdır. Hesap veya API anahtarı gerekmez.

[Hata bildir](https://github.com/kaanastro/ElFare/issues/new?template=bug_report.md) · [Özellik öner](https://github.com/kaanastro/ElFare/issues/new?template=feature_request.md) · [MIT lisansı](LICENSE)

## Kurulum

**Debian 13 x86-64, Python 3.13 ve GNOME X11** üzerinde test edildi. Masaüstü kontrolü X11 ve XTest gerektirir. Wayland oturumunda yalnızca önizleme çalışır.

> **Windows ve macOS şu anda desteklenmiyor.** Projeyi MIT lisansı kapsamında bu sistemlere kendiniz uyarlayabilirsiniz. `gestures.py` içindeki hareket tanıma mantığını yeniden kullanabilirsiniz. Uyarlama için X11 tabanlı fare kontrolünü ve Linux’a özgü kamera erişimini hedef işletim sistemine göre değiştirmeniz, kurulum betiklerini de güncellemeniz gerekir.

Bir terminalde şu komutları çalıştır. Yalnızca sistem paketleri için yönetici izni gerekir.

```bash
sudo apt update
sudo apt install git curl ca-certificates python3-venv python3-gi python3-gi-cairo gir1.2-gtk-3.0 libgl1 libx11-6 libxtst6
git clone https://github.com/kaanastro/ElFare.git
cd ElFare
sh Kur.sh
sh Baslat.sh
```

ZIP ile indirdiysen arşivi açıp proje klasöründe `sh Kur.sh` ve ardından `sh Baslat.sh` çalıştır.

Kurulum, Python paketlerini proje içindeki `.venv` klasörüne kurar. Google'ın [MediaPipe Hand Landmarker](https://ai.google.dev/edge/mediapipe/solutions/vision/hand_landmarker/python) [modelini](https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task) indirir ve [SHA-256 değerini](SHA256SUMS) doğrular. Sonraki açılışlarda yalnızca `sh Baslat.sh` yeterli.

## İlk deneme

1. `Baslat.sh` dosyasına sağ tıklayıp **Program olarak çalıştır** seçeneğini kullan. Terminalden de bu klasörde `sh Baslat.sh` çalışır.
2. Kameraya tek elini göster. Bileğin ve parmak uçların görünsün. Görüntü ayna gibi davranır. İlk açılışta yalnızca görüntüdeki beyaz imleç hareket eder.
3. Hareketleri dene. Tanınan hareketin satırı yeşil yanar. Gerçek fare için pencere açık ve odaktayken **F8** tuşuna bas veya **Fareyi etkinleştir** düğmesini kullan.
4. **Esc** tuşu başka bir uygulamadayken de fare kontrolünü durdurur ve sürüklemeyi bırakır. Kamera önizlemesi açık kalır. Kamerayı da kapatmak için **Kamerayı kapat** düğmesini kullan veya pencereyi kapat.

| Hareket | Nasıl yapılır? | Sonuç |
| --- | --- | --- |
| İmleci taşı | Avucunu kameraya çevir. Başparmağın dahil beş parmağını aç ve elini hareket ettir. | İmleç elinle aynı yönde ilerler. |
| Tut ve sürükle | İmleci hedefe getir. Başparmak ve işaret parmağının uçlarını birleştir. Diğer üç parmağını rahatça açık tut. | İmleç önizlemede sarıya dönünce elini taşı. Bırakmak için parmak uçlarını ayır. |
| Tek sol tık | Elini sabit tut. İşaret parmağını kameraya doğru büküp düzelt, hemen bir kez daha büküp düzelt. | İkinci doğrultmada bir kez tıklar. Önizlemede yeşil halka çıkar. |
| Sağ tık | Sadece başparmağını yukarı kaldırıp yaklaşık 0,4 saniye sabit tut. | Bir kez sağ tıklar. Önizlemede mavi halka çıkar. Yeniden tıklamak için önce elini aç. |
| Sayfayı kaydır | Başparmağını avucunun içine katla, diğer dört parmağın açık kalsın. Elini yukarı veya aşağı hareket ettir. | İmleç yerinde kalır. Elin durduğunda kaydırma da durur. İmleci tekrar taşımak için başparmağını aç. |
| Duraklat ve devam et | Yumruğunu 1 saniye sabit tut. Devam etmek için elini açıp tekrar 1 saniye yumruk yap. | Masaüstü kontrolü geçici olarak durur. Önizlemede yalnızca denemeyi duraklatır. |

**Sürükleme ipucu** — Küçük bir nesneyi iki parmağınla alır gibi yap. Yumrukla karışmaması için diğer üç parmaktan en az biri açık olmalı. Parmaklarını ayırırken elini bir an sabit tut.

**Tıklama ipucu** — Diğer parmaklarını açık bırakabilir veya yalnızca işaret parmağını kaldırabilirsin. İki büküş boyunca diğer parmaklarının duruşunu koru. İşaret parmağını başparmağına değdirmeden bük. İlk düzeltmeden sonra ekranda “1 / 2” görünür. İkinci büküşe yaklaşık yarım saniye içinde başla. Parmağın yeterince bükülmüyorsa **Bükme hassasiyeti** ayarını artır.

**İmleci yeniden konumlandırma** — Hareket elinin konumundaki değişimi izler. Hareket alanın biterse elini kısaca yumruk yap, rahat bir yere getir ve tekrar aç. Hızı önizlemenin altındaki kaydırıcıyla ayarlayabilirsin.

**Kontrolü kapatma** — Yumrukla duraklatınca kameranın çalışması sürer. **Esc** ile fare kontrolünü kapatırsan hiçbir el hareketi masaüstü kontrolünü yeniden etkinleştiremez. Bunun için ElFare penceresinde **F8** veya **Fareyi etkinleştir** düğmesini kullan.

## Kamera ve gizlilik

- Görüntü bilgisayarda işlenir. Uygulama görüntü veya el koordinatlarını diske kaydetmez, internete göndermez. Çalışma sırasında ağ bağlantısı gerekmez.
- Desteklenen kameralarda **Sabit kare hızı** otomatik pozlamanın kare hızını düşürmesini geçici olarak engeller. Hedef 640 × 480 çözünürlükte 30 kare/sn. Karanlıkta bu seçeneği kapatabilir veya elini önden aydınlatabilirsin. Kamera normal şekilde kapatıldığında önceki ayar geri yüklenir.
- El kısa süre kaybolduğunda sürükleme bırakılır. Görüntü akışı takılırsa fare kontrolü durur. Üç dakika boyunca el algılanmazsa kamera kapanır. Yeniden açmak için **Kamerayı aç** düğmesini kullan.
- Esc kontrolü için fare etkinken X11'in anlık tuş durumundaki Esc biti okunur. Uygulama tuş geçmişi tutmaz. Esc açık olan diğer uygulamaya da ulaşabilir.
- Aynı anda yalnızca bir el göster. Başka bir kamera için önce açık pencereyi kapat, sonra örneğin `sh Baslat.sh --kamera 2` komutunu kullan.

## Katkıda bulun

[Issues](https://github.com/kaanastro/ElFare/issues) üzerinden hata bildirebilir veya geliştirme önerebilirsin. Hata bildirirken işletim sistemini, oturum türünü ve sorunun tekrarlanması için gereken adımları ekle. Kamera görüntüsü paylaşman gerekmez. Herkese açık raporlarda kişisel bilgileri gizle.

Kod değişiklikleri için depoyu çatalla ve ayrı bir dalda çalış. Kamera ya da fare erişimi gerektirmeyen testleri çalıştırıp sonucu pull request açıklamasına ekle.

```bash
python3 -B -m unittest test_gestures -v
```

## Lisans

ElFare kaynak kodu [MIT](LICENSE) lisansı altındadır. Harici model ve üçüncü taraf bağımlılıkları kendi lisanslarına tabidir.

## Geliştirme notu

ElFare, GPT 6.3 Astra ile üretilmiştir.
