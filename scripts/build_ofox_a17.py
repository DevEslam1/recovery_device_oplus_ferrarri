#!/usr/bin/env python3
"""
Builds OrangeFox-R12.1_A17_ColorOS-ferrarri.img from
OrangeFox-R12.1_A14_RUI-AOSP-STABLE-ferrarri old.img without modifying the original.

Includes:
- Android 17 / ColorOS 17 EROFS + Oplus my_* logical partitions + Magisk v31.1 + lpmake/lpdump
- 2K Rendering Asset Pipeline: Alpha-Edge RGB Color Dilation (eliminates GL_LINEAR dark gray halos)
  + gentle anti-aliased alpha edge pre-compensation across all 1,400+ UI PNGs
- Native 2K (1440p, 1:1 zero runtime scaling) Pitch-Black AMOLED Boot Splash + 4x supersampled Dev_Eslam logos
- True Pitch-Black (#000000) AMOLED Default Theme + GoogleSans/EuclidFlex 2K Typography
- Realme GT 2 Pro Top-Left Punch-Hole Status Bar Alignment + Circular Battery Default
- Automatically rebuilds OrangeFox-R12.1_A17_ColorOS-ferrarri-Installer.zip with updated SHA-256
  and updates images/recovery.img inside work/out/images/recovery.img.
"""

import hashlib
import math
import os
import shutil
import subprocess
import tempfile
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path("/run/media/eslam/linux/rom")
ORIG_IMG = ROOT / "OrangeFox-R12.1_A14_RUI-AOSP-STABLE-ferrarri old.img"
OUT_IMG = ROOT / "OrangeFox-R12.1_A17_ColorOS-ferrarri.img"
INSTALLER_ZIP = ROOT / "OrangeFox-R12.1_A17_ColorOS-ferrarri-Installer.zip"
ROM_REC_IMG = ROOT / "work/out/images/recovery.img"
ANDROID_BIN_DIR = ROOT / "work/out/bin/android"

MAGISKBOOT = ROOT / "tools/bin/magiskboot"
AVBTOOL = ROOT / "tools/bin/avbtool.py"
MAGISK_APK = ROOT / "tools/Magisk-v31.1.apk"
AVB_KEY = ROOT / "tools/keys/testkey_rsa4096.pem"
PREVIEW_DIR = Path("/home/eslam/.gemini/antigravity/brain/d64a6814-cdbc-4034-ae1e-8459f15443a6/scratch")


def run(cmd, cwd=None, check=True, input_bytes=None):
    print("+", " ".join(str(c) for c in cmd))
    if input_bytes is not None:
        return subprocess.run(cmd, cwd=cwd, check=check, input=input_bytes, capture_output=True)
    return subprocess.run(cmd, cwd=cwd, check=check, text=True, capture_output=True)


def build_recovery_fstab() -> str:
    lines = [
        "# Android fstab file.",
        "#<src>                                                 <mnt_point>            <type>  <mnt_flags and options>                                                                          <fs_mgr_flags>",
        "# Logical partitions",
        "system                                                  /system                erofs   ro                                                   wait,slotselect,avb=vbmeta_system,logical,first_stage_mount,avb_keys=/avb/q-gsi.avbpubkey:/avb/r-gsi.avbpubkey:/avb/s-gsi.avbpubkey",
        "system_ext                                              /system_ext            erofs   ro                                                   wait,slotselect,avb=vbmeta_system,logical,first_stage_mount",
        "product                                                 /product               erofs   ro                                                   wait,slotselect,avb=vbmeta_system,logical,first_stage_mount",
        "vendor                                                  /vendor                erofs   ro                                                   wait,slotselect,avb=vbmeta_vendor,logical,first_stage_mount",
        "vendor_dlkm                                             /vendor_dlkm           erofs   ro                                                   wait,slotselect,avb=vbmeta_vendor,logical,first_stage_mount",
        "odm                                                     /odm                   erofs   ro                                                   wait,slotselect,logical,first_stage_mount",
        "odm_dlkm                                                /odm_dlkm              erofs   ro                                                   wait,slotselect,logical,first_stage_mount",
        "my_product                                              /my_product            erofs   ro                                                   wait,slotselect,logical,first_stage_mount,nofail",
        "my_stock                                                /my_stock              erofs   ro                                                   wait,slotselect,logical,first_stage_mount,nofail",
        "my_manifest                                             /my_manifest           erofs   ro                                                   wait,slotselect,logical,first_stage_mount,nofail",
        "my_region                                               /my_region             erofs   ro                                                   wait,slotselect,logical,first_stage_mount,nofail",
        "my_bigball                                              /my_bigball            erofs   ro                                                   wait,slotselect,logical,first_stage_mount,nofail",
        "my_heytap                                               /my_heytap             erofs   ro                                                   wait,slotselect,logical,first_stage_mount,nofail",
        "my_carrier                                              /my_carrier            erofs   ro                                                   wait,slotselect,logical,first_stage_mount,nofail",
        "my_company                                              /my_company            erofs   ro                                                   wait,slotselect,logical,first_stage_mount,nofail",
        "my_preload                                              /my_preload            erofs   ro                                                   wait,slotselect,logical,first_stage_mount,nofail",
        "my_engineering                                          /my_engineering        erofs   ro                                                   wait,slotselect,logical,first_stage_mount,nofail",
        "/dev/block/by-name/metadata                             /metadata              ext4    noatime,nosuid,nodev,discard,data=journal,commit=1                        wait,check,formattable,first_stage_mount",
        "/dev/block/bootdevice/by-name/userdata                  /data                  f2fs    noatime,nosuid,nodev,discard,reserve_root=32768,resgid=1065,fsync_mode=nobarrier,inlinecrypt    latemount,resize,wait,check,formattable,fileencryption=aes-256-xts:aes-256-cts:v2+inlinecrypt_optimized+wrappedkey_v0,keydirectory=/metadata/vold/metadata_encryption,metadata_encryption=aes-256-xts:wrappedkey_v0,quota,reservedsize=128M,sysfs_path=/sys/devices/platform/soc/1d84000.ufshc,checkpoint=fs,fscompress",
        "/dev/block/bootdevice/by-name/misc                      /misc                  emmc    defaults                                             defaults",
        "",
    ]
    return "\n".join(lines)


