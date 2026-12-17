import AppKit
import CoreMedia
import Foundation
import ScreenCaptureKit

// Keypress → pixels on screen, measured from outside the app: inject a key with
// CGEvent, timestamp it on the mach clock, and read when frames hit the display
// from ScreenCaptureKit's displayTime (same clock).

struct Frame {
    let t: UInt64
    let gray: [UInt8]
}

final class Recorder: NSObject, SCStreamOutput {
    let lock = NSLock()
    var frames: [Frame] = []
    var w = 0, h = 0

    func stream(_ stream: SCStream, didOutputSampleBuffer sb: CMSampleBuffer, of type: SCStreamOutputType) {
        guard type == .screen,
              let info = (CMSampleBufferGetSampleAttachmentsArray(sb, createIfNecessary: false) as? [[SCStreamFrameInfo: Any]])?.first,
              let raw = info[.status] as? Int, SCFrameStatus(rawValue: raw) == .complete,
              let t = info[.displayTime] as? UInt64,
              let px = CMSampleBufferGetImageBuffer(sb) else { return }
        CVPixelBufferLockBaseAddress(px, .readOnly)
        defer { CVPixelBufferUnlockBaseAddress(px, .readOnly) }
        let fw = CVPixelBufferGetWidth(px), fh = CVPixelBufferGetHeight(px)
        let stride = CVPixelBufferGetBytesPerRow(px)
        let base = CVPixelBufferGetBaseAddress(px)!.assumingMemoryBound(to: UInt8.self)
        var g = [UInt8](repeating: 0, count: fw * fh)
        for y in 0..<fh {
            let row = base + y * stride
            for x in 0..<fw {
                let p = row + x * 4
                g[y * fw + x] = UInt8((Int(p[0]) + Int(p[1]) * 2 + Int(p[2])) >> 2)
            }
        }
        lock.lock()
        w = fw; h = fh
        frames.append(Frame(t: t, gray: g))
        if frames.count > 2400 { frames.removeFirst(frames.count - 2400) }
        lock.unlock()
    }

    func snapshot() -> [Frame] { lock.lock(); defer { lock.unlock() }; return frames }
}

struct Target {
    let name: String
    let process: String
    let hotkeyFlags: CGEventFlags
}

let targets = [
    "smallcast": Target(name: "smallcast", process: "desktop", hotkeyFlags: .maskCommand),
    "native": Target(name: "native", process: "native-floor", hotkeyFlags: [.maskCommand, .maskAlternate, .maskControl]),
]

var timebase = mach_timebase_info_data_t()
mach_timebase_info(&timebase)
func ms(_ a: UInt64, since b: UInt64) -> Double { (Double(a) - Double(b)) * Double(timebase.numer) / Double(timebase.denom) / 1e6 }
func ticks(ms: Double) -> UInt64 { UInt64(ms * 1e6 * Double(timebase.denom) / Double(timebase.numer)) }
func sleepMs(_ v: Double) { RunLoop.current.run(until: Date(timeIntervalSinceNow: v / 1000)) }

let src = CGEventSource(stateID: .hidSystemState)
func key(_ code: CGKeyCode, flags: CGEventFlags = []) -> UInt64 {
    let down = CGEvent(keyboardEventSource: src, virtualKey: code, keyDown: true)!
    let up = CGEvent(keyboardEventSource: src, virtualKey: code, keyDown: false)!
    down.flags = flags
    up.flags = flags
    let t = mach_absolute_time()
    down.post(tap: .cghidEventTap)
    up.post(tap: .cghidEventTap)
    return t
}

let keyCodes: [Character: CGKeyCode] = [
    "a": 0, "s": 1, "d": 2, "f": 3, "h": 4, "g": 5, "z": 6, "x": 7, "c": 8, "v": 9, "b": 11, "q": 12,
    "w": 13, "e": 14, "r": 15, "y": 16, "t": 17, "o": 31, "u": 32, "i": 34, "p": 35, "l": 37, "j": 38,
    "k": 40, "n": 45, "m": 46, " ": 49,
]
let kSpace: CGKeyCode = 49, kEsc: CGKeyCode = 53, kDown: CGKeyCode = 125

func pid(of process: String) -> pid_t? {
    NSWorkspace.shared.runningApplications.first { $0.executableURL?.lastPathComponent == process }?.processIdentifier
}

