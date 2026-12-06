# Önyükleme Sağlığı modülü: mimari

Bu belge modülün dosya yapısını, bileşenler arasındaki veri biçimini ve
alınan mimari kararları gerekçeleriyle birlikte kaydeder. Şema değişirse
önce bu belge güncellenir.

Durum: taslak, grup onayı bekliyor (13 Kasım 2026; bulgu kimlikleri
21 Kasım 2026'da eklendi).

## Bileşenler ve sorumlular

```
src/util/boothealth/
    pe.py          PE ayrıştırıcı                               (Feyza)
    efivars.py     EFI değişken okuyucu                         (Feyza)
    collect.py     yetkisiz toplama: değişkenler, çekirdek, paketler (Feyza)
    rules.py       kural motoru                                 (Feyza)
    check.py       arayüz için giriş noktaları (adım adım)      (Feyza)
    __main__.py    komut satırı: python3 -m util.boothealth     (Feyza)
    messages.py    mesaj kimliği -> çevrilebilir metin          (Sena)
src/BootHealthHelper.py    pkexec ile çalışan yardımcı araç     (Kıvanç)
polkit/                    yardımcı araç için yeni eylem        (Kıvanç)
tests/
    pe_builder.py          testler için sentetik PE üretici
    test_pe.py             PE ayrıştırıcı testleri
    fixtures/efi/          ISO'dan çıkarılan gerçek dosyalar
    fixtures/roots/        senaryo başına sahte kök dizin
```

## Veri akışı

1. `collect.py` yetkisiz okunabilen her şeyi toplar: EFI değişkenleri,
   `/boot` altındaki çekirdek, `dpkg` paket durumu.
2. Kullanıcı izin verirse arayüz `BootHealthHelper.py` aracını `pkexec`
   ile çalıştırır. Araç parametre almaz, EFI bölümündeki sabit yollardaki
   dosyaları `pe.py` ile ayrıştırır, sonucu standart çıktıya JSON olarak
   yazar ve hiçbir şey yazmaz.
3. İki çıktı tek bir durum nesnesinde birleşir. Yetki verilmediyse `esp`
   alanı `null` kalır.
4. `rules.py` durum nesnesini bulgu listesine çevirir.
5. `messages.py` bulgu kimliklerini kullanıcıya gösterilecek metne çevirir.

## Durum nesnesi (şema sürümü 1)

```json
{
  "schema": 1,
  "live_session": false,
  "firmware": { "uefi": true, "secure_boot": false, "setup_mode": false },
  "shim": {
    "validation_disabled": null,
    "mok_hashes": [],
    "sbat_level": { "shim": 4, "grub": 3, "grub.debian": 4 }
  },
  "kernel": {
    "path": "/boot/vmlinuz-6.12.0",
    "status": "ok",
    "pe": { "signed": true, "signature_count": 1 }
  },
  "packages": { "shim-signed": true, "grub-efi-amd64-signed": false },
  "esp": {
    "path": "/boot/efi",
    "files": [
      {
        "role": "grub",
        "path": "/boot/efi/EFI/pardus/grubx64.efi",
        "status": "ok",
        "pe": {
          "signed": false,
          "signature_count": 0,
          "authenticode_sha256": "9f2c...",
          "sbat": [ { "component": "grub", "generation": 5 } ],
          "vendor_cert_present": null
        }
      }
    ],
    "errors": []
  }
}
```

Kurallar:

- **Üç durumlu değerler.** Her mantıksal alan `true`, `false` ya da `null`
  olabilir. `null`, "okunamadı ya da bilinmiyor" demektir. Kural motoru
  `null` gördüğünde uyarı üretmez; kontrolün yapılamadığını bildirir.
- **`status`** dört değerden biridir: `ok`, `missing`, `unreadable`,
  `malformed`. `status` `ok` değilse `pe` alanı `null` olur. Yalnızca
  `kernel.status` beşinci bir değer alabilir: `unknown` (çalışan
  çekirdeğin hangi dosya olduğu belirlenemedi, hiçbir dosya okunmadı;
  `path` `null` olur). `missing` ise beklenen dosyanın gerçekten
  bulunmadığı anlamına gelir; ikisi karıştırılmaz (29 Kasım 2026).
- **`role`** üç değerden biridir: `shim`, `grub`, `fallback`
  (`EFI/BOOT/BOOTX64.EFI`). `esp.files` her zaman bu üç girdiyi bu
  sırayla içerir.
- **`esp.errors`** EFI bölümünün tamamını ilgilendiren sorunları listeler.
  Şimdilik tek değer `esp_not_mounted`'dir: `/boot/efi` bağlı değildir,
  dosyalar okunmaz ve üçü de `unreadable` olarak bildirilir. Tek bir
  dosyanın sorunu `errors`'a değil, o dosyanın `status` alanına yazılır.
- **`pe` nesnesi** `pe.parse()` çıktısının aynısıdır. `sbat` ve
  `vendor_cert_present`, ilgili bölüm dosyada yoksa `null` olur.
- **`sbat_level`** `SbatLevelRT` değişkeninin bileşen adı → en düşük
  kabul edilen sürüm sözlüğüdür. Değişkendeki `sbat,1,<tarih>` başlık
  satırı alınmaz; `grub_sbat_revoked` kuralı yalnızca bileşen adına ve
  sürüme bakar. Değişken okunamazsa `null` olur (28 Kasım 2026).
- Şemaya alan eklemek serbesttir; alan silmek ya da anlamını değiştirmek
  `schema` sayısını artırmayı gerektirir.

## Kural motorunun çıktısı

```json
{
  "live_session": false,
  "overall": "warning",
  "findings": [
    { "id": "sb_off_grub_unsigned", "level": "warning", "evidence": "signature_absent" },
    { "id": "check_unavailable", "level": "info", "evidence": null, "subject": "SbatLevelRT" }
  ]
}
```

- **`findings`**: uyan her bulgu listelenir. Senaryolar birbirini
  dışlamaz; örneğin Setup Mode açık ve GRUB imzasız aynı anda olabilir.
- **`overall`**: listedeki en ciddi seviye (`ok` < `info` < `warning`).
  Arayüzün en üstünde gösterilen genel durum budur.
- **`live_session`**: canlı oturumda `true` olur. Bulgular değişmez;
  arayüz her mesajın yanına "bu kurulu sistem değil" notunu bu alandan
  ekler.

Bulgu nesnesinin alanları:

- **`level`**: `ok` (sağlıklı), `info` (bilgi), `warning` (uyarı).
- **`evidence`**: mesajın kurabileceği en güçlü iddiayı belirler.
  - `signature_absent`: dosyada imza tablosu yok.
  - `signature_present`: imza tablosu var; imza doğrulanmadı.
  - `booted_with_secure_boot`: sistem Secure Boot açıkken açıldı, yani
    *açılışta kullanılan* zincir firmware ve shim tarafından doğrulandı.
    Diskte şu an duran dosyalar hakkında tek başına bir şey söylemez.
  - `state`: bulgu bir EFI değişkenine ya da sistem durumuna dayanıyor,
    imzaya değil.
  - `verified`: kriptografik olarak doğrulandı. Yalnızca isteğe bağlı
    imza doğrulama işlevi (#21) yazılırsa kullanılır.
  - `null`: bulgu bir kanıta dayanmıyor (`esp_not_checked`,
    `check_unavailable`).
- **`subject`** (isteğe bağlı): bulgunun ilgili olduğu kontrol, örneğin
  `grub`, `kernel`, `SbatLevelRT`. Yalnızca `check_unavailable` kullanır.
- **`variant`** (isteğe bağlı): yalnızca `shim_validation_disabled`
  kullanır; birleştirme kuralı 5'e bakınız.
- Kural motoru metin döndürmez. Metinler `messages.py` içinde İngilizce
  yazılır ve `po/tr.po` ile Türkçeye çevrilir; depodaki diğer metinler de
  böyle çalışıyor.

## Bulgu kimlikleri

Durum: taslak, #2'de grup onayı bekliyor (21 Kasım 2026).

Her bulgu için kullanıcıya **tek** bir adım önerilir (gerekçe: karar 5).
Bir bulgu için tek ve net bir öneri yazılamıyorsa o bulgu yanlış
tanımlanmış demektir.

| Kimlik | Seviye | Kanıt | Önerilen tek adım | Geri alma |
|---|---|---|---|---|
| `legacy_boot` | bilgi | `state` | İşlem gerekmiyor; bu kipte Secure Boot kullanılamaz. | – |
| `sb_off_chain_signed` | bilgi | `signature_present` | Dosyalarda imza bulundu ama doğrulanmadı; Secure Boot açılırsa sistemin açılacağı garanti edilemez. Açmak isterseniz geri alma adımını bilerek açın. | Açılmazsa BIOS'tan kapatın. |
| `sb_off_no_shim` | bilgi | `state` | Secure Boot'u açmayın. | Açtıysanız BIOS'tan kapatın. |
| `sb_off_shim_unsigned` | uyarı | `signature_absent` | Secure Boot'u açmayın. | Açtıysanız BIOS'tan kapatın. |
| `sb_off_grub_unsigned` | uyarı | `signature_absent` | Secure Boot'u açmayın. | Açtıysanız BIOS'tan kapatın. |
| `sb_off_kernel_unsigned` | uyarı | `signature_absent` | Secure Boot'u açmayın. | Açtıysanız BIOS'tan kapatın. |
| `sb_on_chain_ok` | sağlıklı | `booted_with_secure_boot` | İşlem gerekmiyor. | – |
| `sb_on_grub_mok_hash` | bilgi | `booted_with_secure_boot` | GRUB güncellemesinden sonra, yeniden başlatmadan önce bu sayfayı kontrol edin. | Açılmazsa BIOS'tan Secure Boot'u kapatın. |
| `sb_on_grub_changed` | uyarı | `signature_absent` | Bir sonraki açılış başarısız olabilir; yeniden başlatmadan önce bunu bilin. | Açılmazsa BIOS'tan Secure Boot'u kapatın. |
| `sb_on_kernel_unsigned` | uyarı | `signature_absent` | Bir sonraki açılış başarısız olabilir; yeniden başlatmadan önce bunu bilin. | Açılmazsa BIOS'tan Secure Boot'u kapatın. |
| `shim_validation_disabled` | uyarı | `state` | GRUB ve çekirdekte imza bulunduysa doğrulamayı yeniden açmayı deneyebilirsiniz (imzaların geçerliliği doğrulanmadı); imzasızsa olduğu gibi bırakın. | `mokutil --disable-validation` |
| `setup_mode` | uyarı | `state` | BIOS'ta Secure Boot anahtarlarını fabrika ayarına döndürün. | BIOS'tan anahtarları yeniden silin. |
| `grub_sbat_revoked` | uyarı | `state` | Secure Boot'u açmayın; açıksa yeniden başlatmadan önce sistemi güncelleyin. | Açılmazsa BIOS'tan Secure Boot'u kapatın. |
| `esp_not_checked` | bilgi | `null` | Tam sonuç için "EFI bölümünü de incele"ye basın. | – |
| `check_unavailable` | bilgi | `null` | İşlem gerekmiyor; sonuç bu kontrol olmadan verildi. | – |

Koşullar:

| Kimlik | Ne zaman üretilir |
|---|---|
| `legacy_boot` | `/sys/firmware/efi` yok |
| `sb_off_chain_signed` | Secure Boot kapalı; shim, GRUB ve çekirdek imzalı |
| `sb_off_no_shim` | Secure Boot kapalı; ESP okundu ve `EFI/pardus/shimx64.efi` yok (`missing`) |
| `sb_off_shim_unsigned` | Secure Boot kapalı, shim imzasız |
| `sb_off_grub_unsigned` | Secure Boot kapalı, GRUB imzasız |
| `sb_off_kernel_unsigned` | Secure Boot kapalı, çekirdek imzasız |
| `sb_on_chain_ok` | Açılış Secure Boot ile yapıldı, shim doğrulaması açık (`validation_disabled` `false`) **ve** diskteki GRUB ile çekirdek imzalı |
| `sb_on_grub_mok_hash` | Secure Boot açık, GRUB imzasız ama Authenticode özeti `MokListRT`'de |
| `sb_on_grub_changed` | Secure Boot açık, GRUB imzasız ve özeti `MokListRT`'de yok (açılıştan sonra diskteki GRUB değişmiş olmalı) |
| `sb_on_kernel_unsigned` | Secure Boot açık, çalışan çekirdeğin diskteki dosyası imzasız (açılıştan sonra değişmiş olmalı) |
| `shim_validation_disabled` | `MokSBStateRT` = 1 |
| `setup_mode` | `SetupMode` = 1 |
| `grub_sbat_revoked` | GRUB'un `.sbat` bölümündeki bileşenlerden herhangi birinin sürümü, `SbatLevelRT`'deki aynı bileşenin en düşük sürümünden küçük |
| `esp_not_checked` | Kullanıcı yetki vermedi; `esp` alanı `null` |
| `check_unavailable` | Bir bulgu için gereken değer `null`, ya da dosya `missing`, `unreadable` veya `malformed` |

Birleştirme kuralları:

1. `legacy_boot` varsa başka hiçbir bulgu üretilmez.
2. `sb_off_chain_signed` ile `sb_off_shim_unsigned` / `sb_off_grub_unsigned` /
   `sb_off_kernel_unsigned` birbirini dışlar. `sb_off_chain_signed` yalnızca üç dosyanın durumu da
   biliniyorsa üretilir; biri bilinmiyorsa onun yerine `check_unavailable`
   çıkar.
3. `sb_on_chain_ok`, `sb_on_grub_mok_hash` ve `sb_on_grub_changed` birbirini
   dışlar. `sb_on_kernel_unsigned` bunların yanına eklenebilir, ama
   `sb_on_chain_ok` ile birlikte çıkmaz.
4. `shim_validation_disabled`, `setup_mode` ve `grub_sbat_revoked`
   diğerlerinden bağımsızdır, yanlarına eklenir.
5. `shim_validation_disabled` için hangi önerinin gösterileceğini kural
   motoru imza durumuna bakarak seçer; kullanıcıya seçenek sunulmaz.
   Seçim bulgunun `variant` alanındadır: `chain_signed` (GRUB ve çekirdek
   imzalı, doğrulamayı yeniden açın), `chain_unsigned` (biri imzasız,
   olduğu gibi bırakın) ya da `null` (bilinmiyor; mesaj temkinli olanı,
   yani "olduğu gibi bırakın"ı göstermeli).

28 Kasım 2026'da eklenen birleştirme kuralları (#5):

6. **ESP okunmadıysa zincir hakkında iddia yok.** Secure Boot açık ve
   `esp` `null` ise `sb_on_chain_ok` üretilmez, `esp_not_checked` çıkar.
   GRUB'u bilmeden "her şey yolunda" demek delilsiz bir iddia olurdu.
7. **ESP okunmadıysa çekirdek yine değerlendirilir.** Çekirdek imzasızsa
   `sb_off_kernel_unsigned` / `sb_on_kernel_unsigned` `esp` olmadan da
   çıkar. GRUB ve shim için ayrıca `check_unavailable` üretilmez;
   `esp_not_checked` ikisini de kapsar.
8. **`secure_boot` `null` ise** hiçbir `sb_*` bulgusu üretilmez;
   `check_unavailable` (konu `SecureBoot`) çıkar. `/sys/firmware/efi`
   var ama efivarfs bağlı değilse (`efivars` klasörü yok ya da boş ve
   bağlama noktası değil) `collect`
   `SecureBoot` ve `SetupMode`'u `false` değil `null` yazar. 4. kuraldaki bağımsız
   bulgular yine değerlendirilir.
9. **shim doğrulaması kapalıysa** (`validation_disabled` `true`) `sb_on_*`
   bulguları üretilmez. shim doğrulama yapmadıysa "Secure Boot ile
   açıldı" zincir hakkında kanıt değildir; durumu
   `shim_validation_disabled` anlatır.
10. **`validation_disabled` `null` ise** `check_unavailable` yalnızca
    Secure Boot açıkken çıkar. Kapalıyken shim zaten hiçbir şeyi
    doğrulamaz, bu değeri bilmemek sonucu değiştirmez.
11. **Her konu bir kez.** Aynı konu için `check_unavailable` ve
    `esp_not_checked` listede en fazla bir kez geçer.
12. **Sıra.** Bulgular en ciddiden en hafife sıralanır (`warning`,
    `info`, `ok`); arayüz listeyi bu sırayla gösterebilir.

28 Kasım 2026 akşamı, kod incelemesinden sonra eklenenler:

13. **`validation_disabled` `null` ise `sb_on_chain_ok` üretilmez.**
    "Secure Boot ile açıldı" yalnızca shim'in kendisini kanıtlar; GRUB
    ve çekirdeğin doğrulandığını ancak shim doğrulaması açıksa söyler.
    Bunu bilmeden "sağlıklı" demek, kural 9'un mantığına ve `null` =
    bilinmiyor ilkesine aykırı olurdu: kullanıcı aynı ekranda hem
    "kontrol edilemedi" hem "her şey yolunda" görürdü. İmzasız GRUB ve
    çekirdek bulguları yine üretilir, çünkü onlar diskte doğrudan
    görülen bir eksikliğe dayanır.
14. **SBAT kısmi okunmaz.** GRUB'un `.sbat` bölümünde okunamayan tek
    bir satır bile varsa bölümün tamamı `null` sayılır; bölüm okunsa
    da `grub` satırı yoksa `check_unavailable` (konu `grub_sbat`) çıkar.
    Bozuk satırı atlamak, o satırdaki bileşeni iptal kontrolünden
    sessizce düşürür ve yanlış bir "iptal yok" sonucu verirdi.
15. **Secure Boot kapalı ve shim imzasızsa** `sb_off_shim_unsigned`
    üretilir. Bu bulgu olmadan durum boş bir "sağlıklı" ekranı
    veriyordu, çünkü `sb_off_chain_signed` üç dosyanın da imzalı
    olmasını ister ve shim için ayrı bir kural yoktu.

28 Kasım 2026 gecesi, gerçek Pardus 25.2 kurulumundan sonra eklenen
(`docs/pardus-dogrulama.md`):

16. **shim yoksa bu bir bilgidir, "kontrol edilemedi" değil.** Secure
    Boot kapalıyken ESP okunduysa ve shim dosyası yoksa
    `sb_off_no_shim` üretilir; shim için `check_unavailable` çıkmaz ve
    `sb_off_chain_signed` üretilmez. Yardımcı araç ESP bağlı değilken
    `unreadable` yazar, `missing` yalnızca dosya gerçekten yokken gelir;
    bu yüzden "beklenen yolda (`EFI/pardus/shimx64.efi`) shim yok" kesin
    bir gözlemdir. Bu, başka bir klasörde ya da başka bir açılış
    girdisinde shim olmadığını kanıtlamaz: yardımcı araç yalnızca sabit
    yollara bakar (bilinen kısıt, #27). Pardus 25.2'de firmware'in
    gerçekten açtığı dosya `efibootmgr` ile ayrıca doğrulandı
    (`docs/pardus-dogrulama.md`). Gerekçe: varsayılan Pardus
    25.2 kurulumunda ESP'de shim hiç yok. "Kontrol edilemedi" demek her
    Pardus kullanıcısına yanlış bir belirsizlik gösterirdi. Seviye
    `info`, çünkü asıl uyarıyı yanındaki `sb_off_grub_unsigned` verir.
    Secure Boot açıkken bu bulgu üretilmez: sistem açılmışsa zincir
    shim'siz de çalışıyordur ve önerilecek bir adım yoktur.
17. **"Debian'ın imzalı GRUB'unu kurun" önerilmez.** Pardus
    `grub-efi-amd64-signed` paketini boş bir paketle değiştiriyor ve bu
    paketin sürümü Debian'ınkinden büyük. Debian'ın paketini elle kurmak
    Pardus'un değiştirdiği GRUB'un yerine Debian'ınkini koyar ve ilk
    güncellemede boş paket geri gelir. Bu, karar 5'teki "tek ve geri
    alınabilir adım" ilkesine uymaz; modülün okuma-yalnız kapsamının da
    dışındadır. Durum bilinen kısıtlar arasında belgelenir (#27).
18. **shim beklenen yolda yoksa SBAT denetlenmez.** SBAT'ı shim uygular;
    zincirde shim yoksa GRUB'un `.sbat` bölümü hiçbir şeyi
    engellemez. Bu durumda `grub_sbat_revoked` ve SBAT için
    `check_unavailable` üretilmez: "kontrol edilemedi" (kontrol
    uygulanabilir ama sonuç alınamadı) ile "uygulanamaz" (kontrol bu
    zincir için geçerli değil) farklı şeylerdir, burada ikincisi
    geçerli. Yeni bir bulgu kimliği gerekmez; uygulanamayan kontrol
    bulgu üretmez. Gerçek Pardus kurulumunda makinede derlenen GRUB'da
    `.sbat` bölümü yok; bu kural olmadan kullanıcı gereksiz bir "kontrol
    edilemedi" satırı görüyordu. Shim okunamıyorsa (`unreadable`) SBAT
    denetimi yine yapılır (29 Kasım).

`check_unavailable` için kullanılan `subject` değerleri: `SecureBoot`,
`SetupMode`, `MokSBStateRT`, `MokListRT`, `SbatLevelRT`, `kernel`, `grub`,
`shim` (okunamıyor ya da bozuk; yoksa kural 16), `grub_sbat` (GRUB'da
`.sbat` bölümü yok, okunamıyor ya da `grub` satırı içermiyor).

Test ve demo kuralı: her bulgu kimliği için `tests/fixtures/roots/`
altında en az bir sahte kök dizin bulunur (#8). Böylece her senaryo
birim testinde sınanır ve demoda Secure Boot açık bir makine
gerektirmeden gösterilebilir.

Öneriden sapmalar (sapmalar belgesine işlenecek):

- Önerideki "Secure Boot kapalı, GRUB veya çekirdek imzasız" senaryosu
  ikiye bölündü (`sb_off_grub_unsigned`, `sb_off_kernel_unsigned`), çünkü
  iki durumun nedeni ve çözümü farklı.
- Önerideki tabloda olmayan altı bulgu eklendi: `sb_on_grub_changed`,
  `sb_on_kernel_unsigned` (28 Kasım), `sb_off_shim_unsigned` (28 Kasım;
  yoksa imzasız shim boş bir "sağlıklı" sonuç veriyordu),
  `sb_off_no_shim` (28 Kasım; varsayılan Pardus kurulumunda shim yok),
  `esp_not_checked`, `check_unavailable`.
- `evidence` alanına `booted_with_secure_boot` ve `state` değerleri
  eklendi.

## Kararlar ve gerekçeleri

### 1. Modül `src/util/boothealth/` alt paketi olarak yazılır

Depodaki diğer yardımcı modüller (`DualBootManager.py`,
`SystemReportManager.py`) `src/util/` altında tek dosyadır. Bu modül için
alt paket seçildi, çünkü:

- Modül beş dosyadan oluşuyor. Tek dosyada toplanırsa üç kişinin aynı
  dosyada çalışması birleştirme çakışması üretir; ayrı dosyalarda iş
  bölümü dosya sınırlarıyla örtüşür.
- Önerideki "bağımsız modül" iddiası depoda görünür olur: mevcut koda
  dokunan yerler (arayüz bağlantısı, rapor satırı, polkit eylemi) ile
  yeni yazılan kod ayrı durur. Pull request incelemesinde ve raporda
  "bizim katkımız şu klasör" denebilir.
- `pe.py`, `efivars.py` ve `rules.py` GTK'ye ve çalışan sisteme bağlı
  değildir. Alt paket, bunların Pardus kurulu olmayan bir makinede
  `unittest` ile sınanmasını kolaylaştırır.

Değerlendirilen alternatif: `src/util/BootHealthManager.py` tek dosyası.
Depo düzenine daha yakın, ama yukarıdaki üç yararı sağlamıyor.

### 2. İlk sürümde imzalayanın adı okunmaz; yalnızca imza var/yok

"Microsoft UEFI CA 2011 ile imzalı" diyebilmek için imza bloğunun
(PKCS#7, DER kodlu ASN.1) ayrıştırılması gerekir. İlk sürümde bu
yapılmıyor, çünkü:

- Standart kütüphanede ASN.1 ayrıştırıcı yok. Ya elle yazılmalı ya da ek
  paket bağımlılığı eklenmeli; ikincisi "ek paket gerekmez" hedefine
  aykırı.
- Sekiz teşhis senaryosunun hiçbiri imzalayanın adına bakmıyor. Hepsi
  imzanın varlığına, MOK'taki özete, SBAT seviyesine ya da EFI
  değişkenlerine dayanıyor.
- Yardımcı araç root yetkisiyle çalışıyor. Root olarak çalışan kodda
  karmaşık bir ikili biçim ayrıştırıcısı, gereksiz yere büyüyen bir
  saldırı yüzeyi demek.

İmzalayan adı, isteğe bağlı "kriptografik doğrulama" işleviyle birlikte
ele alınır; o işlev sertifikayı zaten ayrıştırmak zorunda.

Sonucu: ilk sürümün mesajları "imzalı" der, "geçerli imzalı" ya da
"Microsoft tarafından imzalı" demez. `evidence` alanı bunu zorunlu kılar.
Öneri metinleri de buna uyar: imza bulunduğunda bile "Secure Boot'u
açabilirsiniz" denmez. Metin üç şeyi söyler: imza bilgisi bulundu,
imza kriptografik olarak doğrulanmadı, Secure Boot açılırsa sistemin
açılacağı garanti edilemez. Geri alma adımı (BIOS'tan kapatmak) her
zaman yanında verilir. Bir dosyada Authenticode imzası bulunması,
firmware'in imzalayan sertifikaya güveneceğini göstermez. Kriptografik doğrulama (imzanın firmware'in `db`
anahtarlarına kadar zincirlenmesi) bu sürümün kapsamı dışında kalır;
`db` değişkenlerini ve X.509 zincirini ayrıştırmak ayrı bir iş ve root
altında büyüyen bir saldırı yüzeyi demek.

### 3. Rapor özeti arşive `boot_health.json` olarak eklenir

Önerideki "sistem raporu satırı" şöyle gerçekleştirilir:
`SystemReportManager._generate_report()` içinde durum nesnesi ve bulgu
listesi rapor arşivine `boot_health.json` adıyla yazılır. Gerekçe:

- Rapor zaten `pkexec` ile root olarak üretiliyor. EFI bölümü aynı
  yetkiyle okunur; kullanıcıdan ikinci bir yetki istenmez.
- Mevcut koda eklenen şey tek bir işlev çağrısıdır. Arşivdeki diğer
  dosyaların biçimi değişmez.
- Destek tarafında JSON, serbest metinden daha kolay işlenir; arşivde
  `system_info.json` da bu biçimde duruyor.

### 4. Yardımcı araç ayrı dosya ve ayrı polkit eylemidir

Depodaki `Actions.py` de `pkexec` ile çalışıyor, ancak komut parametresi
alıyor ve etkin oturumda parola sormuyor. 19 Ekim kararı (parametre
almayan, kullanıcı onayıyla çalışan yardımcı) bununla bağdaşmadığı için
`BootHealthHelper.py` ayrı tutulur ve kendi eylem tanımını alır.

### 5. Her bulguya tek ve geri alınabilir bir adım önerilir

Bulgu tablosundaki "Önerilen tek adım" ve "Geri alma" sütunlarının
gerekçesi. Kullanıcı ne yapacağını tek bakışta anlamalı: birden fazla
seçenek onu karar vermeye zorlar ve yanlış seçimin bedeli sistemin
açılmaması olabilir. Bu yüzden önerilen adım tektir, geri alınabilir
olmalıdır ve geri alma yolu yanında yazılır ("Açılmazsa BIOS'tan
kapatın"). Geri alınamayan ya da birden fazla seçenek gerektiren bir
öneri yazılamıyorsa bulgu yanlış tanımlanmış demektir. Kural 17
("Debian'ın imzalı GRUB'unu kurun" önerilmez) bu kararın sonucudur.

(Bu bölüm 21 Kasım'dan beri tabloda ve kural 17'de "karar 5" olarak
anılıyordu ama yazılmamıştı; 4 Aralık'ta eklendi.)

### 6. Modül arayüze ayrı adımlarla açılır (`check.py`)

Arayüz modülü tek bir `run(with_esp=...)` çağrısıyla değil, ayrı
adımlarla kullanır:

```python
state = check.collect_state()            # root gerekmez, hızlı
result = check.evaluate(state)           # sayfa açılınca hemen gösterilir
# kullanıcı "EFI bölümünü incele" derse, arka plan iş parçacığında:
esp, reason = check.read_esp()           # pkexec: parola bekler
result = check.evaluate(check.add_esp(state, esp))
```

Gerekçe:

- **Parolanın ne zaman sorulacağına kullanıcı karar verir.** Sayfa
  parolasız açılır, sonuç hemen görünür (`esp_not_checked` ile); parola
  penceresi yalnızca kullanıcı isteyince gelir. Tek çağrıda ya parola
  sayfa açılır açılmaz sorulurdu ya da ikinci bir çağrı gerekirdi.
- **İş tekrarlanmaz, sonuçlar tutarlı kalır.** ESP eklenirken sistem
  yeniden toplanmaz; aynı durum nesnesine yalnızca `esp` eklenir. İki
  ayrı toplama arasında sistem değişirse (örneğin çekirdek güncellenirse)
  ekrandaki iki sonuç birbirini tutmayabilirdi.
- **Bekleyen kısım belli olur.** `pkexec` kullanıcı parolayı girene
  kadar bekler. Arayüz donmasın diye yalnızca `read_esp()` arka planda
  çağrılır (pardus-about'ta `Gio.Task`); diğer adımlar hızlıdır.
- **Parçalar ayrı test edilir; #13 aynı durum nesnesini kullanır.**

`read_esp()` beklenen hiçbir durumda hata fırlatmaz, `(esp, None)` ya da
`(None, neden)` döner. `pkexec` çıkış kodları: 126 → `cancelled`
(kullanıcı pencereyi kapattı), 127 → `denied` (yetki verilmedi), diğer
kodlar, `pkexec`'in olmaması ve bozuk JSON → `failed`. Yardımcı aracın
kendisi her zaman 0 ile çıktığı için (karar 4) 126 ve 127 yalnızca
`pkexec`'ten gelir. Üç durumda da `esp` `null` kalır ve kural motoru
`esp_not_checked` üretir; nedeni gösterip göstermemek arayüzün kararı.

Bedeli: arayüz bir yerine iki üç çağrı yapar. `add_esp()` bunu iki
satıra indirmek için var.

### 7. Komut satırı girişi (`python3 -m util.boothealth`)

`src/` klasöründen:

```
python3 -m util.boothealth                         # parolasız
python3 -m util.boothealth --esp                   # EFI bölümüyle (parola sorar)
python3 -m util.boothealth --root DİZİN --esp-json DOSYA   # sahte kök (#8)
```

Çıktı `{"state", "result", "esp_error"}` JSON'udur. Gerekçe:

- Modül arayüz olmadan baştan sona çalıştırılabilir. Pardus sanal
  makinesindeki uçtan uca test (`docs/pardus-dogrulama.md`) bu sayede
  tek komuta iner; video ve demo için de kullanılır.
- `--root` ile sahte kök dizinler (#8) çalıştırılabilir.
- `--esp` ile `--root` birlikte kullanılamaz: `pkexec` her zaman gerçek
  `/boot/efi`'yi okur, sahte bir kökle karıştırılırsa sonuç hiçbir gerçek
  sistemi anlatmaz. Sahte kök için ESP `--esp-json` ile verilir.

## `pe.py` hakkında notlar

- Yalnızca standart kütüphaneyi (`struct`, `hashlib`) kullanır.
- `parse(data)` bozuk dosyada `PEError` fırlatır. `inspect_file(path)`
  hiçbir zaman hata fırlatmaz; sonucu `status` alanında bildirir.
- **Authenticode özeti düz dosya özeti değildir.** Sağlama toplamı alanı,
  sertifika tablosu girdisi ve sertifika tablosunun kendisi hesap dışında
  tutulur. shim, MOK'a kayıtlı özetleri bu değerle karşılaştırır; "GRUB
  imzasız ama özeti MOK'a kayıtlı" senaryosu bu yüzden bu alana dayanır.
- **Uzun bölüm adları.** PE bölüm adı 8 baytla sınırlıdır. `.vendor_cert`
  ve `.sbatlevel` gibi daha uzun adlar bölüm tablosunda `/<sayı>` olarak
  durur ve gerçek ad COFF dizgi tablosundan okunur.
- **Yapısal sınır kontrolleri.** Her okuma dosya sınırına göre denetlenir
  (`_unpack`); bölümler ve sertifika tablosu dosyanın dışını gösteremez;
  her sertifika girdisi en az 8 bayttır ve tablonun içinde kalır; veri
  dizinleri (`NumberOfRvaAndSizes`) optional header'ın içinde kalmalıdır
  (29 Kasım). Kontrol başarısızsa dosya `malformed` sayılır. Amaç bozuk
  dosyaları güvenilir biçimde reddetmektir, bir güvenlik açığını kapatmak
  değil: yardımcı aracın root olarak okuduğu ESP dosyalarına zaten
  yalnızca root yazabilir (Pardus'ta `EFI/` alt klasörleri `drwx------
  root`; `docs/pardus-dogrulama.md`), ve Python'da sınır dışı okuma bellek
  bozulmasına yol açmaz.
- **Bilinçli olarak yapılmayan kontroller.** Bölüm tablosunun
  `SizeOfHeaders` ile tutarlılığı, bölümlerin birbiriyle çakışmaması ve
  sertifika tablosunun 8 bayt hizalı başlaması denetlenmez. Bunlar
  imzanın varlığını ya da Authenticode özetini değiştirmez; firmware'in
  kendisi bu dosyaları yükleyip yüklemeyeceğine ayrıca karar verir.

### Doğrulananlar ve doğrulanmayanlar

- Sentetik PE dosyalarıyla 33 test geçiyor (ikisi gerçek dosya
  bulunmadığı için atlanıyor).
- Authenticode özeti, beş sentetik dosyada bağımsız bir uygulamanın
  (LIEF kütüphanesi) sonucuyla aynı çıkıyor.
- **Gerçek EFI dosyalarıyla henüz sınanmadı.** ISO'dan çıkarılan
  `grubx64.efi` ve `bootx64.efi` dosyaları `tests/fixtures/efi/` altına
  konduğunda `RealFileTests` çalışır. Özellikle `.vendor_cert` bölümünün
  uzun ad olarak saklandığı varsayımı gerçek shim dosyasında
  doğrulanmalı.
- Gerçek dosyada Authenticode özeti `pesign --hash --in <dosya>`
  çıktısıyla karşılaştırılmalı.

## `efivars.py` hakkında notlar

28 Kasım 2026'da grupça alınan kararlar (#3):

- **Ham durum, anlam değil.** `efivars.py` her değişken için
  `pe.inspect_file` ile aynı dört `status` değerini döndürür. "Yok"
  ile "okunamadı" ayrı tutulur, çünkü bazı değişkenlerin yokluğu bir
  anlam taşır: `MokSBStateRT` yoksa shim doğrulaması açıktır. Bu
  yorumu `collect.py` yapar.
- **Yalnızca `efivars`.** Yeni çekirdekler MOK değişkenlerini
  `/sys/firmware/efi/mok-variables/` altında da gösterir, ama oradaki
  dosyaları yalnızca root okuyabilir. Yetkisiz kod tek bir yoldan,
  `/sys/firmware/efi/efivars` altından okur.
- **Bölünmüş `MokListRT`.** shim büyük bir listeyi `MokListRT`,
  `MokListRT1`, `MokListRT2`... diye böler. Parçalar ilk eksik numaraya
  kadar okunup tek liste gibi ayrıştırılır.
- **`sbat_level` sözlüktür** (şema bölümüne bakınız). Aynı bileşen iki
  kez geçerse büyük sürüm alınır, çünkü daha sıkı olan odur.

Biçimle ilgili ayrıntılar:

- `efivarfs` dosyalarının ilk 4 baytı öznitelik alanıdır; veri ondan
  sonra başlar.
- GUID'ler dosyada karışık bayt sırasıyla durur (ilk üç alan
  little-endian). Kod `uuid.UUID(...).bytes_le` kullanır; bunu bir test
  sabitler.
- Okuma 1 MB ile sınırlıdır; bozuk bir değişken belleği şişiremez.

### Doğrulananlar ve doğrulanmayanlar

- Sahte kök dizinlerle 42 test geçiyor: her değişken için var, yok,
  okunamıyor ve bozuk durumları; gerçekçi bir MOK listesi (iki
  sertifika, bir SHA-256 özeti); bölünmüş liste; shim'in
  `SBAT_VAR_LATEST` biçimindeki bir SBAT seviyesi.
- **Gerçek bir makinede henüz denenmedi.** Pardus 25.2 kurulu bir
  sistemde `MokListRT` ve `SbatLevelRT` okunup `mokutil --list-enrolled`
  ve `mokutil --list-sbat-revocations` çıktılarıyla karşılaştırılmalı
  (#7).

## `collect.py` hakkında notlar

28 Kasım 2026'da grupça alınan kararlar (#4). Temel ilke: bir alan
yalnızca okuma soruyu kesin olarak yanıtlıyorsa `true` ya da `false`
olur, aksi hâlde `null`.

| Alan | Değişken okundu | Değişken yok | Okunamadı / bozuk |
|---|---|---|---|
| `firmware.secure_boot` | değeri | `false` (UEFI var ama efivarfs bağlı değilse `null`; UEFI yoksa her zaman `false`) | `null` |
| `firmware.setup_mode` | değeri | `false` (UEFI var ama efivarfs bağlı değilse `null`; UEFI yoksa her zaman `false`) | `null` |
| `shim.validation_disabled` | değeri | shim açtıysa `false`, yoksa `null` | `null` |
| `shim.mok_hashes` | özet listesi | `null` | `null` |
| `shim.sbat_level` | sözlük | `null` | `null` |

- **`SecureBoot` yoksa `false`.** Değişken UEFI 2.3.1'den beri
  standarttır; yokluğu firmware'in Secure Boot desteklemediğini, yani
  kapalı olduğunu gösterir. `null` seçilseydi Secure Boot desteği olmayan
  sanal makinelerde boş yere "kontrol yapılamadı" çıkardı. Ancak bu
  yalnızca efivarfs bağlıyken geçerlidir; bağlı değilse hiçbir değişken
  okunamamıştır, yokluk bir şey söylemez ve değer `null` olur. Aksi hâlde
  kullanıcı yanlış bir "Secure Boot kapalı" sonucu görürdü.
- **efivarfs bağlı mı (`efivars_mounted`).** `/sys/firmware/efi/efivars`
  klasörünü çekirdek kendisi oluşturur; efivarfs bağlı değilken de
  vardır ama boştur, yani klasörün varlığı bir şey kanıtlamaz (28 Kasım
  akşamki ilk düzeltme yalnızca klasörün varlığına bakıyordu, bu yüzden
  29 Kasım'da değiştirildi). Bağlı sayılması için klasör ya bir bağlama
  noktası olmalı ya da en az bir değişken içermeli: firmware `BootOrder`
  gibi değişkenleri her zaman tutar, bağlı bir efivarfs boş olmaz.
  UEFI hiç yoksa (`/sys/firmware/efi` yok, Legacy BIOS) bu kontrol
  yapılmaz: Secure Boot olamayacağı için `secure_boot` ve `setup_mode`
  `false` olur (3 Aralık; 29 Kasım düzeltmesi bu durumu da yanlışlıkla
  `null` yapıyordu). `/proc/self/mountinfo` okunmadı; bu kural sahte kök dizinlerle test
  edilebiliyor ve aynı sonucu veriyor. Gerçek sistemde doğrulama:
  `docs/pardus-dogrulama.md`.
- **"Shim açtı" = `MokListRT` okunabildi.** shim her açılışta bu
  değişkeni oluşturur. shim olmadan açılmış bir sistemde
  `MokSBStateRT`'nin yokluğu bir şey söylemez.
- **`firmware.uefi`** `/sys/firmware/efi` klasörünün varlığıdır.
- **Çekirdek** çalışan çekirdektir: `/boot/vmlinuz-<uname -r>`. Canlı
  oturumda (`/proc/cmdline` içinde `boot=live`) GRUB'un yüklediği
  çekirdek `/run/live/medium/live/` altındadır. Sıra: çalışan sürümün
  adını taşıyan `vmlinuz-<uname -r>`, sonra Debian live'ın kullandığı
  düz `vmlinuz`, sonra tek bir `vmlinuz*` dosyası varsa o.
- **Canlı oturumda `/boot`'a dönülmez.** Orada hiç çekirdek dosyası
  yoksa durum `missing`; birden fazla aday olup hiçbiri çalışan sürümle
  eşleşmezse `unknown` olur (dosyalar var, yalnızca hangisinin çalıştığı
  bilinmiyor). İki durumda da kural motoru `check_unavailable` (konu
  `kernel`) üretir. Gerekçe: canlı ortamdaki `/boot` dosyası GRUB'un yüklediği
  çekirdek değildir; onu incelemek yanlış dosya hakkında hüküm vermek
  olurdu. Önceki sürüm `/boot`'a dönüyordu; `null` = bilinmiyor
  ilkesiyle çeliştiği için kaldırıldı (28 Kasım).
- `/proc/cmdline` okunamazsa `live_session` `null` olur ve **hiçbir
  çekirdek dosyası okunmaz**; durum `unknown` olur. Canlı oturumda olup
  olmadığımızı bilmeden `/boot`'taki dosyanın çalışan çekirdek olduğunu
  varsaymak `null` = bilinmiyor ilkesine aykırıdır (29 Kasım; önceki
  sürüm bu durumda `/boot`'u deniyordu).
- **Paketler** `dpkg` çalıştırılmadan `/var/lib/dpkg/status` dosyasından
  okunur: alt süreç açılmaz ve testte sahte dosya verilebilir. Paketin
  `Status` satırının son kelimesi `installed` ise `true`, değilse
  `false`; dosya okunamazsa `null`.
- `esp` her zaman `null` döner. Yardımcı aracın çıktısını arayüz
  ekler (#12).

### Doğrulananlar ve doğrulanmayanlar

- Sahte kök dizinlerle 30 test geçiyor: Legacy, UEFI, canlı oturum;
  yukarıdaki tablonun her hücresi; okunamayan ve bozuk çekirdek.
- **Pardus 25.2 kurulu sistemde doğrulandı (28 Kasım,
  `docs/pardus-dogrulama.md`):** paket adları Debian'dakiyle aynı;
  `/boot/vmlinuz-*` herkese okunabilir (`-rw-r--r--`), yani çekirdek
  yardımcı araç olmadan incelenebiliyor.
- **Henüz doğrulanmadı:** Pardus canlı USB'sinde çekirdeğin
  `/run/live/medium/live/` altındaki adı.

## Testleri çalıştırma

```bash
python3 -m unittest discover -s tests -v
```

LIEF karşılaştırması isteğe bağlıdır; kütüphane kurulu değilse o test
atlanır (`pip install lief`).
