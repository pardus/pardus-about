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

### Kurulum yöntemi

ISO'nun açılış menüsündeki "Grafik Arayüz ile Kur" seçeneği Debian
kurucusunu (debian-installer) çalıştırır; canlı masaüstündeki
`pardus-installer` kullanılmadı. Bu, 5 Aralık'ta kurulu sistemde
doğrulandı:

```
$ ls /var/log/installer
15fix-locale.log  cdebconf  firmware-summary  hardware-summary  lsb-release  ...

$ grep efi /etc/fstab
# /boot/efi was on /dev/sda1 during installation
UUID=0B92-D22F  /boot/efi       vfat    umask=0077      0       1

$ grep -h -A2 "install shim-signed" /var/log/apt/history.log
Start-Date: 2026-11-28  21:47:32
Commandline: apt-get ... -q -y install shim-signed
Install: mokutil:amd64 (0.7.2-1, automatic), ... shim-signed:amd64 (1.51~1+deb13u1+16.1-2~deb13u1), ...

$ sudo debconf-show grub-efi-amd64 | grep -i removable
* grub2/force_efi_extra_removable: true
```

`/var/log/installer` ve `fstab`'daki açıklama satırı Debian kurucusuna
özgüdür. Kurucu kurulumun sonunda `shim-signed`'ı kurmuş; `mokutil` onun
bağımlılığı olarak gelmiş, sonradan elle kurulmamış.

Kıvanç'ın `pardus-installer` ile yaptığı iki kurulumla (#35,
`docs/dogrulama.md`) karşılaştırıldığında bazı ayrıntılar kurucuya göre
değişiyor, sonucun özü değişmiyor:

| | Bu kurulum (Debian kurucusu) | `pardus-installer` kurulumları (#35) |
|---|---|---|
| EFI bölümü izinleri | `umask=0077`, yalnızca root okur | `fmask=0022`, herkes okur |
| `shim-signed` ve `mokutil` | kurulu | kurulu değil |
| `EFI/BOOT/BOOTX64.EFI` | var, GRUB'un kopyası (`force_efi_extra_removable`) | yok |
| EFI bölümünde shim | yok | yok |
| `EFI/pardus/grubx64.efi` | imzasız | imzasız |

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

**Genelleme sınırı.** Aşağıdakiler bu belgedeki sanal makinede, XFCE
ISO'suyla ve Debian kurucusunun ("Grafik Arayüz ile Kur", yardımcı ile
bölümleme) yaptığı kurulumda gözlendi. `pardus-installer` ile yapılan
kurulumlarda (#35) Sonuç 1–3'ün özü aynı çıktı: shim yok, GRUB imzasız;
farklar "Kurulum yöntemi" tablosunda. GNOME sürümü ve gerçek donanım
denenmedi. Sonuç 3'teki
nedenin depo düzeyinde olması aynı depoyu kullanan başka kurulumlarda da
aynı durumu düşündürüyor, ama bu sınanmadı. Raporda "Pardus 25.2'de"
değil, "test edilen Pardus 25.2 kurulumunda" denmeli.

1. **Test edilen kurulumda Secure Boot zinciri imzalı bileşenlerle
   kurulmamış.** Firmware doğrudan
   `\EFI\pardus\grubx64.efi` dosyasını açıyor. ESP'de shim yok; yedek
   açılış dosyası `EFI/BOOT/BOOTX64.EFI` de aynı GRUB'un kopyası (bu
   dosya Debian kurucusunun bir seçeneğinden geliyor, `pardus-installer`
   kurulumlarında yok). `shim-signed` paketi kurucu tarafından kurulmuş,
   ama dosyası yalnızca `/usr/lib/shim/` altında duruyor; ESP'ye
   kopyalanmamış.
2. **GRUB imzasız ve makinede derlenmiş.** ESP'deki `grubx64.efi`
   147 KB; ISO'daki imzasız GRUB 2,3 MB'tı. `grub-efi-amd64-signed`
   kurulu olmadığı için `grub-install` imzasız bir GRUB üretmiş ve shim'i
   kopyalamamış.
