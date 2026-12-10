import AppKit
import ApplicationServices

/// 往别的软件里送东西：切前台（并确认真的到了前台）→ 剪贴板 + ⌘V → 需要时回车。
/// 安全规矩照搬工作台 server/deliver.mjs：目标没到前台就不贴；密码管理器复制的内容不读也不还原；默认不自动回车。
/// 这些都要「辅助功能」权限，没有的话系统会把按键静默丢掉——调用前先查 trusted。
enum Deliver {
    static let terminalBundles: Set<String> = ["com.apple.Terminal", "com.googlecode.iterm2", "dev.warp.Warp-Stable",
                                               "net.kovidgoyal.kitty", "io.alacritty", "com.mitchellh.ghostty"]
    static let concealed = NSPasteboard.PasteboardType("org.nspasteboard.ConcealedType")

    static var trusted: Bool { AXIsProcessTrusted() }

    static func promptTrust() {
        let key = kAXTrustedCheckOptionPrompt.takeUnretainedValue() as String
        _ = AXIsProcessTrustedWithOptions([key: true] as CFDictionary)
    }

    // MARK: 切前台

    /// followsFront：用说话 / 按键那一刻记下的前台软件（fallback），它已经在前台就直接用
    static func bringFront(_ tool: WBTool, fallback: NSRunningApplication?,
                           then: @escaping (Result<NSRunningApplication, WBError>) -> Void) {
        let fail = { (msg: String) in then(.failure(WBError(message: msg, kind: "front", offline: false))) }
        if tool.followsFront {
            guard let app = fallback ?? NSWorkspace.shared.frontmostApplication else { fail("不知道当前窗口是哪个软件"); return }
            if NSWorkspace.shared.frontmostApplication?.processIdentifier == app.processIdentifier { then(.success(app)); return }
            app.activate()
            waitFront(pid: app.processIdentifier, bundleId: nil, deadline: Date().addingTimeInterval(1.5), nudge: app) { ok in
                ok ? then(.success(app)) : fail("没能回到「\(app.localizedName ?? "原来的窗口")」")
            }
            return
        }
        let label = tool.appName.isEmpty ? tool.name : tool.appName
        if !tool.bundleId.isEmpty, let url = NSWorkspace.shared.urlForApplication(withBundleIdentifier: tool.bundleId) {
            let cfg = NSWorkspace.OpenConfiguration()
            cfg.activates = true
            NSWorkspace.shared.openApplication(at: url, configuration: cfg) { app, err in
                DispatchQueue.main.async {
                    if let err { fail("打不开 \(label)：\(err.localizedDescription)"); return }
                    waitFront(pid: nil, bundleId: tool.bundleId, deadline: Date().addingTimeInterval(2.5), nudge: app) { ok in
                        guard ok, let front = NSWorkspace.shared.frontmostApplication else { fail("\(label) 没切到前台，没有贴"); return }
                        then(.success(front))
                    }
                }
            }
            return
        }
        if tool.bundleId.isEmpty && !tool.appName.isEmpty {
            let p = Process()
            p.executableURL = URL(fileURLWithPath: "/usr/bin/open")
            p.arguments = ["-a", tool.appName]
            do { try p.run() } catch { fail("打不开 \(label)"); return }
            after(0.3) {
                waitFront(pid: nil, bundleId: nil, name: tool.appName, deadline: Date().addingTimeInterval(2.5), nudge: nil) { ok in
                    guard ok, let front = NSWorkspace.shared.frontmostApplication else { fail("\(label) 没切到前台，没有贴"); return }
                    then(.success(front))
                }
            }
            return
        }
        fail("没装 \(label)（Bundle ID \(tool.bundleId)）")
    }

    private static func waitFront(pid: pid_t?, bundleId: String?, name: String? = nil, deadline: Date,
                                  nudge: NSRunningApplication?, done: @escaping (Bool) -> Void) {
        let front = NSWorkspace.shared.frontmostApplication
        let hit = (pid != nil && front?.processIdentifier == pid)
            || (bundleId != nil && front?.bundleIdentifier == bundleId)
            || (name != nil && front?.localizedName == name)
        if hit { done(true); return }
        if Date() > deadline { done(false); return }
        nudge?.activate()
        after(0.12) { waitFront(pid: pid, bundleId: bundleId, name: name, deadline: deadline, nudge: nudge, done: done) }
    }

    // MARK: 按键

    static func key(_ code: CGKeyCode, command: Bool = false) {
        let src = CGEventSource(stateID: .combinedSessionState)
        let down = CGEvent(keyboardEventSource: src, virtualKey: code, keyDown: true)
        let up = CGEvent(keyboardEventSource: src, virtualKey: code, keyDown: false)
        if command { down?.flags = .maskCommand; up?.flags = .maskCommand }
        down?.post(tap: .cghidEventTap)
        usleep(30_000)
        up?.post(tap: .cghidEventTap)
    }

    static func pressReturn() { key(36) }

    // MARK: 贴

    /// 贴文字，0.4 秒后把原来的剪贴板文字放回去（原来是密码类内容就不读不还原）
    static func paste(text: String) {
        let pb = NSPasteboard.general
        let secret = pb.types?.contains(concealed) ?? false
        let previous = secret ? nil : pb.string(forType: .string)
        pb.clearContents()
        pb.setString(text, forType: .string)
        key(9, command: true)
        guard let previous, previous != text else { return }
        after(0.4) {
            // 这 0.4 秒里用户自己又复制了别的，就别覆盖
            guard pb.string(forType: .string) == text else { return }
            pb.clearContents()
            pb.setString(previous, forType: .string)
        }
    }

