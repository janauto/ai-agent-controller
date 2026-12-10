import AppKit
import Carbon

/// 屏幕顶部的小提示条：在听 / 识别中 / 已打进 XX / 出错。不抢焦点、点不到（鼠标穿透）。
final class Hud {
    enum Style { case info, listening, ok, warn }

    private let panel: NSPanel
    private let label = NSTextField(labelWithString: "")
    private let dot = NSView()
    private var hideWork: DispatchWorkItem?

    init() {
        panel = NSPanel(contentRect: NSRect(x: 0, y: 0, width: 300, height: 38),
                        styleMask: [.borderless, .nonactivatingPanel], backing: .buffered, defer: true)
        panel.level = .statusBar
        panel.isFloatingPanel = true
        panel.hidesOnDeactivate = false
        panel.ignoresMouseEvents = true
        panel.backgroundColor = .clear
        panel.isOpaque = false
        panel.hasShadow = true
        panel.collectionBehavior = [.canJoinAllSpaces, .fullScreenAuxiliary, .stationary]
        let bg = NSView()
        bg.wantsLayer = true
        bg.layer?.backgroundColor = NSColor(calibratedRed: 0.09, green: 0.08, blue: 0.075, alpha: 0.93).cgColor
        bg.layer?.cornerRadius = 19
        bg.layer?.borderWidth = 1
        bg.layer?.borderColor = NSColor(calibratedRed: 0.95, green: 0.70, blue: 0.24, alpha: 0.35).cgColor
        panel.contentView = bg
        dot.wantsLayer = true
        dot.layer?.cornerRadius = 4
        bg.addSubview(dot)
        label.font = NSFont.systemFont(ofSize: 13.5, weight: .medium)
        label.textColor = NSColor(calibratedRed: 0.95, green: 0.94, blue: 0.91, alpha: 1)
        label.lineBreakMode = .byTruncatingTail
        bg.addSubview(label)
    }

    /// hold：几秒后自动收起；nil 表示一直挂着直到下一条
    func show(_ text: String, _ style: Style = .info, hold: Double? = 2.2) {
        hideWork?.cancel()
        let color: NSColor
        switch style {
        case .info: color = NSColor(calibratedRed: 0.95, green: 0.70, blue: 0.24, alpha: 1)
        case .listening: color = NSColor(calibratedRed: 0.96, green: 0.36, blue: 0.30, alpha: 1)
        case .ok: color = NSColor(calibratedRed: 0.40, green: 0.80, blue: 0.48, alpha: 1)
        case .warn: color = NSColor(calibratedRed: 1.0, green: 0.55, blue: 0.42, alpha: 1)
        }
        dot.layer?.backgroundColor = color.cgColor
        label.stringValue = text
        label.sizeToFit()
        let width = min(640, max(180, label.frame.width + 52))
        let mouse = NSEvent.mouseLocation
        let screen = NSScreen.screens.first { NSMouseInRect(mouse, $0.frame, false) } ?? NSScreen.main
        let vf = screen?.visibleFrame ?? NSRect(x: 0, y: 0, width: 1440, height: 900)
        panel.setFrame(NSRect(x: vf.midX - width / 2, y: vf.maxY - 38 - 10, width: width, height: 38), display: false)
        dot.frame = NSRect(x: 16, y: 15, width: 8, height: 8)
        label.frame = NSRect(x: 32, y: 10, width: width - 46, height: 18)
        panel.orderFrontRegardless()
        if let hold {
            let w = DispatchWorkItem { [weak self] in self?.panel.orderOut(nil) }
            hideWork = w
            DispatchQueue.main.asyncAfter(deadline: .now() + hold, execute: w)
        }
    }

    /// 在听时的电平：用一排竖条表示
    func level(_ peak: Float) {
        let n = max(0, min(8, Int((log10(max(peak, 0.0005)) + 3.3) * 3.2)))
        show("在听 " + String(repeating: "▮", count: n) + String(repeating: "▯", count: 8 - n) + "　松开 V 结束", .listening, hold: nil)
    }

    func hide() { hideWork?.cancel(); panel.orderOut(nil) }
}

/// 全局快捷键 ⌃⌥ + 字母：没接手柄也能用。改编自 11-18 版「屏幕圈选」的 HotKey（每个键各存一份引用）。
final class HotKeys {
    static let shared = HotKeys()
    private var refs: [UInt32: EventHotKeyRef] = [:]
    private var actions: [UInt32: () -> Void] = [:]
    private var installed = false

    func register(keyCode: Int, id: UInt32, _ action: @escaping () -> Void) {
        installHandler()
        actions[id] = action
        var ref: EventHotKeyRef?
        let hk = EventHotKeyID(signature: OSType(0x41495053), id: id) // 'AIPS'
        let st = RegisterEventHotKey(UInt32(keyCode), UInt32(controlKey | optionKey), hk, GetApplicationEventTarget(), 0, &ref)
        if st == noErr, let ref { refs[id] = ref } else { log("快捷键 \(id) 注册失败（\(st)），可能被别的软件占了") }
    }

    private func installHandler() {
        guard !installed else { return }
        installed = true
        var spec = EventTypeSpec(eventClass: OSType(kEventClassKeyboard), eventKind: UInt32(kEventHotKeyPressed))
        InstallEventHandler(GetApplicationEventTarget(), { _, event, userData in
            guard let userData, let event else { return noErr }
            let me = Unmanaged<HotKeys>.fromOpaque(userData).takeUnretainedValue()
            var hk = EventHotKeyID()
            GetEventParameter(event, EventParamName(kEventParamDirectObject), EventParamType(typeEventHotKeyID),
                              nil, MemoryLayout<EventHotKeyID>.size, nil, &hk)
            me.actions[hk.id]?()
            return noErr
        }, 1, &spec, Unmanaged.passUnretained(self).toOpaque(), nil)
    }
}
