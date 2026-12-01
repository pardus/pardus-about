#!/usr/bin/python3
"""Generate the fake root directories in tests/fixtures/roots/ (#8).

Every scenario directory holds:

    root/           the files collect.py and the helper read, laid out
                    as on a real system (sys/, proc/, boot/, var/)
    expected.json   the state object collect.py + the helper produce,
                    the hand-written checks it must satisfy, and the
                    finding ids the scenario is meant to trigger
    README.md       what the scenario is and where each value came from

Real values come from tests/fixtures/real/ (see the README there).
EFI files and kernels are small synthetic PE images built with
pe_builder; their .sbat and .vendor_cert sections are copied from the
real Pardus 25.2 files. Real binaries are 1-12 MB each and would make
the repository large; tests/fixtures/efi/ already has the real ones.

Run from the repository root after changing a scenario:

    python3 tests/make_roots.py

and commit the result. test_fixture_roots.py fails if the committed
directories differ from what this script generates.
"""

import json
import os
import shutil
import struct
import sys
import unittest.mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "src"))
sys.path.insert(0, HERE)

import BootHealthHelper as helper  # noqa: E402
from util.boothealth import collect, efivars, pe  # noqa: E402
from pe_builder import build_pe, vendor_cert_section  # noqa: E402
from test_efivars import sha256_list  # noqa: E402

ROOTS_DIR = os.path.join(HERE, "fixtures", "roots")
REAL_DIR = os.path.join(HERE, "fixtures", "real")

# The kernel Pardus 25.2 ships today (linux-image-amd64 6.12.118-1).
KERNEL_RELEASE = "6.12.118+deb13-amd64"

# Every finding id in docs/mimari.md. Each must have at least one root.
FINDING_IDS = (
    "legacy_boot", "sb_off_chain_signed", "sb_off_grub_unsigned",
    "sb_off_kernel_unsigned", "sb_on_chain_ok", "sb_on_grub_mok_hash",
    "sb_on_grub_changed", "shim_validation_disabled", "setup_mode",
    "grub_sbat_revoked", "esp_not_checked", "check_unavailable",
)

ATTRIBUTES_RUNTIME = struct.pack("<I", 0x06)  # as shim creates *RT


def real(*parts):
    with open(os.path.join(REAL_DIR, *parts), "rb") as f:
        return f.read()


def real_var(name, guid):
    return real("efivars", "{}-{}".format(name, guid))


def real_vendor_cert():
    """The DER certificate in the lab machine's MokListRT."""
    data = real_var("MokListRT", efivars.SHIM_GUID)[4:]
    _, _, header_size, sig_size = efivars.ESL_HEADER.unpack_from(data)
    start = efivars.ESL_HEADER.size + header_size + 16  # skip owner GUID
    return data[start:efivars.ESL_HEADER.size + header_size + sig_size]


# Synthetic PE images. The .text payload differs per kind so that each
# kind has its own Authenticode hash.

def shim_image():
    return build_pe(sections=[
        (".text", b"shim 16.1".ljust(64, b"\x90")),
        (".sbat", real("sbat", "shim-16.1-2~deb13u1.csv")),
        (".vendor_cert", vendor_cert_section(real_vendor_cert())),
    ], signatures=2)


def grub_image(vendor):
    """vendor: "pardus" (unsigned, as on the ISO), "pardus-installed"
    (unsigned and without .sbat: built by grub-install at install time)
    or "debian" (signed)."""
    if vendor == "pardus-installed":
        return build_pe(sections=[
            (".text", b"grub pardus-installed".ljust(64, b"\x90"))])
    if vendor == "pardus":
        sbat = real("sbat", "grub-pardus-2.12-9+deb13u2pardus1.csv")
        signatures = 0
    else:
        sbat = real("sbat", "grub-debian-2.12-9+deb13u4.csv")
        signatures = 1
    text = "grub {}".format(vendor).encode("ascii").ljust(64, b"\x90")
    return build_pe(sections=[(".text", text), (".sbat", sbat)],
                    signatures=signatures)


