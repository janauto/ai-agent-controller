import AppKit

/// 圈选截图：冻结鼠标所在那块屏幕 → 按住随手画一圈 → 松手按圈的形状抠图（圈外透明）。
/// 改编自 11-18 版「屏幕圈选」的 Lasso / LassoView：截图改成只截鼠标所在的屏，按住判断同时认鼠标左键和手柄 L。
final class Lasso {
    /// 抠好的 PNG 和像素尺寸
    var onDone: ((Data, CGSize) -> Void)?
    var onCancel: (() -> Void)?
    var onError: ((String) -> Void)?
    /// 现在还按着吗（鼠标左键或手柄 L）
    var isHeld: () -> Bool = { NSEvent.pressedMouseButtons & 1 != 0 }

    private var window: NSWindow?
    private var previousApp: NSRunningApplication?
    var isOpen: Bool { window != nil }

    func begin(_ reason: String) {
        guard window == nil else { return }
        let mouse = NSEvent.mouseLocation
        guard let screen = NSScreen.screens.first(where: { NSMouseInRect(mouse, $0.frame, false) }) ?? NSScreen.main,
              let primary = NSScreen.screens.first else { return }
        if !CGPreflightScreenCaptureAccess() {
            CGRequestScreenCaptureAccess()
            onError?("没有屏幕录制权限：系统设置 → 隐私与安全性 → 屏幕录制 → 勾上「AI品胜手柄助手」，再重开助手")
            return
        }
        let r = captureRect(screenFrame: screen.frame, primaryHeight: primary.frame.height)
        let tmp = FileManager.default.temporaryDirectory.appendingPathComponent("aipinsheng-lasso-\(UUID().uuidString).png")
        defer { try? FileManager.default.removeItem(at: tmp) }
        let p = Process()
        p.executableURL = URL(fileURLWithPath: "/usr/sbin/screencapture")
        p.arguments = ["-x", "-t", "png", "-R\(Int(r.minX)),\(Int(r.minY)),\(Int(r.width)),\(Int(r.height))", tmp.path]
        do { try p.run(); p.waitUntilExit() } catch { onError?("截屏失败：\(error.localizedDescription)"); return }
        guard let img = NSImage(contentsOf: tmp), let cg = img.cgImage(forProposedRect: nil, context: nil, hints: nil) else {
            onError?("没截到屏幕：检查 屏幕录制 权限")
            return
        }
        log("开始圈选（\(reason)）：\(Int(screen.frame.width))×\(Int(screen.frame.height)) 屏，图 \(cg.width)×\(cg.height)")
        show(cg: cg, on: screen)
    }

    private func show(cg: CGImage, on screen: NSScreen) {
        previousApp = NSWorkspace.shared.frontmostApplication
        let w = OverlayWindow(contentRect: screen.frame, styleMask: .borderless, backing: .buffered, defer: false)
        w.setFrame(screen.frame, display: true)
        w.level = NSWindow.Level(rawValue: Int(CGWindowLevelForKey(.screenSaverWindow)))
        w.backgroundColor = .black
        w.isOpaque = true
        w.hasShadow = false
        w.sharingType = .none
        w.collectionBehavior = [.canJoinAllSpaces, .fullScreenAuxiliary]
        let v = LassoView(frame: NSRect(origin: .zero, size: screen.frame.size))
        v.image = NSImage(cgImage: cg, size: screen.frame.size)
        v.cgImage = cg
        v.isHeld = isHeld
        v.onFinish = { [weak self] png, size in self?.close(); self?.onDone?(png, size) }
        v.onCancel = { [weak self] in self?.close(); self?.onCancel?() }
        w.contentView = v
        window = w
        NSApp.activate(ignoringOtherApps: true)
        w.makeKeyAndOrderFront(nil)
        w.makeFirstResponder(v)
        if isHeld() { v.beginExternalStroke(at: NSEvent.mouseLocation) }
    }

    func cancel() {
        guard window != nil else { return }
        close()
        onCancel?()
    }

    private func close() {
        window?.orderOut(nil)
        window = nil
        previousApp?.activate()
        previousApp = nil
    }
}

final class OverlayWindow: NSWindow {
    override var canBecomeKey: Bool { true }
    override var canBecomeMain: Bool { true }
}

final class LassoView: NSView {
    var image: NSImage?
    var cgImage: CGImage?
    var isHeld: () -> Bool = { NSEvent.pressedMouseButtons & 1 != 0 }
    var onFinish: ((Data, CGSize) -> Void)?
    var onCancel: (() -> Void)?
    private var path: [CGPoint] = []
    private var drawing = false
    private var timer: Timer?

    override var acceptsFirstResponder: Bool { true }
    override func acceptsFirstMouse(for event: NSEvent?) -> Bool { true }

