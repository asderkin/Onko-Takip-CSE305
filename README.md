# Onko-Takip · CSE305 Assignment 4 · Sprint 2

Sprint 1, ikinci ödevdeki US01–US03 kapsamını çalıştırır. Mobil ekran boyutlarına uyumlu arayüz bilgisayarınızdaki tarayıcıda açılır. Veriler SQLite ile, OCR işlemi Windows OCR veya Tesseract ile yerelde çalışır. Örnek belgeler kurgusaldır.

## Kurulum ve açma

1. ZIP dosyasını bir klasöre çıkarın.
2. **Python 3.10 veya üzeri** kurulu olmalı. Python paketi kurmak gerekmez.
3. **Windows 10/11:** `Baslat.bat` dosyasını açın veya `py -3 app.py --open` komutunu çalıştırın. Tesseract kuruluysa uygulama onu kullanır. Aksi durumda Windows'un yerleşik OCR'ı kullanılır. OCR dili bulunamadığında Windows Ayarları'ndaki Dil ve Bölge bölümünden Türkçe veya İngilizce için optik karakter tanıma özelliği eklenebilir.
4. **Tesseract ile çalıştırma:** İngilizce (`eng`) veya Türkçe (`tur`) dil verisi gereklidir. Windows'ta Tesseract PATH'te, varsayılan Program Files klasöründe veya `ONKO_TESSERACT` ortam değişkeniyle belirtilen tam yolda aranır. macOS/Linux için Tesseract'ı PATH'e ekledikten sonra `python3 app.py --open` komutunu çalıştırın.

Tarayıcı kendiliğinden açılmazsa [http://127.0.0.1:8000](http://127.0.0.1:8000) adresine gidin. Terminali açık tutun. 8000 portu kullanımdaysa komuta `--port 8001` ekleyin. Uygulamayı kapatmak için terminalde Ctrl+C kullanın.

İlk açılışta `data/onko-takip.sqlite3` oluşur. Aynı klasörden yeniden açtığınızda bilgiler korunur. Uygulama tek bilgisayarda ders demosu içindir. Profil seçici, kayıtları düzenler. Kullanıcı girişi, şifreleme ve cihazlar arası eşitleme bu sürümün kapsamı dışındadır. Demoda örnek veriler kullanın.

## Sprint 2 demosu

1. Örnek profil oluşturun. Kayıtlar ekranından önce samples/2026-12-12.png, ardından samples/2026-11-10.png dosyasını okuyun. Her seferinde görseldeki tarihi girin ve metni düzeltin.
2. Ölçüm 12,5 mm ve Göğüs ??? satırlarını doğrulayıp kaydedin. Kasım raporu Aralık raporundan önce görünür. İkisini de açın ve görselleri karşılaştırın. Türkçe terim rehberi ölçüm birimini açıklar ve soru işaretli satırı işaretler. Bu özellik sınırlı bir yerel sözlüktür.
3. Test için proje klasöründe python test_sprint.py çalıştırın. Windows OCR yoksa ilgili test atlanır. Eski veritabanının bir kopyasını --db ile açarsanız tarihsiz kayıtlar sonda listelenir.

## Sprint 1 demosu

1. **Ana ekran → Profil oluştur.** Örnek bir ad ve yaş girin. Profil ve Kayıtlar ekranlarına geçip ana ekrana dönün. Aktif profil üst menüde korunur (**US01**).
2. **Kayıtlar → Rapor ekle → Örnek raporu kullan.** Alternatif olarak `samples/sample-report.png` dosyasını seçip **Metni oku** düğmesine basın. OCR metni ve asıl görsel aynı ekranda açılır (**US03**).
3. Görseldeki hasta kodunun `DEMO-001` olduğunu kontrol edin. OCR motoru farklı okuduysa kodu düzeltin. Test için bir rapor tarihi girin. **Onayla ve kaydet** düğmesine basın. Raporu **Kayıtlar** üzerinden tekrar açın.
4. **Profil → Yeni profil oluştur** ile ikinci örnek profili ekleyin. Bu profilin Kayıtlar ekranı boş görünür. İlk profile dönün ve adını değiştirin. Sunucuyu kapatıp yeniden çalıştırın. Düzenlenen ad, orijinal görsel ve düzeltilmiş metin kalır (**US02**, **US03**).
5. `samples/unreadable.png` dosyasını yükleyip **Metni oku** düğmesine basın. Tekrar deneme uyarısı görünür. Uyarıdan sonra okunabilir raporu yeniden yükleyebilirsiniz (**US03**).

## Dosyalar

- `app.py` yerel sunucu, SQLite veri modeli ve OCR çağrısı.
- `windows-ocr.ps1` Windows yerleşik OCR bağlantısı.
- `static/` mobil uyumlu ana ekran, profil ve kayıt arayüzleri.
- `samples/` okunabilir örnek ve tekrar deneme testi için boş görsel.
- `evidence/` örnek verilerle doğrulanan senaryolar ve test kapsamı.

