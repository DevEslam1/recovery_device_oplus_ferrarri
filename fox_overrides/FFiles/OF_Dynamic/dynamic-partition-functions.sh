# ***********************************************************************
# 	Description: 	Helper routines for dynamic partition stuff on OrangeFox Recovery
# 	Author: 	DarthJabba9 (updated for Virtual A/B slot suffixes & EROFS)
# 	This file is part of the OrangeFox Recovery Project (GPLv3+)
# ***********************************************************************

SCREEN=/proc/self/fd/$2;

ui_print() {
	until [ ! "$1" ]; do
		echo -e "ui_print $1\nui_print" >> $SCREEN;
		shift;
	done
}

terminate() {
  [ "$1" ] && {
	ui_print "# Error: $1";
	ui_print "# Quitting ...";
	ui_print " ";
   }
   exit 1;
}

resolve_mapper() {
	local base="/dev/block/mapper/$1"
	if [ -e "$base" ]; then
		echo "$base"
		return
	fi
	local slot
	slot=$(getprop ro.boot.slot_suffix 2>/dev/null)
	if [ -n "$slot" ] && [ -e "${base}${slot}" ]; then
		echo "${base}${slot}"
		return
	fi
	for s in _a _b; do
		if [ -e "${base}${s}" ]; then
			echo "${base}${s}"
			return
		fi
	done
	echo "$base"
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
	local part="$1"
	local dir="$2"
	local name="$3"
	if [ ! -e "$part" ]; then
		ui_print "There is no mountpoint for '$name'";
		return 1;
	fi
	mkdir -p "$dir" 2>/dev/null || true
	mount -o ro -t erofs "$part" "$dir" 2>/dev/null || mount -o ro -t auto "$part" "$dir" 2>/dev/null
	local fstype
	fstype=$(grep " $dir " /proc/mounts | awk '{print $3}' | tail -n 1)
	if [ "$fstype" != "erofs" ]; then
		blockdev --setrw "$part" 2>/dev/null || true
		mount -o rw,remount "$dir" 2>/dev/null || true
	fi
	return 0
}

initialise() {
	GETPROP=$(which getprop);
	if [ -z "$GETPROP" ]; then
		GETPROP=/system/bin/getprop;
		[ ! -e "$GETPROP" ] && GETPROP=/sbin/getprop;
		[ ! -e "$GETPROP" ] && terminate "I cannot find any getprop command.";
	fi
	DYNAMIC=$($GETPROP "ro.boot.dynamic_partitions");
	if [ "$DYNAMIC" != "true" ]; then
		terminate "This device does not have dynamic partitions.";
	fi
}

mount_system() { mount_dyn_part "$SYSTEM_PARTITION" "$SYS_ROOT_DIR" "system" || has_system=0; }
mount_vendor() { mount_dyn_part "$VENDOR_PARTITION" "$VENDOR_DIR" "vendor" || has_vendor=0; }
mount_system_ext() { mount_dyn_part "$SYSTEM_EXT_PARTITION" "$SYS_EXT_DIR" "system_ext" || has_system_ext=0; }
mount_product() { mount_dyn_part "$PRODUCT_PARTITION" "$PRODUCT_DIR" "product" || has_product=0; }

mount_all() {
	mount_system;
	mount_vendor;
	mount_system_ext;
	mount_product;
}

unmount_all() {
	umount $PRODUCT_DIR 2>/dev/null || true;
	umount $SYS_EXT_DIR 2>/dev/null || true;
	umount $VENDOR_DIR 2>/dev/null || true;
	umount $SYS_ROOT_DIR 2>/dev/null || true;
}

wipe_system() {
	mount_system;
	[ "$has_system" = "0" ] && return;
	rm -rf $SYS_ROOT_DIR/* 2>/dev/null || ui_print "Note: system is read-only EROFS";
	umount $SYS_ROOT_DIR 2>/dev/null || true;
}

wipe_vendor() {
	mount_vendor;
	[ "$has_vendor" = "0" ] && return;
	rm -rf $VENDOR_DIR/* 2>/dev/null || ui_print "Note: vendor is read-only EROFS";
	umount $VENDOR_DIR 2>/dev/null || true;
}

wipe_system_ext() {
	mount_system_ext;
	[ "$has_system_ext" = "0" ] && return;
	rm -rf $SYS_EXT_DIR/* 2>/dev/null || ui_print "Note: system_ext is read-only EROFS";
	umount $SYS_EXT_DIR 2>/dev/null || true;
}

wipe_product() {
	mount_product;
	[ "$has_product" = "0" ] && return;
	rm -rf $PRODUCT_DIR/* 2>/dev/null || ui_print "Note: product is read-only EROFS";
	umount $PRODUCT_DIR 2>/dev/null || true;
}

wipe_all() {
	wipe_system;
	wipe_system_ext;
	wipe_product;
	wipe_vendor;
}

initialise;