def kernel_image(signed):
    return build_pe(sections=[(".text", b"vmlinuz".ljust(64, b"\x90"))],
                    signatures=1 if signed else 0)


ESP_IMAGES = {
    "shim": shim_image,
    "grub-pardus": lambda: grub_image("pardus"),
    "grub-pardus-installed": lambda: grub_image("pardus-installed"),
    "grub-debian": lambda: grub_image("debian"),
    "grub-truncated": lambda: grub_image("pardus")[:300],
}

ESP_PATHS = dict(helper.ESP_FILES)  # role -> path relative to the ESP

CMDLINE_INSTALLED = ("BOOT_IMAGE=/boot/vmlinuz-{} root=UUID=00000000-0000-"
                     "0000-0000-000000000000 ro quiet splash\n"
                     ).format(KERNEL_RELEASE)
CMDLINE_LIVE = ("BOOT_IMAGE=/live/vmlinuz boot=live components quiet "
                "splash\n")


def dpkg_status(signed_packages):
    """Real Pardus 25.2 stanzas; without the signed packages if asked."""
    stanzas = real("dpkg-status").decode("utf-8").strip().split("\n\n")
    if not signed_packages:
        drop = ("Package: shim-signed\n", "Package: shim-signed-common\n",
                "Package: grub-efi-amd64-signed\n")
        stanzas = [s for s in stanzas if not s.startswith(drop)]
    return "\n\n".join(stanzas) + "\n"


# Scenario fields:
#   name, findings, title, description: shown in README.md
#   uefi: False for a Legacy (BIOS) boot
#   secure_boot, setup_mode: 0 or 1, written into the real variable
#   shim: True if shim booted the system (MokListRT and SbatLevelRT)
#   mok_grub_hash: True to enrol the GRUB image's hash in MokListRT
#   sb_state: MokSBStateRT value, None for no variable
#   sbat_level: SbatLevelRT content; None for the real one,
#               b"" for no variable, "malformed" for a broken one
#   kernel_signed: signature on /boot/vmlinuz-<release>
#   live: live session (kernel under run/live/medium/live)
#   esp: None if the user did not run the helper, else role -> image
#   signed_packages: shim-signed and grub-efi-amd64-signed installed
#                    (default: if the ESP has a shim)
#   checks: "dotted.path": value pairs the state object must contain.
#           In esp.files the role is used instead of a list index.
#   sources: extra lines for the README "where the values come from"

PARDUS_ESP = {"grub": "grub-pardus-installed"}
SIGNED_ESP = {"shim": "shim", "grub": "grub-debian", "fallback": "shim"}