3. **Nedeni depo düzeyinde.** Pardus deposundaki
   `grub-efi-amd64-signed` paketi "Dummy package": içinde EFI dosyası
   yok, yalnızca imzasız GRUB'a (`grub-efi-amd64-bin`) bağımlı. Sürümü
   (`2.12-…pardus1`) Debian'ın imzalı paketinden (`1+2.12…`) büyük
   sayıldığı için apt her zaman boş paketi seçer. Debian'ın imzalı paketi
   `yirmibes-deb` deposunda duruyor ve içindeki dosyalar imzalı.
   Olası neden (doğrulanmadı): Pardus GRUB'a kendi değişikliklerini
   uyguluyor (ISO'daki GRUB'un SBAT bölümünde `grub.pardus` satırı var);
   değiştirilmiş GRUB'u Debian imzalayamaz. Paketin açıklaması ("Dummy
   package") bilinçli bir tercihe işaret ediyor, ama Pardus'un bunu
   açıklayan resmi bir belgesi bulunamadı; gerekçe bir çıkarımdır.
4. **Güncellemeler bunu düzeltmiyor.** Tam güncellemeden sonra GRUB
   ESP'ye yeniden kuruldu ama yine imzasız ve shim'siz; depodaki aday
   paket de değişmedi. GRUB'a elle yapılan bir müdahalenin ilk GRUB
   güncellemesinde üzerine yazılacağını da bu gösteriyor (kural 17'nin
   gerekçelerinden biri).
5. **Kullanıcı açısından sonuç:** bu sistemde Secure Boot açılırsa
   firmware imzasız GRUB'u reddeder ve sistem açılmaz (beklenen davranış;
   Secure Boot açılarak henüz denenmedi, bkz. "Henüz yapılmayanlar").
   Kurulum sırasında ya da kurulu sistemde bunu bildiren bir uyarıya
   rastlamadık; modülün çözdüğü sorun budur.

## Modülün bu sistemde çalıştırılması (uçtan uca, arayüz olmadan)

