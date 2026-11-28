# Gerçek sistemlerden alınan değerler

`tests/make_roots.py` sahte kök dizinleri (#8) bu dosyalardan üretir.
Dosyalar elle değiştirilmez; yeniden alınırsa kök dizinler de yeniden
üretilir.

| Dosya | Kaynak | Nasıl alındı |
|---|---|---|
| `efivars/SecureBoot-…`, `efivars/SetupMode-…` | Laboratuvar makinesi: gerçek UEFI donanım, Debian 13, Secure Boot kapalı (28 Kasım 2026) | `cat /sys/firmware/efi/efivars/<ad>-<guid>` (efivarfs dosyaları `cp` ile kopyalanamıyor) |
| `efivars/MokListRT-…` | Aynı makine; shim 16.1 (`shim-signed 1.51~1+deb13u1+16.1-2~deb13u1`, Pardus 25.2 ile aynı sürüm). Tek X.509: Debian Secure Boot CA | aynı |
| `efivars/SbatLevelRT-…` | Aynı makine: yalnızca `sbat,1,2021030218` başlığı | aynı |
| `dpkg-status` | Pardus 25.2 kapsayıcısı (`pardus/yirmibes:2`) içinde `shim-signed`, `grub-efi-amd64-signed`, `grub-efi-amd64` ve bağımlılıkları kurulduktan sonra `/var/lib/dpkg/status`. Yalnızca `Package`, `Status`, `Architecture`, `Source`, `Version`, `Depends`, `Description` satırları bırakıldı | `apt-get install`, ardından süzme |
| `sbat/grub-pardus-2.12-9+deb13u2pardus1.csv` | Pardus 25.2 XFCE ISO'sundaki `EFI/boot/grubx64.efi` (= `tests/fixtures/efi/grubx64.efi`) | `.sbat` bölümü |
| `sbat/grub-debian-2.12-9+deb13u4.csv` | Debian'ın `grub-efi-amd64-signed 1+2.12+9+deb13u4` paketi (Pardus `yirmibes-deb` deposunda) | `.sbat` bölümü |
| `sbat/shim-16.1-2~deb13u1.csv` | ISO'daki `EFI/boot/bootx64.efi` (= `tests/fixtures/efi/bootx64.efi`) | `.sbat` bölümü |

Ayrıntılar ve diğer ölçümler: `docs/dogrulama.md` (#7, #14 dalında).
