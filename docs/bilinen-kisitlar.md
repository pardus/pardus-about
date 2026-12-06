# Bilinen hatalar, eksikler ve kısıtlar

Bu liste teslim README'sinde ve teknik raporun 9. bölümünde ("Sonuç ve
kısıtlar") kullanılır (#27). Her madde için etkisi ve varsa geçici
çözümü yazılıdır. Gerekçeler `docs/mimari.md`'de, gerçek sistemdeki
kanıtlar `docs/pardus-dogrulama.md`'dedir.

Durum: 5 Aralık 2026. "Bilinen hatalar" bölümü #14'teki yanlış alarm
değerlendirmesine (#35, `docs/dogrulama.md`) göre yazıldı.

## Tasarımdan gelen kısıtlar

Bunlar bilinçli kararlardır; gerekçeleri `mimari.md`'de.

### 1. İmzanın geçerliliği doğrulanmaz, yalnızca varlığına bakılır

Modül bir EFI dosyasında Authenticode imzası olup olmadığını görür, ama
imzayı kriptografik olarak doğrulamaz ve imzalayanın adını okumaz
(karar 2).

- **Etkisi:** "imzalı" görünen bir dosyayı firmware yine de
  reddedebilir (imzalayan sertifika `db`'de yoksa ya da imza bozuksa).
  Bu yüzden `sb_off_chain_signed` önerisi açılışı garanti etmez: "imza
  bulundu ama doğrulanmadı; Secure Boot açılırsa sistemin açılacağı
  garanti edilemez".
- **Geçici çözüm:** öneri her zaman geri alma adımıyla verilir ("Açılmazsa
  BIOS'tan kapatın", karar 5). İmzalayanı görmek isteyen kullanıcı
  `sbsigntool` paketindeki `sbverify --list DOSYA` komutunu
  kullanabilir.

### 2. EFI bölümünde yalnızca sabit yollara bakılır

Yardımcı araç (#25) yalnızca `/boot/efi` altındaki üç dosyayı okur:
`EFI/pardus/shimx64.efi`, `EFI/pardus/grubx64.efi`,
`EFI/BOOT/BOOTX64.EFI`. Firmware'in gerçekten hangi dosyayı açtığını
(`BootCurrent` ve `Boot####` değişkenleri) okumaz.

- **Etkisi:**
  - shim başka bir klasördeyse (örneğin elle yapılmış bir kurulumda
    `EFI/debian/`) modül onu görmez ve `sb_off_no_shim` der. Bu yüzden
    bulgu "beklenen yolda shim yok" anlamındadır (kural 16).
  - ESP `/boot/efi` dışında bir yere bağlıysa dosyalar okunamaz ve
    zincir için `check_unavailable` çıkar.
  - Yollar x86_64 adlarıdır (`*x64.efi`); ARM64 gibi başka mimariler
    desteklenmez. Pardus 25.2 için hedef mimari amd64'tür.
- **Geçici çözüm:** firmware'in açtığı dosya `efibootmgr -v` ile
  görülebilir. Pardus 25.2'nin varsayılan kurulumunda bu dosyanın
  `\EFI\pardus\grubx64.efi` olduğu doğrulandı.

### 3. Modül zinciri düzeltmez, yalnızca teşhis eder

Modül sisteme hiçbir şey yazmaz; paket kurmaz, EFI değişkeni ya da
dosya değiştirmez. Önerilen adımları kullanıcı kendisi uygular.

- **Etkisi:** test edilen Pardus 25.2 kurulumunda Secure Boot zinciri
  imzalı bileşenlerle kurulmamış (ESP'de shim yok, GRUB imzasız). Modül
  bunu bildirir ve "Secure Boot'u açmayın" der, ama zinciri kurmaz.
- **Neden "Debian'ın imzalı GRUB'unu kurun" denmiyor:** Pardus
  `grub-efi-amd64-signed` paketini boş bir paketle değiştiriyor ve
  sürümü Debian'ınkinden büyük. Debian'ın paketini elle kurmak Pardus'un
  GRUB'unu değiştirir ve ilk GRUB güncellemesinde geri döner (kural 17;
  güncellemede `grub-install`'un yeniden çalıştığı doğrulandı).
- **Geçici çözüm:** yok; bu Pardus'un dağıtım tercihi. Durum Pardus'a
  bildirilecek (#19).

### 4. shim hiç çalışmadıysa MOK ve SBAT kontrolleri yapılamaz

`MokListRT`, `MokSBStateRT` ve `SbatLevelRT` değişkenlerini shim
oluşturur. shim çalışmadan açılmış bir sistemde bunlar yoktur.

- **Etkisi:** bu alanlar "bilinmiyor" (`null`) olur. shim beklenen yolda
  yoksa SBAT hiç denetlenmez, çünkü zincirde onu uygulayacak bir bileşen
  yoktur (kural 18). Test edilen Pardus kurulumunda durum budur.
- **Geçici çözüm:** gerekmez; zincirde shim yokken bu kontroller zaten
  bir şey korumaz.

### 5. EFI bölümünü incelemek parola ister

ESP dosyaları yalnızca root tarafından okunabilir (Pardus'ta `EFI/` alt
klasörleri `drwx------ root`). Yardımcı araç `pkexec` ile çalışır.

- **Etkisi:** kullanıcı parola girmezse ya da yetkisi yoksa zincir
  incelenmez; sonuç `esp_not_checked` olur. Çekirdek ve EFI değişkenleri
  yine de değerlendirilir.
- **Geçici çözüm:** yok; parolasız sonuç kısmi olarak gösterilir ve
  neyin incelenmediği söylenir (karar 6).

## Doğrulama sınırları

### 6. Yalnızca sanal makinelerde ve iki kurulum yönteminde denendi

Gerçek sistem doğrulaması XFCE ISO'suyla, sanal makinelerde ve iki
kurulum yöntemiyle yapıldı: Debian kurucusu (`docs/pardus-dogrulama.md`)
ve `pardus-installer` (#35, `docs/dogrulama.md`). İkisinde de EFI
bölümünde shim yok ve GRUB imzasız; EFI bölümünün izinleri, `mokutil`
ve yedek önyükleyici kurucuya göre değişiyor.

- **Etkisi:** GNOME sürümü, gerçek donanım ve Pardus'un başka sürümleri
  denenmedi. Nedenin depo düzeyinde olması (boş `grub-efi-amd64-signed`
  paketi) aynı depoyu kullanan kurulumlarda da aynı durumu düşündürüyor,
  ama bu sınanmadı.
- **Geçici çözüm:** yok.

### 7. Secure Boot açık senaryosu gerçek sistemde denenmedi

Test edilen kurulumda imzalı bir zincir olmadığı için "Secure Boot açık
ve sağlıklı" durumu gerçek sistemde oluşmuyor.

- **Etkisi:** `sb_on_*` bulguları yalnızca birim testleri ve sahte kök
  dizinlerle (#8) sınandı. Secure Boot açılınca bu kurulumun açılmaması
  bekleniyor, ama bu da henüz denenmedi.
- **Geçici çözüm:** yok.

### 8. Canlı USB'de çekirdek dosyasının adı doğrulanmadı

Canlı oturumda modül çekirdeği `/run/live/medium/live/` altında arar.

- **Etkisi:** dosya orada farklı bir adla duruyorsa ve birden fazla aday
  varsa çekirdek "bilinmiyor" (`unknown`) olur; çekirdek için
  `check_unavailable` çıkar. Yanlış dosya okunmaz.
- **Geçici çözüm:** doğrulama #7'de sürüyor.

### 9. Arayüz üzerinden uçtan uca test henüz yapılmadı

Modül gerçek Pardus'ta arayüz olmadan, Python'dan çağrılarak çalıştırıldı
(`docs/pardus-dogrulama.md`; artık `python3 -m util.boothealth` ile tek
komut, karar 7).

- **Etkisi:** "Önyükleme Sağlığı" sayfası ve `pkexec` yetki penceresi
  henüz gerçek sistemde denenmedi.
- **Geçici çözüm:** arayüz (#10, #11) ve entegrasyon (#12) bitince
  denenecek; bu madde o zaman güncellenecek.

## Kapsamdan çıkarılanlar

3 Aralık 2026'da grup kararıyla, süre nedeniyle yapılmayacak:

| Issue | İş | Sonucu |
|---|---|---|
| #21 | GRUB ve çekirdek imzasının kriptografik doğrulanması | Madde 1 geçerli kalır. |
| #22 | Forum için kopyalanabilir özet | Kullanıcı sonucu forumda paylaşmak için elle yazar. |
| #23 | Firmware ve aygıt teşhis katmanı | Firmware'e özgü sorunlar (örneğin üreticinin `db` anahtarları) teşhis edilmez. |

## Bilinen hatalar

### 10. Bozuk GRUB uyarı olarak gösterilmez

#14'teki yanlış alarm değerlendirmesinde bulundu (#35,
`docs/dogrulama.md`, madde 3). EFI bölümündeki `EFI/pardus/grubx64.efi`
okunabiliyor ama PE olarak ayrıştırılamıyorsa (`malformed`), kural
motoru yalnızca bilgi düzeyinde `check_unavailable` (konu: GRUB) üretir
ve genel sonuç "bilgi" olur.

- **Etkisi:** Bozuk bir önyükleyici gerçek bir sorun olduğu hâlde
  kullanıcı uyarı görmez; "kontrol edilemedi" görür. Sistem zaten
  açılmış olduğu için bu durum, dosya açılıştan sonra bozulmadıkça
  oluşmaz.
- **Neden düzeltilmedi:** Ayrı bir uyarı yeni bir bulgu kimliği ve
  mesajı gerektirir; `check_unavailable`'ın seviyesini yükseltmek ise
  "kontrol edilemedi" mesajıyla çelişir. Teslim süresi nedeniyle kural
  motoru, mesajlar ve testler değiştirilmedi.
- **Geçici çözüm:** "Teknik ayrıntılar"daki JSON'da (`state` → `esp` → `files`)
  GRUB'un durumu `malformed` olarak görünür.
- **Dosya yoksa (`missing`):** bilgi düzeyinde kalması bilinçlidir;
  modül yalnızca beklenen yola bakar (madde 2), GRUB başka bir yolda
  olabilir.