    /// 贴图：PNG + TIFF 两份都放（有的软件只认其中一种），不还原——用户可能还要再贴一次
    static func paste(png: Data) {
        let pb = NSPasteboard.general
        pb.clearContents()
        pb.declareTypes([.png, .tiff], owner: nil)
        pb.setData(png, forType: .png)
        if let tiff = NSImage(data: png)?.tiffRepresentation { pb.setData(tiff, forType: .tiff) }
        key(9, command: true)
    }

    static func copy(png: Data) {
        let pb = NSPasteboard.general
        pb.clearContents()
        pb.declareTypes([.png, .tiff], owner: nil)
        pb.setData(png, forType: .png)
        if let tiff = NSImage(data: png)?.tiffRepresentation { pb.setData(tiff, forType: .tiff) }
    }

    static func copy(text: String) {
        let pb = NSPasteboard.general
        pb.clearContents()
        pb.setString(text, forType: .string)
    }

    // MARK: 点亮输入框

    /// 用辅助功能找窗口里最大的文本输入框，点一下它的中心。终端类软件切过去就能打字，不点。
    /// 焦点已经在输入框里也不点。改编自 11-18 版「屏幕圈选」的 doFocus（原来只认 DeepSeek）。
    static func focusInput(of app: NSRunningApplication, done: @escaping (String) -> Void) {
        if let b = app.bundleIdentifier, terminalBundles.contains(b) { done("终端：切过去就能打字"); return }
        DispatchQueue.global(qos: .userInitiated).async {
            let result = focusInputSync(pid: app.processIdentifier)
            DispatchQueue.main.async { done(result) }
        }
    }

    private static func attr(_ el: AXUIElement, _ name: String) -> CFTypeRef? {
        var v: CFTypeRef?
        return AXUIElementCopyAttributeValue(el, name as CFString, &v) == .success ? v : nil
    }

    private static func role(_ el: AXUIElement) -> String { attr(el, kAXRoleAttribute) as? String ?? "" }

    private static func frame(_ el: AXUIElement) -> CGRect? {
        var p = CGPoint.zero, s = CGSize.zero
        guard let pv = attr(el, kAXPositionAttribute), let sv = attr(el, kAXSizeAttribute),
              CFGetTypeID(pv) == AXValueGetTypeID(), CFGetTypeID(sv) == AXValueGetTypeID() else { return nil }
        AXValueGetValue(pv as! AXValue, .cgPoint, &p)
        AXValueGetValue(sv as! AXValue, .cgSize, &s)
        return CGRect(origin: p, size: s)
    }

    private static let inputRoles: Set<String> = ["AXTextArea", "AXTextField", "AXComboBox", "AXSearchField"]

    private static func focusInputSync(pid: pid_t) -> String {
        let ax = AXUIElementCreateApplication(pid)
        AXUIElementSetMessagingTimeout(ax, 0.6)
        if let f = attr(ax, kAXFocusedUIElementAttribute), inputRoles.contains(role(f as! AXUIElement)) {
            return "焦点已经在输入框里"
        }
        guard let win = (attr(ax, kAXFocusedWindowAttribute) ?? attr(ax, kAXMainWindowAttribute)).map({ $0 as! AXUIElement })
                ?? (attr(ax, kAXWindowsAttribute) as? [AXUIElement])?.first else { return "这个软件没有窗口" }
        var found: [(AXUIElement, CGRect)] = []
        var visited = 0
        func walk(_ el: AXUIElement, _ depth: Int) {
            guard depth <= 40, visited < 4000 else { return }
            visited += 1
            if inputRoles.contains(role(el)), let r = frame(el), r.width > 20, r.height > 10 { found.append((el, r)) }
            for c in (attr(el, kAXChildrenAttribute) as? [AXUIElement]) ?? [] { walk(c, depth + 1) }
        }
        walk(win, 0)
        guard let best = found.max(by: { $0.1.width * $0.1.height < $1.1.width * $1.1.height }) else {
            return "窗口里没找到输入框（看了 \(visited) 个元素），只切到了前台"
        }
        let center = CGPoint(x: best.1.midX, y: best.1.midY)
        let src = CGEventSource(stateID: .hidSystemState)
        CGEvent(mouseEventSource: src, mouseType: .mouseMoved, mouseCursorPosition: center, mouseButton: .left)?.post(tap: .cghidEventTap)
        usleep(50_000)
        CGEvent(mouseEventSource: src, mouseType: .leftMouseDown, mouseCursorPosition: center, mouseButton: .left)?.post(tap: .cghidEventTap)
        usleep(40_000)
        CGEvent(mouseEventSource: src, mouseType: .leftMouseUp, mouseCursorPosition: center, mouseButton: .left)?.post(tap: .cghidEventTap)
        usleep(200_000)
        let now = attr(ax, kAXFocusedUIElementAttribute).map { role($0 as! AXUIElement) } ?? "?"
        return "点了输入框 \(Int(best.1.width))×\(Int(best.1.height))，焦点=\(now)"
    }
}