SCENARIOS = [
    {
        "name": "legacy_boot",
        "findings": ["legacy_boot"],
        "title": "Legacy (BIOS) ile açılmış sistem",
        "description": "`/sys/firmware/efi` yok. Diğer hiçbir bulgu "
                       "üretilmemeli (birleştirme kuralı 1).",
        "uefi": False, "esp": None,
        "checks": {"firmware.uefi": False,
                   "firmware.secure_boot": False,
                   "shim.mok_hashes": None},
    },
    {
        "name": "sb_off_chain_signed",
        "findings": ["sb_off_chain_signed"],
        "title": "Secure Boot kapalı, zincirin tamamı imzalı",
        "description": "shim, GRUB ve çekirdek imzalı; Secure Boot "
                       "açılabilir. Pardus 25.2'nin bugünkü paketleriyle "
                       "bu durum oluşmuyor (GRUB imzasız); Debian'ın "
                       "imzalı GRUB'u kurulmuş bir sistemi temsil eder.",
        "esp": SIGNED_ESP,
        "checks": {"firmware.secure_boot": False,
                   "esp.files.shim.pe.signed": True,
                   "esp.files.grub.pe.signed": True,
                   "kernel.pe.signed": True},
        "sources": ["GRUB `.sbat` bölümü Debian'ın imzalı "
                    "`grub-efi-amd64-signed 1+2.12+9+deb13u4` paketinden."],
    },
    {
        "name": "sb_off_grub_unsigned",
        "findings": ["sb_off_grub_unsigned"],
        "title": "Kurulu Pardus 25.2: Secure Boot kapalı, GRUB imzasız",
        "description": "`pardus-installer` ile kurulmuş bir Pardus "
                       "25.2 (docs/dogrulama.md bulgu 4, 5, 14): EFI "
                       "bölümünde yalnızca imzasız ve `.sbat` bölümü "
                       "olmayan `EFI/pardus/grubx64.efi` var, shim ve "
                       "yedek önyükleyici yok, shim zincirde olmadığı "
                       "için `MokListRT` ve `SbatLevelRT` yok, imzalı "
                       "paketler kurulu değil.",
        "shim": False, "esp": PARDUS_ESP,
        "checks": {"firmware.secure_boot": False,
                   "shim.validation_disabled": None,
                   "esp.files.grub.pe.signed": False,
                   "esp.files.shim.status": "missing",
                   "esp.files.grub.pe.sbat": None,
                   "packages.grub-efi-amd64-signed": False},
        "sources": ["Kurulum sonrası durum, `pardus-installer` 4.0.1 ile "
                    "sanal makineye yapılan kurulumda ölçüldü (#7): EFI "
                    "bölümü, değişkenler ve paketler bu dizindekiyle "
                    "aynı."],
    },
    {
        "name": "sb_off_kernel_unsigned",
        "findings": ["sb_off_kernel_unsigned"],
        "title": "Secure Boot kapalı, çekirdek imzasız",
        "description": "Zincirin geri kalanı imzalı, çalışan çekirdek "
                       "imzasız (örneğin kullanıcının derlediği çekirdek).",
        "esp": SIGNED_ESP, "kernel_signed": False,
        "checks": {"kernel.pe.signed": False,
                   "esp.files.grub.pe.signed": True},
    },
    {
        "name": "sb_on_chain_ok",
        "findings": ["sb_on_chain_ok"],
        "title": "Secure Boot açık, diskteki GRUB ve çekirdek imzalı",
        "description": "Sağlıklı durum.",
        "secure_boot": 1, "esp": SIGNED_ESP,
        "checks": {"firmware.secure_boot": True,
                   "esp.files.grub.pe.signed": True,
                   "kernel.pe.signed": True},
    },
    {
        "name": "sb_on_grub_mok_hash",
        "findings": ["sb_on_grub_mok_hash"],
        "title": "Secure Boot açık, imzasız GRUB'un özeti MOK'ta",
        "description": "Pardus GRUB'u imzasız; kullanıcı Secure Boot ile "
                       "açabilmek için özetini `mokutil --import-hash` ile "
                       "kaydetmiş. `MokListRT` gerçek listeye GRUB "
                       "görüntüsünün Authenticode özeti eklenerek üretildi.",
        "secure_boot": 1, "mok_grub_hash": True,
        "esp": {"shim": "shim", "grub": "grub-pardus"},
        "checks": {"firmware.secure_boot": True,
                   "esp.files.grub.pe.signed": False},
    },
    {
        "name": "sb_on_grub_changed",
        "findings": ["sb_on_grub_changed"],
        "title": "Secure Boot açık, imzasız GRUB'un özeti MOK'ta yok",
        "description": "Bir önceki senaryodaki sistemde GRUB yeniden "
                       "kurulmuş: diskteki dosyanın özeti artık "
                       "`MokListRT`'de değil, bir sonraki açılış "
                       "başarısız olabilir.",
        "secure_boot": 1,
        "esp": {"shim": "shim", "grub": "grub-pardus"},
        "checks": {"firmware.secure_boot": True,
                   "shim.mok_hashes": [],
                   "esp.files.grub.pe.signed": False},
    },
    {
        "name": "shim_validation_disabled",
        "findings": ["shim_validation_disabled"],
        "title": "shim doğrulaması kapatılmış",
        "description": "`mokutil --disable-validation` sonrası: "
                       "`MokSBStateRT` = 1. İmzasız Pardus GRUB'u bu "
                       "yüzden açılabiliyor. **Dikkat:** GRUB'un özeti "
                       "MOK'ta olmadığı için `sb_on_grub_changed` koşulu "
                       "da sağlanıyor; oysa doğrulama kapalıyken GRUB "
                       "değişmemiş olabilir. Kural motoru (#5) bu durumda "
                       "`sb_on_grub_changed` üretmemeli.",
        "secure_boot": 1, "sb_state": 1,
        "esp": {"shim": "shim", "grub": "grub-pardus"},
        "checks": {"shim.validation_disabled": True,
                   "firmware.secure_boot": True},
    },
    {
        "name": "setup_mode",
        "findings": ["setup_mode"],
        "title": "Firmware Setup Mode'da",
        "description": "Platform anahtarı silinmiş: `SetupMode` = 1, "
                       "Secure Boot kapalı.",
        "setup_mode": 1, "esp": SIGNED_ESP,
        "checks": {"firmware.setup_mode": True,
                   "firmware.secure_boot": False},
    },
    {
        "name": "grub_sbat_revoked",
        "findings": ["grub_sbat_revoked", "sb_off_grub_unsigned"],
        "title": "GRUB'un SBAT sürümü iptal edilmiş",
        "description": "Varsayımsal ama gerçek değerlerden türetilmiş: "
                       "shim'in SBAT seviyesi `grub,7`'ye (Debian GRUB'unun "
                       "bugünkü sürümü) yükselirse Pardus GRUB'u "
                       "(`grub,5`) iptal edilmiş sayılır "
                       "(docs/dogrulama.md bulgu 11).",
        "sbat_level": b"sbat,1,2025051000\nshim,4\ngrub,7\n",
        "esp": {"shim": "shim", "grub": "grub-pardus"},
        "checks": {"shim.sbat_level": {"shim": 4, "grub": 7}},
        "sources": ["`SbatLevelRT` başlık satırı shim 16.1'in `.sbatlevel` "
                    "bölümündeki `latest` seviyesinden; `grub,7` "
                    "varsayımsal."],
    },
    {
        "name": "esp_not_checked",
        "findings": ["esp_not_checked"],
        "title": "Kullanıcı EFI bölümünün incelenmesine izin vermedi",
        "description": "Yardımcı araç çalıştırılmadı (`pkexec` 126/127): "
                       "`esp` alanı `null`, `root/boot/efi` yok.",
        "esp": None,
        "checks": {"esp": None},
    },
    {
        "name": "check_unavailable",
        "findings": ["check_unavailable"],
        "title": "Bazı kontroller yapılamadı",
        "description": "`SbatLevelRT` bozuk (`malformed` → `sbat_level: "
                       "null`) ve EFI bölümündeki GRUB yarıda kesilmiş "
                       "(`malformed`). Her biri için `check_unavailable` "
                       "beklenir (`subject`: `SbatLevelRT`, `grub`).",
        "sbat_level": "malformed",
        "esp": {"shim": "shim", "grub": "grub-truncated"},
        "checks": {"shim.sbat_level": None,
                   "esp.files.grub.status": "malformed"},
    },
    {
        "name": "live_session",
        "findings": ["esp_not_checked"],
        "title": "Pardus 25.2 canlı USB oturumu",
        "description": "`/proc/cmdline` içinde `boot=live`; çekirdek "
                       "`/run/live/medium/live/vmlinuz` (ISO'daki adı). "
                       "Bulgular değişmez, arayüz \"bu kurulu sistem "
                       "değil\" notunu ekler.",
        "live": True, "esp": None,
        "checks": {"live_session": True,
                   "kernel.path": "/run/live/medium/live/vmlinuz",
                   "packages.shim-signed": False},
        "sources": ["Canlı çekirdeğin yolu Pardus 25.2 XFCE ISO'sundan "
                    "(`/live/vmlinuz`). Canlı sistemin paket listesinde "
                    "(`live/filesystem.packages`) imzalı paketler yok. "
                    "Canlı USB'de `/boot/efi` bağlı olmadığı için `esp` "
                    "boş bırakıldı."],
    },
]


