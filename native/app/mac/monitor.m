#import <CoreFoundation/CoreFoundation.h>
#include <IOKit/ps/IOPSKeys.h>
#include <IOKit/ps/IOPowerSources.h>
#include <libproc.h>
#include <mach/mach.h>
#include <mach/mach_time.h>
#include <net/if.h>
#include <net/route.h>
#include <signal.h>
#include <string.h>
#include <sys/mount.h>
#include <sys/proc_info.h>
#include <sys/sysctl.h>
#include <time.h>
#include <unistd.h>

// Called from one lane only. The layouts are read by native/pkg/monitor.
enum { LAYOUT = 1, HEAD = 18, CORES = 128, IFACES = 64, CORE_BYTES = 16, IFACE_BYTES = 32 };
enum { SLOW_EVERY_NS = 5000000000, PIDS = 8192, FDS = 4096, NAME_MOST = 127, PATH_MOST = 255, RECORD = 40 };
_Static_assert(CPU_STATE_MAX * sizeof(unsigned) == CORE_BYTES && CPU_STATE_USER == 0 && CPU_STATE_SYSTEM == 1 && CPU_STATE_IDLE == 2, "tick order");

static uint64_t now_ns(void) { return clock_gettime_nsec_np(CLOCK_MONOTONIC); }

static uint64_t cores(uint8_t *out, host_t host) {
    natural_t count = 0;
    processor_info_array_t info = NULL;
    mach_msg_type_number_t words = 0;
    if (host_processor_info(host, PROCESSOR_CPU_LOAD_INFO, &count, &info, &words) != KERN_SUCCESS) return 0;
    uint64_t kept = count < CORES ? count : CORES;
    memcpy(out, info, kept * CORE_BYTES);
    vm_deallocate(mach_task_self(), (vm_address_t)info, words * sizeof(integer_t));
    return kept;
}

// NET_RT_IFLIST2 counts in 64 bits. The if_data of getifaddrs counts in 32 and wraps at 4 GB.
static uint64_t interfaces(uint8_t *out) {
    static _Alignas(struct if_msghdr2) char raw[1 << 16];
    int mib[] = { CTL_NET, PF_ROUTE, 0, 0, NET_RT_IFLIST2, 0 };
    size_t length = sizeof raw;
    if (sysctl(mib, 6, raw, &length, NULL, 0) != 0) return 0;
    uint64_t count = 0;
    for (size_t at = 0; at + sizeof(struct if_msghdr) <= length && count < IFACES;) {
        const struct if_msghdr *head = (const void *)(raw + at);
        if (head->ifm_msglen == 0) break;
        if (head->ifm_type == RTM_IFINFO2 && at + sizeof(struct if_msghdr2) <= length) {
            const struct if_msghdr2 *face = (const void *)(raw + at);
            char name[IF_NAMESIZE] = { 0 };
            if ((face->ifm_flags & IFF_UP) && !(face->ifm_flags & IFF_LOOPBACK) && if_indextoname(face->ifm_index, name)) {
                uint8_t *into = out + count++ * IFACE_BYTES;
                uint64_t bytes[] = { face->ifm_data.ifi_ibytes, face->ifm_data.ifi_obytes };
                memcpy(into, name, 16);
                memcpy(into + 16, bytes, sizeof bytes);
            }
        }
        at += head->ifm_msglen;
    }
    return count;
}

static uint64_t capacity(CFURLRef volume, CFStringRef key) {
    CFNumberRef number = NULL;
    int64_t value = 0;
    if (CFURLCopyResourcePropertyForKey(volume, key, &number, NULL) && number) {
        CFNumberGetValue(number, kCFNumberSInt64Type, &value);
        CFRelease(number);
    }
    return value > 0 ? (uint64_t)value : 0;
}

// The free space that Finder shows, which counts what macOS can purge.
static void disk(uint64_t *free_bytes, uint64_t *total_bytes) {
    static CFURLRef root;
    if (!root) root = CFURLCreateWithFileSystemPath(NULL, CFSTR("/"), kCFURLPOSIXPathStyle, true);
    CFURLClearResourcePropertyCache(root);
    *free_bytes = capacity(root, kCFURLVolumeAvailableCapacityForImportantUsageKey);
    *total_bytes = capacity(root, kCFURLVolumeTotalCapacityKey);
    struct statfs volume;
    if ((*free_bytes && *total_bytes) || statfs("/", &volume) != 0) return;
    if (!*free_bytes) *free_bytes = (uint64_t)volume.f_bavail * volume.f_bsize;
    if (!*total_bytes) *total_bytes = (uint64_t)volume.f_blocks * volume.f_bsize;
}

