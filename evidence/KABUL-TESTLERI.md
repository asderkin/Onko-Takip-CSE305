# Sprint 1 kabul testleri

11 Aralık 2026. Yerel Python sunucusu, SQLite ve Windows OCR (`tr`) örnek verilerle çalıştırıldı. Microsoft Edge'de 390 px genişlikte gezinme, OCR ve kayıt akışı gerçek yerel sunucuya bağlanarak sınandı.

| Hikâye | Gözlenen sonuç |
|---|---|
| US01 | Ana ekran → Profil → Ana ekran ve Ana ekran → Kayıtlar → Ana ekran akışlarında aktif profil korundu. 390 px genişlikte yatay taşma olmadı. |
| US02 | Sunucu aynı SQLite dosyasıyla yeniden başlatılınca düzenlenen ad ve yaş okundu. |
| US02 | İki profile birer ayrı belge kaydedildi. Her liste yalnız kendi belgesini döndürdü. Diğer profilin belge ve görsel adresleri HTTP 404 döndürdü. |
| US03 | Windows OCR örnek PNG ve JPG görsellerindeki metni okudu. Onay öncesi belge listesi boştu. |
| US03 | PNG çıktısındaki `DEMO-OOI`, kaynak görseldeki `DEMO-001` değerine düzeltildi. Sunucu yeniden başladığında düzeltilmiş metin ve bayt düzeyinde aynı orijinal resim geri geldi. |
| US03 | Boş görsel tekrar deneme mesajı üretti. Bir sonraki geçerli görsel okundu. Geçersiz görsel verisi reddedildi. |

Tarayıcı testine ek olarak JPG desteği ve sunucu yeniden başlatma senaryoları yerel API üzerinden doğrulandı. Kabul ölçütleri ve test sonuçları [Onkoloji panosundaki](https://trello.com/b/djZo9IZT/onkoloji) üç kartta kayıtlı. Kartlar **Code Review / Testing** sütununda ekip incelemesini bekliyor.