def write(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(data.encode("utf-8") if isinstance(data, str) else data)


def build_root(scenario, root):
    vars_dir = os.path.join(root, efivars.EFIVARS_DIR)
    esp_images = {role: ESP_IMAGES[kind]()
                  for role, kind in (scenario["esp"] or {}).items()}

    if scenario.get("uefi", True):
        def put(name, guid, data):
            write(os.path.join(vars_dir, "{}-{}".format(name, guid)), data)

        secure_boot = real_var("SecureBoot", efivars.GLOBAL_GUID)
        put("SecureBoot", efivars.GLOBAL_GUID,
            secure_boot[:4] + bytes([scenario.get("secure_boot", 0)]))
        setup_mode = real_var("SetupMode", efivars.GLOBAL_GUID)
        put("SetupMode", efivars.GLOBAL_GUID,
            setup_mode[:4] + bytes([scenario.get("setup_mode", 0)]))

        if scenario.get("shim", True):
            mok = real_var("MokListRT", efivars.SHIM_GUID)
            if scenario.get("mok_grub_hash"):
                grub = pe.parse(esp_images["grub"])
                digest = bytes.fromhex(grub["authenticode_sha256"])
                mok += sha256_list(digest)
            put("MokListRT", efivars.SHIM_GUID, mok)

            sbat = scenario.get("sbat_level")
            if sbat is None:
                put("SbatLevelRT", efivars.SHIM_GUID,
                    real_var("SbatLevelRT", efivars.SHIM_GUID))
            elif sbat == "malformed":
                put("SbatLevelRT", efivars.SHIM_GUID,
                    ATTRIBUTES_RUNTIME + b"\xff\xfe not sbat\0")
            elif sbat:
                put("SbatLevelRT", efivars.SHIM_GUID,
                    ATTRIBUTES_RUNTIME + sbat)

            if scenario.get("sb_state") is not None:
                put("MokSBStateRT", efivars.SHIM_GUID,
                    ATTRIBUTES_RUNTIME + bytes([scenario["sb_state"]]))

    kernel = kernel_image(scenario.get("kernel_signed", True))
    if scenario.get("live"):
        write(os.path.join(root, collect.CMDLINE), CMDLINE_LIVE)
        write(os.path.join(root, collect.LIVE_KERNEL_DIR, "vmlinuz"), kernel)
    else:
        write(os.path.join(root, collect.CMDLINE), CMDLINE_INSTALLED)
        write(os.path.join(root, "boot", "vmlinuz-" + KERNEL_RELEASE),
              kernel)

    # By default the signed packages are installed exactly when shim is
    # on the ESP: that is where the ESP's shim comes from.
    signed = scenario.get("signed_packages",
                          "shim" in (scenario["esp"] or {}))
    write(os.path.join(root, collect.DPKG_STATUS), dpkg_status(signed))

    for role, image in esp_images.items():
        write(os.path.join(root, "boot", "efi", ESP_PATHS[role]), image)


def esp_of(root):
    """The helper's output for a fixture root, as on a real system.

    None if the root has no boot/efi (the helper was not run). The
    fixture directory is not a mount point, so the helper's mount check
    is bypassed, and paths are reported relative to /boot/efi.
    """
    esp_dir = os.path.join(root, "boot", "efi")
    if not os.path.isdir(esp_dir):
        return None
    with unittest.mock.patch.object(helper.os.path, "ismount",
                                    return_value=True):
        esp = helper.collect_esp(esp_dir)
    esp["path"] = helper.ESP_PATH
    for entry in esp["files"]:
        entry["path"] = helper.ESP_PATH + "/" + ESP_PATHS[entry["role"]]
    return esp


def state_of(root):
    """The state object the module builds for a fixture root."""
    state = collect.collect(root, kernel_release=KERNEL_RELEASE)
    state["esp"] = esp_of(root)
    return state


def lookup(state, dotted):
    """Value at a dotted path; esp.files.<role> selects by role."""
    value = state
    parts = dotted.split(".")
    i = 0
    while i < len(parts):
        part = parts[i]
        if part == "files" and isinstance(value.get("files"), list):
            role = parts[i + 1]
            value = next(f for f in value["files"] if f["role"] == role)
            i += 2
            continue
        value = value[part]
        i += 1
    return value


def failed_checks(state, checks):
    return {path: (expected, lookup(state, path))
            for path, expected in checks.items()
            if lookup(state, path) != expected}


SOURCES_COMMON = [
    "`SecureBoot`, `SetupMode`, `MokListRT`, `SbatLevelRT`: laboratuvar "
    "makinesinin (gerçek UEFI, Debian 13, shim 16.1) değişkenleri, "
    "`tests/fixtures/real/efivars/`. `SecureBoot` ve `SetupMode` için "
    "yalnızca değer baytı senaryoya göre değiştirildi.",
    "`var/lib/dpkg/status`: Pardus 25.2 kapsayıcısındaki gerçek "
    "kayıtlar (`tests/fixtures/real/dpkg-status`).",
    "EFI dosyaları ve çekirdek: `pe_builder` ile üretilen küçük PE "
    "dosyaları. `.sbat` bölümleri gerçek Pardus ISO'su ve Debian "
    "paketlerindeki dosyalardan, shim'in `.vendor_cert` bölümü "
    "`MokListRT`'deki gerçek Debian Secure Boot CA sertifikasından.",
    "Çekirdek sürümü `{}` (Pardus 25.2'nin bugünkü çekirdeği).".format(
        KERNEL_RELEASE),
]


def readme(scenario):
    lines = [
        "# {}".format(scenario["name"]),
        "",
        scenario["title"] + ".",
        "",
        scenario["description"],
        "",
        "Beklenen bulgular (en az bunlar): " + ", ".join(
            "`{}`".format(f) for f in scenario["findings"]) + ".",
        "",
        "## Değerlerin kaynağı",
        "",
    ]
    lines += ["- " + line for line in SOURCES_COMMON]
    lines += ["- " + line for line in scenario.get("sources", [])]
    return "\n".join(lines) + "\n"


def index_readme():
    lines = [
        "# Senaryo başına sahte kök dizinler (#8)",
        "",
        "Bu dizinler `tests/make_roots.py` ile üretilir; elle "
        "değiştirmeyin. Her dizinde `root/` (gerçek sistemdeki "
        "yerleşimle), `expected.json` ve `README.md` vardır.",
        "",
        "`expected.json` alanları: `state` (collect.py ve yardımcı "
        "aracın birlikte ürettiği durum nesnesi), `checks` (senaryonun "
        "elle yazılmış koşulları), `findings` (kural motorunun en az "
        "üretmesi gereken bulgular; #5 bu listeyle sınanabilir).",
        "",
        "`root/boot/efi/` yardımcı aracın okuduğu EFI bölümüdür. "
        "Test verisi kipinde arayüz yardımcı aracı `pkexec` olmadan bu "
        "dizinle çalıştırabilir (bkz. `make_roots.esp_of`).",
        "",
        "| Dizin | Senaryo | Beklenen bulgular |",
        "|---|---|---|",
    ]
    for s in SCENARIOS:
        lines.append("| [`{0}`]({0}/README.md) | {1} | {2} |".format(
            s["name"], s["title"],
            ", ".join("`{}`".format(f) for f in s["findings"])))
    return "\n".join(lines) + "\n"


def build_all(out_dir=ROOTS_DIR):
    os.makedirs(out_dir, exist_ok=True)
    for scenario in SCENARIOS:
        directory = os.path.join(out_dir, scenario["name"])
        if os.path.isdir(directory):
            shutil.rmtree(directory)
        root = os.path.join(directory, "root")
        build_root(scenario, root)
        state = state_of(root)
        failed = failed_checks(state, scenario["checks"])
        if failed:
            raise AssertionError("{}: {}".format(scenario["name"], failed))
        expected = {
            "kernel_release": KERNEL_RELEASE,
            "findings": scenario["findings"],
            "checks": scenario["checks"],
            "state": state,
        }
        write(os.path.join(directory, "expected.json"),
              json.dumps(expected, indent=2, ensure_ascii=False) + "\n")
        write(os.path.join(directory, "README.md"), readme(scenario))
    write(os.path.join(out_dir, "README.md"), index_readme())


if __name__ == "__main__":
    build_all(sys.argv[1] if len(sys.argv) > 1 else ROOTS_DIR)