static int number_of(CFDictionaryRef from, CFStringRef key, int otherwise) {
    CFTypeRef value = CFDictionaryGetValue(from, key);
    int out = otherwise;
    if (value && CFGetTypeID(value) == CFNumberGetTypeID() && CFNumberGetValue(value, kCFNumberIntType, &out)) return out;
    return otherwise;
}

static bool says(CFDictionaryRef from, CFStringRef key, CFStringRef text) {
    CFTypeRef value = CFDictionaryGetValue(from, key);
    return value && CFEqual(value, text);
}

static bool is_true(CFDictionaryRef from, CFStringRef key) { return CFDictionaryGetValue(from, key) == kCFBooleanTrue; }

// Words 11 to 15 of the head: flags, capacity, its maximum, minutes to full and to empty.
static void battery(uint64_t *words) {
    memset(words, 0, 5 * sizeof *words);
    words[3] = words[4] = (uint64_t)-1;
    CFTypeRef blob = IOPSCopyPowerSourcesInfo();
    if (!blob) return;
    CFArrayRef list = IOPSCopyPowerSourcesList(blob);
    for (CFIndex i = 0; list && i < CFArrayGetCount(list); i++) {
        CFDictionaryRef source = IOPSGetPowerSourceDescription(blob, CFArrayGetValueAtIndex(list, i));
        if (!source || !says(source, CFSTR(kIOPSTypeKey), CFSTR(kIOPSInternalBatteryType)) || !is_true(source, CFSTR(kIOPSIsPresentKey))) continue;
        bool charging = is_true(source, CFSTR(kIOPSIsChargingKey));
        bool on_ac = says(source, CFSTR(kIOPSPowerSourceStateKey), CFSTR(kIOPSACPowerValue));
        words[0] = 1 | (charging ? 2 : 0) | (is_true(source, CFSTR(kIOPSIsChargedKey)) ? 4 : 0) | (on_ac ? 8 : 0);
        words[1] = (uint64_t)number_of(source, CFSTR(kIOPSCurrentCapacityKey), 0);
        words[2] = (uint64_t)number_of(source, CFSTR(kIOPSMaxCapacityKey), 100);
        words[3] = (uint64_t)(int64_t)number_of(source, CFSTR(kIOPSTimeToFullChargeKey), -1);
        int to_empty = number_of(source, CFSTR(kIOPSTimeToEmptyKey), -1);
        if (to_empty < 0 && !on_ac) {
            CFTimeInterval left = IOPSGetTimeRemainingEstimate();
            if (left > 0) to_empty = (int)(left / 60);
        }
        words[4] = (uint64_t)(int64_t)to_empty;
        break;
    }
    if (list) CFRelease(list);
    CFRelease(blob);
}

uint64_t sc_monitor_system(uint8_t *out, size_t room) {
    static host_t host;
    static uint64_t memory, page, slow_at, slow[7];
    if (room < HEAD * 8 + CORES * CORE_BYTES + IFACES * IFACE_BYTES) return 0;
    if (!host) {
        host = mach_host_self();
        size_t length = sizeof memory;
        sysctlbyname("hw.memsize", &memory, &length, NULL, 0);
        vm_size_t size = 0;
        host_page_size(host, &size);
        page = size;
    }
    uint64_t head[HEAD] = { LAYOUT, now_ns(), page };
    vm_statistics64_data_t pages;
    mach_msg_type_number_t length = HOST_VM_INFO64_COUNT;
    if (host_statistics64(host, HOST_VM_INFO64, (host_info64_t)&pages, &length) != KERN_SUCCESS) return 0;
    head[3] = pages.internal_page_count;
    head[4] = pages.purgeable_count;
    head[5] = pages.wire_count;
    head[6] = pages.compressor_page_count;
    head[7] = memory;
    int level = 1;
    size_t level_length = sizeof level;
    if (sysctlbyname("kern.memorystatus_vm_pressure_level", &level, &level_length, NULL, 0) != 0) level = 1;
    head[8] = (uint64_t)level;
    // Free space and the battery change slowly and cost a call into the system each.
    if (!slow_at || head[1] - slow_at >= SLOW_EVERY_NS) {
        slow_at = head[1];
        disk(&slow[0], &slow[1]);
        battery(&slow[2]);
    }
    head[9] = slow[0];
    head[10] = slow[1];
    memcpy(&head[11], &slow[2], 5 * sizeof *head);
    head[16] = cores(out + sizeof head, host);
    uint8_t *faces = out + sizeof head + head[16] * CORE_BYTES;
    head[17] = interfaces(faces);
    memcpy(out, head, sizeof head);
    return (uint64_t)(faces - out) + head[17] * IFACE_BYTES;
}

