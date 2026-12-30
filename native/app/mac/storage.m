// Plain C apart from the last section, so the guard and the walk also build where they can be attacked: see pkg/storage/parity.
#ifdef __linux__
#define _GNU_SOURCE
#endif
#include <dirent.h>
#include <errno.h>
#include <fcntl.h>
#include <pthread.h>
#include <signal.h>
#include <spawn.h>
#include <stdatomic.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include <sys/stat.h>
#include <sys/statvfs.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>
#ifdef __APPLE__
#include <sys/attr.h>
#include <sys/mount.h>
#include <sys/param.h>
#include <sys/resource.h>
#include <sys/vnode.h>
#else
#include <linux/openat2.h>
#include <mntent.h>
#include <sys/syscall.h>
#endif
#ifndef PATH_MAX
#define PATH_MAX 4096
#endif

// What only the system can do. The Objective-C at the end has these; the harness has its own.
bool sc_platform_trash(const char *path, bool *denied);
size_t sc_platform_plist(const char *path, char *out, size_t cap);

enum { SC_FILE, SC_FOLDER, SC_LINK, SC_OTHER };
enum { SC_STORAGE = 1, SC_UNINSTALL = 2 };
enum {
    SC_OK, SC_BAD_PATH, SC_THROUGH_LINK, SC_SPELLING, SC_OUTSIDE, SC_PROTECTED,
    SC_KIND, SC_OWNER, SC_VOLUME, SC_CHANGED, SC_NOT_THE_APPS, SC_FAILED, SC_DENIED,
};

typedef struct { uint64_t dev, ino, born, mtime, ctime, bytes, uid, mode; int kind; } ScStat;

static uint64_t sc_ns(int64_t s, int64_t ns) { return (uint64_t)s * 1000000000u + (uint64_t)ns; }

static int sc_kind(mode_t mode) {
    return S_ISDIR(mode) ? SC_FOLDER : S_ISREG(mode) ? SC_FILE : S_ISLNK(mode) ? SC_LINK : SC_OTHER;
}

// The entry itself, never what a link points to.
static bool sc_stat_at(int fd, const char *name, ScStat *out) {
    struct stat st;
    if (fstatat(fd, name, &st, AT_SYMLINK_NOFOLLOW) != 0) return false;
    *out = (ScStat){ .dev = (uint64_t)st.st_dev, .ino = (uint64_t)st.st_ino, .uid = st.st_uid, .mode = st.st_mode,
                     .bytes = (uint64_t)st.st_blocks * 512, .kind = sc_kind(st.st_mode) };
#ifdef __APPLE__
    out->born = sc_ns(st.st_birthtimespec.tv_sec, st.st_birthtimespec.tv_nsec);
    out->mtime = sc_ns(st.st_mtimespec.tv_sec, st.st_mtimespec.tv_nsec);
    out->ctime = sc_ns(st.st_ctimespec.tv_sec, st.st_ctimespec.tv_nsec);
#else
    struct statx x;
    if (statx(fd, name, AT_SYMLINK_NOFOLLOW, STATX_BTIME, &x) == 0 && (x.stx_mask & STATX_BTIME))
        out->born = sc_ns(x.stx_btime.tv_sec, x.stx_btime.tv_nsec);
    out->mtime = sc_ns(st.st_mtim.tv_sec, st.st_mtim.tv_nsec);
    out->ctime = sc_ns(st.st_ctim.tv_sec, st.st_ctim.tv_nsec);
#endif
    return true;
}

// Opens a folder and refuses a link in any part of the path.
static int sc_open_folder(int at, const char *path) {
#ifdef __APPLE__
    return openat(at, path, O_RDONLY | O_DIRECTORY | O_NOFOLLOW_ANY | O_CLOEXEC);
#else
    struct open_how how = { .flags = O_RDONLY | O_DIRECTORY | O_CLOEXEC, .resolve = RESOLVE_NO_SYMLINKS };
    return (int)syscall(SYS_openat2, at, path, &how, sizeof how);
#endif
}

static bool sc_utf8(const unsigned char *s) {
    while (*s) {
        unsigned c = *s++, more, low;
        if (c < 0x80) continue;
        if ((c & 0xe0) == 0xc0) { more = 1; low = 0x80; c &= 0x1f; }
        else if ((c & 0xf0) == 0xe0) { more = 2; low = 0x800; c &= 0x0f; }
        else if ((c & 0xf8) == 0xf0) { more = 3; low = 0x10000; c &= 0x07; }
        else return false;
        while (more--) { if ((*s & 0xc0) != 0x80) return false; c = c << 6 | (*s++ & 0x3f); }
        if (c < low || c > 0x10ffff || (c >= 0xd800 && c <= 0xdfff)) return false;
    }
    return true;
}

// Absolute, no empty, "." or ".." part, no control or line-breaking character.
static bool sc_plain_path(const char *p) {
    size_t n = strlen(p);
    if (n < 2 || n >= PATH_MAX || p[0] != '/' || p[n - 1] == '/' || !sc_utf8((const unsigned char *)p)) return false;
    for (const unsigned char *c = (const unsigned char *)p; *c; c++) {
        if (*c < 0x20 || *c == 0x7f) return false;
        if (c[0] == 0xc2 && c[1] >= 0x80 && c[1] <= 0x9f) return false;
        if (c[0] == 0xe2 && c[1] == 0x80 && (c[2] == 0xa8 || c[2] == 0xa9)) return false;
    }
    for (const char *part = p + 1;;) {
        const char *end = strchr(part, '/');
        size_t len = end ? (size_t)(end - part) : strlen(part);
        if (!len || len > 255 || (len == 1 && part[0] == '.') || (len == 2 && part[0] == '.' && part[1] == '.')) return false;
        if (!end) return true;
        part = end + 1;
    }
}

static bool sc_same(const ScStat *a, const ScStat *b) { return a->dev == b->dev && a->ino == b->ino; }

static bool sc_in(const char *word, const char *const *list) {
    for (; *list; list++) if (!strcasecmp(word, *list)) return true;
    return false;
}

static bool sc_ends(const char *s, const char *end) {
    size_t n = strlen(s), m = strlen(end);
    return n >= m && !strcasecmp(s + n - m, end);
}

// The main folders of a home. Never trashed, whatever the policy.
static const char *const sc_main_folders[] = {
    "Desktop", "Documents", "Downloads", "Movies", "Music", "Pictures", "Public",
    "Applications", "Sites", "Library", 0,
};
// Parts of the system, and everything under them for an app.
static const char *const sc_system_folders[] = {
    "/System", "/Library", "/usr", "/bin", "/sbin", "/private", "/etc", "/var", "/tmp",
    "/cores", "/dev", "/opt", "/Applications", "/Volumes", "/Network", "/Users",
    "/Users/Shared", "/Applications/Utilities", "/System/Volumes", "/System/Volumes/Data", "/proc", "/boot",
    "/lib", "/lib64", "/root", "/home", 0,
};
static const char *const sc_no_apps_under[] = {
    "/System", "/usr", "/bin", "/sbin", "/Library/Apple", "/cores", "/private", "/dev", 0,
};
// Trashing one file inside these breaks the whole library.
static const char *const sc_libraries[] = {
    ".photoslibrary", ".photolibrary", ".aplibrary", ".musiclibrary", ".tvlibrary",
    ".imovielibrary", ".fcpbundle", 0,
};

// What Storage may mark, given a path below the home folder.
static bool sc_storage_rule(const char *below) {
    char copy[PATH_MAX];
    if (strlen(below) >= sizeof copy) return false;
    strcpy(copy, below);
    char *parts[PATH_MAX / 2], *save = NULL;
    size_t n = 0;
    for (char *p = strtok_r(copy, "/", &save); p; p = strtok_r(NULL, "/", &save)) parts[n++] = p;
    if (!n || parts[0][0] == '.' || (n == 1 && sc_in(parts[0], sc_main_folders))) return false;
    static const char *const disposable[] = { "Caches", "Logs", "Developer", 0 };
    if (!strcasecmp(parts[0], "Library") && (n < 3 || !sc_in(parts[1], disposable))) return false;
    for (size_t i = 0; i < n; i++) {
        if (!strcasecmp(parts[i], ".Trash") || sc_ends(parts[i], ".app")) return false;
        for (size_t j = 0; i + 1 < n && sc_libraries[j]; j++) if (sc_ends(parts[i], sc_libraries[j])) return false;
    }
    return true;
}