func windowRect(pid: pid_t) -> CGRect? {
    let list = CGWindowListCopyWindowInfo([.optionOnScreenOnly], kCGNullWindowID) as? [[String: Any]] ?? []
    for w in list where (w[kCGWindowOwnerPID as String] as? pid_t) == pid {
        if let b = w[kCGWindowBounds as String] as? [String: CGFloat], let width = b["Width"], width > 300 {
            return CGRect(x: b["X"]!, y: b["Y"]!, width: width, height: b["Height"]!)
        }
    }
    return nil
}

func frontmostIs(_ p: pid_t) -> Bool {
    let list = CGWindowListCopyWindowInfo([.optionOnScreenOnly], kCGNullWindowID) as? [[String: Any]] ?? []
    let first = list.first { ($0[kCGWindowLayer as String] as? Int ?? 0) >= 0 && ($0[kCGWindowBounds as String] as? [String: CGFloat])?["Width"] ?? 0 > 300 }
    return (first?[kCGWindowOwnerPID as String] as? pid_t) == p
}

// Bands in captured-pixel rows; the caret and perf pill live in `inputRows`.
var inputRows = 0..<0
func diff(_ a: Frame, _ b: Frame, w: Int, rows: Range<Int>) -> Int {
    var n = 0
    for y in rows {
        let o = y * w
        for x in 0..<w where abs(Int(a.gray[o + x]) - Int(b.gray[o + x])) > 6 { n += 1 }
    }
    return n
}

func dump(_ f: Frame, w: Int, h: Int, to path: String) {
    let data = Data(f.gray) as CFData
    let img = CGImage(width: w, height: h, bitsPerComponent: 8, bitsPerPixel: 8, bytesPerRow: w,
                      space: CGColorSpaceCreateDeviceGray(), bitmapInfo: CGBitmapInfo(rawValue: 0),
                      provider: CGDataProvider(data: data)!, decode: nil, shouldInterpolate: false, intent: .defaultIntent)!
    let dest = CGImageDestinationCreateWithURL(URL(fileURLWithPath: path) as CFURL, "public.png" as CFString, 1, nil)!
    CGImageDestinationAddImage(dest, img, nil)
    CGImageDestinationFinalize(dest)
}

struct Trial: Codable {
    let scenario: String
    let visibleMs: Double?
    let correctMs: Double?
    let detail: String
}

// Real keys, clicks and pointer moves over the palette would land in it mid-trial; such trials are thrown away.
var userInputAt: UInt64 = 0
var guardRect = CGRect.null
func watchUserInput() {
    let types: [CGEventType] = [.keyDown, .leftMouseDown, .rightMouseDown, .mouseMoved, .scrollWheel]
    let mask = types.reduce(CGEventMask(0)) { $0 | (1 << $1.rawValue) }
    guard let tap = CGEvent.tapCreate(tap: .cgSessionEventTap, place: .headInsertEventTap, options: .listenOnly,
                                      eventsOfInterest: mask, callback: { _, _, ev, _ in
        let real = ev.getIntegerValueField(.eventSourceUnixProcessID) != Int64(getpid())
        let moveElsewhere = (ev.type == .mouseMoved || ev.type == .scrollWheel) && !guardRect.contains(ev.location)
        if real && !moveElsewhere { userInputAt = mach_absolute_time() }
        return Unmanaged.passUnretained(ev)
    }, userInfo: nil) else { fatalError("cannot watch input (Accessibility)") }
    CFRunLoopAddSource(CFRunLoopGetMain(), CFMachPortCreateRunLoopSource(nil, tap, 0), .commonModes)
}
func waitForUserIdle() {
    while ms(mach_absolute_time(), since: userInputAt) < 2000 { sleepMs(250) }
}

