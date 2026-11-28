# live_session

Pardus 25.2 canlı USB oturumu.

`/proc/cmdline` içinde `boot=live`; çekirdek `/run/live/medium/live/vmlinuz` (ISO'daki adı). Bulgular değişmez, arayüz "bu kurulu sistem değil" notunu ekler.

Beklenen bulgular (en az bunlar): `esp_not_checked`.

## Değerlerin kaynağı

- `SecureBoot`, `SetupMode`, `MokListRT`, `SbatLevelRT`: laboratuvar makinesinin (gerçek UEFI, Debian 13, shim 16.1) değişkenleri, `tests/fixtures/real/efivars/`. `SecureBoot` ve `SetupMode` için yalnızca değer baytı senaryoya göre değiştirildi.
- `var/lib/dpkg/status`: Pardus 25.2 kapsayıcısındaki gerçek kayıtlar (`tests/fixtures/real/dpkg-status`).
- EFI dosyaları ve çekirdek: `pe_builder` ile üretilen küçük PE dosyaları. `.sbat` bölümleri gerçek Pardus ISO'su ve Debian paketlerindeki dosyalardan, shim'in `.vendor_cert` bölümü `MokListRT`'deki gerçek Debian Secure Boot CA sertifikasından.
- Çekirdek sürümü `6.12.118+deb13-amd64` (Pardus 25.2'nin bugünkü çekirdeği).
- Canlı çekirdeğin yolu Pardus 25.2 XFCE ISO'sundan (`/live/vmlinuz`). Canlı sistemin paket listesinde (`live/filesystem.packages`) imzalı paketler yok. Canlı USB'de `/boot/efi` bağlı olmadığı için `esp` boş bırakıldı.
