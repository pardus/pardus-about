# Senaryo başına sahte kök dizinler (#8)

Bu dizinler `tests/make_roots.py` ile üretilir; elle değiştirmeyin. Her dizinde `root/` (gerçek sistemdeki yerleşimle), `expected.json` ve `README.md` vardır.

`expected.json` alanları: `state` (collect.py ve yardımcı aracın birlikte ürettiği durum nesnesi), `checks` (senaryonun elle yazılmış koşulları), `findings` (kural motorunun en az üretmesi gereken bulgular; #5 bu listeyle sınanabilir).

`root/boot/efi/` yardımcı aracın okuduğu EFI bölümüdür. Test verisi kipinde arayüz yardımcı aracı `pkexec` olmadan bu dizinle çalıştırabilir (bkz. `make_roots.esp_of`).

| Dizin | Senaryo | Beklenen bulgular |
|---|---|---|
| [`legacy_boot`](legacy_boot/README.md) | Legacy (BIOS) ile açılmış sistem | `legacy_boot` |
| [`sb_off_chain_signed`](sb_off_chain_signed/README.md) | Secure Boot kapalı, zincirin tamamı imzalı | `sb_off_chain_signed` |
| [`sb_off_grub_unsigned`](sb_off_grub_unsigned/README.md) | Kurulu Pardus 25.2: Secure Boot kapalı, GRUB imzasız | `sb_off_grub_unsigned` |
| [`sb_off_kernel_unsigned`](sb_off_kernel_unsigned/README.md) | Secure Boot kapalı, çekirdek imzasız | `sb_off_kernel_unsigned` |
| [`sb_on_chain_ok`](sb_on_chain_ok/README.md) | Secure Boot açık, diskteki GRUB ve çekirdek imzalı | `sb_on_chain_ok` |
| [`sb_on_grub_mok_hash`](sb_on_grub_mok_hash/README.md) | Secure Boot açık, imzasız GRUB'un özeti MOK'ta | `sb_on_grub_mok_hash` |
| [`sb_on_grub_changed`](sb_on_grub_changed/README.md) | Secure Boot açık, imzasız GRUB'un özeti MOK'ta yok | `sb_on_grub_changed` |
| [`shim_validation_disabled`](shim_validation_disabled/README.md) | shim doğrulaması kapatılmış | `shim_validation_disabled` |
| [`setup_mode`](setup_mode/README.md) | Firmware Setup Mode'da | `setup_mode` |
| [`grub_sbat_revoked`](grub_sbat_revoked/README.md) | GRUB'un SBAT sürümü iptal edilmiş | `grub_sbat_revoked`, `sb_off_grub_unsigned` |
| [`esp_not_checked`](esp_not_checked/README.md) | Kullanıcı EFI bölümünün incelenmesine izin vermedi | `esp_not_checked` |
| [`check_unavailable`](check_unavailable/README.md) | Bazı kontroller yapılamadı | `check_unavailable` |
| [`live_session`](live_session/README.md) | Pardus 25.2 canlı USB oturumu | `esp_not_checked` |
