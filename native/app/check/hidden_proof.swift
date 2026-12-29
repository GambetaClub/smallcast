import AppKit
import notify

struct Window: Codable {
    let pid: Int32, id: Int, frame: CGRect, alpha: Double?
}
struct Sample: Codable {
    let at: Double, front: Int32, displays: [CGRect], windows: [Window]
}

func violations(_ sample: Sample, _ apps: Set<Int32>) -> [(pid: Int32, what: String)] {
    let mine = sample.windows.filter { apps.contains($0.pid) }
    // An empty frame has no pixels to show, yet CGRect.intersects can count it.
    let shown = mine.filter { w in !w.frame.isEmpty && sample.displays.contains { $0.intersects(w.frame) } }
    let unjudged = sample.displays.isEmpty ? mine : []
    return shown.map { ($0.pid, "window \($0.id) of pid \($0.pid) is on a display at \($0.frame)") }
        + unjudged.map { ($0.pid, "window \($0.id) of pid \($0.pid) was open while no display was active, so the run proves nothing") }
        + (apps.contains(sample.front) ? [(sample.front, "pid \(sample.front) is frontmost")] : [])
}

let clock = { ProcessInfo.processInfo.systemUptime }

func parent(_ pid: Int32) -> Int32 {
    var info = kinfo_proc()
    var size = MemoryLayout<kinfo_proc>.stride
    var query = [CTL_KERN, KERN_PROC, KERN_PROC_PID, pid]
    return sysctl(&query, 4, &info, &size, nil, 0) == 0 && size > 0 ? info.kp_eproc.e_ppid : 0
}

func displays() -> [CGRect] {
    var ids = [CGDirectDisplayID](repeating: 0, count: 16)
    var count: UInt32 = 0
    CGGetActiveDisplayList(16, &ids, &count)
    return ids.prefix(Int(count)).map(CGDisplayBounds)
}

func onscreen() -> [Window] {
    let list = CGWindowListCopyWindowInfo([.optionOnScreenOnly], kCGNullWindowID) as? [[String: Any]] ?? []
    return list.map {
        Window(pid: $0[kCGWindowOwnerPID as String] as! Int32, id: $0[kCGWindowNumber as String] as! Int,
               frame: CGRect(dictionaryRepresentation: $0[kCGWindowBounds as String] as! CFDictionary)!,
               alpha: $0[kCGWindowAlpha as String] as? Double)
    }
}

func neverWaitForTheCPU() {
    var base = mach_timebase_info_data_t()
    mach_timebase_info(&base)
    let ms = 1_000_000 * base.denom / base.numer
    var policy = thread_time_constraint_policy_data_t(period: 10 * ms, computation: 2 * ms, constraint: 5 * ms, preemptible: 1)
    let words = MemoryLayout.size(ofValue: policy) / MemoryLayout<integer_t>.size
    withUnsafeMutablePointer(to: &policy) {
        _ = $0.withMemoryRebound(to: integer_t.self, capacity: words) {
            thread_policy_set(mach_thread_self(), UInt32(THREAD_TIME_CONSTRAINT_POLICY), $0, mach_msg_type_number_t(words))
        }
    }
}

func finish(_ bad: [String], _ summary: String, _ code: Int32) -> Never {
    for line in NSOrderedSet(array: bad).array.prefix(20) { print("hidden-proof: VIOLATION \(line)") }
    print("hidden-proof: \(summary), \(bad.count) violations")
    exit(bad.isEmpty ? code : 1)
}

let arguments = Array(CommandLine.arguments.dropFirst())
if arguments.first == "--replay" {
    let samples = try String(contentsOfFile: arguments[1], encoding: .utf8).split(separator: "\n")
        .map { try JSONDecoder().decode(Sample.self, from: Data($0.utf8)) }
    let apps = Set(arguments.dropFirst(2).map { Int32($0)! })
    finish(samples.flatMap { violations($0, apps).map(\.what) }, "replayed \(samples.count) samples", 0)
}

if displays().isEmpty {
    print("hidden-proof: the command was not started, because no display is active (asleep or unplugged) and nothing could be proven")
    exit(EX_UNAVAILABLE)
}

// hidden.m writes a line here for every program that it kept an app from starting.
let refused: String = {
    var folder = [CChar](repeating: 0, count: Int(PATH_MAX))
    confstr(_CS_DARWIN_USER_TEMP_DIR, &folder, folder.count)
    return String(cString: folder) + "/hidden-proof.\(getpid())"
}()
guard FileManager.default.createFile(atPath: refused, contents: nil) else { fatalError("cannot write \(refused)") }

