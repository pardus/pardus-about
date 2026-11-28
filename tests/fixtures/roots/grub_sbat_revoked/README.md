# grub_sbat_revoked

GRUB'un SBAT sürümü iptal edilmiş.

Varsayımsal ama gerçek değerlerden türetilmiş: shim'in SBAT seviyesi `grub,7`'ye (Debian GRUB'unun bugünkü sürümü) yükselirse Pardus GRUB'u (`grub,5`) iptal edilmiş sayılır (docs/dogrulama.md bulgu 11).

Beklenen bulgular (en az bunlar): `grub_sbat_revoked`, `sb_off_grub_unsigned`.

## Değerlerin kaynağı

- `SecureBoot`, `SetupMode`, `MokListRT`, `SbatLevelRT`: laboratuvar makinesinin (gerçek UEFI, Debian 13, shim 16.1) değişkenleri, `tests/fixtures/real/efivars/`. `SecureBoot` ve `SetupMode` için yalnızca değer baytı senaryoya göre değiştirildi.
- `var/lib/dpkg/status`: Pardus 25.2 kapsayıcısındaki gerçek kayıtlar (`tests/fixtures/real/dpkg-status`).
- EFI dosyaları ve çekirdek: `pe_builder` ile üretilen küçük PE dosyaları. `.sbat` bölümleri gerçek Pardus ISO'su ve Debian paketlerindeki dosyalardan, shim'in `.vendor_cert` bölümü `MokListRT`'deki gerçek Debian Secure Boot CA sertifikasından.
- Çekirdek sürümü `6.12.118+deb13-amd64` (Pardus 25.2'nin bugünkü çekirdeği).
- `SbatLevelRT` başlık satırı shim 16.1'in `.sbatlevel` bölümündeki `latest` seviyesinden; `grub,7` varsayımsal.