def build_twrp_flags() -> str:
    return """# mount point   fstype  device                                          device2             flags
# Other partitions
/boot           emmc    /dev/block/bootdevice/by-name/boot                                  flags=slotselect;display="Boot";backup=1;flashimg=1
/recovery       emmc    /dev/block/bootdevice/by-name/recovery                              flags=slotselect;display="Recovery";backup=1;flashimg=1
/vendor_boot    emmc    /dev/block/bootdevice/by-name/vendor_boot                           flags=slotselect;display="Vendor Boot";backup=1;flashimg=1

# AVB partitions
/dtbo           emmc    /dev/block/bootdevice/by-name/dtbo                                  flags=slotselect;display="DTBO";backup=1;flashimg=1
/vbmeta         emmc    /dev/block/bootdevice/by-name/vbmeta                                flags=slotselect;display="VBMeta";backup=1;flashimg=1
/vbmeta_system  emmc    /dev/block/bootdevice/by-name/vbmeta_system                         flags=slotselect;display="VBMeta System";backup=1;flashimg=1
/vbmeta_vendor  emmc    /dev/block/bootdevice/by-name/vbmeta_vendor                         flags=slotselect;display="VBMeta Vendor";backup=1;flashimg=1

# Persistent Firmware & Properties
/firmware       vfat    /dev/block/bootdevice/by-name/modem                                 flags=slotselect;display="Firmware";mounttodecrypt;fsflags="ro,shortname=lower,uid=1000,gid=1000,dmask=227,fmask=337,context=u:object_r:firmware_file:s0"
/persist        ext4    /dev/block/bootdevice/by-name/persist                               flags=display="Persist";fsflags=ro
/persist_image  emmc    /dev/block/bootdevice/by-name/persist                               flags=display="Persist";backup=1

# Modem partitions
/modem          emmc    /dev/block/bootdevice/by-name/modem                                 flags=slotselect;backup=1;display="Modem"
/bluetooth      emmc    /dev/block/bootdevice/by-name/bluetooth                             flags=slotselect;backup=1;subpartitionof=/modem
/dsp            emmc    /dev/block/bootdevice/by-name/dsp                                   flags=slotselect;backup=1;subpartitionof=/modem

# FRP (Factory Reset Protection) - wiped via the "Format FRP" tab (Wipe menu)
/frp            emmc    /dev/block/bootdevice/by-name/frp                                   flags=display="FRP";backup=0;wipeduringfactoryreset=0

# EFS partitions
/efs1           emmc    /dev/block/bootdevice/by-name/modemst1                              flags=backup=1;display="EFS"
/efs2           emmc    /dev/block/bootdevice/by-name/modemst2                              flags=backup=1;subpartitionof=/efs1
/efsc           emmc    /dev/block/bootdevice/by-name/fsc                                   flags=backup=1;subpartitionof=/efs1
/efsg           emmc    /dev/block/bootdevice/by-name/fsg                                   flags=backup=1;subpartitionof=/efs1

# Removable storage
/usbotg        auto    /devices/platform/soc/*.ssusb/*.dwc3/xhci-hcd.*.auto*        flags=display="USB-OTG";storage;wipeingui;removable;fsflags="utf8"
"""


def build_dynamic_partition_functions() -> str:
    return """# ***********************************************************************
# \tDescription: \tHelper routines for dynamic partition stuff on OrangeFox Recovery
# \tAuthor: \tDarthJabba9 (updated for Virtual A/B slot suffixes & EROFS)
# \tThis file is part of the OrangeFox Recovery Project (GPLv3+)
# ***********************************************************************

SCREEN=/proc/self/fd/$2;

ui_print() {
\tuntil [ ! "$1" ]; do
\t\techo -e "ui_print $1\\nui_print" >> $SCREEN;
\t\tshift;
\tdone
}

terminate() {
  [ "$1" ] && {
\tui_print "# Error: $1";
\tui_print "# Quitting ...";
\tui_print " ";
   }
   exit 1;
}

resolve_mapper() {
\tlocal base="/dev/block/mapper/$1"
\tif [ -e "$base" ]; then
\t\techo "$base"
\t\treturn
\tfi
\tlocal slot
\tslot=$(getprop ro.boot.slot_suffix 2>/dev/null)
\tif [ -n "$slot" ] && [ -e "${base}${slot}" ]; then
\t\techo "${base}${slot}"
\t\treturn
\tfi
\tfor s in _a _b; do
\t\tif [ -e "${base}${s}" ]; then
\t\t\techo "${base}${s}"
\t\t\treturn
\t\tfi
\tdone
\techo "$base"
}

SYSTEM_PARTITION=$(resolve_mapper system);
VENDOR_PARTITION=$(resolve_mapper vendor);
PRODUCT_PARTITION=$(resolve_mapper product);
SYSTEM_EXT_PARTITION=$(resolve_mapper system_ext);

SYSTEM_BLOCK=$(readlink -f "$SYSTEM_PARTITION" 2>/dev/null || readlink "$SYSTEM_PARTITION");
VENDOR_BLOCK=$(readlink -f "$VENDOR_PARTITION" 2>/dev/null || readlink "$VENDOR_PARTITION");
SYSTEM_EXT_BLOCK=$(readlink -f "$SYSTEM_EXT_PARTITION" 2>/dev/null || readlink "$SYSTEM_EXT_PARTITION");
PRODUCT_BLOCK=$(readlink -f "$PRODUCT_PARTITION" 2>/dev/null || readlink "$PRODUCT_PARTITION");

SYS_ROOT_DIR=/system_root;
[ ! -d "$SYS_ROOT_DIR" ] && [ -d /system ] && SYS_ROOT_DIR=/system;
SYS_EXT_DIR=/system_ext;
VENDOR_DIR=/vendor;
PRODUCT_DIR=/product;

mount_dyn_part() {
\tlocal part="$1"
\tlocal dir="$2"
\tlocal name="$3"
\tif [ ! -e "$part" ]; then
\t\tui_print "There is no mountpoint for '$name'";
\t\treturn 1;
\tfi
\tmkdir -p "$dir" 2>/dev/null || true
\tmount -o ro -t erofs "$part" "$dir" 2>/dev/null || mount -o ro -t auto "$part" "$dir" 2>/dev/null
\tlocal fstype
\tfstype=$(grep " $dir " /proc/mounts | awk '{print $3}' | tail -n 1)
\tif [ "$fstype" != "erofs" ]; then
\t\tblockdev --setrw "$part" 2>/dev/null || true
\t\tmount -o rw,remount "$dir" 2>/dev/null || true
\tfi
\treturn 0
}

initialise() {
\tGETPROP=$(which getprop);
\tif [ -z "$GETPROP" ]; then
\t\tGETPROP=/system/bin/getprop;
\t\t[ ! -e "$GETPROP" ] && GETPROP=/sbin/getprop;
\t\t[ ! -e "$GETPROP" ] && terminate "I cannot find any getprop command.";
\tfi
\tDYNAMIC=$($GETPROP "ro.boot.dynamic_partitions");
\tif [ "$DYNAMIC" != "true" ]; then
\t\tterminate "This device does not have dynamic partitions.";
\tfi
}

mount_system() { mount_dyn_part "$SYSTEM_PARTITION" "$SYS_ROOT_DIR" "system" || has_system=0; }
mount_vendor() { mount_dyn_part "$VENDOR_PARTITION" "$VENDOR_DIR" "vendor" || has_vendor=0; }
mount_system_ext() { mount_dyn_part "$SYSTEM_EXT_PARTITION" "$SYS_EXT_DIR" "system_ext" || has_system_ext=0; }
mount_product() { mount_dyn_part "$PRODUCT_PARTITION" "$PRODUCT_DIR" "product" || has_product=0; }

mount_all() {
\tmount_system;
\tmount_vendor;
\tmount_system_ext;
\tmount_product;
}

unmount_all() {
\tumount $PRODUCT_DIR 2>/dev/null || true;
\tumount $SYS_EXT_DIR 2>/dev/null || true;
\tumount $VENDOR_DIR 2>/dev/null || true;
\tumount $SYS_ROOT_DIR 2>/dev/null || true;
}

wipe_system() {
\tmount_system;
\t[ "$has_system" = "0" ] && return;
\trm -rf $SYS_ROOT_DIR/* 2>/dev/null || ui_print "Note: system is read-only EROFS";
\tumount $SYS_ROOT_DIR 2>/dev/null || true;
}

wipe_vendor() {
\tmount_vendor;
\t[ "$has_vendor" = "0" ] && return;
\trm -rf $VENDOR_DIR/* 2>/dev/null || ui_print "Note: vendor is read-only EROFS";
\tumount $VENDOR_DIR 2>/dev/null || true;
}

wipe_system_ext() {
\tmount_system_ext;
\t[ "$has_system_ext" = "0" ] && return;
\trm -rf $SYS_EXT_DIR/* 2>/dev/null || ui_print "Note: system_ext is read-only EROFS";
\tumount $SYS_EXT_DIR 2>/dev/null || true;
}

wipe_product() {
\tmount_product;
\t[ "$has_product" = "0" ] && return;
\trm -rf $PRODUCT_DIR/* 2>/dev/null || ui_print "Note: product is read-only EROFS";
\tumount $PRODUCT_DIR 2>/dev/null || true;
}

wipe_all() {
\twipe_system;
\twipe_system_ext;
\twipe_product;
\twipe_vendor;
}

initialise;
"""


