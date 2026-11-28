# shim_validation_disabled

shim doğrulaması kapatılmış.

`mokutil --disable-validation` sonrası: `MokSBStateRT` = 1. İmzasız Pardus GRUB'u bu yüzden açılabiliyor. **Dikkat:** GRUB'un özeti MOK'ta olmadığı için `sb_on_grub_changed` koşulu da sağlanıyor; oysa doğrulama kapalıyken GRUB değişmemiş olabilir. Kural motoru (#5) bu durumda `sb_on_grub_changed` üretmemeli.

Beklenen bulgular (en az bunlar): `shim_validation_disabled`.

## Değerlerin kaynağı

- `SecureBoot`, `SetupMode`, `MokListRT`, `SbatLevelRT`: laboratuvar makinesinin (gerçek UEFI, Debian 13, shim 16.1) değişkenleri, `tests/fixtures/real/efivars/`. `SecureBoot` ve `SetupMode` için yalnızca değer baytı senaryoya göre değiştirildi.
- `var/lib/dpkg/status`: Pardus 25.2 kapsayıcısındaki gerçek kayıtlar (`tests/fixtures/real/dpkg-status`).
- EFI dosyaları ve çekirdek: `pe_builder` ile üretilen küçük PE dosyaları. `.sbat` bölümleri gerçek Pardus ISO'su ve Debian paketlerindeki dosyalardan, shim'in `.vendor_cert` bölümü `MokListRT`'deki gerçek Debian Secure Boot CA sertifikasından.
- Çekirdek sürümü `6.12.118+deb13-amd64` (Pardus 25.2'nin bugünkü çekirdeği).
