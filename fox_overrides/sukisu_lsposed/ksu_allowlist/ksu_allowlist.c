#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define ALLOWLIST_PATH "/data/adb/ksu/.allowlist"
#define KSU_MAGIC 0x7f4b5355u
#define RECORD_SIZE 784
#define HEADER_SIZE 8
#define KEY_OFFSET 4
#define KEY_LEN 256
#define UID_OFFSET 260
#define ALLOW_SU_OFFSET 264
#define USE_DEFAULT_OFFSET 272
#define SELINUX_OFFSET 664

static int read_file(const char *path, uint8_t **out_buf, size_t *out_len) {
    FILE *f = fopen(path, "rb");
    if (!f) return -1;
    fseek(f, 0, SEEK_END);
    long sz = ftell(f);
    if (sz < HEADER_SIZE) {
        fclose(f);
        return -1;
    }
    fseek(f, 0, SEEK_SET);
    uint8_t *buf = (uint8_t *)malloc((size_t)sz);
    if (!buf) {
        fclose(f);
        return -1;
    }
    if (fread(buf, 1, (size_t)sz, f) != (size_t)sz) {
        free(buf);
        fclose(f);
        return -1;
    }
    fclose(f);
    *out_buf = buf;
    *out_len = (size_t)sz;
    return 0;
}

static int write_file(const char *path, const uint8_t *buf, size_t len) {
    FILE *f = fopen(path, "wb");
    if (!f) return -1;
    if (fwrite(buf, 1, len, f) != len) {
        fclose(f);
        return -1;
    }
    fclose(f);
    return 0;
}

static uint32_t read_u32(const uint8_t *p) {
    return (uint32_t)p[0] | ((uint32_t)p[1] << 8) | ((uint32_t)p[2] << 16) | ((uint32_t)p[3] << 24);
}

static void write_u32(uint8_t *p, uint32_t v) {
    p[0] = (uint8_t)(v & 0xff);
    p[1] = (uint8_t)((v >> 8) & 0xff);
    p[2] = (uint8_t)((v >> 16) & 0xff);
    p[3] = (uint8_t)((v >> 24) & 0xff);
}

int main(int argc, char **argv) {
    if (argc < 2) return 1;
    const char *cmd = argv[1];

    uint8_t *buf = NULL;
    size_t len = 0;
    int has_file = (read_file(ALLOWLIST_PATH, &buf, &len) == 0);

    if (has_file) {
        uint32_t magic = read_u32(buf);
        if (magic != KSU_MAGIC || ((len - HEADER_SIZE) % RECORD_SIZE) != 0) {
            free(buf);
            return 2;
        }
    }

    size_t count = has_file ? (len - HEADER_SIZE) / RECORD_SIZE : 0;

    if (strcmp(cmd, "list") == 0) {
        for (size_t i = 0; i < count; i++) {
            const uint8_t *rec = buf + HEADER_SIZE + i * RECORD_SIZE;
            char key[KEY_LEN + 1];
            memcpy(key, rec + KEY_OFFSET, KEY_LEN);
            key[KEY_LEN] = '\0';
            uint32_t uid = read_u32(rec + UID_OFFSET);
            uint8_t allow = rec[ALLOW_SU_OFFSET] ? 1 : 0;
            if (key[0] != '\0') {
                printf("%s|%u|%u\n", key, uid, allow);
            }
        }
        free(buf);
        return 0;
    }

    if (strcmp(cmd, "count") == 0) {
        size_t active = 0;
        for (size_t i = 0; i < count; i++) {
            const uint8_t *rec = buf + HEADER_SIZE + i * RECORD_SIZE;
            if (rec[KEY_OFFSET] != '\0' && rec[ALLOW_SU_OFFSET]) active++;
        }
        printf("%zu\n", active);
        free(buf);
        return 0;
    }

    if (strcmp(cmd, "toggle") == 0 && argc >= 3) {
        const char *pkg = argv[2];
        uint32_t uid = (argc >= 4) ? (uint32_t)strtoul(argv[3], NULL, 10) : 0;

        for (size_t i = 0; i < count; i++) {
            uint8_t *rec = buf + HEADER_SIZE + i * RECORD_SIZE;
            if (strncmp((const char *)(rec + KEY_OFFSET), pkg, KEY_LEN) == 0) {
                rec[ALLOW_SU_OFFSET] = rec[ALLOW_SU_OFFSET] ? 0 : 1;
                int r = write_file(ALLOWLIST_PATH, buf, len);
                free(buf);
                return r == 0 ? 0 : 3;
            }
        }

        // Not found yet: append new default root profile record if uid > 0
        size_t new_len = has_file ? (len + RECORD_SIZE) : (HEADER_SIZE + RECORD_SIZE);
        uint8_t *nbuf = (uint8_t *)calloc(1, new_len);
        if (!nbuf) {
            free(buf);
            return 4;
        }
        if (has_file) {
            memcpy(nbuf, buf, len);
        } else {
            write_u32(nbuf, KSU_MAGIC);
            write_u32(nbuf + 4, 4);
        }
        uint8_t *rec = nbuf + (new_len - RECORD_SIZE);
        write_u32(rec, 4);
        strncpy((char *)(rec + KEY_OFFSET), pkg, KEY_LEN - 1);
        write_u32(rec + UID_OFFSET, uid);
        rec[ALLOW_SU_OFFSET] = 1;
        rec[USE_DEFAULT_OFFSET] = 1;
        strncpy((char *)(rec + SELINUX_OFFSET), "u:r:ksu:s0", 63);

        int r = write_file(ALLOWLIST_PATH, nbuf, new_len);
        free(nbuf);
        free(buf);
        return r == 0 ? 0 : 3;
    }

    free(buf);
    return 1;
}