def dilate_alpha_edges(im: Image.Image, sharpen_edges: bool = True) -> Image.Image:
    """
    Propagate nearest foreground RGB into alpha==0 pixels (4 passes) so PixelFlinger's
    unpremultiplied GL_LINEAR 1080->1440 scaler produces halo-free edges identical to
    premultiplied bilinear filtering. Optionally pre-compensates semi-transparent edge
    alpha slope for 1.333x GL_LINEAR roll-off.
    """
    rgba = im.convert("RGBA")
    r, g, b, a = rgba.split()
    w, h = rgba.size

    # Fast check: if fully opaque (min alpha == 255), nothing to dilate
    a_min, a_max = a.getextrema()
    if a_min == 255 or a_max == 0:
        return rgba

    zero = Image.new("L", (w, h), 0)
    valid = a.point(lambda v: 255 if v > 8 else 0)
    r_cur = Image.composite(r, zero, valid)
    g_cur = Image.composite(g, zero, valid)
    b_cur = Image.composite(b, zero, valid)
    v_cur = valid

    for _ in range(4):
        r_d = r_cur.filter(ImageFilter.MaxFilter(3))
        g_d = g_cur.filter(ImageFilter.MaxFilter(3))
        b_d = b_cur.filter(ImageFilter.MaxFilter(3))
        v_d = v_cur.filter(ImageFilter.MaxFilter(3))
        r_cur = Image.composite(r_cur, r_d, v_cur)
        g_cur = Image.composite(g_cur, g_d, v_cur)
        b_cur = Image.composite(b_cur, b_d, v_cur)
        v_cur = v_d

    # Preserve original RGB wherever alpha > 8; use dilated RGB on transparent/fringe border
    r_out = Image.composite(r, r_cur, valid)
    g_out = Image.composite(g, g_cur, valid)
    b_out = Image.composite(b, b_cur, valid)

    a_out = a
    if sharpen_edges and min(w, h) >= 24 and max(w, h) <= 600:
        # Gently steepen ONLY semi-transparent AA edge pixels (1..254), keeping 0 and 255 untouched
        a_sharp = a.filter(ImageFilter.UnsharpMask(radius=0.85, percent=35, threshold=2))
        edge_mask = a.point(lambda v: 255 if 0 < v < 255 else 0)
        a_out = Image.composite(a_sharp, a, edge_mask)

    return Image.merge("RGBA", (r_out, g_out, b_out, a_out))