let command = Process()
command.executableURL = URL(fileURLWithPath: "/usr/bin/env")
command.arguments = arguments
let record = ProcessInfo.processInfo.environment["HIDDEN_PROOF_RECORD"].map { path -> FileHandle in
    FileManager.default.createFile(atPath: path, contents: nil)
    return FileHandle(forWritingAtPath: path)!
}
var family: [Int32: Bool] = [:]
func started(_ pid: Int32) -> Bool {
    if pid == command.processIdentifier || getpgid(pid) == command.processIdentifier { return true }
    if pid <= 1 { return false }
    if let known = family[pid] { return known }
    let answer = started(parent(pid))
    family[pid] = answer
    return answer
}
let lock = NSLock()
var front = NSWorkspace.shared.frontmostApplication?.processIdentifier ?? 0
var fronted = [front]
let token = NSWorkspace.shared.notificationCenter.addObserver(
    forName: NSWorkspace.didActivateApplicationNotification, object: nil, queue: nil) { note in
    lock.withLock {
        front = (note.userInfo![NSWorkspace.applicationUserInfoKey] as! NSRunningApplication).processIdentifier
        fronted.append(front)
    }
}
var bad: [String] = []
var apps = Set<Int32>(), ids = Set<Int>(), last = ""
var gaps: [Double] = []
var pictures = 0.0, stray = 0.0, strays = Set<Int>()
var tokens: [Int32: Int32] = [:]
func takingPicture(_ pid: Int32, since seen: UInt64) -> Bool {
    if tokens[pid] == nil {
        var token: Int32 = 0
        notify_register_check("hidden.\(pid)", &token)
        tokens[pid] = token
    }
    var until: UInt64 = 0
    notify_get_state(tokens[pid]!, &until)
    return until >= seen
}
let begin = clock()
var before = begin

func sample() throws {
    let now = clock()
    gaps.append((now - before) * 1000)
    before = now
    let seen = clock_gettime_nsec_np(CLOCK_UPTIME_RAW)
    let list = onscreen()
    let fronts = lock.withLock { defer { fronted = [front] }; return fronted }
    for pid in fronts + list.map(\.pid) where started(pid) { apps.insert(pid) }
    let mine = list.filter { apps.contains($0.pid) }
    ids.formUnion(mine.map(\.id))
    let opaque = mine.filter { !$0.frame.isEmpty && $0.alpha ?? 0 > 0 }
    let odd = opaque.filter { !takingPicture($0.pid, since: seen) }
    strays.formUnion(odd.map(\.id))
    if !odd.isEmpty { stray += gaps.last! } else if !opaque.isEmpty { pictures += gaps.last! }
    let active = displays()
    for pid in fronts {
        let sample = Sample(at: now - begin, front: pid, displays: active, windows: mine)
        for (pid, what) in violations(sample, apps) {
            kill(pid, SIGKILL)
            bad.append(what)
        }
        let key = "\(pid) \(active) \(mine)"
        if let record, key != last { try record.write(contentsOf: JSONEncoder().encode(sample) + Data("\n".utf8)) }
        last = key
    }
}

try command.run()
let sampler = Thread {
    neverWaitForTheCPU()
    repeat {
        try! sample()
        usleep(4000)
    } while command.isRunning
    report()
}
sampler.start()
RunLoop.main.add(Port(), forMode: .default)
while true { RunLoop.main.run(mode: .default, before: .distantFuture) }

func report() -> Never {
    bad += try! String(contentsOfFile: refused, encoding: .utf8).split(separator: "\n").map(String.init)
    try! FileManager.default.removeItem(atPath: refused)
    gaps.sort()
    let summary = String(format: "%d samples in %.1f s, gap median %.1f ms, worst %.1f ms, %d over 20 ms, %d apps %@, %d windows, opaque for %.0f ms in pictures, command exit %d",
                         gaps.count, before - begin, gaps[gaps.count / 2], gaps.last!, gaps.filter { $0 > 20 }.count,
                         apps.count, apps.sorted().description, ids.count, pictures, command.terminationStatus)
    if !strays.isEmpty { print(String(format: "hidden-proof: OPAQUE outside a picture for %.0f ms: windows %@", stray, strays.sorted().description)) }
    if ids.isEmpty && command.terminationStatus != EX_UNAVAILABLE { bad.append("no window was seen, so nothing was proven") }
    finish(bad, summary, command.terminationStatus)
}
