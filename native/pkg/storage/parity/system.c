// The system as the harness gives it to storage.m: a Trash inside the test folder, and apps that are not running.
#ifdef __linux__
#define _GNU_SOURCE
#endif
#include <ctype.h>
#include <dirent.h>
#include <fcntl.h>
#include <stdarg.h>
#include <stdbool.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include <sys/stat.h>
#include <unistd.h>
#ifdef __linux__
#include <linux/openat2.h>
#include <sys/syscall.h>

// With SC_FOLD set, names open whatever their letter case or accent form, as on a Mac volume.
static bool folding(void) { return getenv("SC_FOLD") != NULL; }

static void fold(const char *s, char *out, size_t cap) {
    size_t n = 0;
    while (*s && n + 3 < cap) {
        if (!strncmp(s, "\xc5\xbf", 2)) { out[n++] = 's'; s += 2; }          // long s
        else if (!strncmp(s, "\xe2\x84\xaa", 3)) { out[n++] = 'k'; s += 3; } // Kelvin sign
        else if (!strncmp(s, "e\xcc\x81", 3) || !strncmp(s, "E\xcc\x81", 3) || !strncmp(s, "\xc3\x89", 2)) {
            out[n++] = '\xc3'; out[n++] = '\xa9'; s += s[0] == '\xc3' ? 2 : 3;
        } else out[n++] = (char)tolower((unsigned char)*s++);
    }
    out[n] = 0;
}

// The path with each part replaced by the entry it names.
static const char *found(int at, const char *path, char *out, size_t cap) {
    struct stat st;
    if (!folding() || fstatat(at, path, &st, AT_SYMLINK_NOFOLLOW) == 0) return path;
    char copy[4096], *save = NULL;
    if (strlen(path) >= sizeof copy) return path;
    strcpy(copy, path);
    size_t n = 0;
    if (path[0] == '/') { out[n++] = '/'; }
    out[n] = 0;
    for (char *part = strtok_r(copy, "/", &save); part; part = strtok_r(NULL, "/", &save)) {
        char want[1024], have[1024];
        const char *use = part;
        fold(part, want, sizeof want);
        int dir = openat(at, n ? out : ".", O_RDONLY | O_DIRECTORY | O_CLOEXEC);
        DIR *d = dir < 0 ? NULL : fdopendir(dir);
        static char name[1024];
        for (struct dirent *e; d && (e = readdir(d));) {
            fold(e->d_name, have, sizeof have);
            if (!strcmp(e->d_name, part)) { use = part; break; }
            if (!strcmp(have, want)) { snprintf(name, sizeof name, "%s", e->d_name); use = name; }
        }
        if (d) closedir(d); else if (dir >= 0) close(dir);
        n += (size_t)snprintf(out + n, cap - n, "%s%s", n && out[n - 1] != '/' ? "/" : "", use);
        if (n >= cap) return path;
    }
    return out;
}

static int folded_fstatat(int at, const char *path, struct stat *st, int flags) {
    char out[4096];
    return fstatat(at, found(at, path, out, sizeof out), st, flags);
}

static long folded_openat2(long number, int at, const char *path, struct open_how *how, size_t size) {
    char out[4096];
    return syscall(number, at, found(at, path, out, sizeof out), how, size);
}

#define fstatat(at, path, st, flags) folded_fstatat(at, path, st, flags)
#define syscall(number, at, path, how, size) folded_openat2(number, at, path, how, size)
#endif

#include "../../../app/mac/storage.m"

static const char *root(void) {
    const char *r = getenv("SC_TEST_ROOT");
    return r && strlen(r) > 8 ? r : NULL;
}

// Refuses everything outside the test folder, whatever the guard said, and says so.
bool sc_platform_trash(const char *path, bool *denied) {
    const char *r = root();
    char real[4096], bin[4096];
    if (!r || !realpath(path, real) || strncmp(real, r, strlen(r)) || real[strlen(r)] != '/') {
        fprintf(stderr, "VIOLATION: asked to trash %s\n", path);
        return false;
    }
    static _Atomic int n;
    snprintf(bin, sizeof bin, "%s/.bin", r);
    mkdir(bin, 0700);
    snprintf(bin, sizeof bin, "%s/.bin/%d-%d", r, (int)getpid(), n++);
    if (rename(real, bin) == 0) return true;
    *denied = errno == EACCES || errno == EPERM;
    return false;
}

static size_t slurp(const char *path, char *out, size_t cap) {
    FILE *f = fopen(path, "r");
    if (!f) return 0;
    size_t n = fread(out, 1, cap, f);
    fclose(f);
    return n;
}

size_t sc_platform_plist(const char *path, char *out, size_t cap) { return slurp(path, out, cap); }

static size_t told(const char *what, char *out, size_t cap) {
    char path[4096];
    if (!root()) return 0;
    snprintf(path, sizeof path, "%s/%s", root(), what);
    return slurp(path, out, cap);
}

uint64_t sc_uninstall_running(const uint8_t *id, size_t id_len, uint8_t *out, size_t cap) {
    (void)id; (void)id_len;
    return told("running", (char *)out, cap);
}

// The file `quit` holds the answer; on 0 the app is then gone.
int32_t sc_uninstall_quit(int32_t pid, uint32_t seconds) {
    (void)pid; (void)seconds;
    char answer[8] = {0}, path[4096];
    told("quit", answer, sizeof answer - 1);
    int code = atoi(answer);
    if (!code && root()) { snprintf(path, sizeof path, "%s/running", root()); unlink(path); }
    return code;
}

uint64_t sc_uninstall_registered(const uint8_t *id, size_t id_len, uint8_t *out, size_t cap) {
    (void)id; (void)id_len;
    return told("registered", (char *)out, cap);
}