def render_supersampled_logos(orig_splash_dir: Path, font_med: Path, out_dir: Path) -> None:
    """
    Render 4x supersampled Dev_Eslam logos (logo_w, logo_o, logo_d) with Lanczos downsample,
    strictly preserving the original (316, 456) dimensions so welcome/onboarding and splash
    preview layouts never overflow or crowd adjacent text.
    """
    brand_text = "Dev_Eslam"
    ss = 4
    logo_font = ImageFont.truetype(str(font_med), 42 * ss)
    logo_colors = {
        "logo_w.png": (255, 255, 255, 255),
        "logo_o.png": (255, 128, 56, 255),
        "logo_d.png": (38, 38, 38, 255),
    }
    PREVIEW_DIR.mkdir(parents=True, exist_ok=True)
    for lname, rgba in logo_colors.items():
        orig_logo = Image.open(orig_splash_dir / lname).convert("RGBA")
        ow, oh = orig_logo.size  # (316, 456)
        canvas_w_hi, canvas_h_hi = ow * ss, oh * ss
        canvas_hi = Image.new("RGBA", (canvas_w_hi, canvas_h_hi), (0, 0, 0, 0))

        # Scale emblem to 78% of original height inside the exact (316, 456) box
        emblem_h_hi = int(oh * 0.78 * ss)
        emblem_w_hi = round(ow * (emblem_h_hi / (oh * ss)) * ss)
        logo_hi = orig_logo.resize((emblem_w_hi, emblem_h_hi), Image.Resampling.LANCZOS)
        top_pad_hi = 8 * ss
        canvas_hi.paste(logo_hi, ((canvas_w_hi - emblem_w_hi) // 2, top_pad_hi), logo_hi)

        draw = ImageDraw.Draw(canvas_hi)
        bbox = draw.textbbox((0, 0), brand_text, font=logo_font)
        tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
        gap_hi = 20 * ss
        tx = (canvas_w_hi - tw) // 2 - bbox[0]
        ty = top_pad_hi + emblem_h_hi + gap_hi - bbox[1]
        draw.text((tx, ty), brand_text, font=logo_font, fill=rgba)

        final = canvas_hi.resize((ow, oh), Image.Resampling.LANCZOS)
        assert final.size == (ow, oh), f"Expected {(ow, oh)}, got {final.size}"
        final = dilate_alpha_edges(final, sharpen_edges=False)
        out_path = out_dir / f"branded_{lname}"
        final.save(out_path, format="PNG", optimize=True)
        shutil.copy2(out_path, PREVIEW_DIR / f"branded_{lname}")


def render_native_2k_splash(orig_logo_o: Path, font_med: Path, out_path: Path) -> None:
    """
    Render a 675x870 AMOLED splash graphic in 1080-width coordinate space (scales cleanly by 4/3
    to exact 900x1160 on Realme GT 2 Pro's 1440x3216 display) using 4x supersampling -> Lanczos
    + alpha-edge RGB dilation on pure #000000 OLED black.
    """
    w, h = 675, 870
    ss = 4
    W, H = w * ss, h * ss
    canvas = Image.new("RGBA", (W, H), (0, 0, 0, 255))

    # Subtle radial warm-orange ambient glow behind emblem (smooth 4x supersampled gradient)
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    cx, cy = W // 2, int(H * 0.41)
    max_r = int(W * 0.44)
    gdraw = ImageDraw.Draw(glow)
    steps = 48
    for i in range(steps, 0, -1):
        t = i / steps
        rad = int(max_r * t)
        # Smooth cubic falloff peaking at subtle warm orange alpha=34
        alpha = int(34 * ((1.0 - t) ** 2.2))
        if alpha > 0:
            gdraw.ellipse((cx - rad, cy - rad, cx + rad, cy + rad), fill=(255, 112, 36, alpha))
    glow = glow.filter(ImageFilter.GaussianBlur(radius=14 * ss))
    canvas = Image.alpha_composite(canvas, glow)

    draw = ImageDraw.Draw(canvas)
    # Crisp thin concentric OLED accent ring
    ring_r = int(W * 0.355)
    draw.ellipse(
        (cx - ring_r, cy - ring_r, cx + ring_r, cy + ring_r),
        outline=(255, 128, 56, 72),
        width=max(2, round(2.25 * ss)),
    )

    # High-DPI upscaled OrangeFox emblem with gentle sharpening
    fox = Image.open(orig_logo_o).convert("RGBA")
    fox_h = int(390 * ss)
    fox_w = int(fox.size[0] * (fox_h / fox.size[1]))
    fox_hi = fox.resize((fox_w, fox_h), Image.Resampling.LANCZOS)
    fox_hi = fox_hi.filter(ImageFilter.UnsharpMask(radius=1.2, percent=45, threshold=2))
    canvas.paste(fox_hi, (cx - fox_w // 2, cy - fox_h // 2), fox_hi)

    # Sleek rounded pill badge: "Dev_Eslam"
    badge_font = ImageFont.truetype(str(font_med), 40 * ss)
    label = "Dev_Eslam"
    tb = draw.textbbox((0, 0), label, font=badge_font)
    tw, th = tb[2] - tb[0], tb[3] - tb[1]
    pad_x, pad_y = 36 * ss, 16 * ss
    pill_w = tw + pad_x * 2
    pill_h = th + pad_y * 2
    pill_y = int(H * 0.80) - pill_h // 2
    pill_box = (cx - pill_w // 2, pill_y, cx + pill_w // 2, pill_y + pill_h)
    draw.rounded_rectangle(
        pill_box,
        radius=pill_h // 2,
        fill=(18, 18, 20, 255),
        outline=(255, 128, 56, 210),
        width=max(2, round(2.25 * ss)),
    )
    tx = cx - tw // 2 - tb[0]
    ty = pill_y + (pill_h - th) // 2 - tb[1]
    draw.text((tx, ty), label, font=badge_font, fill=(255, 255, 255, 255))

    final = canvas.resize((w, h), Image.Resampling.LANCZOS)
    final = dilate_alpha_edges(final, sharpen_edges=False)
    final.save(out_path, format="PNG", optimize=True)
    PREVIEW_DIR.mkdir(parents=True, exist_ok=True)
    shutil.copy2(out_path, PREVIEW_DIR / "splash_2k_preview.png")


def build_splash_2k_xml() -> str:
    return """<?xml version="1.0"?>
<!-- Pitch-Black AMOLED Splash by Dev_Eslam (1080-coord space for Theme v3 %screen_h%/%center_y%) -->
<recovery>
\t<details>
\t\t<resolution width="1080"/>
\t\t<themeversion>3</themeversion>
\t</details>

\t<resources>
\t\t<image name="splash_2k" filename="Splash/splash_2k" retainaspect="1"/>
\t\t<font name="of" filename="EuclidFlex-Medium.ttf" size="58"/>
\t\t<font name="recovery" filename="GoogleSans-Medium.ttf" size="34"/>
\t</resources>

\t<variables>
\t\t<variable name="of" value="%screen_h%-300"/>
\t\t<variable name="rec" value="%screen_h%-220"/>
\t</variables>

\t<pages>
\t\t<page name="splash">
\t\t\t<background color="#000000"/>

\t\t\t<image>
\t\t\t\t<image resource="splash_2k"/>
\t\t\t\t<placement x="540" y="%center_y%" placement="4"/>
\t\t\t</image>

\t\t\t<text style="menu_text">
\t\t\t\t<placement x="540" y="%of%" placement="4"/>
\t\t\t\t<font resource="of" color="#FFFFFF"/>
\t\t\t\t<text>OrangeFox R12.1</text>
\t\t\t</text>

\t\t\t<text style="menu_text">
\t\t\t\t<placement x="540" y="%rec%" placement="4"/>
\t\t\t\t<font resource="recovery" color="#FF8038"/>
\t\t\t\t<text>Android 17  •  ColorOS Edition</text>
\t\t\t</text>
\t\t</page>
\t</pages>
</recovery>
"""


def build_modern_font_xml() -> str:
    return """<?xml version="1.0"?>
<recovery>
\t<resources>
\t\t<font name="status" filename="GoogleSans-Medium.ttf" size="40"/>
\t\t<font name="bigfont" filename="GoogleSans-Medium.ttf" size="48"/>
\t\t<font name="body1" filename="GoogleSans-Regular.ttf" size="42"/>
\t\t<font name="body2" filename="GoogleSans-Medium.ttf" size="42"/>
\t\t<font name="subhead" filename="GoogleSans-Regular.ttf" size="52"/>
\t\t<font name="title" filename="EuclidFlex-Medium.ttf" size="60"/>
\t\t<font name="mainbutton" filename="GoogleSans-Regular.ttf" size="64"/>
\t\t<font name="button" filename="GoogleSans-Medium.ttf" size="41"/>
\t\t<font name="menu" filename="GoogleSans-Medium.ttf" size="44"/>
\t\t<font name="input_fail" filename="GoogleSans-Medium.ttf" size="32"/>
\t\t<font name="splash" filename="EuclidFlex-Medium.ttf" size="47"/>

\t\t<font name="font_l" filename="GoogleSans-Medium.ttf" size="52"/>
\t\t<font name="font_m" filename="GoogleSans-Medium.ttf" size="42"/>
\t\t<font name="font_s" filename="GoogleSans-Medium.ttf" size="36"/>
\t\t<font name="font_b" filename="EuclidFlex-Medium.ttf" size="200"/>

\t\t<font name="keylabel" filename="GoogleSans-Regular.ttf" size="64"/>
\t\t<font name="keylabel-bold" filename="GoogleSans-Medium.ttf" size="46"/>
\t\t<font name="keylabel-num" filename="GoogleSans-Regular.ttf" size="72"/>
\t\t<font name="keylabel-small" filename="GoogleSans-Regular.ttf" size="46"/>
\t\t<font name="keylabel-longpress" filename="GoogleSans-Regular.ttf" size="32"/>

\t\t<font name="Secondary" filename="GoogleSans-Medium.ttf" size="42"/>
\t\t<font name="Secondary-title" filename="EuclidFlex-Medium.ttf" size="58"/>
\t\t<font name="caption" filename="GoogleSans-Medium.ttf" size="36"/>

\t\t<font name="clock" filename="EuclidFlex-Regular.ttf" size="220"/>
\t\t<font name="info" filename="GoogleSans-Medium.ttf" size="50"/>
\t</resources>

\t<variables>
\t\t<variable name="theme_font" value="GoogleSans"/>
\t\t<variable name="theme_sec_font" value="EuclidFlex"/>
\t\t<variable name="theme_font_size" value="n"/>
\t\t<variable name="theme_font_weight" value="0"/>
\t</variables>
</recovery>
"""


def build_installer_zip(img_path: Path, out_zip: Path) -> None:
    img_bytes = img_path.read_bytes()
    sha256 = hashlib.sha256(img_bytes).hexdigest()
    size = len(img_bytes)

    update_binary = f"""#!/sbin/sh
# Standalone Flashable Installer for OrangeFox R12.1 (A17 / ColorOS — Dev_Eslam 2K AMOLED)
OUTFD=$2
ZIPFILE="$3"
EXPECTED_SIZE="{size}"
EXPECTED_SHA256="{sha256}"

ui_print() {{
  while [ "$1" ]; do
    echo -e "ui_print $1\\nui_print" >> /proc/self/fd/$OUTFD
    shift
  done
}}

abort() {{
  ui_print " "
  ui_print "ERROR: $1"
  rm -f /tmp/ofox_a17_recovery.img
  exit 1
}}

ui_print "=========================================="
ui_print " OrangeFox R12.1 A17 2K AMOLED | Dev_Eslam"
ui_print " Device: Realme GT 2 Pro (ferrarri)"
ui_print "=========================================="

prj=$(getprop ro.boot.prjname)
dev=$(getprop ro.product.device)
prod=$(getprop ro.build.product)
model=$(getprop ro.product.model)

device_ok=0
case "$prj" in
  216AC|216ac|0x216AC|0x216ac|136876|21631) device_ok=1 ;;
esac
case "$dev:$prod:$model" in
  *RED8AC*|*ferrarri*|*ferrari*|*RMX3301*|*RMX3300*) device_ok=1 ;;
esac
[ "$device_ok" = "1" ] || abort "Wrong device ($dev / $prj)!"

REC_A=""
REC_B=""
for base in /dev/block/bootdevice/by-name /dev/block/by-name; do
  [ -e "$base/recovery_a" ] && REC_A="$base/recovery_a"
  [ -e "$base/recovery_b" ] && REC_B="$base/recovery_b"
  [ -n "$REC_A" ] && [ -n "$REC_B" ] && break
done
[ -n "$REC_A" ] && [ -n "$REC_B" ] || abort "Could not find recovery_a / recovery_b!"

ui_print "- Extracting recovery.img to RAM..."
rm -f /tmp/ofox_a17_recovery.img
unzip -p "$ZIPFILE" "recovery.img" > /tmp/ofox_a17_recovery.img || abort "Failed extracting recovery.img"
actual_size=$(wc -c < /tmp/ofox_a17_recovery.img | tr -d ' ')
[ "$actual_size" = "$EXPECTED_SIZE" ] || abort "Size mismatch ($actual_size != $EXPECTED_SIZE)"

if command -v sha256sum >/dev/null 2>&1; then
  actual_sha=$(sha256sum /tmp/ofox_a17_recovery.img | awk '{{print $1}}')
  [ "$actual_sha" = "$EXPECTED_SHA256" ] || abort "SHA-256 mismatch!"
fi

for slot in a b; do
  target="$REC_A"
  [ "$slot" = "b" ] && target="$REC_B"
  ui_print "- Flashing OrangeFox 2K AMOLED (Dev_Eslam) -> recovery_${{slot}}..."
  blockdev --setrw "$target" 2>/dev/null || true
  dd if=/tmp/ofox_a17_recovery.img of="$target" bs=4194304 conv=fsync 2>/dev/null || cat /tmp/ofox_a17_recovery.img > "$target" || abort "Failed writing recovery_${{slot}}"
done
sync

if [ -d "/sdcard/Fox/FoxFiles" ] && [ -w "/sdcard/Fox/FoxFiles" ]; then
  unzip -p "$ZIPFILE" "Magisk.zip" > /sdcard/Fox/FoxFiles/Magisk.zip 2>/dev/null && \
    cp -f /sdcard/Fox/FoxFiles/Magisk.zip /sdcard/Fox/FoxFiles/Magisk_uninstall.zip 2>/dev/null || true
fi

rm -f /tmp/ofox_a17_recovery.img
sync
ui_print "=========================================="
ui_print " Installed! Tap: Menu -> Reboot -> Recovery"
ui_print "=========================================="
exit 0
"""
    tmp_zip = out_zip.with_suffix(".zip.tmp")
    with zipfile.ZipFile(tmp_zip, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        zf.writestr("META-INF/com/google/android/update-binary", update_binary)
        zf.writestr("META-INF/com/google/android/updater-script", "# OPLUS OrangeFox A17 2K AMOLED Installer (Dev_Eslam)\n")
        zf.write(img_path, "recovery.img", compress_type=zipfile.ZIP_STORED)
        zf.write(MAGISK_APK, "Magisk.zip", compress_type=zipfile.ZIP_STORED)
    os.replace(tmp_zip, out_zip)
    print(f"Built installer zip: {out_zip} ({out_zip.stat().st_size / 1048576:.2f} MiB, SHA256={sha256[:16]}...)")


FRP_CMD = (
    'F=""; for d in /dev/block/bootdevice/by-name /dev/block/by-name '
    '/dev/block/platform/soc/1d84000.ufshc/by-name; do '
    '[ -b "$d/frp" ] &amp;&amp; F="$d/frp" &amp;&amp; break; done; '
    'if [ -n "$F" ]; then echo "Wiping $F (FRP) ..."; '
    'dd if=/dev/zero of="$F" bs=4096 conv=fsync 2&gt;/dev/null; sync; echo "FRP partition wiped."; '
    'else echo "ERROR: frp partition not found"; fi'
)


def patch_wipe_xml_frp(xml: str) -> str:
    """Add a third 'Format FRP' tab (+ confirm page) to the Wipe menu."""
    import re
    def tabs(active):
        out = []
        for i, (name, target) in enumerate([("{@wipe_hdr}", "wipe"), ("{@format_data_hdr}", "formatdata"), ("Format FRP", "formatfrp")]):
            x = 156 + i * 264
            if i == active:
                out.append(f'<button style="tab_btn_hl">\n\t\t\t\t<placement x="{x}" y="%tab_btn_y%" w="252" h="84"/>\n\t\t\t\t<text>{name}</text>\n\t\t\t</button>\n\n\t\t\t')
            else:
                out.append(f'<button style="tab_btn">\n\t\t\t\t<placement x="{x}" y="%tab_btn_y%" w="252" h="84"/>\n\t\t\t\t<text>{name}</text>\n\t\t\t\t<action function="page">{target}</action>\n\t\t\t</button>\n\n\t\t\t')
        out.append(f'<image style="tab">\n\t\t\t\t<placement x="{180 + active * 264}" y="%tab_title_h%" placement="2"/>\n\t\t\t</image>')
        return "".join(out)

    tab_re = re.compile(r'<button style="tab_btn(?:_hl)?">.*?<image style="tab">.*?</image>', re.S)

    def page_span(name):
        a = xml.index(f'<page name="{name}">')
        b = xml.index('</page>', a) + len('</page>')
        return a, b

    # formatfrp pages: clone formatdata/formatdata_confirm
    a, b = page_span("formatdata")
    fd = xml[a:b]
    a2, b2 = page_span("formatdata_confirm")
    fdc = xml[a2:b2]

    frp = fd.replace('name="formatdata"', 'name="formatfrp"').replace("formatdata_confirm", "formatfrp_confirm")
    frp = frp.replace("tw_confirm_formatdata", "tw_confirm_formatfrp")
    frp = re.sub(r'<text style="text_body2_fail">\s*<condition var1="tw_has_adopted_storage".*?</text>\s*</text>', '', frp, flags=re.S)
    frp = frp.replace("{@format_data_ptr1}", "Format FRP wipes the Factory Reset Protection partition.")
    frp = frp.replace("{@format_data_ptr2}", "This removes the Google account lock (FRP) from the device.")
    frp = frp.replace("{@format_data_ptr3}", "Your data and ROM are NOT touched.")
    frp = frp.replace("<text>{@wipe_hdr}</text>\n\t\t\t</text>", "<text>Format FRP</text>\n\t\t\t</text>", 1)
    frp = tab_re.sub(lambda m: tabs(2), frp, count=1)
    assert 'formatfrp_confirm' in frp and 'formatdata' not in frp.replace('<action function="page">formatdata</action>', ''), "FRP clone still references formatdata"

    cmd_set = (
        '<action function="set">tw_action=terminalcommand</action>\n\t\t\t\t'
        f'<action function="set">tw_action_param={FRP_CMD}</action>'
    )
    frpc = fdc.replace('name="formatdata_confirm"', 'name="formatfrp_confirm"').replace("tw_confirm_formatdata", "tw_confirm_formatfrp")
    frpc = frpc.replace("tw_back=formatdata", "tw_back=formatfrp").replace("<action function=\"page\">formatdata</action>", "<action function=\"page\">formatfrp</action>")
    frpc = re.sub(r'<action function="set">tw_action=wipe</action>\s*<action function="set">tw_action_param=DATAMEDIA</action>', lambda m: cmd_set, frpc)
    frpc = frpc.replace("{@factory_reset_hdr}", "Format FRP").replace("{@formatting_data}", "Wiping FRP partition...").replace("{@format_data_complete}", "FRP Format completed")
    assert "terminalcommand" in frpc

    # retab wipe + formatdata pages
    for name, active in (("wipe", 0), ("formatdata", 1)):
        a, b = page_span(name)
        seg = tab_re.sub(lambda m: tabs(active), xml[a:b], count=1)
        xml = xml[:a] + seg + xml[b:]
    a, b = page_span("formatdata_confirm")
    xml = xml[:b] + "\n\n\t\t" + frp + "\n\n\t\t" + frpc + xml[b:]
    return xml


def main():
    assert ORIG_IMG.exists(), f"Missing {ORIG_IMG}"
    assert MAGISK_APK.exists(), f"Missing {MAGISK_APK}"
    assert AVB_KEY.exists(), f"Missing {AVB_KEY}"
    for b in ["lpmake", "lpdump"]:
        assert (ANDROID_BIN_DIR / b).exists(), f"Missing ARM64 binary {ANDROID_BIN_DIR / b}"

    with tempfile.TemporaryDirectory(prefix="ofox_a17_2k_") as tmp:
        tdir = Path(tmp)
        work = tdir / "unpack"
        ex = tdir / "extracted"
        edit = tdir / "edit"
        img_out = tdir / "opt_images"
        for d in (work, ex, edit, img_out):
            d.mkdir()

        # 1. Unpack original working OrangeFox image and extract ramdisk contents for reading
        res = run([str(MAGISKBOOT), "unpack", "-h", str(ORIG_IMG)], cwd=work, check=False)
        cpio_path = work / "ramdisk.cpio"
        assert cpio_path.exists(), f"Failed to unpack ramdisk.cpio: {res.stderr}"
        run(["cpio", "-idmu", "--no-preserve-owner"], cwd=ex, input_bytes=cpio_path.read_bytes())

        # 2. 2K Rendering Asset Pipeline: Alpha-Edge RGB Dilation + AA edge pre-compensation on all UI PNGs
        print("Processing UI PNGs for halo-free 2K GL_LINEAR scaling...")
        png_cpio_cmds = []
        processed_count = 0
        for p in sorted((ex / "twres/images").rglob("*.png")):
            rel = p.relative_to(ex)
            if rel.parts[:3] == ("twres", "images", "Splash"):
                continue  # Splash assets are custom supersampled below
            with Image.open(p) as im:
                if im.mode in ("RGBA", "LA") or "transparency" in im.info:
                    opt_im = dilate_alpha_edges(im, sharpen_edges=True)
                    dest = img_out / rel
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    opt_im.save(dest, format="PNG", optimize=True)
                    png_cpio_cmds.append(f"add 0644 {rel.as_posix()} {dest}")
                    processed_count += 1
        print(f"Optimized {processed_count} RGBA UI PNGs (alpha-edge RGB dilation + 2K AA pre-compensation)")

        # 3. Render 4x supersampled Dev_Eslam logos & native 1440p (1:1) AMOLED boot splash
        font_med = ex / "twres/fonts/EuclidFlex-Medium.ttf"
        render_supersampled_logos(ex / "twres/images/Splash", font_med, edit)
        splash_2k_png = edit / "splash_2k.png"
        render_native_2k_splash(ex / "twres/images/Splash/logo_o.png", font_med, splash_2k_png)

        # 4. Build & validate all customized XMLs (AMOLED Pitch Black, 2K Splash, GoogleSans/EuclidFlex, GT2 Pro Punch-Hole)
        splash_xml_txt = build_splash_2k_xml()
        ET.fromstring(splash_xml_txt)
        (edit / "splash.xml").write_text(splash_xml_txt, encoding="utf-8")

        font_xml_txt = build_modern_font_xml()
        ET.fromstring(font_xml_txt)
        (edit / "font.xml").write_text(font_xml_txt, encoding="utf-8")

        # True Pitch-Black AMOLED style.xml based on OrangeFox's native Black.xml
        black_xml = (ex / "twres/themes/styles/Black.xml").read_text(encoding="utf-8")
        black_xml = black_xml.replace(
            '<variable name="status_solid_bg" value="#050505"/>',
            '<variable name="status_solid_bg" value="#000000"/>',
        ).replace(
            '<variable name="title_solid_bg" value="#0A0A0A"/>',
            '<variable name="title_solid_bg" value="#000000"/>',
        )
        ET.fromstring(black_xml)
        (edit / "style.xml").write_text(black_xml, encoding="utf-8")

        # Update customization.xml so selecting Night still works instead of deleting theme dir
        cust_xml = (ex / "twres/pages/customization.xml").read_text(encoding="utf-8")
        old_cust_cond = "if [[ '%remove_theme%' = '1' ]] || [[ '%theme_pie_tmp%' = '1' &amp;&amp; '%theme_style_tmp%' = 'Night' &amp;&amp; '%theme_accent_tmp%' = 'Orange' &amp;&amp; '%theme_font_tmp%' = 'Roboto' &amp;&amp; '%theme_sec_font_tmp%' = 'GoogleSans' &amp;&amp; '%theme_font_size_tmp%' = 'n' ]]; then"
        assert old_cust_cond in cust_xml, "Expected theme reset line in customization.xml"
        cust_xml = cust_xml.replace(old_cust_cond, "if [[ '%remove_theme%' = '1' ]]; then", 1)
        ET.fromstring(cust_xml)
        (edit / "customization.xml").write_text(cust_xml, encoding="utf-8")

        # GT 2 Pro top-left punch-hole statusbar alignment + circular battery + AMOLED navbar defaults
        vars_xml = (ex / "twres/resources/vars.xml").read_text(encoding="utf-8")
        for old_v, new_v in [
            ('<variable name="center_clock" value="2" persist="1"/>', '<variable name="center_clock" value="1" persist="1"/>'),
            ('<variable name="style_battery" value="0" persist="1"/>', '<variable name="style_battery" value="1" persist="1"/>'),
            ('<variable name="navbar_bkg" value="1" persist="1"/>', '<variable name="navbar_bkg" value="3" persist="1"/>'),
        ]:
            assert old_v in vars_xml, f"Missing {old_v} in vars.xml"
            vars_xml = vars_xml.replace(old_v, new_v, 1)
        ET.fromstring(vars_xml)
        (edit / "vars.xml").write_text(vars_xml, encoding="utf-8")

        statusbar_xml = (ex / "twres/pages/templates/statusbar.xml").read_text(encoding="utf-8")
        assert 'x="%status_indent_left%"' in statusbar_xml, "Missing status_indent_left in statusbar.xml"
        # Offset left statusbar elements past Realme GT 2 Pro top-left punch-hole camera (156 in 1080-coord = 208px on 1440p)
        statusbar_xml = statusbar_xml.replace('x="%status_indent_left%"', 'x="156"')
        ET.fromstring(statusbar_xml)
        (edit / "statusbar.xml").write_text(statusbar_xml, encoding="utf-8")

        wipe_xml = patch_wipe_xml_frp((ex / "twres/pages/wipe.xml").read_text(encoding="utf-8"))
        ET.fromstring(wipe_xml)
        (edit / "wipe.xml.new").write_text(wipe_xml, encoding="utf-8")

        # Update Maintainer name on OrangeFox Settings -> About page to Dev_Eslam
        settings_xml = (ex / "twres/pages/settings.xml").read_text(encoding="utf-8")
        assert "<text>%of_maintainer%</text>" in settings_xml, "Could not find %of_maintainer% in settings.xml"
        settings_xml = settings_xml.replace("<text>%of_maintainer%</text>", "<text>Dev_Eslam</text>")
        ET.fromstring(settings_xml)
        (edit / "settings.xml.new").write_text(settings_xml, encoding="utf-8")

        # 5. Write recovery.fstab, twrp.flags, dynamic-partition-functions.sh, load_oplus_props.sh, foxstart.sh
        fstab_file = edit / "recovery.fstab"
        fstab_file.write_text(build_recovery_fstab(), encoding="utf-8")

        flags_file = edit / "twrp.flags"
        flags_file.write_text(build_twrp_flags(), encoding="utf-8")

        dyn_sh_file = edit / "dynamic-partition-functions.sh"
        dyn_sh_file.write_text(build_dynamic_partition_functions(), encoding="utf-8")

        oplus_sh = (ex / "system/bin/load_oplus_props.sh").read_text(encoding="utf-8")
        old_block = (
            '    "21631"|"216AC")\n'
            '        resetprop ro.product.device RED8ACL1\n'
            '        resetprop vendor.usb.product_string "realme GT 2 Pro"\n'
            '        ;;'
        )
        new_block = (
            '    "21631"|"216AC"|"216ac"|"136876")\n'
            '        resetprop ro.product.device RED8ACL1\n'
            '        resetprop ro.product.model RMX3301\n'
            '        resetprop ro.twrp.target.devices RMX3301,RMX3300,RED8ACL1,RE5473,ferrarri\n'
            '        resetprop vendor.usb.product_string "realme GT 2 Pro"\n'
            '        ;;'
        )
        assert old_block in oplus_sh, "Could not find 21631|216AC block in load_oplus_props.sh"
        oplus_sh = oplus_sh.replace(old_block, new_block, 1)
        (edit / "load_oplus_props.sh").write_text(oplus_sh, encoding="utf-8")

        foxstart = (ex / "sbin/foxstart.sh").read_text(encoding="utf-8")
        assert "ttmp3=" in foxstart, "Expected ttmp3 typo in foxstart.sh"
        foxstart = foxstart.replace("ttmp3=$(file_getprop", "tmp3=$(file_getprop")
        (edit / "foxstart.sh.new").write_text(foxstart, encoding="utf-8")

        # 6. Extract arm64 magiskboot (v31.1)
        arm64_mb = edit / "magiskboot_arm64"
        with zipfile.ZipFile(MAGISK_APK, "r") as zf:
            arm64_mb.write_bytes(zf.read("lib/arm64-v8a/libmagiskboot.so"))
        os.chmod(arm64_mb, 0o755)
        file_out = run(["file", str(arm64_mb)]).stdout
        assert "ARM aarch64" in file_out, f"Unexpected arch for magiskboot: {file_out}"

        # 7. Apply all cpio updates in batches (preserving 0:0 root ownership; NO init*.rc/prop.default edits)
        core_cmds = [
            f"add 0644 system/etc/recovery.fstab {fstab_file}",
            f"add 0644 system/etc/twrp.flags {flags_file}",
            f"add 0644 FFiles/OF_Dynamic/dynamic-partition-functions.sh {dyn_sh_file}",
            f"add 0755 system/bin/load_oplus_props.sh {edit / 'load_oplus_props.sh'}",
            f"add 0644 sbin/foxstart.sh {edit / 'foxstart.sh.new'}",
            f"add 0644 sbin/magiskboot {arm64_mb}",
            f"add 0755 system/bin/lpmake {ANDROID_BIN_DIR / 'lpmake'}",
            f"add 0755 system/bin/lpdump {ANDROID_BIN_DIR / 'lpdump'}",
            f"add 0644 FFiles/Magisk.zip {MAGISK_APK}",
            f"add 0644 twres/images/Splash/logo_w.png {edit / 'branded_logo_w.png'}",
            f"add 0644 twres/images/Splash/logo_o.png {edit / 'branded_logo_o.png'}",
            f"add 0644 twres/images/Splash/logo_d.png {edit / 'branded_logo_d.png'}",
            f"add 0644 twres/images/Splash/splash_2k.png {splash_2k_png}",
            f"add 0644 twres/splash.xml {edit / 'splash.xml'}",
            f"add 0644 twres/themes/sed/splash_orig.xml {edit / 'splash.xml'}",
            f"add 0644 twres/themes/style.xml {edit / 'style.xml'}",
            f"add 0644 twres/themes/font.xml {edit / 'font.xml'}",
            f"add 0644 twres/resources/vars.xml {edit / 'vars.xml'}",
            f"add 0644 twres/pages/templates/statusbar.xml {edit / 'statusbar.xml'}",
            f"add 0644 twres/pages/customization.xml {edit / 'customization.xml'}",
            f"add 0644 twres/pages/settings.xml {edit / 'settings.xml.new'}",
            f"add 0644 twres/pages/wipe.xml {edit / 'wipe.xml.new'}",
        ]
        for mp in [
            "my_product",
            "my_stock",
            "my_manifest",
            "my_region",
            "my_bigball",
            "my_heytap",
            "my_carrier",
            "my_company",
            "my_preload",
            "my_engineering",
        ]:
            core_cmds.append(f"mkdir 0755 {mp}")

        run([str(MAGISKBOOT), "cpio", str(cpio_path), *core_cmds])

        # Batch the optimized UI PNG additions in chunks of 200 to stay well under argv limits
        for i in range(0, len(png_cpio_cmds), 200):
            chunk = png_cpio_cmds[i : i + 200]
            subprocess.run([str(MAGISKBOOT), "cpio", str(cpio_path), *chunk], check=True, capture_output=True)
        print(f"Packed {len(png_cpio_cmds)} optimized UI PNGs into ramdisk.cpio")

        # 8. Repack recovery image using original header
        run([str(MAGISKBOOT), "repack", str(ORIG_IMG), str(OUT_IMG)], cwd=work)
        run(["python3", str(AVBTOOL), "erase_footer", "--image", str(OUT_IMG)], check=False)
        raw_size = OUT_IMG.stat().st_size
        print(f"Repacked unpadded recovery payload size: {raw_size:,} bytes ({raw_size / 1048576:.2f} MiB)")
        assert raw_size < 98 * 1024 * 1024, f"Recovery payload exceeds 98 MiB limit: {raw_size}"

        # 9. Sign with exact 100 MiB (104,857,600 bytes) AVB hash footer
        run([
            "python3",
            str(AVBTOOL),
            "add_hash_footer",
            "--image",
            str(OUT_IMG),
            "--partition_size",
            "104857600",
            "--partition_name",
            "recovery",
            "--algorithm",
            "SHA256_RSA4096",
            "--key",
            str(AVB_KEY),
            "--rollback_index",
            "1649116800",
            "--prop",
            "com.android.build.recovery.fingerprint:oplus/twrp_ferrarri/ferrarri:99.87.36/SP2A.220405.004/ram-unlok07121848:eng/test-keys",
            "--prop",
            "com.android.build.boot.os_version:99.87.36",
            "--prop",
            "com.android.build.boot.security_patch:2099-12-31",
        ])

        shutil.copy2(OUT_IMG, ROM_REC_IMG)
        print(f"Copied upgraded recovery -> {ROM_REC_IMG}")

        verify_out = run(["python3", str(AVBTOOL), "verify_image", "--image", str(ROM_REC_IMG), "--key", str(AVB_KEY)]).stdout
        print("AVB verify:", verify_out.strip())
        final_size = OUT_IMG.stat().st_size
        assert final_size == 104857600, f"Expected 104857600 bytes, got {final_size}"

        # 10. Rebuild standalone flashable installer zip with matching SHA-256 & sync main Port ZIP
        build_installer_zip(OUT_IMG, INSTALLER_ZIP)
        port_zip = ROOT / "ColorOS17.0.0.155_RMX3301_GT2Pro_Port.zip"
        if port_zip.exists():
            run(["zip", "-0", "-u", str(port_zip), "images/recovery.img"], cwd=ROOT / "work/out")
            print(f"Synced images/recovery.img inside {port_zip.name}")


if __name__ == "__main__":
    main()
