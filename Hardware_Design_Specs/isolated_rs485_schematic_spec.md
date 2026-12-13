# İzole RS-485 arayüzü tasarım şartnamesi

## Kapsam ve varsayımlar

Bu referans, 3,3 V STM32G4 lojik alanını saha kablosundan galvanik olarak ayıran, yarı çift yönlü 2 telli RS-485 arayüzünü tanımlar. Kablo 120 Ω karakteristik empedanslı bükümlü çifttir; nominal veri hızı 921,6 kbit/s, hat uzunluğu saha kurulumuna bağlıdır. Nihai PCB, konektör, kablo, EMC ve emniyet doğrulaması ürünün hedef standartlarına göre yapılmalıdır. Bu veri hızı için 12 Mbit/s sınıfı ISO1430 ve izole DC-DC dönüştürücü kullanılır. ISO3082 200 kbit/s ile sınırlı olduğundan bu hatta uygun değildir. Optokuplörlü alternatifte 6N137 için üç lojik kanala ve karşı tarafta en az 1 Mbit/s sınıfı RS-485 alıcı-vericiye ihtiyaç vardır.

Parça sınıfı ve hız seçimi üretici kaynaklarıyla doğrulanmalıdır: [TI ISO1430](https://www.ti.com/product/ISO1430), [TI ISO3082](https://www.ti.com/product/ISO3082), [RECOM R1SE-0505-R](https://recom-power.com/en/products/dc-dc-converters/dc-dc-unregulated/rec-p-R1SE-0505.html), [Bourns SM712](https://bourns.com/products/diodes/product-detail/diode-arrays/cdsot23-sm712).

## Blok ve bağlantı tanımı

1. STM32 UART_TX → ISO1430 D, UART_RX ← ISO1430 R.
2. STM32 GPIO → ISO1430 DE; `/RE` alıcı etkinleştirme hattı projeye göre bağımsız GPIO veya DE ile birleştirilmiş kontrol kullanır. Yarı çift yönlü aktarımda DE yalnızca DMA TX süresince aktif tutulur; TX tamamlanma kesmesinden sonra son stop bitinin hatta çıkması için veri sayfasındaki gecikme/TC davranışı doğrulanır.
3. ISO1430 lojik beslemesi MCU 3,3 V alanından, bus beslemesi ise izole DC-DC çıkışından sağlanır. İzole tarafta 100 nF seramik kondansatör her IC besleme pininin yakınına, 1–4,7 µF yerel rezerv kondansatörü besleme girişine yerleştirilir. Bariyer altından bakır, via veya ground plane geçirilmez.
4. A/B diferansiyel çifti konektöre kısa ve eş uzunluklu izlerle gider. Kablo ekranı şasi/koruma toprağına konektör girişinde, ürünün EMC stratejisine göre bağlanır; MCU GND ile doğrudan köprülenmez.

## Hat sonlandırması ve kutuplama hesabı

120 Ω sonlandırma, yalnızca fiziksel bus'ın iki ucunda ve A-B arasına yerleştirilir. İki uçtaki 120 Ω paralel olarak sürücünün yaklaşık 60 Ω yük görmesine neden olur. İz uzunluğu ve alıcı kapasitansı ile birlikte sürücünün veri sayfası yük sınırı kontrol edilmelidir; ara düğümlere sonlandırma konmaz.

Boşta diferansiyel durumu belirlemek için tek bir noktada A hattı izole +5 V'a pull-up, B hattı izole GND'ye pull-down ile bağlanır (A/B isimleri bazı üreticilerde ters kullanılabildiğinden alıcı lojik durumu kart üzerinde ölçülerek doğrulanır). İki adet 120 Ω uç sonlandırma varken yaklaşık 60 Ω diferansiyel yük vardır. RPU=RPD=680 Ω seçilirse, ideal boşta diferansiyel gerilim yaklaşık `Vdiff = 5 V × 60/(680+60+680) = 0,211 V` olur. Bu değer alıcı eşik ve gürültü marjı ile uyumluluk açısından ilgili alıcı-verici veri sayfasında doğrulanmalıdır. Daha düşük direnç daha yüksek marj, daha yüksek sürekli akım getirir; birden fazla kutuplama noktası paralel bağlanmamalıdır. Entegre fail-safe özelliği varsa harici direnç ihtiyacı ve giriş eşikleri üretici dokümanına göre yeniden değerlendirilir.

## Koruma ve PCB yerleşimi

- Konektör girişinde SM712 çift yönlü TVS, A/B hatları arasındaki ve ortak moda yönelik darbeleri sınırlandırmak için yerleştirilir. TVS'nin toprak dönüşü kısa ve geniş olmalı; koruma akımı lojik GND'ye akıtılmamalıdır.
- Saha besleme hattı seri sıfırlanabilir PTC sigorta ile korunur. Tutma akımı gerçek hat beslemesinden, DC-DC kalkış akımından ve çevre sıcaklığı düşürme katsayısından seçilir. PTC, A/B sinyal uçlarına seri konmaz.
- TVS, konektörden sonra ilk bileşen; ortak mod bobini kullanılacaksa TVS ile transceiver arasındaki dönüş akımı yolu ve bobin doyumu birlikte incelenir. Transceiver'ın mutlak maksimum A/B gerilimleri aşılmamalıdır.
- A/B izleri diferansiyel çift olarak yönlendirilir; dallanma (stub) kısa tutulur. Sonlandırma konektörün gerçek bus ucunda ve hat çiftinin üzerinde bulunur. ESD akımı bariyer kapasitansı üzerinden MCU alanına taşınmamalıdır.
- MCU tarafı UART, DE ve `/RE` hatlarında seri sönümleme dirençleri için footprint bırakılabilir. Değer, osiloskop ölçümüyle seçilir; üretim değeri ölçüm raporunda sabitlenir.

## Güvenli çalışma ve doğrulama

CRC, framing ve UART hata sayaçları izlenir. 200 ms içinde doğrulanmış heartbeat veya hareket hedefi alınmazsa uygulama `System_EnterSafeState()` çağrısında sürücü enable çıkışlarını pasifleştirmelidir. Donanımda motor sürücü enable girişleri reset/power-up sırasında pasif seviyeye dirençle çekilir; acil durdurma, firmware yürütmesinden bağımsız donanım yolu olmalıdır. Referans firmware'in zayıf (weak) fonksiyonu kart özelindeki güvenli çıkış fonksiyonu ile override edilmelidir.

Üretim öncesi doğrulama: diferansiyel osiloskop probu ile bus uçlarında overshoot/ringing ölçümü, ortak-mod sınırları, ESD/EFT/surge testleri, izolasyon dayanım testi, kablo kopması ve kısa devre senaryoları, en kötü yükte UART hata oranı ve 200 ms watchdog gecikme ölçümü.
