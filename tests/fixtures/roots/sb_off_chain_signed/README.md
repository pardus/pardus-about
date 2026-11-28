# sb_off_chain_signed

Secure Boot kapalı, zincirin tamamı imzalı.

shim, GRUB ve çekirdek imzalı; Secure Boot açılabilir. Pardus 25.2'nin bugünkü paketleriyle bu durum oluşmuyor (GRUB imzasız); Debian'ın imzalı GRUB'u kurulmuş bir sistemi temsil eder.

Beklenen bulgular (en az bunlar): `sb_off_chain_signed`.

## Değerlerin kaynağı

- `SecureBoot`, `SetupMode`, `MokListRT`, `SbatLevelRT`: laboratuvar makinesinin (gerçek UEFI, Debian 13, shim 16.1) değişkenleri, `tests/fixtures/real/efivars/`. `SecureBoot` ve `SetupMode` için yalnızca değer baytı senaryoya göre değiştirildi.
- `var/lib/dpkg/status`: Pardus 25.2 kapsayıcısındaki gerçek kayıtlar (`tests/fixtures/real/dpkg-status`).
- EFI dosyaları ve çekirdek: `pe_builder` ile üretilen küçük PE dosyaları. `.sbat` bölümleri gerçek Pardus ISO'su ve Debian paketlerindeki dosyalardan, shim'in `.vendor_cert` bölümü `MokListRT`'deki gerçek Debian Secure Boot CA sertifikasından.
- Çekirdek sürümü `6.12.118+deb13-amd64` (Pardus 25.2'nin bugünkü çekirdeği).
- GRUB `.sbat` bölümü Debian'ın imzalı `grub-efi-amd64-signed 1+2.12+9+deb13u4` paketinden.