    override func draw(_ dirtyRect: NSRect) {
        image?.draw(in: bounds)
        NSColor.black.withAlphaComponent(0.25).setFill()
        bounds.fill()
        if path.count >= 2 {
            let p = NSBezierPath()
            p.move(to: path[0])
            for q in path.dropFirst() { p.line(to: q) }
            NSColor(calibratedRed: 0.95, green: 0.70, blue: 0.24, alpha: 1).setStroke()
            p.lineWidth = 2.5
            p.lineJoinStyle = .round
            p.stroke()
            NSColor(calibratedRed: 0.95, green: 0.70, blue: 0.24, alpha: 0.16).setFill()
            p.close()
            p.fill()
        }
        let hint = "按住手柄 L（或鼠标左键）随手画一圈　·　松手就按圈的形状抠图　·　S / Esc 取消"
        let attrs: [NSAttributedString.Key: Any] = [.font: NSFont.systemFont(ofSize: 13, weight: .medium), .foregroundColor: NSColor.white]
        let s = NSAttributedString(string: hint, attributes: attrs)
        let sz = s.size()
        let box = NSRect(x: bounds.midX - sz.width / 2 - 14, y: bounds.maxY - 64, width: sz.width + 28, height: 30)
        NSColor.black.withAlphaComponent(0.7).setFill()
        NSBezierPath(roundedRect: box, xRadius: 9, yRadius: 9).fill()
        s.draw(at: NSPoint(x: box.minX + 14, y: box.minY + 7))
    }

    func beginExternalStroke(at screenPoint: NSPoint) {
        guard let w = window else { return }
        path = [convert(w.convertPoint(fromScreen: screenPoint), from: nil)]
        drawing = true
        startTimer()
    }

    override func mouseDown(with event: NSEvent) {
        path = [convert(event.locationInWindow, from: nil)]
        drawing = true
        needsDisplay = true
        startTimer()
    }

    private func startTimer() {
        timer?.invalidate()
        let t = Timer(timeInterval: 1.0 / 120.0, repeats: true) { [weak self] t in
            guard let self, let w = self.window else { t.invalidate(); return }
            if !self.isHeld() {
                t.invalidate(); self.timer = nil
                if self.drawing { self.drawing = false; self.finishStroke() }
                return
            }
            let p = self.convert(w.convertPoint(fromScreen: NSEvent.mouseLocation), from: nil)
            if let last = self.path.last, hypot(p.x - last.x, p.y - last.y) < 2 { return }
            self.path.append(p)
            self.needsDisplay = true
        }
        RunLoop.main.add(t, forMode: .common)
        timer = t
    }

    override func mouseUp(with event: NSEvent) {
        // 手柄 L 还按着（鼠标抬起是别的原因）就继续画，交给计时器判断
        if isHeld() { return }
        timer?.invalidate(); timer = nil
        guard drawing else { return }
        drawing = false
        let p = convert(event.locationInWindow, from: nil)
        if let last = path.last, hypot(p.x - last.x, p.y - last.y) > 2 { path.append(p) }
        finishStroke()
    }

    private func finishStroke() {
        guard path.count >= 4, let cg = cgImage else { onCancel?(); return }
        let xs = path.map(\.x), ys = path.map(\.y)
        guard let minX = xs.min(), let maxX = xs.max(), let minY = ys.min(), let maxY = ys.max(),
              maxX - minX >= 8, maxY - minY >= 8 else { onCancel?(); return }
        let scale = CGFloat(cg.width) / bounds.width
        let pad: CGFloat = 2
        let rect = CGRect(x: minX - pad, y: minY - pad, width: maxX - minX + pad * 2, height: maxY - minY + pad * 2)
        let pxW = Int((rect.width * scale).rounded()), pxH = Int((rect.height * scale).rounded())
        guard pxW > 0, pxH > 0,
              let ctx = CGContext(data: nil, width: pxW, height: pxH, bitsPerComponent: 8, bytesPerRow: 0,
                                  space: CGColorSpaceCreateDeviceRGB(), bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue)
        else { onCancel?(); return }
        let poly = CGMutablePath()
        for (i, p) in path.enumerated() {
            let q = CGPoint(x: (p.x - rect.minX) * scale, y: (p.y - rect.minY) * scale)
            if i == 0 { poly.move(to: q) } else { poly.addLine(to: q) }
        }
        poly.closeSubpath()
        ctx.addPath(poly)
        ctx.clip()
        ctx.draw(cg, in: CGRect(x: -(rect.minX * scale), y: -(rect.minY * scale), width: CGFloat(cg.width), height: CGFloat(cg.height)))
        guard let out = ctx.makeImage(),
              let png = NSBitmapImageRep(cgImage: out).representation(using: .png, properties: [:]) else { onCancel?(); return }
        onFinish?(png, CGSize(width: pxW, height: pxH))
    }

    override func keyDown(with event: NSEvent) {
        if event.keyCode == 53 { timer?.invalidate(); onCancel?() } else { super.keyDown(with: event) }
    }
}
