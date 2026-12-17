import AppKit
import Carbon

final class Panel: NSPanel {
    override var canBecomeKey: Bool { true }
}

final class Floor: NSObject, NSTextFieldDelegate {
    let panel = Panel(contentRect: NSRect(x: 0, y: 0, width: 760, height: 500),
                      styleMask: [.borderless, .nonactivatingPanel], backing: .buffered, defer: false)
    let field = NSTextField(frame: NSRect(x: 16, y: 500 - 52, width: 728, height: 36))
    var rows: [NSTextField] = []
    let names: [String]
    var shown: [String] = []
    var selected = 0

    override init() {
        let dirs = ["/Applications", "/System/Applications", "/System/Applications/Utilities"]
        names = dirs.flatMap { (try? FileManager.default.contentsOfDirectory(atPath: $0)) ?? [] }
            .filter { $0.hasSuffix(".app") }.map { String($0.dropLast(4)) }.sorted()
        super.init()
        panel.level = .screenSaver
        panel.isOpaque = false
        panel.backgroundColor = NSColor(white: 0.12, alpha: 1)
        panel.animationBehavior = .none
        panel.collectionBehavior = [.canJoinAllSpaces, .fullScreenAuxiliary]
        field.font = .systemFont(ofSize: 20)
        field.isBordered = false
        field.focusRingType = .none
        field.drawsBackground = false
        field.textColor = .white
        field.delegate = self
        panel.contentView!.addSubview(field)
        for i in 0..<10 {
            let r = NSTextField(labelWithString: "")
            r.frame = NSRect(x: 16, y: 500 - 100 - CGFloat(i) * 40, width: 728, height: 34)
            r.font = .systemFont(ofSize: 15)
            r.textColor = .white
            r.drawsBackground = true
            panel.contentView!.addSubview(r)
            rows.append(r)
        }
        render()
    }

    func render() {
        let q = field.stringValue.lowercased()
        shown = q.isEmpty ? names : names.filter { $0.lowercased().contains(q) }
        selected = min(selected, max(0, shown.count - 1))
        for (i, r) in rows.enumerated() {
            r.stringValue = i < shown.count ? shown[i] : ""
            r.backgroundColor = i == selected ? NSColor(white: 0.3, alpha: 1) : .clear
        }
    }

    func controlTextDidChange(_ obj: Notification) { selected = 0; render() }

    func control(_ control: NSControl, textView: NSTextView, doCommandBy sel: Selector) -> Bool {
        switch sel {
        case #selector(NSResponder.moveDown(_:)): selected += 1
        case #selector(NSResponder.moveUp(_:)): selected = max(0, selected - 1)
        case #selector(NSResponder.cancelOperation(_:)): panel.orderOut(nil); return true
        default: return false
        }
        render()
        return true
    }

    func toggle() {
        if panel.isVisible { panel.orderOut(nil); return }
        field.stringValue = ""
        selected = 0
        render()
        NSApp.activate(ignoringOtherApps: true)
        panel.center()
        panel.makeKeyAndOrderFront(nil)
        panel.makeFirstResponder(field)
    }
}

let app = NSApplication.shared
app.setActivationPolicy(.accessory)
let floor = Floor()

var handler: EventHandlerRef?
var spec = EventTypeSpec(eventClass: OSType(kEventClassKeyboard), eventKind: UInt32(kEventHotKeyPressed))
InstallEventHandler(GetApplicationEventTarget(), { _, _, _ in floor.toggle(); return noErr }, 1, &spec, nil, &handler)
var hotKey: EventHotKeyRef?
RegisterEventHotKey(UInt32(kVK_Space), UInt32(cmdKey | optionKey | controlKey),
                    EventHotKeyID(signature: OSType(0x464C5252), id: 1), GetApplicationEventTarget(), 0, &hotKey)
app.run()