static bool sc_hex(const char *s, size_t n) {
    for (size_t i = 0; i < n; i++)
        if (!((s[i] >= '0' && s[i] <= '9') || (s[i] >= 'a' && s[i] <= 'f') || (s[i] >= 'A' && s[i] <= 'F'))) return false;
    return true;
}

static bool sc_uuid(const char *s, size_t n) {
    return n == 36 && sc_hex(s, 8) && s[8] == '-' && sc_hex(s + 9, 4) && s[13] == '-' && sc_hex(s + 14, 4) &&
        s[18] == '-' && sc_hex(s + 19, 4) && s[23] == '-' && sc_hex(s + 24, 12);
}

static bool sc_identifier(const char *s) {
    size_t n = strlen(s), dots = 0;
    if (n < 5 || n > 200 || s[0] == '.' || s[n - 1] == '.') return false;
    for (size_t i = 0; i < n; i++) {
        char c = s[i];
        if (c == '.') { if (s[i - 1] == '.') return false; dots++; continue; }
        if (!((c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9') || c == '-')) return false;
    }
    return dots > 0;
}

// Ownership is never guessed from a display name, a shared group or a prefix of the identifier.
static bool sc_matches_app(const char *folder, const char *name, const char *ident) {
    size_t n = strlen(name), m = strlen(ident);
    if (!sc_identifier(ident)) return false;
    if (!strcmp(folder, "Preferences/ByHost"))
        return n == m + 43 && !strncmp(name, ident, m) && name[m] == '.' && sc_uuid(name + m + 1, 36) && !strcmp(name + m + 37, ".plist");
    if (!strcmp(folder, "LaunchAgents")) return n >= m + 6 && !strncmp(name, ident, m) && name[m] == '.' && sc_ends(name, ".plist");
    const char *end = !strcmp(folder, "Preferences") ? ".plist"
        : !strcmp(folder, "Saved Application State") ? ".savedState"
        : !strcmp(folder, "Cookies") ? ".binarycookies" : "";
    return n == m + strlen(end) && !strncmp(name, ident, m) && !strcmp(name + m, end);
}

static const char *const sc_app_folders[] = {
    "Application Support", "Caches", "Preferences", "Preferences/ByHost", "Saved Application State",
    "Containers", "HTTPStorages", "WebKit", "Logs", "Cookies", "Application Scripts", "LaunchAgents", 0,
};

// A wrapped iOS app keeps its data in a folder with a random name, which its own record ties to the app.
static bool sc_container_of(const char *path, const char *ident) {
    char meta[PATH_MAX], json[4096], want[256];
    if (snprintf(meta, sizeof meta, "%s/.com.apple.containermanagerd.metadata.plist", path) >= (int)sizeof meta) return false;
    size_t n = sc_platform_plist(meta, json, sizeof json - 1);
    if (!n || n >= sizeof json) return false;
    json[n] = 0;
    snprintf(want, sizeof want, "\"MCMMetadataIdentifier\":\"%s\"", ident);
    return strstr(json, want) != NULL;
}

static bool sc_app_bundle_path(const char *path) {
    if (!sc_ends(path, ".app") || sc_ends(path, "/.app")) return false;
    for (const char *p = path; *p; p++) if (!strncasecmp(p, ".app/", 5)) return false;
    for (const char *const *f = sc_no_apps_under; *f; f++) {
        size_t n = strlen(*f);
        if (!strncasecmp(path, *f, n) && path[n] == '/') return false;
    }
    return !sc_ends(path, "/smallcast.app");
}

static bool sc_uninstall_rule(const char *path, const char *home, const char *ident) {
    if (sc_app_bundle_path(path)) return true;
    size_t h = strlen(home);
    if (strncmp(path, home, h) || strncmp(path + h, "/Library/", 9)) return false;
    const char *below = path + h + 9, *name = strrchr(below, '/');
    if (!name) return false;
    size_t len = (size_t)(name - below);
    name++;
    for (const char *const *f = sc_app_folders; *f; f++) {
        if (strlen(*f) != len || strncmp(below, *f, len)) continue;
        if (sc_matches_app(*f, name, ident)) return true;
        return !strcmp(*f, "Containers") && sc_uuid(name, strlen(name)) && sc_identifier(ident) && sc_container_of(path, ident);
    }
    return false;
}

// Whether the folder open on `fd` has an entry spelled exactly `name`: a volume that ignores letter case opens others too.
static bool sc_listed(int fd, const char *name) {
    int copy = openat(fd, ".", O_RDONLY | O_DIRECTORY | O_CLOEXEC);
    DIR *dir = copy < 0 ? NULL : fdopendir(copy);
    if (!dir) { if (copy >= 0) close(copy); return false; }
    bool found = false;
    for (struct dirent *e; !found && (e = readdir(dir));) found = !strcmp(e->d_name, name);
    closedir(dir);
    return found;
}

static bool sc_below(const char *under, const char *path) {
    size_t n = strlen(path);
    return !strncmp(under, path, n) && (under[n] == '/' || !under[n]);
}

// A volume mounted inside a folder would go to the Trash with it, and be emptied with it.
static bool sc_holds_mount(const char *path) {
    bool held = false;
#ifdef __APPLE__
    int n = getfsstat(NULL, 0, MNT_NOWAIT);
    struct statfs *all = n > 0 ? calloc((size_t)n + 8, sizeof *all) : NULL;
    if (!all) return true;
    n = getfsstat(all, (int)(((size_t)n + 8) * sizeof *all), MNT_NOWAIT);
    for (int i = 0; i < n && !held; i++) held = sc_below(all[i].f_mntonname, path);
    free(all);
    if (n <= 0) return true;
#else
    FILE *table = setmntent("/proc/self/mounts", "r");
    if (!table) return true;
    for (struct mntent *m; !held && (m = getmntent(table));) held = sc_below(m->mnt_dir, path);
    endmntent(table);
#endif
    return held;
}

// The whole answer to "may this go to the Trash", from the disk as it is now.
static int sc_guard(int policy, const char *path, const char *home, const char *ident, ScStat *seen) {
    if (!sc_plain_path(path) || !sc_plain_path(home)) return SC_BAD_PATH;
    ScStat homes, chain[PATH_MAX / 2];
    size_t depth = 0;
    int at = sc_open_folder(AT_FDCWD, "/");
    if (at < 0 || !sc_stat_at(at, ".", &chain[depth++])) { if (at >= 0) close(at); return SC_FAILED; }
    char copy[PATH_MAX];
    strcpy(copy, path + 1);
    char *save = NULL, *part = strtok_r(copy, "/", &save);
    int bad = SC_OK;
    while (part) {
        char *next = strtok_r(NULL, "/", &save);
        ScStat st;
        if (!sc_stat_at(at, part, &st)) { bad = errno == EACCES || errno == EPERM ? SC_DENIED : SC_CHANGED; break; }
        if (st.kind == SC_LINK) { bad = SC_THROUGH_LINK; break; }
        if (!sc_listed(at, part)) { bad = SC_SPELLING; break; }
        chain[depth++] = st;
        if (!next) break;
        int in = sc_open_folder(at, part);
        if (in < 0) { bad = SC_THROUGH_LINK; break; }
        close(at);
        at = in;
        part = next;
    }
    close(at);
    if (bad) return bad;
    ScStat item = chain[depth - 1];
    if (seen) *seen = item;
    if (item.kind != SC_FOLDER && item.kind != SC_FILE) return SC_KIND;
    if (item.dev != chain[depth - 2].dev || sc_holds_mount(path)) return SC_VOLUME;

    // By identity, so that no spelling, firmlink or second name can stand in for one of these.
    int homefd = sc_open_folder(AT_FDCWD, home);
    if (homefd < 0 || !sc_stat_at(homefd, ".", &homes)) { if (homefd >= 0) close(homefd); return SC_FAILED; }
    for (const char *const *f = sc_main_folders; *f; f++) {
        ScStat st;
        if (sc_stat_at(homefd, *f, &st) && sc_same(&st, &item)) bad = SC_PROTECTED;
    }
    close(homefd);
    for (const char *const *f = sc_system_folders; *f; f++) {
        ScStat st;
        if (sc_stat_at(AT_FDCWD, *f, &st) && sc_same(&st, &item)) bad = SC_PROTECTED;
    }
    char above[PATH_MAX];
    strcpy(above, home);
    for (;;) {
        ScStat st;
        if (sc_stat_at(AT_FDCWD, above, &st) && sc_same(&st, &item)) bad = SC_PROTECTED;
        char *slash = strrchr(above, '/');
        if (slash == above) break;
        *slash = 0;
    }
    if (bad || sc_same(&chain[0], &item)) return SC_PROTECTED;

    if (policy == SC_STORAGE) {
        size_t under = 0;
        for (size_t i = 1; i + 1 < depth; i++) if (sc_same(&chain[i], &homes)) under = i;
        if (!under) return SC_OUTSIDE;
        const char *below = path + 1;
        for (size_t i = 0; i < under; i++) below = strchr(below, '/') + 1;
        if (!sc_storage_rule(below)) return SC_PROTECTED;
        if (item.dev != homes.dev) return SC_VOLUME;
        if (item.uid != getuid()) return SC_OWNER;
    } else if (policy == SC_UNINSTALL) {
        if (!sc_uninstall_rule(path, home, ident)) return SC_NOT_THE_APPS;
        if (sc_app_bundle_path(path)) {
            if (item.kind != SC_FOLDER) return SC_KIND;
            for (const char *const *f = sc_no_apps_under; *f; f++) {
                ScStat st;
                if (!sc_stat_at(AT_FDCWD, *f, &st)) continue;
                for (size_t i = 0; i < depth; i++) if (sc_same(&chain[i], &st)) return SC_NOT_THE_APPS;
            }
        }
    } else return SC_NOT_THE_APPS;
    return SC_OK;
}

static bool sc_copy(const uint8_t *bytes, size_t n, char *out, size_t cap) {
    if (n >= cap || (n && memchr(bytes, 0, n))) return false;
    if (n) memcpy(out, bytes, n);
    out[n] = 0;
    return true;
}

int32_t sc_storage_guard(int32_t policy, const uint8_t *path, size_t path_len, const uint8_t *home, size_t home_len, const uint8_t *ident, size_t ident_len) {
    char p[PATH_MAX], h[PATH_MAX], i[256];
    if (!sc_copy(path, path_len, p, sizeof p) || !sc_copy(home, home_len, h, sizeof h) || !sc_copy(ident, ident_len, i, sizeof i)) return SC_BAD_PATH;
    return sc_guard(policy, p, h, i, NULL);
}

// The only place that trashes. `shown` is device, file number, birth time and kind, as the person saw the item.
int32_t sc_storage_trash(int32_t policy, const uint8_t *path, size_t path_len, const uint8_t *home, size_t home_len, const uint8_t *ident, size_t ident_len, const uint64_t *shown, size_t fields) {
    char p[PATH_MAX], h[PATH_MAX], i[256];
    if (fields != 4 || !sc_copy(path, path_len, p, sizeof p) || !sc_copy(home, home_len, h, sizeof h) || !sc_copy(ident, ident_len, i, sizeof i)) return SC_BAD_PATH;
    ScStat now;
    int why = sc_guard(policy, p, h, i, &now);
    if (why) return why;
    if (!shown[1] || now.dev != shown[0] || now.ino != shown[1] || now.born != shown[2] || (uint64_t)now.kind != shown[3]) return SC_CHANGED;
    bool denied = false;
    if (sc_platform_trash(p, &denied)) return SC_OK;
    return denied ? SC_DENIED : SC_FAILED;
}

int32_t sc_storage_stat(const uint8_t *path, size_t path_len, uint64_t *out, size_t fields) {
    char p[PATH_MAX];
    ScStat st;
    if (fields != 9 || !sc_copy(path, path_len, p, sizeof p) || !sc_stat_at(AT_FDCWD, p, &st)) return 0;
    const uint64_t values[9] = { (uint64_t)st.kind, st.dev, st.ino, st.born, st.mtime, st.ctime, st.bytes, st.uid, st.mode };
    memcpy(out, values, sizeof values);
    return 1;
}

// ---- The walk ----

#define SC_MAX_READERS 8
#define SC_ROWS 512
#define SC_LIVE_ROWS 32
#define SC_DEEPEST 256
#define SC_LINK_SHARDS 64

typedef struct ScNode {
    _Atomic uint64_t bytes;
    uint64_t dev, ino;
    char *name;
    bool folder;
    struct ScNode **kids, **files; // every folder, and only the largest files
    size_t nkids, kid_cap, nfiles, file_cap;
} ScNode;

typedef struct { pthread_mutex_t lock; uint64_t *keys; size_t len, cap; } ScShard;

// A folder still to be read: where its path starts in the arena, and what its bytes count towards.
typedef struct { size_t at, len; ScNode *row, *kid; unsigned depth; } ScJob;
typedef struct { ScJob *jobs; char *arena; size_t n, cap, used, room; } ScStack;

typedef struct ScScan {
    uint64_t ticket, free_bytes, dev;
    int root_fd;
    char *root, *home;
    _Atomic uint64_t total, count, denied, unreadable, deep;
    _Atomic bool cancel, failed;
    _Atomic unsigned idle;
    unsigned readers, waiting, running;
    bool finished, delivered;
    pthread_t threads[SC_MAX_READERS];
    pthread_mutex_t mu;     // queue, rows, names of what is being read
    pthread_cond_t work, news;
    ScStack queue;
    ScNode top;             // its kids are the rows
    ScShard links[SC_LINK_SHARDS];
    char measuring[256];
    uint64_t sent_count;
    int refs;
} ScScan;

static void sc_stack_push(ScStack *s, const char *dir, size_t dlen, const char *name, ScNode *row, ScNode *kid, unsigned depth, ScScan *scan) {
    size_t nlen = strlen(name), len = dlen ? dlen + 1 + nlen : nlen;
    if (s->n == s->cap) {
        size_t cap = s->cap ? s->cap * 2 : 64;
        ScJob *jobs = realloc(s->jobs, cap * sizeof *jobs);
        if (!jobs) { atomic_store(&scan->failed, true); return; }
        s->jobs = jobs; s->cap = cap;
    }
    if (s->used + len + 1 > s->room) {
        size_t room = s->room ? s->room : 4096;
        while (room < s->used + len + 1) room *= 2;
        char *arena = realloc(s->arena, room);
        if (!arena) { atomic_store(&scan->failed, true); return; }
        s->arena = arena; s->room = room;
    }
    char *at = s->arena + s->used;
    if (dlen) { memcpy(at, dir, dlen); at[dlen] = '/'; at += dlen + 1; }
    memcpy(at, name, nlen + 1);
    s->jobs[s->n++] = (ScJob){ s->used, len, row, kid, depth };
    s->used += len + 1;
}

// Hands the oldest jobs, the ones nearest the top of the tree, to readers with nothing to do.
static void sc_share(ScScan *s, ScStack *own) {
    size_t give = own->n / 2;
    if (!give) return;
    pthread_mutex_lock(&s->mu);
    for (size_t i = 0; i < give; i++) {
        ScJob *j = &own->jobs[i];
        sc_stack_push(&s->queue, NULL, 0, own->arena + j->at, j->row, j->kid, j->depth, s);
    }
    pthread_cond_broadcast(&s->work);
    pthread_mutex_unlock(&s->mu);
    size_t base = own->jobs[give].at;
    memmove(own->arena, own->arena + base, own->used - base);
    own->used -= base;
    own->n -= give;
    memmove(own->jobs, own->jobs + give, own->n * sizeof *own->jobs);
    for (size_t i = 0; i < own->n; i++) own->jobs[i].at -= base;
}

// A second link to a file already counted answers true.
static bool sc_counted(ScScan *s, uint64_t ino) {
    uint64_t h = ino;
    h = (h ^ (h >> 30)) * 0xbf58476d1ce4e5b9ULL;
    h = (h ^ (h >> 27)) * 0x94d049bb133111ebULL;
    h ^= h >> 31;
    ScShard *sh = &s->links[h % SC_LINK_SHARDS];
    pthread_mutex_lock(&sh->lock);
    if ((sh->len + 1) * 10 >= sh->cap * 7) {
        size_t cap = sh->cap ? sh->cap * 2 : 64;
        uint64_t *keys = calloc(cap, sizeof *keys);
        if (!keys) { atomic_store(&s->failed, true); pthread_mutex_unlock(&sh->lock); return true; }
        for (size_t i = 0; i < sh->cap; i++) if (sh->keys[i]) {
            uint64_t k = sh->keys[i], g = k;
            g = (g ^ (g >> 30)) * 0xbf58476d1ce4e5b9ULL;
            g = (g ^ (g >> 27)) * 0x94d049bb133111ebULL;
            g ^= g >> 31;
            size_t at = (size_t)(g >> 6) & (cap - 1);
            while (keys[at]) at = (at + 1) & (cap - 1);
            keys[at] = k;
        }
        free(sh->keys);
        sh->keys = keys; sh->cap = cap;
    }
    size_t at = (size_t)(h >> 6) & (sh->cap - 1);
    while (sh->keys[at] && sh->keys[at] != ino) at = (at + 1) & (sh->cap - 1);
    bool seen = sh->keys[at] == ino;
    if (!seen) { sh->keys[at] = ino; sh->len++; }
    pthread_mutex_unlock(&sh->lock);
    return seen;
}

// Called with s->mu held.
static ScNode *sc_node(ScNode ***list, size_t *len, size_t *room, const char *name, bool folder, uint64_t bytes, uint64_t dev, uint64_t ino) {
    if (*len == *room) {
        size_t cap = *room ? *room * 2 : 8;
        ScNode **more = realloc(*list, cap * sizeof *more);
        if (!more) return NULL;
        *list = more; *room = cap;
    }
    ScNode *n = calloc(1, sizeof *n);
    if (!n || !(n->name = strdup(name))) { free(n); return NULL; }
    atomic_store(&n->bytes, bytes);
    n->folder = folder; n->dev = dev; n->ino = ino;
    (*list)[(*len)++] = n;
    return n;
}

static bool sc_outranks(uint64_t bytes, const char *name, const ScNode *n) {
    uint64_t other = atomic_load(&n->bytes);
    return bytes != other ? bytes > other : strcmp(name, n->name) < 0;
}

// Only the largest files can ever be shown, so no more than that many are kept. Called with s->mu held.
static void sc_keep_file(ScNode *parent, size_t limit, const char *name, uint64_t bytes, uint64_t dev, uint64_t ino) {
    if (parent->nfiles < limit) {
        sc_node(&parent->files, &parent->nfiles, &parent->file_cap, name, false, bytes, dev, ino);
        return;
    }
    size_t last = 0;
    for (size_t i = 1; i < parent->nfiles; i++)
        if (sc_outranks(atomic_load(&parent->files[last]->bytes), parent->files[last]->name, parent->files[i])) last = i;
    ScNode *n = parent->files[last];
    if (!sc_outranks(bytes, name, n)) return;
    char *copy = strdup(name);
    if (!copy) return;
    free(n->name);
    n->name = copy; n->dev = dev; n->ino = ino;
    atomic_store(&n->bytes, bytes);
}

static void sc_skip(ScScan *s, int err) {
    atomic_fetch_add_explicit(err == EACCES || err == EPERM ? &s->denied : &s->unreadable, 1, memory_order_relaxed);
}

typedef struct { const char *name; uint64_t bytes, ino, dev; bool folder, regular, linked, mount, dataless; } ScLeaf;

typedef struct {
    ScScan *s;
    ScJob job;
    const char *path;
    ScStack *own;
    uint64_t bytes, count;
    unsigned seen;
} ScReading;

static void sc_flush(ScReading *r) {
    if (r->bytes) {
        atomic_fetch_add_explicit(&r->s->total, r->bytes, memory_order_relaxed);
        if (r->job.row) atomic_fetch_add_explicit(&r->job.row->bytes, r->bytes, memory_order_relaxed);
        if (r->job.kid) atomic_fetch_add_explicit(&r->job.kid->bytes, r->bytes, memory_order_relaxed);
    }
    atomic_fetch_add_explicit(&r->s->count, r->count, memory_order_relaxed);
    r->bytes = r->count = 0;
}

// NULL is an entry that could not be read; errno says why.
static bool sc_visit(ScReading *r, const ScLeaf *leaf) {
    ScScan *s = r->s;
    int err = errno;
    if ((++r->seen & 255) == 0) {
        sc_flush(r);
        if (atomic_load(&s->cancel)) return false;
    }
    if (!leaf) { sc_skip(s, err); return true; }
    if (leaf->dev != s->dev || leaf->mount) return true;
    unsigned depth = r->job.depth;
    ScNode *row = r->job.row, *kid = r->job.kid;
    if (leaf->folder) {
        if (leaf->dataless) { atomic_fetch_add(&s->unreadable, 1); return true; }
        if (depth >= SC_DEEPEST) { atomic_fetch_add(&s->deep, 1); return true; }
        atomic_fetch_add_explicit(&s->total, leaf->bytes, memory_order_relaxed);
        atomic_fetch_add_explicit(&s->count, 1, memory_order_relaxed);
        if (depth == 0) {
            pthread_mutex_lock(&s->mu);
            row = sc_node(&s->top.kids, &s->top.nkids, &s->top.kid_cap, leaf->name, true, leaf->bytes, leaf->dev, leaf->ino);
            pthread_mutex_unlock(&s->mu);
            if (!row) { atomic_store(&s->failed, true); return false; }
        } else {
            atomic_fetch_add_explicit(&row->bytes, leaf->bytes, memory_order_relaxed);
            if (depth == 1) {
                pthread_mutex_lock(&s->mu);
                kid = sc_node(&row->kids, &row->nkids, &row->kid_cap, leaf->name, true, leaf->bytes, leaf->dev, leaf->ino);
                pthread_mutex_unlock(&s->mu);
                if (!kid) atomic_store(&s->failed, true);
            } else if (kid) atomic_fetch_add_explicit(&kid->bytes, leaf->bytes, memory_order_relaxed);
        }
        sc_stack_push(r->own, r->path, r->job.len, leaf->name, row, kid, depth + 1, s);
        return true;
    }
    // Only a file with a second link is remembered.
    uint64_t bytes = leaf->linked && sc_counted(s, leaf->ino) ? 0 : leaf->bytes;
    r->count++;
    r->bytes += bytes;
    if (depth < 2) {
        pthread_mutex_lock(&s->mu);
        sc_keep_file(depth ? row : &s->top, depth ? 12 : SC_ROWS, leaf->name, bytes, leaf->dev, leaf->regular ? leaf->ino : 0);
        pthread_mutex_unlock(&s->mu);
    }
    return true;
}

static bool sc_stat_leaf(int fd, const char *name, ScLeaf *leaf) {
    struct stat st;
#ifdef __APPLE__
    if (fstatat(fd, name, &st, AT_SYMLINK_NOFOLLOW | AT_REALDEV) != 0) return false;
#else
    if (fstatat(fd, name, &st, AT_SYMLINK_NOFOLLOW) != 0) return false;
#endif
    *leaf = (ScLeaf){ .name = name, .bytes = (uint64_t)st.st_blocks * 512, .ino = (uint64_t)st.st_ino, .dev = (uint64_t)st.st_dev,
                      .folder = S_ISDIR(st.st_mode), .regular = S_ISREG(st.st_mode) };
    leaf->linked = !leaf->folder && st.st_nlink > 1;
#ifdef __APPLE__
    leaf->mount = (st.st_flags & SF_FIRMLINK) != 0;
    leaf->dataless = (st.st_flags & SF_DATALESS) != 0;
#endif
    return true;
}

static bool sc_read_plain(ScReading *r, int fd) {
    int copy = openat(fd, ".", O_RDONLY | O_DIRECTORY | O_CLOEXEC);
    DIR *dir = copy < 0 ? NULL : fdopendir(copy);
    if (!dir) { if (copy >= 0) close(copy); return false; }
    for (;;) {
        errno = 0;
        struct dirent *e = readdir(dir);
        if (!e) break;
        if (!strcmp(e->d_name, ".") || !strcmp(e->d_name, "..")) continue;
        ScLeaf leaf;
        bool ok = sc_stat_leaf(fd, e->d_name, &leaf);
        if (!sc_visit(r, ok ? &leaf : NULL)) break;
    }
    int err = errno;
    closedir(dir);
    errno = err;
    return err == 0;
}

// The device number as the walk's readers report it, which on macOS differs from stat's across a volume group.
static void sc_walk_device(int fd, uint64_t *dev) {
#ifdef __APPLE__
    struct attrlist req = { .bitmapcount = ATTR_BIT_MAP_COUNT, .commonattr = ATTR_CMN_DEVID };
    struct { uint32_t size; dev_t device; } __attribute__((packed)) got;
    if (fgetattrlist(fd, &req, &got, sizeof got, FSOPT_RETURN_REALDEV) == 0) *dev = (uint64_t)got.device;
#else
    (void)fd; (void)dev;
#endif
}

#ifdef __APPLE__
#define SC_BULK 65536
// A whole batch of names and sizes per call. Adapted from Switchblade; see THIRD_PARTY_NOTICES.
static bool sc_decode(const uint8_t *p, const uint8_t *end, ScLeaf *leaf) {
#define SC_TAKE(field) do { if ((size_t)(end - p) < sizeof(field)) return false; memcpy(&(field), p, sizeof(field)); p += sizeof(field); } while (0)
    attribute_set_t attrs;
    SC_TAKE(attrs);
    uint32_t error = 0;
    if (attrs.commonattr & ATTR_CMN_ERROR) SC_TAKE(error);
    if (!(attrs.commonattr & ATTR_CMN_NAME)) return false;
    const uint8_t *base = p;
    attrreference_t ref;
    SC_TAKE(ref);
    if (ref.attr_dataoffset < (int)sizeof ref || (size_t)ref.attr_dataoffset > (size_t)(end - base)) return false;
    leaf->name = (const char *)(base + ref.attr_dataoffset);
    if (ref.attr_length < 2 || ref.attr_length > (size_t)((const char *)end - leaf->name) || leaf->name[ref.attr_length - 1]) return false;
    const attrgroup_t required = ATTR_CMN_DEVID | ATTR_CMN_OBJTYPE | ATTR_CMN_FLAGS | ATTR_CMN_FILEID;
    if (error || (attrs.commonattr & required) != required) return false;
    dev_t device; uint32_t type, flags, mounted = 0, links = 1; uint64_t inode; off_t bytes = 0;
    SC_TAKE(device); SC_TAKE(type); SC_TAKE(flags); SC_TAKE(inode);
    if (type == VDIR) {
        if (!(attrs.dirattr & ATTR_DIR_MOUNTSTATUS) || !(attrs.dirattr & ATTR_DIR_ALLOCSIZE)) return false;
        SC_TAKE(mounted); SC_TAKE(bytes);
    } else {
        const attrgroup_t needed = ATTR_FILE_LINKCOUNT | ATTR_FILE_ALLOCSIZE;
        if ((attrs.fileattr & needed) != needed) return false;
        SC_TAKE(links); SC_TAKE(bytes);
    }
#undef SC_TAKE
    leaf->bytes = bytes > 0 ? (uint64_t)bytes : 0;
    leaf->ino = inode; leaf->dev = (uint64_t)device;
    leaf->folder = type == VDIR; leaf->regular = type == VREG; leaf->linked = type != VDIR && links > 1;
    leaf->mount = mounted || (flags & SF_FIRMLINK);
    leaf->dataless = (flags & SF_DATALESS) != 0;
    return true;
}

static bool sc_read(ScReading *r, int fd, uint8_t *buf) {
    struct attrlist req = {
        .bitmapcount = ATTR_BIT_MAP_COUNT,
        .commonattr = ATTR_CMN_RETURNED_ATTRS | ATTR_CMN_ERROR | ATTR_CMN_NAME | ATTR_CMN_DEVID | ATTR_CMN_OBJTYPE | ATTR_CMN_FLAGS | ATTR_CMN_FILEID,
        .dirattr = ATTR_DIR_MOUNTSTATUS | ATTR_DIR_ALLOCSIZE,
        .fileattr = ATTR_FILE_LINKCOUNT | ATTR_FILE_ALLOCSIZE,
    };
    for (bool first = true;; first = false) {
        int n = getattrlistbulk(fd, &req, buf, SC_BULK, FSOPT_NOFOLLOW | FSOPT_RETURN_REALDEV);
        if (n < 0 && errno == EINTR) continue;
        // A volume may not know bulk attributes. Changing method after a batch would count twice.
        if (n < 0) return first && errno != EDEADLK && sc_read_plain(r, fd);
        if (!n) return true;
        const uint8_t *p = buf;
        for (int i = 0; i < n; i++) {
            uint32_t size;
            if ((size_t)(buf + SC_BULK - p) < sizeof size) return false;
            memcpy(&size, p, sizeof size);
            if (size < sizeof size || size > (size_t)(buf + SC_BULK - p)) return false;
            ScLeaf leaf = {0};
            bool ok = sc_decode(p + sizeof size, p + size, &leaf);
            p += size;
            // An incomplete record with a usable name gets one stat.
            if (!ok && leaf.name) ok = sc_stat_leaf(fd, leaf.name, &leaf);
            errno = 0;
            if (!sc_visit(r, ok ? &leaf : NULL)) return true;
        }
    }
}
#else
static bool sc_read(ScReading *r, int fd, uint8_t *buf) { (void)buf; return sc_read_plain(r, fd); }
#define SC_BULK 1
#endif

static void *sc_reader(void *arg) {
    ScScan *s = arg;
#ifdef __APPLE__
    // Below what the person is doing, and never a download of a file that is only in the cloud.
    pthread_set_qos_class_self_np(QOS_CLASS_UTILITY, 0);
    setiopolicy_np(IOPOL_TYPE_VFS_MATERIALIZE_DATALESS_FILES, IOPOL_SCOPE_THREAD, IOPOL_MATERIALIZE_DATALESS_FILES_OFF);
#endif
    uint8_t *buf = malloc(SC_BULK);
    ScStack own = {0};
    char path[PATH_MAX];
    while (buf && !atomic_load(&s->cancel) && !atomic_load(&s->failed)) {
        ScJob job;
        if (own.n) {
            job = own.jobs[--own.n];
            own.used = job.at;
            if (job.len >= sizeof path) { atomic_fetch_add(&s->deep, 1); continue; }
            memcpy(path, own.arena + job.at, job.len + 1);
        } else {
            pthread_mutex_lock(&s->mu);
            while (!s->queue.n && !atomic_load(&s->cancel) && !atomic_load(&s->failed)) {
                if (s->waiting + 1 == s->running) goto none;
                s->waiting++;
                atomic_fetch_add(&s->idle, 1);
                pthread_cond_wait(&s->work, &s->mu);
                atomic_fetch_sub(&s->idle, 1);
                s->waiting--;
            }
            if (!s->queue.n) goto none;
            job = s->queue.jobs[--s->queue.n];
            s->queue.used = job.at;
            bool fits = job.len < sizeof path;
            if (fits) memcpy(path, s->queue.arena + job.at, job.len + 1);
            pthread_mutex_unlock(&s->mu);
            if (!fits) { atomic_fetch_add(&s->deep, 1); continue; }
        }
        if (job.row && pthread_mutex_trylock(&s->mu) == 0) {
            snprintf(s->measuring, sizeof s->measuring, "%s", job.row->name);
            pthread_mutex_unlock(&s->mu);
        }
        int fd = job.depth ? sc_open_folder(s->root_fd, path) : sc_open_folder(s->root_fd, ".");
        if (fd < 0) { sc_skip(s, errno); continue; }
        ScReading r = { .s = s, .job = job, .path = path, .own = &own };
        if (!job.depth) r.job.len = 0;
        if (!sc_read(&r, fd, buf)) {
            sc_skip(s, errno);
            if (!job.depth) atomic_store(&s->failed, true);
        }
        sc_flush(&r);
        close(fd);
        if (atomic_load_explicit(&s->idle, memory_order_relaxed)) sc_share(s, &own);
        continue;
    none:
        pthread_mutex_unlock(&s->mu);
        break;
    }
    free(buf);
    free(own.jobs);
    free(own.arena);
    pthread_mutex_lock(&s->mu);
    if (--s->running == 0) { s->finished = true; pthread_cond_broadcast(&s->news); }
    pthread_cond_broadcast(&s->work);
    pthread_mutex_unlock(&s->mu);
    return NULL;
}

// ---- What a walk tells ----

typedef struct { char *out; size_t len, cap; bool full; } ScText;

static void sc_put(ScText *t, const char *s) {
    size_t n = strlen(s);
    if (t->full || t->len + n > t->cap) { t->full = true; return; }
    memcpy(t->out + t->len, s, n);
    t->len += n;
}

static void sc_put_number(ScText *t, uint64_t n) {
    char b[24];
    snprintf(b, sizeof b, "%llu", (unsigned long long)n);
    sc_put(t, b);
}

static void sc_put_field(ScText *t, const char *name) {
    for (const char *c = name; *c && !t->full; c++) {
        const char *esc = *c == '\\' ? "\\\\" : *c == '\t' ? "\\t" : *c == '\r' ? "\\r" : *c == '\n' ? "\\n" : NULL;
        if (esc) sc_put(t, esc);
        else if (t->len < t->cap) t->out[t->len++] = *c;
        else t->full = true;
    }
}

typedef struct { ScNode *n; uint64_t bytes; } ScRanked;

static int sc_larger(const void *a, const void *b) {
    const ScRanked *x = a, *y = b;
    if (x->bytes != y->bytes) return x->bytes > y->bytes ? -1 : 1;
    return strcmp(x->n->name, y->n->name);
}

static size_t sc_rank(ScNode *parent, ScRanked **out, size_t limit) {
    size_t n = parent->nkids + parent->nfiles;
    ScRanked *all = malloc((n + 1) * sizeof *all);
    if (!all) return 0;
    for (size_t i = 0; i < n; i++) {
        ScNode *e = i < parent->nkids ? parent->kids[i] : parent->files[i - parent->nkids];
        all[i] = (ScRanked){ e, atomic_load(&e->bytes) };
    }
    qsort(all, n, sizeof *all, sc_larger);
    *out = all;
    return n < limit ? n : limit;
}

// A name that is not UTF-8 is not shown: it could not be asked for again.
static bool sc_showable(const char *name) { return sc_utf8((const unsigned char *)name); }

// Called with s->mu held. Its lines are the ones Switchblade's screen reads, with the birth time added.
static void sc_snapshot(ScScan *s, const char *status, bool done, ScText *t) {
    uint64_t denied = atomic_load(&s->denied), unreadable = atomic_load(&s->unreadable), deep = atomic_load(&s->deep);
    sc_put_number(t, s->ticket); sc_put(t, "\t"); sc_put(t, status); sc_put(t, "\t");
    sc_put_number(t, atomic_load(&s->total)); sc_put(t, "\t");
    sc_put_number(t, atomic_load(&s->count)); sc_put(t, "\t");
    sc_put_number(t, denied + unreadable + deep); sc_put(t, "\t");
    sc_put_number(t, s->free_bytes); sc_put(t, "\t");
    if (done) sc_put_number(t, s->top.nkids + s->top.nfiles);
    else sc_put_field(t, sc_showable(s->measuring) ? s->measuring : "");
    sc_put(t, "\t"); sc_put_number(t, denied); sc_put(t, ":"); sc_put_number(t, unreadable); sc_put(t, ":"); sc_put_number(t, deep);
    sc_put(t, "\n");
    ScRanked *rows = NULL;
    size_t n = sc_rank(&s->top, &rows, done ? SC_ROWS : SC_LIVE_ROWS);
    size_t home = strlen(s->home);
    const char *local = !strncmp(s->root, "/System/Volumes/Data/", 21) ? s->root + 20 : s->root;
    for (size_t i = 0; i < n; i++) {
        ScNode *e = rows[i].n;
        if (!sc_showable(e->name)) continue;
        size_t mark = t->len;
        sc_put(t, "row\t"); sc_put_number(t, rows[i].bytes); sc_put(t, e->folder ? "\t1\t" : "\t0\t"); sc_put_field(t, e->name);
        char full[PATH_MAX];
        ScStat st;
        // The identity goes with a row only if it may be marked.
        if (done && e->ino && snprintf(full, sizeof full, "%s/%s", local, e->name) < (int)sizeof full &&
            !strncmp(full, s->home, home) && full[home] == '/' && sc_plain_path(full) && sc_storage_rule(full + home + 1) &&
            sc_stat_at(AT_FDCWD, full, &st) && st.ino == e->ino && st.uid == getuid() && !sc_holds_mount(full)) {
            sc_put(t, "\t"); sc_put_number(t, st.dev); sc_put(t, "\t"); sc_put_number(t, st.ino); sc_put(t, "\t"); sc_put_number(t, st.born);
        }
        sc_put(t, "\n");
        if (t->full) { t->len = mark; break; }
    }
    for (size_t i = 0; i < n && i < 48 && !t->full; i++) {
        ScRanked *kids = NULL;
        size_t m = sc_rank(rows[i].n, &kids, 12);
        for (size_t j = 0; j < m; j++) {
            if (!sc_showable(kids[j].n->name)) continue;
            size_t mark = t->len;
            sc_put_number(t, i); sc_put(t, "\t"); sc_put_number(t, kids[j].bytes);
            sc_put(t, kids[j].n->folder ? "\t1\t" : "\t0\t"); sc_put_field(t, kids[j].n->name); sc_put(t, "\n");
            if (t->full) { t->len = mark; break; }
        }
        free(kids);
    }
    free(rows);
}

static pthread_mutex_t sc_scans_mu = PTHREAD_MUTEX_INITIALIZER;
static ScScan *sc_scans[16];
static uint64_t sc_cancelled; // tickets up to here are no longer wanted

// A walk is named by its ticket, so a late cancel of one that is gone does nothing.
static ScScan *sc_hold(uint64_t ticket) {
    ScScan *s = NULL;
    pthread_mutex_lock(&sc_scans_mu);
    for (size_t i = 0; i < 16; i++) if (sc_scans[i] && sc_scans[i]->ticket == ticket) { s = sc_scans[i]; s->refs++; }
    pthread_mutex_unlock(&sc_scans_mu);
    return s;
}

static void sc_node_free(ScNode *n) {
    for (size_t i = 0; i < n->nkids; i++) { sc_node_free(n->kids[i]); free(n->kids[i]); }
    for (size_t i = 0; i < n->nfiles; i++) { sc_node_free(n->files[i]); free(n->files[i]); }
    free(n->kids);
    free(n->files);
    free(n->name);
}

static void sc_drop(ScScan *s) {
    pthread_mutex_lock(&sc_scans_mu);
    bool last = --s->refs == 0;
    pthread_mutex_unlock(&sc_scans_mu);
    if (!last) return;
    for (unsigned i = 0; i < s->readers; i++) pthread_join(s->threads[i], NULL);
    for (size_t i = 0; i < SC_LINK_SHARDS; i++) { free(s->links[i].keys); pthread_mutex_destroy(&s->links[i].lock); }
    sc_node_free(&s->top);
    free(s->queue.jobs);
    free(s->queue.arena);
    if (s->root_fd >= 0) close(s->root_fd);
    free(s->root);
    free(s->home);
    pthread_mutex_destroy(&s->mu);
    pthread_cond_destroy(&s->work);
    pthread_cond_destroy(&s->news);
    free(s);
}

// Returns at once. 0 if it cannot start or is already cancelled.
int32_t sc_storage_start(const uint8_t *path, size_t path_len, const uint8_t *home, size_t home_len, uint64_t ticket, uint32_t readers) {
    char p[PATH_MAX], h[PATH_MAX];
    if (!sc_copy(path, path_len, p, sizeof p) || !sc_copy(home, home_len, h, sizeof h) || p[0] != '/') return 0;
    ScScan *s = calloc(1, sizeof *s);
    if (!s || !(s->root = strdup(p)) || !(s->home = strdup(h))) { if (s) { free(s->root); free(s); } return 0; }
    s->ticket = ticket;
    s->refs = 1;
    pthread_mutex_init(&s->mu, NULL);
    pthread_cond_init(&s->work, NULL);
    pthread_cond_init(&s->news, NULL);
    for (size_t i = 0; i < SC_LINK_SHARDS; i++) pthread_mutex_init(&s->links[i].lock, NULL);
    s->root_fd = sc_open_folder(AT_FDCWD, p);
    ScStat st;
    if (s->root_fd >= 0 && sc_stat_at(s->root_fd, ".", &st)) {
        s->dev = st.dev;
        sc_walk_device(s->root_fd, &s->dev);
        struct statvfs v;
        if (fstatvfs(s->root_fd, &v) == 0) s->free_bytes = (uint64_t)v.f_bavail * v.f_frsize;
        sc_stack_push(&s->queue, NULL, 0, ".", NULL, NULL, 0, s);
        readers = readers < 1 ? 1 : readers > SC_MAX_READERS ? SC_MAX_READERS : readers;
        pthread_mutex_lock(&s->mu);
        for (unsigned i = 0; i < readers; i++) {
            if (pthread_create(&s->threads[s->readers], NULL, sc_reader, s) != 0) break;
            s->readers++;
            s->running++;
        }
        pthread_mutex_unlock(&s->mu);
        if (!s->readers) atomic_store(&s->failed, true);
    } else {
        sc_skip(s, errno);
        atomic_store(&s->failed, true);
    }
    if (!s->readers) s->finished = true;
    pthread_mutex_lock(&sc_scans_mu);
    size_t slot = 0;
    while (slot < 16 && sc_scans[slot]) slot++;
    bool kept = slot < 16 && ticket > sc_cancelled;
    if (kept) sc_scans[slot] = s;
    pthread_mutex_unlock(&sc_scans_mu);
    if (!kept) {
        atomic_store(&s->cancel, true);
        pthread_mutex_lock(&s->mu);
        pthread_cond_broadcast(&s->work);
        pthread_mutex_unlock(&s->mu);
        sc_drop(s);
    }
    return kept;
}

// Waits for news and writes it. 0: nothing yet. -1: there will be no more.
int64_t sc_storage_wait(uint64_t ticket, uint32_t ms, uint8_t *out, size_t cap) {
    ScScan *s = sc_hold(ticket);
    if (!s) return -1;
    struct timespec until;
    clock_gettime(CLOCK_REALTIME, &until);
    until.tv_nsec += (long)(ms % 1000) * 1000000;
    until.tv_sec += ms / 1000 + until.tv_nsec / 1000000000;
    until.tv_nsec %= 1000000000;
    pthread_mutex_lock(&s->mu);
    while (!s->finished && !atomic_load(&s->cancel))
        if (pthread_cond_timedwait(&s->news, &s->mu, &until) != 0) break;
    int64_t n = 0;
    ScText t = { .out = (char *)out, .cap = cap };
    if (atomic_load(&s->cancel) || s->delivered) n = -1;
    else if (s->finished) {
        sc_snapshot(s, atomic_load(&s->failed) ? "error" : "done", true, &t);
        s->delivered = true;
        n = (int64_t)t.len;
    } else if (atomic_load(&s->count) != s->sent_count) {
        s->sent_count = atomic_load(&s->count);
        sc_snapshot(s, "scan", false, &t);
        n = (int64_t)t.len;
    }
    pthread_mutex_unlock(&s->mu);
    sc_drop(s);
    return n;
}

static void sc_stop(ScScan *s) {
    atomic_store(&s->cancel, true);
    pthread_mutex_lock(&s->mu);
    pthread_cond_broadcast(&s->work);
    pthread_cond_broadcast(&s->news);
    pthread_mutex_unlock(&s->mu);
}

// Ends every walk up to this ticket, also one not yet started. Never waits for a reader: safe on the main thread.
void sc_storage_cancel(uint64_t ticket) {
    ScScan *held[16];
    size_t n = 0;
    pthread_mutex_lock(&sc_scans_mu);
    if (ticket > sc_cancelled) sc_cancelled = ticket;
    for (size_t i = 0; i < 16; i++) if (sc_scans[i] && sc_scans[i]->ticket <= ticket) { sc_scans[i]->refs++; held[n++] = sc_scans[i]; }
    pthread_mutex_unlock(&sc_scans_mu);
    for (size_t i = 0; i < n; i++) { sc_stop(held[i]); sc_drop(held[i]); }
}

// Waits for the readers, so it belongs in the walk's lane.
void sc_storage_free(uint64_t ticket) {
    ScScan *s = sc_hold(ticket);
    if (!s) return;
    sc_stop(s);
    pthread_mutex_lock(&sc_scans_mu);
    for (size_t i = 0; i < 16; i++) if (sc_scans[i] == s) { sc_scans[i] = NULL; s->refs--; }
    pthread_mutex_unlock(&sc_scans_mu);
    sc_drop(s);
}

// ---- Uninstall ----

// Whether the path is what it says: no link anywhere in it, and spelled as on the disk.
int32_t sc_uninstall_canonical(const uint8_t *path, size_t path_len) {
    char p[PATH_MAX];
    if (!sc_copy(path, path_len, p, sizeof p) || !sc_plain_path(p)) return 0;
    int at = sc_open_folder(AT_FDCWD, "/");
    char *save = NULL, *part = strtok_r(p + 1, "/", &save);
    while (at >= 0 && part) {
        char *next = strtok_r(NULL, "/", &save);
        ScStat st;
        int in = -1;
        if (sc_stat_at(at, part, &st) && st.kind != SC_LINK && sc_listed(at, part))
            in = next ? sc_open_folder(at, part) : openat(at, ".", O_RDONLY | O_CLOEXEC);
        close(at);
        at = in;
        part = next;
    }
    if (at < 0) return 0;
    close(at);
    return 1;
}

int32_t sc_uninstall_matches(const uint8_t *folder, size_t folder_len, const uint8_t *name, size_t name_len, const uint8_t *ident, size_t ident_len) {
    char f[64], n[512], i[256];
    if (!sc_copy(folder, folder_len, f, sizeof f) || !sc_copy(name, name_len, n, sizeof n) || !sc_copy(ident, ident_len, i, sizeof i)) return 0;
    return sc_matches_app(f, n, i);
}

uint64_t sc_uninstall_link(const uint8_t *path, size_t path_len, uint8_t *out, size_t cap) {
    char p[PATH_MAX];
    if (!sc_copy(path, path_len, p, sizeof p)) return 0;
    ssize_t n = readlink(p, (char *)out, cap);
    return n > 0 && (size_t)n < cap ? (uint64_t)n : 0;
}

// Whether both paths lead to one item, links followed.
int32_t sc_uninstall_same(const uint8_t *a, size_t a_len, const uint8_t *b, size_t b_len) {
    char x[PATH_MAX], y[PATH_MAX];
    struct stat p, q;
    return sc_copy(a, a_len, x, sizeof x) && sc_copy(b, b_len, y, sizeof y) && stat(x, &p) == 0 && stat(y, &q) == 0 &&
        p.st_dev == q.st_dev && p.st_ino == q.st_ino;
}

int32_t sc_uninstall_writable(const uint8_t *path, size_t path_len) {
    char p[PATH_MAX];
    if (!sc_copy(path, path_len, p, sizeof p)) return 0;
    if (access(p, W_OK) != 0) return 0;
    char *slash = strrchr(p, '/');
    if (!slash || slash == p) return 0;
    *slash = 0;
    return access(p, W_OK) == 0;
}

uint64_t sc_uninstall_plist(const uint8_t *path, size_t path_len, uint8_t *out, size_t cap) {
    char p[PATH_MAX];
    ScStat st;
    if (!sc_copy(path, path_len, p, sizeof p) || !sc_stat_at(AT_FDCWD, p, &st) || st.kind != SC_FILE) return 0;
    size_t n = sc_platform_plist(p, (char *)out, cap);
    return n <= cap ? n : 0;
}

// Runs Homebrew with a fixed environment and no shell. Its exit status, -1 if it did not start, -2 if it was too slow.
int64_t sc_uninstall_brew(const uint8_t *brew, size_t brew_len, const uint8_t *cask, size_t cask_len, int32_t zap, const uint8_t *home, size_t home_len, const uint8_t *user, size_t user_len, uint32_t seconds) {
    char b[PATH_MAX], c[300], h[PATH_MAX], u[256], env_home[PATH_MAX + 8], env_user[264];
    if (!sc_copy(brew, brew_len, b, sizeof b) || !sc_copy(cask, cask_len, c, sizeof c) || !sc_copy(home, home_len, h, sizeof h) ||
        !sc_copy(user, user_len, u, sizeof u) || b[0] != '/' || !c[0] || c[0] == '-') return -1;
    snprintf(env_home, sizeof env_home, "HOME=%s", h);
    snprintf(env_user, sizeof env_user, "USER=%s", u);
    char *argv[6] = { b, "uninstall", "--cask", zap ? "--zap" : c, zap ? c : NULL, NULL };
    char *envp[] = { env_home, env_user, "PATH=/usr/bin:/bin:/usr/sbin:/sbin", "HOMEBREW_NO_AUTO_UPDATE=1",
                     "HOMEBREW_NO_AUTOREMOVE=1", "HOMEBREW_NO_ANALYTICS=1", "NONINTERACTIVE=1", NULL };
    posix_spawn_file_actions_t files;
    posix_spawn_file_actions_init(&files);
    for (int fd = 0; fd < 3; fd++) posix_spawn_file_actions_addopen(&files, fd, "/dev/null", fd ? O_WRONLY : O_RDONLY, 0);
    posix_spawn_file_actions_addchdir_np(&files, "/");
    pid_t pid;
    int failed = posix_spawn(&pid, b, &files, NULL, argv, envp);
    posix_spawn_file_actions_destroy(&files);
    if (failed) return -1;
    for (uint64_t tick = 0;; tick++) {
        int status;
        pid_t got = waitpid(pid, &status, WNOHANG);
        if (got == pid) return WIFEXITED(status) ? WEXITSTATUS(status) : 128;
        if (got < 0 && errno != EINTR) return -1;
        if (tick >= (uint64_t)seconds * 20) { kill(pid, SIGTERM); waitpid(pid, &status, 0); return -2; }
        nanosleep(&(struct timespec){ 0, 50000000 }, NULL);
    }
}

#ifdef __OBJC__
#import <AppKit/AppKit.h>

static size_t sc_give(NSString *s, char *out, size_t cap) {
    NSData *d = [s dataUsingEncoding:NSUTF8StringEncoding];
    if (!d || d.length > cap) return 0;
    memcpy(out, d.bytes, d.length);
    return d.length;
}

bool sc_platform_trash(const char *path, bool *denied) {
    @autoreleasepool {
        NSString *p = [NSFileManager.defaultManager stringWithFileSystemRepresentation:path length:strlen(path)];
        NSError *error = nil;
        if ([NSFileManager.defaultManager trashItemAtURL:[NSURL fileURLWithPath:p] resultingItemURL:nil error:&error]) return true;
        for (NSError *e = error; e; e = e.userInfo[NSUnderlyingErrorKey])
            if (([e.domain isEqual:NSCocoaErrorDomain] && e.code == NSFileWriteNoPermissionError) ||
                ([e.domain isEqual:NSPOSIXErrorDomain] && (e.code == EACCES || e.code == EPERM))) *denied = true;
        return false;
    }
}

// Only the keys that are read, so that a date or a blob elsewhere in the list cannot make it unreadable.
size_t sc_platform_plist(const char *path, char *out, size_t cap) {
    @autoreleasepool {
        struct stat st;
        if (lstat(path, &st) != 0 || !S_ISREG(st.st_mode) || st.st_size > 2 * 1024 * 1024) return 0;
        NSDictionary *all = [NSDictionary dictionaryWithContentsOfFile:[NSString stringWithUTF8String:path]];
        if (!all) return 0;
        NSMutableDictionary *few = [NSMutableDictionary new];
        for (NSString *key in @[@"CFBundleIdentifier", @"Label", @"Program", @"ProgramArguments", @"RunAtLoad", @"MCMMetadataIdentifier"]) {
            id value = all[key];
            if (value && [NSJSONSerialization isValidJSONObject:@[value]]) few[key] = value;
        }
        NSData *json = [NSJSONSerialization dataWithJSONObject:few options:NSJSONWritingWithoutEscapingSlashes error:nil];
        if (!json || json.length > cap) return 0;
        memcpy(out, json.bytes, json.length);
        return json.length;
    }
}

// "pid\tpath" for each app now running under the identifier.
uint64_t sc_uninstall_running(const uint8_t *ident, size_t ident_len, uint8_t *out, size_t cap) {
    @autoreleasepool {
        NSString *bundle = [[NSString alloc] initWithBytes:ident length:ident_len encoding:NSUTF8StringEncoding];
        NSMutableString *all = [NSMutableString new];
        for (NSRunningApplication *a in [NSRunningApplication runningApplicationsWithBundleIdentifier:bundle ?: @""])
            if (!a.terminated) [all appendFormat:@"%d\t%@\n", a.processIdentifier, a.bundleURL.path ?: @""];
        return sc_give(all, (char *)out, cap);
    }
}

// Asks, as the Quit menu does, so the app can offer to save. Never forces. 0: it has quit.
int32_t sc_uninstall_quit(int32_t pid, uint32_t seconds) {
    @autoreleasepool {
        NSRunningApplication *a = [NSRunningApplication runningApplicationWithProcessIdentifier:pid];
        if (!a || a.terminated) return 0;
        if (![a terminate]) return 1;
        for (uint32_t i = 0; i < seconds * 10; i++) {
            if (a.terminated || kill(pid, 0) != 0) return 0;
            [NSThread sleepForTimeInterval:0.1];
        }
        return 2;
    }
}

// Every app Launch Services knows under the identifier, one path per line.
uint64_t sc_uninstall_registered(const uint8_t *ident, size_t ident_len, uint8_t *out, size_t cap) {
    @autoreleasepool {
        NSString *bundle = [[NSString alloc] initWithBytes:ident length:ident_len encoding:NSUTF8StringEncoding];
        NSMutableString *all = [NSMutableString new];
        for (NSURL *url in [NSWorkspace.sharedWorkspace URLsForApplicationsWithBundleIdentifier:bundle ?: @""])
            if ([NSFileManager.defaultManager fileExistsAtPath:url.path]) [all appendFormat:@"%@\n", url.path];
        return sc_give(all, (char *)out, cap);
    }
}
#endif