func measure(_ rec: Recorder, scenario: String, detail: String, quietMs: Double = 400, maxMs: Double = 3000,
             fire: () -> UInt64) -> Trial? {
    let before = rec.snapshot().last
    let t0 = fire()
    let w = rec.w, h = rec.h
    let all = 0..<h, list = inputRows.upperBound..<h
    var lastChange = t0
    while true {
        sleepMs(50)
        let fs = rec.snapshot().filter { $0.t > t0 }
        if fs.count >= 2 {
            for i in 1..<fs.count where diff(fs[i], fs[i - 1], w: w, rows: list) > 30 { lastChange = max(lastChange, fs[i].t) }
        }
        let now = mach_absolute_time()
        if ms(now, since: lastChange) > quietMs || ms(now, since: t0) > maxMs { break }
    }
    if userInputAt + ticks(ms: 300) > t0 { return nil }
    let fs = rec.snapshot().filter { $0.t > t0 }
    if let dir = ProcessInfo.processInfo.environment["BENCH_DUMP"] {
        let d = "\(dir)/\(scenario)-\(detail.replacingOccurrences(of: " ", with: "_"))"
        try? FileManager.default.createDirectory(atPath: d, withIntermediateDirectories: true)
        for f in ([before].compactMap { $0 } + fs) { dump(f, w: w, h: h, to: String(format: "%@/%07.1f.png", d, f.t > t0 ? ms(f.t, since: t0) : -ms(t0, since: f.t))) }
    }
    guard let settled = fs.last, let before else { return Trial(scenario: scenario, visibleMs: nil, correctMs: nil, detail: detail) }
    let visible = fs.first { diff($0, before, w: w, rows: all) > 30 }
    var correct: Frame? = nil
    for f in fs.reversed() {
        if diff(f, settled, w: w, rows: list) > 30 { break }
        correct = f
    }
    if diff(settled, before, w: w, rows: list) <= 30 { correct = visible }
    return Trial(scenario: scenario,
                 visibleMs: visible.map { ms($0.t, since: t0) },
                 correctMs: correct.map { ms($0.t, since: t0) },
                 detail: detail)
}

// MARK: main

var args = CommandLine.arguments.dropFirst().makeIterator()
var targetName = "smallcast", runs = 50, coldIdleSec = 30.0, coldRuns = -1, outPath = "bench-result.json"
var queries = ["sy", "terminal", "activity monitor", "settings"]
while let a = args.next() {
    switch a {
    case "--target": targetName = args.next()!
    case "--runs": runs = Int(args.next()!)!
    case "--cold-runs": coldRuns = Int(args.next()!)!
    case "--cold-idle": coldIdleSec = Double(args.next()!)!
    case "--out": outPath = args.next()!
    case "--queries": queries = args.next()!.split(separator: ",").map(String.init)
    default: fatalError("unknown arg \(a)")
    }
}
if coldRuns < 0 { coldRuns = runs }
guard CGPreflightPostEventAccess() else { fatalError("needs Accessibility for the app running this (to post key events)") }
guard CGPreflightScreenCaptureAccess() else { fatalError("needs Screen Recording for the app running this") }
let target = targets[targetName]!
guard let p = pid(of: target.process) else { fatalError("\(target.process) is not running") }

func isOpen() -> Bool { windowRect(pid: p) != nil }
func close() {
    if isOpen() { _ = key(kEsc); sleepMs(150) }
    if isOpen() { _ = key(kSpace, flags: target.hotkeyFlags); sleepMs(150) }
}
func open() {
    _ = key(kSpace, flags: target.hotkeyFlags)
    for _ in 0..<40 where !isOpen() { sleepMs(25) }
    sleepMs(500)
}

close()
open()
guard let rect = windowRect(pid: p), frontmostIs(p) else { fatalError("palette did not open in front: rect=\(String(describing: windowRect(pid: p))) pid=\(p)") }
close()

// The palette is translucent: put a still backdrop behind it so only the app under test changes pixels.
NSApplication.shared.setActivationPolicy(.accessory)
let screenH = NSScreen.screens[0].frame.height
let backdrop = NSPanel(contentRect: NSRect(x: rect.minX - 40, y: screenH - rect.maxY - 40, width: rect.width + 80, height: rect.height + 80),
                       styleMask: [.borderless, .nonactivatingPanel], backing: .buffered, defer: false)
backdrop.backgroundColor = NSColor(calibratedWhite: 0.5, alpha: 1)
backdrop.level = .floating
backdrop.ignoresMouseEvents = true
backdrop.collectionBehavior = [.canJoinAllSpaces]
backdrop.orderFrontRegardless()
sleepMs(200)

let rec = Recorder()
func wait<T>(_ body: (@escaping (T) -> Void) -> Void) -> T {
    let sem = DispatchSemaphore(value: 0)
    var out: T!
    body { out = $0; sem.signal() }
    sem.wait()
    return out
}
let content: SCShareableContent = wait { done in
    SCShareableContent.getExcludingDesktopWindows(false, onScreenWindowsOnly: false) { c, e in
        guard let c else { fatalError("screen capture: \(String(describing: e))") }
        done(c)
    }
}
let display = content.displays.first { $0.frame.contains(CGPoint(x: rect.midX, y: rect.midY)) }!
let cfg = SCStreamConfiguration()
cfg.sourceRect = CGRect(x: rect.minX - display.frame.minX, y: rect.minY - display.frame.minY,
                        width: rect.width, height: rect.height)