28 Kasım 2026 gecesi, güncel sistemde. Depo sanal makineye klonlandı,
`rules` dalına geçildi ve yardımcı araç (#25) yalnızca bu makinede
yerel olarak birleştirildi. Arayüz (#12) henüz yok; modüller Python'dan
doğrudan çağrıldı. Yalnızca **Secure Boot kapalı** senaryosu sınandı;
Secure Boot açık senaryosu gerçek sistemde sınanmadı (test edilen
kurulumda imzalı zincir yok, bkz. Sonuçlar 1 ve 3).

### Testler Pardus'ta

```
$ python3 --version
Python 3.13.5

$ python3 -m unittest discover -s tests
Ran 205 tests
OK (skipped=1)
```

Atlanan tek test, LIEF kütüphanesiyle Authenticode karşılaştırması
(LIEF kurulu değil; isteğe bağlı).

Test sayısı hangi dalların birleştiğine bağlıdır: 205 = o anki `rules`
dalının 175 testi + yardımcı aracın (#25) 30 testi. Kural 18'den sonra
`rules` dalında 179 test var; yardımcı araçla birlikte 209. Teknik
raporda nihai sayı, bütün PR'lar birleştikten sonraki commit ile
birlikte verilmeli.

### efivarfs

```
$ findmnt /sys/firmware/efi/efivars
TARGET                    SOURCE   FSTYPE   OPTIONS
/sys/firmware/efi/efivars efivarfs efivarfs rw,nosuid,nodev,noexec,relatime
```

`collect.efivars_mounted()` de `True` döndü: modülün kuralı sistemin
kendi aracıyla aynı sonucu veriyor.

### collect, normal kullanıcı olarak

```
$ python3 -c "... collect.collect() ..."
{
 "schema": 1,
 "live_session": false,
 "firmware": { "uefi": true, "secure_boot": false, "setup_mode": false },
 "shim": { "validation_disabled": null, "mok_hashes": null, "sbat_level": null },
 "kernel": {
  "path": "/boot/vmlinuz-6.12.118+deb13-amd64",
  "status": "ok",
  "pe": { "signed": true, "signature_count": 1, "sbat": null, ... }
 },
 "packages": { "shim-signed": true, "grub-efi-amd64-signed": false },
 "esp": null
}
```

- `shim` alanlarının üçü de `null`: shim hiç çalışmadığı için
  `MokListRT` yok, kurallar gereği "bilinmiyor".
- Debian çekirdeği imzalı (bir imza).

### Yardımcı araç, root olarak

```
$ sudo python3 src/BootHealthHelper.py
{"path": "/boot/efi",
 "files": [
  {"role": "shim",     "path": ".../EFI/pardus/shimx64.efi", "status": "missing", "pe": null},
  {"role": "grub",     "path": ".../EFI/pardus/grubx64.efi", "status": "ok",
   "pe": {"signed": false, "signature_count": 0,
          "authenticode_sha256": "7c35a4f3...d6608", "sbat": null, ...}},
  {"role": "fallback", "path": ".../EFI/BOOT/BOOTX64.EFI",   "status": "ok",
   "pe": {"signed": false, "signature_count": 0,
          "authenticode_sha256": "7c35a4f3...d6608", "sbat": null, ...}}],
 "errors": []}

$ find ~/pardus-about -user root
(boş)
```

- shim `missing`, GRUB imzasız: elle yapılan kontrollerle aynı.
- `grub` ve `fallback` Authenticode özetleri aynı: `cmp` çıktısıyla
  tutarlı, yedek dosya GRUB'un kopyası.
- **Yeni gözlem:** makinede derlenen GRUB'da `.sbat` bölümü yok
  (`sbat: null`). ISO'daki GRUB'da vardı (`grub.pardus` satırı dahil).
- "shim yok" yalnızca beklenen yol (`EFI/pardus/shimx64.efi`) için
  söylenebilir; yardımcı araç başka yollara bakmaz. Bu sistemde zincirde
  shim olmadığı ayrıca `efibootmgr` (firmware doğrudan
  `\EFI\pardus\grubx64.efi`'yi açıyor) ve `cmp` (yedek dosya GRUB'un
  kopyası) ile doğrulandı.
- Yardımcı araç root olarak çalıştı ama depoda root'a ait hiçbir dosya
  bırakmadı: "diske hiçbir şey yazmaz" kuralı tuttu.

### Kural motoru

Kullanıcı EFI bölümünün incelenmesine izin verdiğinde:

```
{
 "overall": "warning",
 "findings": [
  { "id": "sb_off_grub_unsigned", "level": "warning", "evidence": "signature_absent" },
  { "id": "sb_off_no_shim", "level": "info", "evidence": "state" },
  { "id": "check_unavailable", "level": "info", "evidence": null, "subject": "grub_sbat" }
 ]
}
```

İzin vermediğinde:

```
{ "overall": "info",
  "findings": [ { "id": "esp_not_checked", "level": "info", "evidence": null } ] }
```

- Ana teşhis doğru: "Secure Boot'u açmayın" (`sb_off_grub_unsigned`)
  ve bu kurulumda Secure Boot zinciri yok (`sb_off_no_shim`).
- `check_unavailable` (konu `grub_sbat`) GRUB'da `.sbat` bölümü
  olmadığı için çıktı. Teknik olarak doğru, ama shim'in olmadığı bir
  zincirde SBAT denetimi zaten uygulanmaz (SBAT'ı shim denetler); bu
  satır kullanıcıya gereksiz bir "kontrol edilemedi" gösteriyordu. Bu
  yüzden `mimari.md`'ye kural 18 eklendi: shim beklenen yolda yoksa SBAT
  denetlenmez.

Kural 18'den sonra, sanal makinede alınan aynı iki JSON çıktısı
(`/tmp/state.json`, `/tmp/esp.json`) kural motoruna yeniden verildi:

```
{ "overall": "warning",
  "findings": [
    { "id": "sb_off_grub_unsigned", "level": "warning", "evidence": "signature_absent" },
    { "id": "sb_off_no_shim", "level": "info", "evidence": "state" } ] }
```

ESP olmadan sonuç değişmedi (`esp_not_checked`).
- İzin verilmediğinde çekirdek imzalı olduğu için hiçbir uyarı yok ve
  zincir hakkında iddiada bulunulmuyor (kural 6 ve 7).

Varsayılan kurulumun durumu ayrıca `tests/test_rules.py` içinde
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

- Arayüz üzerinden çalıştırma: modüller doğrudan çağrılarak sınandı;
  arayüz entegrasyonu (#12) bitince "Önyükleme Sağlığı" sayfası ve
  `pkexec` yetki penceresi bu makinede denenecek.
- Secure Boot açık senaryosu gerçek sistemde sınanmadı (yalnızca
  birim testlerinde ve sahte kök dizinlerde).
- VirtualBox'ta Secure Boot açılıp sistemin gerçekten açılmadığı
  gösterilecek (video için; sonra `temiz-kurulum` görüntüsüne dönülür).
- Pardus canlı USB'sinde çekirdeğin `/run/live/medium/live/` altındaki
  adı.
