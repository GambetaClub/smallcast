// The icons of macOS that the README pictures show: swift icons.swift <folder>
import AppKit

let folder = CommandLine.arguments[1]
let side = 128

func save(_ icon: NSImage, _ name: String) throws {
    let bitmap = NSBitmapImageRep(bitmapDataPlanes: nil, pixelsWide: side, pixelsHigh: side, bitsPerSample: 8, samplesPerPixel: 4, hasAlpha: true, isPlanar: false, colorSpaceName: .deviceRGB, bytesPerRow: 0, bitsPerPixel: 0)!
    NSGraphicsContext.current = NSGraphicsContext(bitmapImageRep: bitmap)
    icon.draw(in: NSRect(x: 0, y: 0, width: side, height: side))
    try bitmap.representation(using: .png, properties: [:])!.write(to: URL(fileURLWithPath: "\(folder)/\(name).png"))
}

try save(NSWorkspace.shared.icon(forFile: "/System/Applications/Notes.app"), "Notes")
for name in CommandLine.arguments.dropFirst(2) {
    try save(NSWorkspace.shared.icon(forFile: name), (name as NSString).pathExtension)
}
