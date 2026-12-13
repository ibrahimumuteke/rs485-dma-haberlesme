# Endüstriyel RS-485 DMA Haberleşme Sistemi

[![Protokol](https://img.shields.io/badge/protokol-RS--485-blue)](https://en.wikipedia.org/wiki/RS-485)
[![Firmware](https://img.shields.io/badge/firmware-STM32G4%20HAL-03234B)](https://www.st.com/en/microcontrollers-microprocessors/stm32g4-series.html)
[![Python](https://img.shields.io/badge/python-3.10%2B-3776AB)](https://www.python.org/)

Raspberry Pi sınıfı bir ana bilgisayar ile STM32 tabanlı motor/BMS kontrolcüsü arasında, gürültülü saha koşullarına dayanıklı seri haberleşme için örnek bir uçtan uca referans projedir. DMA tabanlı UART alımı, IDLE Line olayları, CRC-16-CCITT ile korunan ikili çerçeveler, watchdog tabanlı emniyet zaman aşımı, Python master sürücüsü ve sinyal bütünlüğü simülasyonu içerir.

> 🤖 **Yapay zekâ desteği:** Bu projenin kodu ve belgeleri OpenAI Codex ile üretildi; derleme ve testlerde Claude'dan yararlanıldı. Öğrenme ve referans amacıyla paylaşılıyor.

> **Mühendislik kapsamı:** Bu depo bir referans tasarımdır. **Gerçek donanım üzerinde henüz denenmedi**; sertifikalı ürün veya doğrulanmış PCB değildir. STM32Cube HAL sürümü ve MCU projesi hedef karta göre seçilir. Motor enable pinlerinin güvenli seviyesi, transceiver besleme/lojik uyumu, izolasyon, EMC ve saha kablosu ürün düzeyinde doğrulanmalıdır. `System_EnterSafeState()` uygulaması kartın gerçek sürücü enable çıkışlarını pasifleştirecek şekilde güçlü bir uygulama tarafından override edilmelidir.

## Problem ve mimari

Yüksek akımlı step motor sürücüleri, PWM kenarları ve uzun kablo demetleri UART'ın ortak referansını bozabilir. Çıplak TTL UART tek uçludur, kısa bağlantı ve ortak toprak varsayar; ground bounce veya ortak mod darbeleri alıcı eşiğini aşabilir. RS-485 diferansiyel sürüşü ortak mod bozuculara karşı daha dayanıklı bir fiziksel katman sağlar. Galvanik izolasyon, MCU ile saha kablosu arasındaki ground loop ve darbe akımlarını azaltır. DMA ve IDLE Line alımı CPU'yu her bayt için kesmeye gerek bırakmadan veri toplar. CRC ise çerçeve bozulmasını algılar; emniyet zaman aşımı da iletişim kaybında hareketi durdurur.

```mermaid
flowchart LR
    Pi["Raspberry Pi / Linux"] -->|"PySerial · paket · CRC"| USB["USB-UART / RS-485 dönüştürücü"]
    USB -->|"A/B bükümlü çift"| TVS["TVS · kutuplama · 120 Ω"]
    TVS --> ISO["Galvanik izolasyon + RS-485"]
    ISO --> UART["STM32G4 UART · DMA circular"]
    UART --> RB["IDLE olaylı ring buffer"]
    RB --> FSM["Byte FSM · CRC-16-CCITT"]
    FSM --> SAFE["Watchdog · 200 ms failsafe"]
    SAFE --> MOT["Pan-Tilt sürücüleri / BMS"]
```

## Depo içeriği

| Yol | İçerik |
|---|---|
| `Firmware_STM32_DMA/Inc` ve `Src` | STM32F1/F4/G4 HAL seçici, DMA ring buffer, paket FSM ve watchdog kaynakları |
| `Host_Python_Driver/comm_master.py` | PySerial sürücüsü, paketleyici, CRC ve stream ayrıştırıcısı |
| `Host_Python_Driver/telemetry_simulator.py` | Tekrarlanabilir gürültü/bit hatası enjeksiyonu ve 10.000 çerçeve testi |
| `Host_Python_Driver/test_protocol_unit.py` | CRC sınırları, paketleme ve yeniden eşzamanlama testleri |
| `Signal_Integrity_Sim/` | Python dalga şekli karşılaştırması ve LTspice netlisti |
| `Hardware_Design_Specs/` | İzole arayüz tasarım şartnamesi ve BOM |

## Binary çerçeve

| Alan | Boyut | Açıklama |
|---|---:|---|
| SOF | 2 bayt | `AA 55` |
| CMD_ID | 1 bayt | Komut kodu |
| LEN | 1 bayt | 0–64 arası yük uzunluğu |
| PAYLOAD | 0–64 bayt | Komuta özel, packed little-endian alanlar |
| CRC16 | 2 bayt | CRC-16-CCITT, düşük bayt önce |

CRC kapsamı `CMD_ID + LEN + PAYLOAD` baytlarıdır; başlangıç `0xFFFF`, polinom `0x1021`, yansımasızdır. `123456789` girişinin kontrol değeri `0x29B1`'dir. UART hattındaki çok baytlı tamsayılar little-endian'dır. Float alanları IEEE-754 binary32 kabul edilir ve STM32 hedef derleyicisinde bu ABI doğrulanmalıdır.
Parser üç komutun kimliğini ve beklenen payload uzunluğunu doğrular; bilinmeyen komut veya yanlış boyutlu yük CRC kontrolüne geçmeden reddedilir.

| Komut | ID | Payload düzeni |
|---|---:|---|
| `CMD_SET_PAN_TILT_TARGET` | `0x10` | `float pan_deg, float tilt_deg, float max_vel` (12 B) |
| `CMD_BMS_TELEMETRY_REPORT` | `0x20` | `uint16 cell1_mv, uint16 cell2_mv, int16 current_ma, uint8 soc_percent, uint8 status_flags` (8 B) |
| `CMD_HEARTBEAT` | `0x30` | `uint32 uptime_ms, uint8 system_state` (5 B) |

Yük baytları C tarafında `packed` struct ile temsil edilir. ARM hedefinde hizasız alan erişim davranışı derleyici ve çekirdek ayarlarıyla doğrulanmalı; gerekiyorsa yük baytlarını `memcpy` ile yerel hizalı değişkene alınmalıdır. Komut çözümlemesinde alınan payload uzunluğu komuta özel beklenen uzunlukla karşılaştırılmalıdır.

```mermaid
stateDiagram-v2
    [*] --> STATE_WAIT_SOF1
    STATE_WAIT_SOF1 --> STATE_WAIT_SOF2: AA
    STATE_WAIT_SOF2 --> STATE_CMD: 55
    STATE_WAIT_SOF2 --> STATE_WAIT_SOF2: AA
    STATE_WAIT_SOF2 --> STATE_WAIT_SOF1: diğer
    STATE_CMD --> STATE_LEN: komut baytı
    STATE_LEN --> STATE_PAYLOAD: LEN 1..64
    STATE_LEN --> STATE_CRC: LEN 0
    STATE_LEN --> STATE_WAIT_SOF1: LEN > 64 / framing hata
    STATE_PAYLOAD --> STATE_CRC: LEN bayt tamamlandı
    STATE_CRC --> STATE_CRC: CRC düşük bayt
    STATE_CRC --> STATE_WAIT_SOF1: CRC yüksek bayt / paket veya hata
```

Parser her byte için sabit ve sınırlı iş yapar; bloklamaz, dinamik bellek ayırmaz. CRC hatasında sayaç artırılır ve bir sonraki SOF aranır. Hatalı uzunluk çerçeveyi terk eder.

## STM32 DMA ve failsafe entegrasyonu

`UartDmaRingBuffer_Init()` öncesinde UART, DMA ve GPIO saatleri/handle'ları STM32CubeMX veya proje kodu tarafından hazırlanmalıdır. RX DMA kanalını circular moda alın. Fonksiyon `HAL_UARTEx_ReceiveToIdle_DMA()` başlatır; HAL'in RX event callback'i DMA tamponundaki yeni aralığı ring buffer'a aktarır. Uygulama ana döngüsü `UartDmaRingBuffer_Read()` ile veriyi alıp byte-byte `CommParser_Feed()` çağırır. DMA buffer ve ring buffer boyutları artırılabilir; ISR içinde yalnızca kopyalama yapılır, paket işleme ana bağlamda kalır.

`UartDmaRingBuffer_Transmit()` DE'yi etkinleştirip DMA TX'i başlatır; `HAL_UART_TxCpltCallback()` DE'yi kapatır. HAL callback sembolleri projede tek bir yerde tanımlanmalıdır; projede zaten bu callback'ler varsa yönlendirmeyi mevcut callback içine ekleyin. RS-485 transceiver'in DE polaritesi ve son stop bitinden sonra disable zamanlaması osiloskopla kontrol edilmelidir. RX callback'inin HT/TC/IDLE event davranışı kullanılan STM32 HAL sürümüne bağlı olduğundan dairesel tampon sarma ve uzun süreli yoğun trafik hedef HAL'de doğrulanmalıdır.

`CommParser_Feed()` geçerli paket döndürdüğünde `FailsafeWatchdog_ProcessPacket()` çağrılır; yalnızca geçerli CRC'li heartbeat veya doğru uzunluktaki hareket komutu timer'ı yeniler. Periyodik ana döngüden `FailsafeWatchdog_Poll()` çalıştırılır. 200 ms geçerli güvenlik paketi yoksa `System_EnterSafeState()` devreye girer. `FailsafeWatchdog_Refresh()` IWDG'yi besler; yalnızca sistemin sağlık şartları sağlanmışsa çağrılmalıdır. Donanım motor enable girişlerini reset sırasında pasif seviyede tutmalı, acil durdurma güvenliği yalnızca firmware'e bırakılmamalıdır.

## Donanım sinyal bütünlüğü

Önerilen saha hattı 120 Ω diferansiyel bükümlü çifttir; yalnızca fiziksel bus uçlarına A-B arasına 120 Ω konur. Kutuplama, tek noktada ve izolasyonun saha tarafında uygulanır. Şartname örneğinde 5 V saha beslemesi ve iki 680 Ω direnç için çift uç sonlandırma eşdeğeri 60 Ω kabul edilerek yaklaşık 0,211 V boşta fark hesaplanmıştır; alıcı eşik marjı transceiver veri sayfası ve toleranslarla yeniden doğrulanmalıdır. BOM'da 921,6 kbit/s hızını karşılayan 12 Mbit/s sınıfı ISO1430 seçilmiştir; ISO3082'nin 200 kbit/s sınırı bu hat hızını karşılamaz. [ISO1430 ürün sayfası](https://www.ti.com/product/ISO1430), [RECOM R1SE serisi](https://recom-power.com/en/products/dc-dc-converters/dc-dc-unregulated/rec-p-R1SE-0505.html). Konektör yakınındaki SM712 TVS, ESD akımını saha tarafında sınırlar. PTC yalnızca saha besleme kolundadır. Yerleşim, kablo topolojisi ve gerçek EMC testleri simülasyon grafiğiyle ikame edilemez.

![Sonlandırılmamış ve 120 Ω sonlandırılmış RS-485 sinyal bütünlüğü karşılaştırması](Signal_Integrity_Sim/signal_integrity_comparison.png)

Grafik `transmission_line_ringing_sim.py` ile üretilir. Bu, dalga şekli sezgisi veren basitleştirilmiş bir davranış modelidir; üretici SPICE modelleri ve ölçüm yerine geçmez. `rs485_line_analysis.cir` LTspice'ta doğrudan çalıştırılabilir: aynı sürücüyle sonlandırılmamış ve 120 Ω ile sonlandırılmış 20 m'lik iki ideal hattı karşılaştırır. ±2 V kaynakta alıcı ucundaki tepe gerilim sonlandırmasız hatta yaklaşık 4,5 V, sonlandırılmış hatta yaklaşık 1,6 V çıkar.

## Kurulum ve çalıştırma

Python 3.10 veya üzeri gerekir. Grafik scripti NumPy ve Matplotlib kuruluysa bunlarla çalışır; bu paketler yoksa standart kütüphane ile aynı PNG çıktısını üretir. PySerial gerçek seri port sürücüsü için gereklidir.

```bash
python -m pip install numpy matplotlib pyserial
python Signal_Integrity_Sim/transmission_line_ringing_sim.py
python -m unittest discover -s Host_Python_Driver -p "test_protocol_unit.py" -v
python Host_Python_Driver/telemetry_simulator.py
```

Simülatör sabit tohumla 10.000 Pan-Tilt ve BMS çerçevesi üretir; rastgele bit bozulması, byte kaybı ve EMI baytları uygular. Bozulmuş çerçevelerin CRC/framing nedeniyle reddedilmesini ve yanlış kabul sayısını raporlar. Gürültü rastgele olduğundan farklı tohumlarda sonuçlar değişir; sıfır yanlış kabul sonucu bu protokolün hata olasılığını mutlak sıfır yapmaz. Hat verimliliği simülatörde çerçeve baytlarının toplam kanala oranı olarak verilir.

Gerçek porttan heartbeat göndermek için sürücü örneği:

```python
from comm_master import Rs485Master

master = Rs485Master("/dev/ttyUSB0", baudrate=921600)
try:
    master.set_pan_tilt_target(15.0, -5.0, 30.0)
    master.send_heartbeat(1250, system_state=1)
finally:
    master.close()
```

Windows'ta port adı `COM3` gibi verilir. Raspberry Pi ile STM32 kartı arasında fiziksel izolasyonlu RS-485 dönüştürücü ve ortak protokol ayarları gerekir.

## Firmware derleme notu

`stm32_hal_port.h`, `STM32F1xx`/F103 parça makroları, `STM32F4xx`/F4 parça makroları veya `STM32G4xx`/G4 parça makrolarına göre doğru HAL üstbilgisini seçer. Örneğin STM32F103 için Cube projesinin cihaz makrosu `STM32F103xB` olmalıdır. ST'nin F1, F4 ve G4 HAL UART sürücülerinde `HAL_UARTEx_ReceiveToIdle_DMA()` desteği bulunur; kullanılacak Cube HAL sürümü bu API'yi içermelidir. Kaynaklar yine de tek başına bağımsız bir firmware projesi değildir: uygun STM32Cube paketi, startup kodu, linker script'i ve proje UART/DMA/GPIO başlatımı gerekir. Derleme CubeIDE/CMake projesine eklenir. HAL RX/TX hata callback'leri başka modüllerle çakışmayacak biçimde birleştirilmelidir.

## Doğrulama durumu

| Kontrol | Sonuç |
|---|---|
| Python birim testleri | 5 / 5 geçti |
| Gürültü simülasyonu (10.000 çerçeve) | 799 çerçeve bozuldu, yanlış kabul 0 |
| C ve Python protokol karşılaştırması | Denenen iki komutta çerçeveler birebir aynı |
| Firmware derlemesi (arm-none-eabi-gcc 14.3, STM32F103xB, STM32Cube F1 V1.8.7) | Üç kaynak dosya `-Wall -Wextra` ile uyarısız derlendi |
| STM32F4 / G4 derlemesi | Denenmedi |
| Gerçek kart, RS-485 hattı ve EMC ölçümü | Yapılmadı |

## Donanım belgeleri

Detaylı bağlantı, kutuplama hesabı, yerleşim ve doğrulama maddeleri [`isolated_rs485_schematic_spec.md`](Hardware_Design_Specs/isolated_rs485_schematic_spec.md) dosyasındadır. Parça listesi [`BOM.csv`](Hardware_Design_Specs/BOM.csv) içindedir. Üretici parça seçimi, izolasyon gerilimi, veri hızı, güç ve saha beslemesi hedef ürüne göre gözden geçirilmelidir.

---

**Hazırlayan:** [İbrahim Umut Eke](https://github.com/ibrahimumuteke) · Sakarya Üniversitesi Elektrik-Elektronik Mühendisliği
