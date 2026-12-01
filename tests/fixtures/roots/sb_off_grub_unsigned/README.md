# sb_off_grub_unsigned

Kurulu Pardus 25.2: Secure Boot kapalı, GRUB imzasız.

`pardus-installer` ile kurulmuş bir Pardus 25.2 (docs/dogrulama.md bulgu 4, 5, 14): EFI bölümünde yalnızca imzasız ve `.sbat` bölümü olmayan `EFI/pardus/grubx64.efi` var, shim ve yedek önyükleyici yok, shim zincirde olmadığı için `MokListRT` ve `SbatLevelRT` yok, imzalı paketler kurulu değil.

Beklenen bulgular (en az bunlar): `sb_off_grub_unsigned`.

## Değerlerin kaynağı

- `SecureBoot`, `SetupMode`, `MokListRT`, `SbatLevelRT`: laboratuvar makinesinin (gerçek UEFI, Debian 13, shim 16.1) değişkenleri, `tests/fixtures/real/efivars/`. `SecureBoot` ve `SetupMode` için yalnızca değer baytı senaryoya göre değiştirildi.
- `var/lib/dpkg/status`: Pardus 25.2 kapsayıcısındaki gerçek kayıtlar (`tests/fixtures/real/dpkg-status`).
- EFI dosyaları ve çekirdek: `pe_builder` ile üretilen küçük PE dosyaları. `.sbat` bölümleri gerçek Pardus ISO'su ve Debian paketlerindeki dosyalardan, shim'in `.vendor_cert` bölümü `MokListRT`'deki gerçek Debian Secure Boot CA sertifikasından.
- Çekirdek sürümü `6.12.118+deb13-amd64` (Pardus 25.2'nin bugünkü çekirdeği).
- Kurulum sonrası durum, `pardus-installer` 4.0.1 ile sanal makineye yapılan kurulumda ölçüldü (#7): EFI bölümü, değişkenler ve paketler bu dizindekiyle aynı.