cfg.width = Int(rect.width)
cfg.height = Int(rect.height)
cfg.minimumFrameInterval = CMTime(value: 1, timescale: 240)
cfg.queueDepth = 8
cfg.showsCursor = false
cfg.pixelFormat = kCVPixelFormatType_32BGRA
let stream = SCStream(filter: SCContentFilter(display: display, excludingWindows: []), configuration: cfg, delegate: nil)
try stream.addStreamOutput(rec, type: .screen, sampleHandlerQueue: DispatchQueue(label: "frames"))
if let e: Error? = wait({ done in stream.startCapture { done($0) } }), let e { fatalError("capture: \(e)") }
sleepMs(300)
inputRows = 0..<Int(Double(rec.h) * 0.13)
guardRect = rect
watchUserInput()

var trials: [Trial] = []
func log(_ t: Trial?) -> Bool {
    guard let t else { FileHandle.standardError.write("disturbed by real input; retrying\n".data(using: .utf8)!); return false }
    trials.append(t)
    FileHandle.standardError.write("\(t.scenario) visible=\(t.visibleMs.map { String(format: "%.1f", $0) } ?? "-") correct=\(t.correctMs.map { String(format: "%.1f", $0) } ?? "-") \(t.detail)\n".data(using: .utf8)!)
    return true
}
func inFront() -> Bool {
    if frontmostIs(p) { return true }
    FileHandle.standardError.write("\(target.name) not in front; skipping the rest of this run\n".data(using: .utf8)!)
    return false
}

var done = 0
run: while done < runs {
    let i = done
    waitForUserIdle()
    close()
    sleepMs(1000)
    guard log(measure(rec, scenario: "warm_open", detail: "run=\(i)") { key(kSpace, flags: target.hotkeyFlags) }),
          inFront(),
          log(measure(rec, scenario: "arrow", detail: "run=\(i)") { key(kDown, flags: [.maskNumericPad, .maskSecondaryFn]) })
    else { continue }
    let q = queries[i % queries.count]
    for (n, c) in q.enumerated() {
        let scenario = n == 0 ? "first_key" : n == 1 ? "short_query" : n >= 7 ? "long_query" : "mid_query"
        guard inFront(), log(measure(rec, scenario: scenario, detail: "q=\(q.prefix(n + 1)) run=\(i)") { key(keyCodes[c]!) })
        else { continue run }
    }
    done += 1
}
done = 0
while done < coldRuns {
    waitForUserIdle()
    close()
    sleepMs(coldIdleSec * 1000)
    waitForUserIdle()
    if log(measure(rec, scenario: "cold_open", detail: "idle=\(Int(coldIdleSec))s run=\(done)", maxMs: 5000) {
        key(kSpace, flags: target.hotkeyFlags)
    }) { done += 1 }
}
close()
backdrop.orderOut(nil)
let _: Error? = wait { done in stream.stopCapture { done($0) } }

func pct(_ a: [Double], _ p: Double) -> Double { let s = a.sorted(); return s[min(s.count - 1, Int(Double(s.count) * p))] }
var summary: [String: [String: Double]] = [:]
for s in Set(trials.map(\.scenario)) {
    let ts = trials.filter { $0.scenario == s }
    let v = ts.compactMap(\.visibleMs), c = ts.compactMap(\.correctMs)
    guard !v.isEmpty, !c.isEmpty else { continue }
    summary[s] = ["n": Double(ts.count), "visible_p50": pct(v, 0.5), "visible_p95": pct(v, 0.95),
                  "correct_p50": pct(c, 0.5), "correct_p95": pct(c, 0.95)]
}
struct Out: Codable { let target: String; let summary: [String: [String: Double]]; let trials: [Trial] }
let enc = JSONEncoder()
enc.outputFormatting = [.prettyPrinted, .sortedKeys]
try enc.encode(Out(target: target.name, summary: summary, trials: trials)).write(to: URL(fileURLWithPath: outPath))
for s in summary.keys.sorted() {
    let m = summary[s]!
    print(String(format: "%-12@ n=%3.0f  visible p50 %6.1f p95 %6.1f   correct p50 %6.1f p95 %6.1f", s as NSString,
                 m["n"]!, m["visible_p50"]!, m["visible_p95"]!, m["correct_p50"]!, m["correct_p95"]!))
}
