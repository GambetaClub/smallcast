import AppKit
import UniformTypeIdentifiers

let words = CommandLine.arguments
let webp = "UklGRj4AAABXRUJQVlA4TDEAAAAvP8AHEB8gEEjeHzqN+RcQFPwfnYCg6LrlImYPApEAiSc96UkTmRrR/wkYFn0Fj74AAA=="
let ink: [(name: String, rgba: [Int])] = [
    ("red", [255, 0, 0, 255]), ("green", [0, 255, 0, 255]), ("blue", [0, 0, 255, 255]), ("white", [255, 255, 255, 255]), ("half", [255, 255, 255, 128]),
]

func board(_ name: String) -> NSPasteboard {
    guard name.hasPrefix("CFPasteboardUnique") else { fatalError("\(name) is not a private pasteboard") }
    return NSPasteboard(name: NSPasteboard.Name(name))
}

func picture(last: String, scale: Int) -> CGImage {
    let width = 64 * scale, height = 32 * scale
    let page = CGContext(data: nil, width: width, height: height, bitsPerComponent: 8, bytesPerRow: 0, space: CGColorSpace(name: CGColorSpace.sRGB)!, bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue)!
    for (i, name) in ["blue", last, "red", "green"].enumerated() {
        let part = ink.first { $0.name == name }!.rgba.map { CGFloat($0) / 255 }
        page.setFillColor(red: part[0], green: part[1], blue: part[2], alpha: part[3])
        page.fill(CGRect(x: i % 2 * width / 2, y: i / 2 * height / 2, width: width / 2, height: height / 2))
    }
    return page.makeImage()!
}

func save(_ folder: String, _ name: String, _ type: UTType, _ image: CGImage, _ how: [CFString: Any] = [:]) {
    let file = CGImageDestinationCreateWithURL(URL(fileURLWithPath: "\(folder)/\(name)") as CFURL, type.identifier as CFString, 1, nil)!
    CGImageDestinationAddImage(file, image, how as CFDictionary)
    precondition(CGImageDestinationFinalize(file), name)
}

func color(_ pixels: Data, _ at: Int) -> String {
    let seen = (0..<4).map { Int(pixels[at + $0]) }
    return ink.first { zip($0.rgba, seen).allSatisfy { abs($0 - $1) <= 12 } }?.name ?? "\(seen)"
}

switch words[1] {
case "copy":
    let into = board(words[2])
    into.clearContents()
    into.writeObjects([words[3] as NSString])
    for type in words.dropFirst(4) { into.setString("", forType: NSPasteboard.PasteboardType(type)) }
case "copy-slowly":
    let into = board(words[2])
    into.clearContents()
    Thread.sleep(forTimeInterval: 1.3)
    into.writeObjects([words[3] as NSString])
case "copy-two":
    let into = board(words[2])
    into.clearContents()
    into.writeObjects([words[3] as NSString, words[4] as NSString])
case "read":
    let from = board(words[2])
    print(from.pasteboardItems!.map { item in item.types.map { "\($0.rawValue)=\(item.string(forType: $0) ?? "?")" }.joined(separator: " ") }.joined(separator: " | "))
case "same":
    let data = board(words[2]).pasteboardItems!.first!.data(forType: NSPasteboard.PasteboardType(words[3]))
    print(board(words[2]).pasteboardItems!.first!.types.map(\.rawValue), data == FileManager.default.contents(atPath: words[4]))
case "pictures":
    let clear = picture(last: "half", scale: 20), solid = picture(last: "white", scale: 20)
    save(words[2], "one.png", .png, clear)
    save(words[2], "turned.JPG", .jpeg, solid, [kCGImagePropertyOrientation: 6])
    save(words[2], "one.gif", .gif, solid)
    save(words[2], "one.heic", .heic, solid)
    save(words[2], "huge.jpg", .jpeg, picture(last: "white", scale: 180))
    try! Data(base64Encoded: webp)!.write(to: URL(fileURLWithPath: "\(words[2])/one.webp"))
    try! Data("no picture".utf8).write(to: URL(fileURLWithPath: "\(words[2])/broken.png"))
case "quit":
    let pid = pid_t(words[2])!
    guard NSRunningApplication(processIdentifier: pid)?.executableURL?.path.hasSuffix("/build/check") == true else { fatalError("\(pid) is not the check") }
    let gone = DispatchSemaphore(value: 0)
    let watch = DispatchSource.makeProcessSource(identifier: pid, eventMask: .exit, queue: .global())
    watch.setEventHandler { gone.signal() }
    watch.activate()
    let quit = NSAppleEventDescriptor(eventClass: AEEventClass(kCoreEventClass), eventID: AEEventID(kAEQuitApplication), targetDescriptor: NSAppleEventDescriptor(processIdentifier: pid),
                                      returnID: AEReturnID(kAutoGenerateReturnID), transactionID: AETransactionID(kAnyTransactionID))
    let began = ProcessInfo.processInfo.systemUptime
    let silently = NSAppleEventDescriptor.SendOptions(rawValue: UInt(kAEDoNotPromptForUserConsent))
    do {
        let reply = try quit.sendEvent(options: [.waitForReply, .neverInteract, silently], timeout: 5)
        print("answer", reply.paramDescriptor(forKeyword: AEKeyword(keyErrorNumber))?.int32Value ?? 0)
    } catch { print("not answered: \(error)") }
    let ended = gone.wait(timeout: .now() + 5) == .success
    let took = Int((ProcessInfo.processInfo.systemUptime - began) * 1000)
    print(ended && took < 1000 ? "ended in time" : "still there after \(took) ms")
case "corners":
    let pixels = FileManager.default.contents(atPath: words[2])!, width = Int(words[3])!, height = Int(words[4])!
    let middles = [(1, 1), (3, 1), (1, 3), (3, 3)].map { (height * $0.1 / 4 * width + width * $0.0 / 4) * 4 }
    print(width, height, middles.map { color(pixels, $0) }.joined(separator: " "))
default:
    fatalError(words[1])
}
