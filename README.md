# OrangeFox Recovery R12.1 — Android 17 / ColorOS 17 Edition (2K AMOLED)
**Device:** Realme GT 2 Pro (`ferrarri` / `RED8ACL1` / `RMX3301` / `RMX3300` / `216AC` / `21631` / `136876`)  
**Fork Maintainer:** [Dev_Eslam (`DevEslam1`)](https://github.com/DevEslam1)  
**Upstream Device Tree:** [`pjgowtham/recovery_device_oplus_ferrarri`](https://github.com/pjgowtham/recovery_device_oplus_ferrarri)  
**Base Binary:** `OrangeFox-R12.1_A14_RUI-AOSP-STABLE-ferrarri` (built by **ram-unlok**, 2024-07-12)

---

## What's New in the ColorOS 17 / A17 2K AMOLED Edition

- **Full ColorOS 17 / Android 17 EROFS & Dynamic Partitions Support**
  - Updated `recovery.fstab` with EROFS mounts for `system`, `system_ext`, `product`, `vendor`, `vendor_dlkm`, `odm`, `odm_dlkm`, and all Oplus logical partitions (`my_product`, `my_stock`, `my_manifest`, `my_region`, `my_bigball`, `my_heytap`, `my_carrier`, `my_company`, `my_preload`, `my_engineering`).
  - Updated F2FS `/data` (`inlinecrypt_optimized+wrappedkey_v0`) and `/metadata` (`data=journal,commit=1`) flags.
  - Updated Virtual A/B `dynamic-partition-functions.sh` with slot-suffix resolution (`_a`/`_b`) and EROFS read-only awareness.
  - Added ARM64 `lpmake` and `lpdump` binaries in `/system/bin/`.
- **2K (1440×3216) AMOLED UI & Asset Pipeline**
  - **Alpha-Edge RGB Color Dilation + Anti-Aliased Edge Pre-Compensation** applied across 1,400+ UI PNGs to eliminate `GL_LINEAR` dark gray halos when scaling from 1080p to 1440p.
  - **True Pitch-Black (`#000000`) AMOLED** default style, circular battery default, AMOLED navbar, and `GoogleSans` / `EuclidFlex` 2K typography.
  - **Native 2K AMOLED Boot Splash** (`4x` supersampled Lanczos downsample + `Dev_Eslam` branding) without overflowing theme layouts.
  - **GT 2 Pro Top-Left Punch-Hole Alignment** (`statusbar.xml` left-indent offset `x="156"` in 1080-coord space = `208px` on 1440p).
- **Updated Tools & Recovery Fixes**
  - Embedded **Magisk v31.1** (`FFiles/Magisk.zip`) and **ARM64 `magiskboot` v31.1** (`sbin/magiskboot`).
  - Added **Format FRP** tab in the Wipe menu (`wipe.xml` + `/frp` in `twrp.flags`) to wipe Factory Reset Protection safely without touching `/data` or the ROM.
  - Updated `load_oplus_props.sh` to recognize `21631`, `216AC`, `216ac`, and `136876`, setting `ro.product.model=RMX3301` and `ro.twrp.target.devices=RMX3301,RMX3300,RED8ACL1,RE5473,ferrarri`.
  - Fixed `ttmp3` variable typo in `sbin/foxstart.sh` and updated Maintainer display (`Dev_Eslam`).
  - Signed with exact `100 MiB` (`104,857,600` bytes) AVB `SHA256_RSA4096` hash footer.

---

## Downloads & Checksums

Ready-to-flash images and installer ZIPs are available in the **[GitHub Releases](https://github.com/DevEslam1/recovery_device_oplus_ferrarri/releases)** section:

| File | Size | SHA-256 |
| --- | --- | --- |
| `OrangeFox-R12.1_A17_ColorOS-ferrarri.img` | `100.00 MiB` (`104,857,600` bytes) | `3b8df329c1923cd4a9a14f216aceb1785001e49df8ea78533615375209b4ba1a` |
| `OrangeFox-R12.1_A17_ColorOS-ferrarri-Installer.zip` | `110.19 MiB` (`115,538,608` bytes) | `a609f5872e4606deffec7568b95c6189b7438ced94980ef9cf527ed149fb51d4` |

![OrangeFox R12.1 2K AMOLED Splash](assets/splash_2k_preview.png)

---

## Flashing Instructions

### Option A: From Existing Recovery (OrangeFox / TWRP)
1. Boot into your current custom recovery.
2. Flash `OrangeFox-R12.1_A17_ColorOS-ferrarri-Installer.zip` (verifies device `prjname`/model and SHA-256, then flashes both `recovery_a` and `recovery_b`).
3. Tap **Menu → Reboot → Recovery**.

### Option B: Via Fastboot (Bootloader / `fastbootd`)
```bash
fastboot flash recovery_a OrangeFox-R12.1_A17_ColorOS-ferrarri.img
fastboot flash recovery_b OrangeFox-R12.1_A17_ColorOS-ferrarri.img
fastboot reboot recovery
```

### Using Format FRP
1. In OrangeFox, open the **Wipe** menu.
2. Select the **Format FRP** tab and swipe to confirm.
3. This wipes `/frp` (removing Factory Reset Protection / Google account lock) without touching `/data` or your installed ROM.

---

## Donate

If this project helped you, consider supporting development:  
**PayPal:** [paypal.me/smsmlord33](https://paypal.me/smsmlord33)

---

## Rebuilding from the Base Image

You can reproduce the exact `100 MiB` AVB-signed image and flashable installer ZIP using [`scripts/build_ofox_a17.py`](scripts/build_ofox_a17.py):

```bash
python3 scripts/build_ofox_a17.py
```

*(Requires Python 3 + Pillow, `magiskboot`, `avbtool.py`, `cpio`, ARM64 `lpmake`/`lpdump`, `Magisk-v31.1.apk`, and the base `OrangeFox-R12.1_A14_RUI-AOSP-STABLE-ferrarri` image.)*

---

## Credits & Acknowledgments

This project stands on the work of the original developers and maintainers—full credit to all of them:

- **[pjgowtham](https://github.com/pjgowtham/recovery_device_oplus_ferrarri)** — Original GKI 2.0 Oplus/Realme `ferrarri` TWRP/OrangeFox device tree, `BoardConfig.mk`, `twrp.flags`, and `load_oplus_props.sh`.
- **ram-unlok** — Built the original `OrangeFox-R12.1_A14_RUI-AOSP-STABLE-ferrarri` (`2024-07-12`) recovery image used as the base binary.
- **[OrangeFox Recovery Project](https://orangefox.download/)** & **DarthJabba9** — OrangeFox R12.1 base recovery, build system, `dynamic-partition-functions.sh`, and OrangeFox maintainers/testers/moderators (`KMP Design`, `@zakaryan2004`, `@ko_he`, `@Steamrev`, `@N1mu3h`, `@Palmbeach05`, `@Diodelvento`, `@SitiSchu`, `@brombinmirko`, `@GodOfOwls`, `@Felenov`).
- **[TeamWin Recovery Project (TWRP)](https://twrp.me/)** — Base recovery foundation.
- **[topjohnwu](https://github.com/topjohnwu/Magisk)** — `Magisk v31.1` and `magiskboot`.
- **[Dev_Eslam (`DevEslam1`)](https://github.com/DevEslam1)** — Android 17 / ColorOS 17 EROFS + `my_*` logical partition support, 2K AMOLED theme & alpha-edge asset pipeline, GT 2 Pro punch-hole alignment, `Format FRP`, and installer packaging.
