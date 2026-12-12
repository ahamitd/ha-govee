<p align="center">
  <img src="logo.png" alt="Govee for Home Assistant Logo" width="160" />
</p>

<h1 align="center">Govee for Home Assistant (Direct — No MQTT)</h1>

<p align="center">
  <a href="https://github.com/hacs/integration"><img src="https://img.shields.io/badge/HACS-Custom-41BDF5.svg" alt="HACS Custom" /></a>
  <img src="https://img.shields.io/badge/Home%20Assistant-2024.1%2B-41BDF5.svg" alt="Home Assistant 2024.1+" />
  <img src="https://img.shields.io/badge/Version-1.0.0-brightgreen.svg" alt="Version 1.0.0" />
  <img src="https://img.shields.io/badge/License-MIT-blue.svg" alt="MIT License" />
</p>

MQTT broker veya ek eklenti (add-on) gerektirmeden **Govee OpenAPI v1** üzerinden doğrudan Home Assistant'a bağlanan, **çökmez mimarili** ve **HACS uyumlu** özel Govee entegrasyonu.

---

## Neden Bu Entegrasyon?
- **Sıfır MQTT, %100 Native HA:** Mosquitto veya ayrı Docker/add-on gerekmez.
- **Hayalet Grup / `GeneralGroup` Koruması:** Govee bulutunda silinmiş olsa bile dönmeye devam eden `GeneralGroup`, `SameModeGroup`, `DreamViewScenic` gibi sanal grupları otomatik filtreler; `diy-scenes` veya `scenes` uç noktası `400 devices not exist` dönse bile **asla çökmez**.
- **Türkçe & İngilizce Arayüz:** Kurulum ve ayarlar ekranı tamamen Türkçe ve İngilizce desteklidir.

---

## Desteklenen Özellikler

| Platform | Özellikler |
| :--- | :--- |
| **`light`** | Aç/Kapa, Parlaklık, RGB Renk, Renk Sıcaklığı (Kelvin), Efektler (Hazır Sahneler, `[DIY]` Sahneler, `[Snapshot]`) |
| **`select`** | Ayrı **Scene**, **DIY Scene**, **Snapshot**, **Music Mode** ve **Work Mode** seçicileri |
| **`switch`** | Akıllı prizler + cihazın tüm ekstra anahtarları (`Gradient`, `DreamView`, `Nightlight` vb.) |
| **`number`** | **Music Sensitivity** (0–100%) ve cihazın diğer sayısal aralık kontrolleri |
| **`button`** | Cihaz kartından tek tıkla **Refresh Scenes** ve **Refresh State** |
| **`sensor`** | `online` / `offline` tanılama sensörü (SKU, oda, yüklenen sahne sayısı ve kalan API limiti öznitelikleriyle) |

---

## Kurulum (HACS ile)

1. Home Assistant'ta **HACS**'ı açın.
2. Sağ üstteki **⋮ (üç nokta)** menüsünden **Özel depolar (Custom repositories)** seçeneğine tıklayın.
3. Bu GitHub deposunun URL'sini yapıştırın, kategori olarak **Entegrasyon (Integration)** seçip **Ekle** deyin.
4. HACS'ta **Govee** aratıp indirin.
5. Home Assistant'ı yeniden başlatın.
6. **Ayarlar → Cihazlar ve Hizmetler → Entegrasyon Ekle → Govee** yolunu izleyip Govee API anahtarınızı girin.

### Manuel Kurulum
`custom_components/govee` klasörünü Home Assistant `/config/custom_components/govee` dizinine kopyalayıp Home Assistant'ı yeniden başlatın.

---

## Govee API Anahtarı Nasıl Alınır?
1. Telefonunuzda **Govee Home** uygulamasını açın.
2. **Profil → Ayarlar (dişli simgesi) → Apply for API Key** menüsüne girin.
3. Onay sonrası API anahtarınız e-posta adresinize gönderilir.

---

## Servisler

### `govee.refresh_scenes`
Tüm Govee cihazlarının hazır ve DIY sahne listelerini yeniden çeker.

### `govee.set_segment_color`
RGBIC segment destekleyen cihazlarda (örn. `H605C` TV Backlight T2) belirli segmentlere renk atar:
```yaml
service: govee.set_segment_color
data:
  device_id: <cihaz_id>
  segments: [0, 1, 2, 3]
  rgb_color: [0, 229, 255]
```

### `govee.set_segment_brightness`
Belirli RGBIC segmentlerinin parlaklığını (0–100) ayarlar:
```yaml
service: govee.set_segment_brightness
data:
  device_id: <cihaz_id>
  segments: [0, 1, 2, 3]
  brightness: 80
```

---

## Sürüm Notları
Tüm değişiklikler için [CHANGELOG.md](CHANGELOG.md) dosyasına bakın.
