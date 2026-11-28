# Pardus 25.2 üzerinde doğrulama

Bu belge modülün varsayımlarının gerçek bir Pardus 25.2 kurulumunda
nasıl sınandığını kaydeder: ortam, çalıştırılan komutlar, çıktılar ve
çıkan sonuçlar (#7). Teknik rapordaki "Pardus üzerinde test" bölümünün
kaynağıdır.

## Ortam

- Tarih: 28 Kasım 2026
- Sanal makine: Oracle VirtualBox, EFI etkin, Secure Boot kapalı,
  4 GB bellek, 25 GB disk
- Kurulum ortamı: `Pardus-25.2-XFCE-amd64.iso`
- Kurulum: "Grafik Arayüz ile Kur", "Yardımcı ile - diskin tamamını
  kullan", tüm dosyalar tek bölümde. Yükleyici ESP'yi (1 GB, FAT),
  kök bölümü (ext4) ve takas alanını kendisi oluşturdu; başka hiçbir
  ayar değiştirilmedi.
- Kurulumdan hemen sonra VirtualBox'ta `temiz-kurulum` adlı anlık
  görüntü alındı. Deneyler bu görüntüye geri dönülerek tekrarlanabilir.

## Komutlar ve çıktılar

### Kurulu sistem, çekirdek

```
$ cat /proc/cmdline
BOOT_IMAGE=/boot/vmlinuz-6.12.95+deb13-amd64 root=UUID=e3d65c3a-... ro quiet splash

$ ls -l /boot/vmlinuz-*
-rw-r--r-- 1 root root 12122048 Tem  4 21:24 /boot/vmlinuz-6.12.95+deb13-amd64
```

### EFI bölümü

```
$ sudo ls -lR /boot/efi/EFI
/boot/efi/EFI:
drwx------ 2 root root 4096 Kas 28 21:47 BOOT
drwx------ 2 root root 4096 Kas 28 21:47 pardus

/boot/efi/EFI/BOOT:
-rwx------ 1 root root 147456 Kas 28 21:47 BOOTX64.EFI

/boot/efi/EFI/pardus:
-rwx------ 1 root root 147456 Kas 28 21:47 grubx64.efi

$ sudo cmp /boot/efi/EFI/BOOT/BOOTX64.EFI /boot/efi/EFI/pardus/grubx64.efi && echo AYNI
AYNI
```

### Firmware'in açtığı dosya

```
$ efibootmgr -v
BootCurrent: 0003
BootOrder: 0003,0000,0002
Boot0003* pardus  HD(1,GPT,61f35bf5-...,0x800,0x1e8000)/File(\EFI\pardus\grubx64.efi)
```

### Secure Boot ve paketler

```
$ mokutil --sb-state
SecureBoot disabled

$ dpkg -l shim-signed grub-efi-amd64-signed
un  grub-efi-amd64-signed <yok>
ii  shim-signed:amd64     1.51~1+deb13u1+16.1-2~deb13u1

$ ls -l /usr/lib/shim/
-rw-r--r-- 1 root root 1036152 Haz 23 00:30 shimx64.efi.signed
(diğer dosyalar kısaltıldı)

$ apt-cache policy grub-efi-amd64-signed
  Kurulu: (hiçbiri)
  Aday:   2.12-9+deb13u4pardus1
     2.12-9+deb13u4pardus1 500  .../pardus yirmibes/main
     1+2.12+9+deb13u4      500  .../pardus yirmibes-deb/main
```

### Depodaki iki `grub-efi-amd64-signed` paketi (kurulmadan incelendi)

Pardus sürümü:

```
$ apt-get download grub-efi-amd64-signed
... grub-efi-amd64-signed amd64 2.12-9+deb13u4pardus1 [2.308 B]

$ dpkg-deb -I grub-efi-amd64-signed_*pardus1*.deb
 Version: 2.12-9+deb13u4pardus1
 Installed-Size: 12
 Depends: grub-efi-amd64-bin
 Description: Dummy package.

$ dpkg-deb -c grub-efi-amd64-signed_*pardus1*.deb
(yalnızca usr/share/bug ve usr/share/doc altında dosyalar; EFI dosyası yok)
```

Debian sürümü:

```
$ apt-get download grub-efi-amd64-signed=1+2.12+9+deb13u4
... [1.364 kB]

$ python3 -c "... PE sertifika tablosu boyutu ..."
g/usr/lib/grub/x86_64-efi-signed/grubx64.efi.signed 1472 bayt imza
g/usr/lib/grub/x86_64-efi-signed/grubnetx64.efi.signed 1472 bayt imza
g/usr/lib/grub/x86_64-efi-signed/grubnetx64-installer.efi.signed 1472 bayt imza
g/usr/lib/grub/x86_64-efi-signed/gcdx64.efi.signed 1472 bayt imza
```

(Sertifika tablosu boyutu, PE başlığındaki 4 numaralı veri dizini
girdisinden okundu; `pe.py`'nin `signature_count` için baktığı tablo
budur.)

### Güncelleme sonrası

Aynı akşam `sudo apt update`, `sudo apt full-upgrade` ve yeniden
başlatmadan sonra aynı kontroller tekrarlandı:

```
$ ls -l /boot/vmlinuz-*
-rw-r--r-- 1 root root 12179392 Kas 20 20:06 /boot/vmlinuz-6.12.118+deb13-amd64
-rw-r--r-- 1 root root 12122048 Tem  4 21:24 /boot/vmlinuz-6.12.95+deb13-amd64

$ sudo ls -lR /boot/efi/EFI
/boot/efi/EFI/BOOT:
-rwx------ 1 root root 147456 Kas 28 22:58 BOOTX64.EFI
/boot/efi/EFI/pardus:
-rwx------ 1 root root 147456 Kas 28 22:58 grubx64.efi

$ efibootmgr -v
BootCurrent: 0003
Boot0003* pardus  HD(1,GPT,...)/File(\EFI\pardus\grubx64.efi)

$ dpkg -l shim-signed grub-efi-amd64-signed | cat
un  grub-efi-amd64-signed <yok>
ii  shim-signed:amd64     1.51~1+deb13u1+16.1-2~deb13u1

$ apt-cache policy grub-efi-amd64-signed      (apt update sonrası)
  Kurulu: (hiçbiri)
  Aday:   2.12-9+deb13u4pardus1
     1+2.12+9+deb13u4  500  .../pardus yirmibes-deb/main

$ mokutil --sb-state
SecureBoot disabled
```

Güncelleme yeni bir çekirdek (6.12.118) getirdi; o da herkese
okunabilir. GRUB güncellemesi `grub-install`'u yeniden çalıştırdı:
ESP'deki iki dosya 22:58'de yeniden yazıldı, ama yine imzasız ve yine
shim'siz. Güncel depoda da aday hâlâ boş paket. Güncelleme sonrası
sistem `guncel` adlı anlık görüntüye kaydedildi.

## Sonuçlar

1. **Varsayılan kurulumda Secure Boot zinciri yok.** Firmware doğrudan
   `\EFI\pardus\grubx64.efi` dosyasını açıyor. ESP'de shim yok; yedek
   açılış dosyası `EFI/BOOT/BOOTX64.EFI` de aynı GRUB'un kopyası.
   `shim-signed` paketi kurulu, ama dosyası yalnızca `/usr/lib/shim/`
   altında duruyor; ESP'ye kopyalanmamış.
2. **GRUB imzasız ve makinede derlenmiş.** ESP'deki `grubx64.efi`
   147 KB; ISO'daki imzasız GRUB 2,3 MB'tı. `grub-efi-amd64-signed`
   kurulu olmadığı için `grub-install` imzasız bir GRUB üretmiş ve shim'i
   kopyalamamış.
3. **Bu Pardus'un bilinçli bir dağıtım kararı.** Pardus deposundaki
   `grub-efi-amd64-signed` paketi "Dummy package": içinde EFI dosyası
   yok, yalnızca imzasız GRUB'a (`grub-efi-amd64-bin`) bağımlı. Sürümü
   (`2.12-…pardus1`) Debian'ın imzalı paketinden (`1+2.12…`) büyük
   sayıldığı için apt her zaman boş paketi seçer. Debian'ın imzalı paketi
   `yirmibes-deb` deposunda duruyor ve içindeki dosyalar imzalı.
   Olası neden (doğrulanmadı): Pardus GRUB'a kendi değişikliklerini
   uyguluyor (ISO'daki GRUB'un SBAT bölümünde `grub.pardus` satırı var);
   değiştirilmiş GRUB'u Debian imzalayamaz. Pardus'un bunu açıklayan
   resmi bir belgesi bulunamadı.
4. **Güncellemeler bunu düzeltmiyor.** Tam güncellemeden sonra GRUB
   ESP'ye yeniden kuruldu ama yine imzasız ve shim'siz; depodaki aday
   paket de değişmedi. GRUB'a elle yapılan bir müdahalenin ilk GRUB
   güncellemesinde üzerine yazılacağını da bu gösteriyor (kural 17'nin
   gerekçelerinden biri).
5. **Kullanıcı açısından sonuç:** bu sistemde Secure Boot açılırsa
   firmware imzasız GRUB'u reddeder ve sistem açılmaz. Pardus bunu
   kullanıcıya hiçbir yerde söylemiyor; modülün çözdüğü sorun budur.

## Modülün bu sistemdeki çıktısı

Durum nesnesi: Secure Boot kapalı; shim `missing`; GRUB imzasız;
çekirdek imzalı; `MokListRT` yok (shim hiç çalışmadı).

- `sb_off_grub_unsigned` (uyarı): Secure Boot'u açmayın.
- `sb_off_no_shim` (bilgi): bu kurulumda Secure Boot zinciri yok.
- Genel durum: **uyarı**.

Bu senaryo `tests/test_rules.py` içinde
`test_stock_pardus_25_2_install` olarak sabitlendi.

## Koda yansıyanlar

- Çekirdek dosyası herkese okunabilir: yardımcı aracın çekirdeği
  okumasına gerek yok.
- EFI klasörünün adı `pardus`: yardımcı araçtaki `EFI/pardus/...`
  yolları doğru.
- Paket adları Debian'dakiyle aynı: `collect.py`'deki `PACKAGES` doğru.
- shim'in yokluğu için yeni bulgu: `sb_off_no_shim` (`mimari.md`,
  birleştirme kuralı 16).
- "Debian'ın imzalı GRUB'unu kurun" önerilmez (`mimari.md`, kural 17).

## Henüz yapılmayanlar

- Modülün kendisi bu sanal makinede çalıştırılmadı; arayüz
  entegrasyonu (#12) bitince çalıştırılıp çıktı buraya eklenecek.
- VirtualBox'ta Secure Boot açılıp sistemin gerçekten açılmadığı
  gösterilecek (video için; sonra `temiz-kurulum` görüntüsüne dönülür).
- Pardus canlı USB'sinde çekirdeğin `/run/live/medium/live/` altındaki
  adı.