static uint32_t listening_port(pid_t pid) {
    static struct proc_fdinfo files[FDS];
    int filled = proc_pidinfo(pid, PROC_PIDLISTFDS, 0, files, sizeof files);
    for (int i = 0; i < filled / (int)sizeof *files; i++) {
        struct socket_fdinfo info;
        if (files[i].proc_fdtype != PROX_FDTYPE_SOCKET) continue;
        if (proc_pidfdinfo(pid, files[i].proc_fd, PROC_PIDFDSOCKETINFO, &info, sizeof info) != sizeof info) continue;
        if (info.psi.soi_kind != SOCKINFO_TCP || info.psi.soi_proto.pri_tcp.tcpsi_state != TSI_S_LISTEN) continue;
        uint16_t port = ntohs((uint16_t)info.psi.soi_proto.pri_tcp.tcpsi_ini.insi_lport);
        if (port) return port;
    }
    return 0;
}

// The information of a process of this user, and nothing for anyone else's.
static bool own(pid_t pid, struct proc_taskallinfo *info) {
    return proc_pidinfo(pid, PROC_PIDTASKALLINFO, 0, info, sizeof *info) == sizeof *info && info->pbsd.pbi_uid == getuid();
}

static uint64_t started(const struct proc_taskallinfo *info) { return info->pbsd.pbi_start_tvsec * 1000000 + info->pbsd.pbi_start_tvusec; }

uint64_t sc_monitor_processes(uint8_t *out, size_t room) {
    static pid_t pids[PIDS];
    static char path[PROC_PIDPATHINFO_MAXSIZE];
    static mach_timebase_info_data_t base;
    if (room < 32) return 0;
    if (!base.denom) mach_timebase_info(&base);
    int count = proc_listallpids(pids, sizeof pids);
    if (count <= 0) return 0;
    uint64_t head[4] = { LAYOUT, now_ns(), (uint64_t)getpid(), 0 };
    size_t at = sizeof head;
    for (int i = 0; i < count && i < PIDS; i++) {
        struct proc_taskallinfo info;
        if (pids[i] <= 1 || pids[i] == getpid() || !own(pids[i], &info)) continue;
        if (proc_pidpath(pids[i], path, sizeof path) <= 0) path[0] = 0;
        const char *slash = strrchr(path, '/');
        const char *name = slash && slash[1] ? slash + 1 : info.pbsd.pbi_name[0] ? info.pbsd.pbi_name : info.pbsd.pbi_comm;
        const char *command = path[0] ? path : name;
        uint32_t name_length = (uint32_t)strnlen(name, NAME_MOST), command_length = (uint32_t)strnlen(command, PATH_MOST);
        if (!name_length || at + RECORD + name_length + command_length > room) continue;
        uint32_t ids[] = { (uint32_t)pids[i], listening_port(pids[i]) };
        uint64_t units = info.ptinfo.pti_total_user + info.ptinfo.pti_total_system;
        uint64_t figures[] = { units / base.denom * base.numer + units % base.denom * base.numer / base.denom, info.ptinfo.pti_resident_size, started(&info) };
        uint32_t lengths[] = { name_length, command_length };
        memcpy(out + at, ids, sizeof ids);
        memcpy(out + at + 8, figures, sizeof figures);
        memcpy(out + at + 32, lengths, sizeof lengths);
        memcpy(out + at + RECORD, name, name_length);
        memcpy(out + at + RECORD + name_length, command, command_length);
        at += RECORD + name_length + command_length;
        head[3]++;
    }
    memcpy(out, head, sizeof head);
    return at;
}

// The list can be old: the PID must still be the same process, of this user.
int32_t sc_monitor_kill(uint64_t pid, uint64_t since, int32_t force) {
    struct proc_taskallinfo info;
    if (pid <= 1 || pid > INT32_MAX || (pid_t)pid == getpid() || !own((pid_t)pid, &info) || started(&info) != since) return 0;
    return kill((pid_t)pid, force ? SIGKILL : SIGTERM) == 0;
}
