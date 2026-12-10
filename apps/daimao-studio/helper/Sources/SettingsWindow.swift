import AppKit
import IOKit.hid
import AVFoundation
import ServiceManagement

/// 「新手教程 / 按键 / 手柄与校准 / 权限」一个窗口四页。按键设置写回工作台配置（helper 段），工作台设置页也能改同一份。
final class SettingsWindow: NSObject, NSWindowDelegate {
    enum Tab: Int, CaseIterable { case tutorial, keys, device, permissions }
    static let titles = ["新手教程", "按键", "手柄与校准", "权限"]

    private weak var app: AppDelegate?
    private let window: NSWindow
    private let tabs = NSSegmentedControl(labels: SettingsWindow.titles, trackingMode: .selectOne, target: nil, action: nil)
    private let scroll = NSScrollView()
    private var tab: Tab = .tutorial
    private var timer: Timer?
    // 按键测试
    private var keyCaps: [UInt8: NSTextField] = [:]
    private var testSeen: UInt8 = 0
    private var testEnds: Date?
    private var testNote: NSTextField?

    init(app: AppDelegate) {
        self.app = app
        window = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 640, height: 620),
                          styleMask: [.titled, .closable, .miniaturizable], backing: .buffered, defer: false)
        super.init()
        window.title = "AI品胜手柄助手"
        window.isReleasedWhenClosed = false
        window.delegate = self
        window.center()
        let root = NSView()
        window.contentView = root
        tabs.target = self
        tabs.action = #selector(tabChanged)
        tabs.translatesAutoresizingMaskIntoConstraints = false
        scroll.translatesAutoresizingMaskIntoConstraints = false
        scroll.hasVerticalScroller = true
        scroll.drawsBackground = false
        root.addSubview(tabs)
        root.addSubview(scroll)
        NSLayoutConstraint.activate([
            tabs.topAnchor.constraint(equalTo: root.topAnchor, constant: 14),
            tabs.centerXAnchor.constraint(equalTo: root.centerXAnchor),
            scroll.topAnchor.constraint(equalTo: tabs.bottomAnchor, constant: 10),
            scroll.leadingAnchor.constraint(equalTo: root.leadingAnchor),
            scroll.trailingAnchor.constraint(equalTo: root.trailingAnchor),
            scroll.bottomAnchor.constraint(equalTo: root.bottomAnchor),
        ])
    }

    func show(tab: Tab) {
        self.tab = tab
        tabs.selectedSegment = tab.rawValue
        rebuild()
        NSApp.activate(ignoringOtherApps: true)
        window.makeKeyAndOrderFront(nil)
        timer?.invalidate()
        let t = Timer(timeInterval: 1.0, repeats: true) { [weak self] _ in self?.tickRefresh() }
        RunLoop.main.add(t, forMode: .common)
        timer = t
    }

    func windowWillClose(_ notification: Notification) {
        timer?.invalidate(); timer = nil
        stopKeyTest()
        if tab == .tutorial { defaults.set(true, forKey: "tutorialShown") }
    }

    @objc private func tabChanged() {
        stopKeyTest()
        tab = Tab(rawValue: tabs.selectedSegment) ?? .tutorial
        rebuild()
    }

    /// 状态变了才重画（滑块、下拉框正在用时整页重画会把它们打断）
    private var shown = ""
    func refresh() {
        guard window.isVisible else { return }
        if signature() != shown { rebuild() }
    }

    private func tickRefresh() {
        guard window.isVisible else { return }
        if let end = testEnds, Date() > end { finishKeyTest() }
        refresh()
    }

    private func signature() -> String {
        guard let app else { return "" }
        let f = app.hid.lastFrame
        let common = "\(tab.rawValue)|\(app.hid.connected)|\(app.hid.live)|\(app.ownerHost)|\(app.wb.online)"
        switch tab {
        case .tutorial:
            return common + "|\(app.hid.inputMonitoringGranted)|\(Deliver.trusted)|\(CGPreflightScreenCaptureAccess())|\(VoiceRecorder.permission.rawValue)|\(app.keys.map.sorted { $0.key < $1.key }.map { $0.value.rawValue })|\(testEnds != nil)|\(testSeen)"
        case .keys:
            return common + "|\(app.keys.map.sorted { $0.key < $1.key }.map { $0.value.rawValue })|\(app.wb.mode)|\(app.wb.targetId)|\(app.wb.desktopTools.map(\.id))"
        case .device:
            let t = app.tuner
            return common + "|\(f?.calibrated ?? false)|\(f?.faults ?? 0)|\(t.pointerState ?? 9)|\(t.params ?? [])|\(t.dirty)|\(t.busy)|\(t.message)"
        case .permissions:
            return common + "|\(Deliver.trusted)|\(CGPreflightScreenCaptureAccess())|\(VoiceRecorder.permission.rawValue)|\(app.hid.needsInputMonitoring)|\(SMAppService.mainApp.status.rawValue)"
        }
    }

    // MARK: 排版小工具

    private func label(_ s: String, size: CGFloat = 13, weight: NSFont.Weight = .regular, color: NSColor = .labelColor) -> NSTextField {
        let l = NSTextField(wrappingLabelWithString: s)
        l.font = .systemFont(ofSize: size, weight: weight)
        l.textColor = color
        l.preferredMaxLayoutWidth = 560
        return l
    }

    private func title(_ s: String) -> NSTextField { label(s, size: 15, weight: .semibold) }
    private func note(_ s: String) -> NSTextField { label(s, size: 12, color: .secondaryLabelColor) }

    private func button(_ t: String, _ sel: Selector, tag: Int = 0) -> NSButton {
        let b = NSButton(title: t, target: self, action: sel)
        b.bezelStyle = .rounded
        b.tag = tag
        return b
    }

    private func row(_ views: [NSView], spacing: CGFloat = 10) -> NSStackView {
        let s = NSStackView(views: views)
        s.orientation = .horizontal
        s.alignment = .centerY
        s.spacing = spacing
        return s
    }

    private func status(_ ok: Bool, _ text: String) -> NSTextField {
        label((ok ? "✓ " : "✗ ") + text, color: ok ? .systemGreen : .systemOrange)
    }

    private func rebuild() {
        let stack = NSStackView()
        stack.orientation = .vertical
        stack.alignment = .leading
        stack.spacing = 12
        stack.edgeInsets = NSEdgeInsets(top: 8, left: 32, bottom: 28, right: 32)
        keyCaps = [:]
        shown = signature()
        switch tab {
        case .tutorial: buildTutorial(stack)
        case .keys: buildKeys(stack)
        case .device: buildDevice(stack)
        case .permissions: buildPermissions(stack)
        }
        let doc = FlippedView()
        doc.translatesAutoresizingMaskIntoConstraints = false
        stack.translatesAutoresizingMaskIntoConstraints = false
        doc.addSubview(stack)
        scroll.documentView = doc
        NSLayoutConstraint.activate([
            doc.widthAnchor.constraint(equalTo: scroll.contentView.widthAnchor),
            stack.topAnchor.constraint(equalTo: doc.topAnchor),
            stack.leadingAnchor.constraint(equalTo: doc.leadingAnchor),
            stack.trailingAnchor.constraint(equalTo: doc.trailingAnchor),
            stack.bottomAnchor.constraint(equalTo: doc.bottomAnchor),
        ])
    }

    // MARK: 新手教程

    private func buildTutorial(_ s: NSStackView) {
        guard let app else { return }
        s.addArrangedSubview(label("欢迎使用 AI品胜手柄", size: 20, weight: .bold))
        s.addArrangedSubview(note("助手常驻在屏幕右上角的菜单栏。手柄平时照常当鼠标用；在任何软件里按住 V 说话，话就打进去；长按 L 圈屏幕，截图贴给 AI。下面四步，大约两分钟。"))

        s.addArrangedSubview(title("① 打开四项权限"))
        s.addArrangedSubview(row([status(app.hid.inputMonitoringGranted, "输入监控（读手柄上的按键）"), button("去打开", #selector(grantInput))]))
        s.addArrangedSubview(row([status(Deliver.trusted, "辅助功能（往别的软件里打字、贴图、回车）"), button("去打开", #selector(grantAccessibility))]))
        s.addArrangedSubview(row([status(CGPreflightScreenCaptureAccess(), "屏幕录制（长按 L 圈屏幕）"), button("去打开", #selector(grantScreen))]))
        s.addArrangedSubview(row([status(VoiceRecorder.permission == .authorized, "麦克风（按住 V 说话）"), button("去打开", #selector(grantMic))]))
        s.addArrangedSubview(note("在系统设置里勾上「AI品胜手柄助手」。输入监控、屏幕录制勾完要退出助手再打开才生效（菜单栏图标 → 退出，再从「应用程序」里打开）。"))

        s.addArrangedSubview(title("② 接上手柄"))
        s.addArrangedSubview(deviceLine(app))
        s.addArrangedSubview(note(DeviceGuide.connect))

        s.addArrangedSubview(title("③ 认识四个键，测一下"))
        s.addArrangedSubview(keyCapsRow(app))
        let n = note(keyTestText())
        testNote = n
        s.addArrangedSubview(n)
        s.addArrangedSubview(row([button(testEnds == nil ? "测一下四个键" : "测试中…", #selector(startKeyTest))]))

        s.addArrangedSubview(title("④ 试一句"))
        s.addArrangedSubview(note("点下面的按钮打开「备忘录」，把光标放进一条新备忘录。按住手柄 V 说「明天下午三点开会」，松开后文字会打进去；再短按 L 就是回车。想换成 Claude Code、Cursor：菜单栏图标 → 派活目标。"))
        s.addArrangedSubview(row([button("打开备忘录试试", #selector(openNotes)), button("完成，以后不再自动弹出", #selector(finishTutorial))]))
    }

    private func deviceLine(_ app: AppDelegate) -> NSTextField {
        if !app.hid.connected { return status(false, "没找到手柄：用 USB 线接到电脑上") }
        if !app.hid.inputMonitoringGranted { return status(false, "已连接，但还没有「输入监控」权限，听不到按键（见第 ① 步）") }
        if app.ownerHost { return status(true, "已连接，正被工作台接管（第 5 档），助手让路") }
        return status(app.hid.live, app.hid.live ? "已连接，按键信号正常（只听，不抢鼠标）" : "已连接，还没收到按键信号")
    }

    private func keyCapsRow(_ app: AppDelegate) -> NSStackView {
        let caps: [NSView] = [Aikey.V, Aikey.L, Aikey.R, Aikey.S].map { k in
            let cap = NSTextField(labelWithString: Aikey.name(k))
            cap.font = .monospacedSystemFont(ofSize: 22, weight: .bold)
            cap.alignment = .center
            cap.wantsLayer = true
            cap.layer?.cornerRadius = 8
            cap.layer?.borderWidth = 1.5
            let seen = testSeen & k != 0
            cap.layer?.borderColor = (seen ? NSColor.systemGreen : NSColor.tertiaryLabelColor).cgColor
            cap.layer?.backgroundColor = (seen ? NSColor.systemGreen.withAlphaComponent(0.18) : NSColor.clear).cgColor
            cap.translatesAutoresizingMaskIntoConstraints = false
            cap.widthAnchor.constraint(equalToConstant: 54).isActive = true
            cap.heightAnchor.constraint(equalToConstant: 40).isActive = true
            keyCaps[k] = cap
            let desc = note((app.keys.map[k] ?? .none).label + (KeyMachine.isMouseKey(k) ? "\n（平时是鼠标\(k == Aikey.L ? "左" : "右")键）" : ""))
            desc.alignment = .center
            desc.preferredMaxLayoutWidth = 128
            let col = NSStackView(views: [cap, desc])
            col.orientation = .vertical
            col.alignment = .centerX
            col.spacing = 6
            col.translatesAutoresizingMaskIntoConstraints = false
            col.widthAnchor.constraint(equalToConstant: 132).isActive = true
            return col
        }
        let r = row(caps, spacing: 6)
        r.alignment = .top
        return r
    }

    private func keyTestText() -> String {
        if testEnds != nil { return "依次按一下手柄上的 V、L、R、S（测试时按键不会触发任何动作）…" }
        if testSeen == 0xF { return "四个键都好。" }
        if testSeen != 0 {
            let missing = Aikey.keys.filter { testSeen & $0 == 0 }.map(Aikey.name).joined(separator: "、")
            return "这些键没收到：\(missing)。旧板子的 S 键接线有问题（从没收到过），换板子或在「按键」页把取消挪到别的键。"
        }
        return "点「测一下四个键」，再依次按 V、L、R、S，按到的键会亮绿。"
    }

    @objc private func startKeyTest() {
        guard let app else { return }
        testSeen = 0
        testEnds = Date().addingTimeInterval(20)
        app.keyTest = { [weak self] k in
            guard let self else { return }
            self.testSeen |= k
            if let cap = self.keyCaps[k] {
                cap.layer?.borderColor = NSColor.systemGreen.cgColor
                cap.layer?.backgroundColor = NSColor.systemGreen.withAlphaComponent(0.18).cgColor
            }
            if self.testSeen == 0xF { self.finishKeyTest() }
        }
        rebuild()
    }

    private func finishKeyTest() {
        stopKeyTest()
        log("按键测试：收到 \(Aikey.keys.filter { testSeen & $0 != 0 }.map(Aikey.name))")
        rebuild()
    }

    private func stopKeyTest() {
        app?.keyTest = nil
        testEnds = nil
    }

    @objc private func openNotes() {
        if let url = NSWorkspace.shared.urlForApplication(withBundleIdentifier: "com.apple.Notes") {
            NSWorkspace.shared.openApplication(at: url, configuration: NSWorkspace.OpenConfiguration()) { _, _ in }
        }
    }

    @objc private func finishTutorial() {
        defaults.set(true, forKey: "tutorialShown")
        window.close()
    }

    // MARK: 按键

    private func buildKeys(_ s: NSStackView) {
        guard let app else { return }
        s.addArrangedSubview(title("后台时四个键做什么"))
        s.addArrangedSubview(note("这里改的是「菜单栏助手」的键位，存在工作台配置里；工作台网页在最前时按它自己的键位（工作台 → 设置 → 手柄）。L、R 平时是鼠标左右键：放在它们上的「跳转 / 换目标」要按住半秒才算，短按就是普通点击。"))
        if !app.wb.online { s.addArrangedSubview(status(false, "工作台服务没开，改不了（菜单里点「启动工作台服务」）")) }
        for k in [Aikey.V, Aikey.L, Aikey.R, Aikey.S] {
            let pop = NSPopUpButton(frame: .zero, pullsDown: false)
            pop.addItems(withTitles: HelperKeyAction.allCases.map(\.label))
            pop.selectItem(at: HelperKeyAction.allCases.firstIndex(of: app.keys.map[k] ?? .none) ?? 0)
            pop.tag = Int(k)
            pop.target = self
            pop.action = #selector(keyChanged(_:))
            pop.isEnabled = app.wb.online
            let name = label("\(Aikey.name(k)) 键", weight: .semibold)
            name.translatesAutoresizingMaskIntoConstraints = false
            name.widthAnchor.constraint(equalToConstant: 60).isActive = true
            s.addArrangedSubview(row([name, pop]))
        }
        s.addArrangedSubview(title("说完以后"))
        let mode = NSPopUpButton(frame: .zero, pullsDown: false)
        mode.addItems(withTitles: ["直接打原话", "先翻译成给 AI 的提示词"])
        mode.selectItem(at: app.wb.mode == "translate" ? 1 : 0)
        mode.target = self; mode.action = #selector(modeChanged(_:)); mode.isEnabled = app.wb.online
        s.addArrangedSubview(mode)
        s.addArrangedSubview(note("「先翻译」用工作台的翻译官把口语改写成清楚的任务；说「让 Cursor……」会自动派给 Cursor。翻译官没听懂时会反问，不会乱打。"))
        s.addArrangedSubview(title("派活目标"))
        let tools = app.wb.desktopTools
        let target = NSPopUpButton(frame: .zero, pullsDown: false)
        target.addItems(withTitles: tools.map(\.name))
        target.selectItem(at: tools.firstIndex { $0.id == app.target.id } ?? 0)
        target.target = self; target.action = #selector(targetChanged(_:)); target.isEnabled = app.wb.online
        s.addArrangedSubview(target)
        s.addArrangedSubview(note("「当前窗口」= 说话时哪个软件在最前就打进哪个，不切应用、不自动回车。别的目标会先切过去、点亮输入框再贴。目标列表在工作台设置里增删。"))
        s.addArrangedSubview(row([button("恢复默认键位", #selector(resetKeys))]))
        s.addArrangedSubview(title("没接手柄时的快捷键"))
        s.addArrangedSubview(note("⌃⌥S 圈选截图　⌃⌥V 贴图 / 发送　⌃⌥Y 开始 / 结束说话　⌃⌥D 跳到派活目标"))
    }

    @objc private func keyChanged(_ sender: NSPopUpButton) {
        let a = HelperKeyAction.allCases[sender.indexOfSelectedItem]
        app?.wb.saveHelper(["keys": [Aikey.name(UInt8(sender.tag)): a.rawValue]])
    }

    @objc private func modeChanged(_ sender: NSPopUpButton) {
        app?.wb.saveHelper(["mode": sender.indexOfSelectedItem == 1 ? "translate" : "raw"])
    }

    @objc private func targetChanged(_ sender: NSPopUpButton) {
        guard let tools = app?.wb.desktopTools, tools.indices.contains(sender.indexOfSelectedItem) else { return }
        app?.wb.saveHelper(["target": tools[sender.indexOfSelectedItem].id])
    }

    @objc private func resetKeys() {
        app?.wb.saveHelper(["keys": ["V": "talk", "L": "lasso-or-send", "R": "jump", "S": "cancel"]])
    }

    // MARK: 手柄与校准

    private func buildDevice(_ s: NSStackView) {
        guard let app else { return }
        let t = app.tuner
        let f = app.hid.lastFrame
        let canTalk = app.hid.live && !(f?.imuFault ?? true)
        if app.hid.live && t.params == nil && !t.busy { t.refresh() }

        s.addArrangedSubview(title("连接"))
        s.addArrangedSubview(deviceLine(app))
        if let f {
            s.addArrangedSubview(note("模式：\(f.ownerHost ? "被工作台接管（不当鼠标）" : "鼠标模式")　故障：\(DeviceGuide.faults(f.faults))"))
        }
        s.addArrangedSubview(note(DeviceGuide.connect))

        s.addArrangedSubview(title("无线配对"))
        s.addArrangedSubview(status(false, "这块板子只支持 USB 线连接"))
        for line in DeviceGuide.wireless { s.addArrangedSubview(note(line)) }

        s.addArrangedSubview(title("陀螺仪校准"))
        let g = DeviceGuide.gyroLine(frame: f, tuner: t)
        s.addArrangedSubview(status(g.ok, g.text))
        s.addArrangedSubview(note("光标自己慢慢飘、或插上后光标不动，就校准一次：把手柄平放在桌上别碰，点下面的按钮，大约 2 秒。手柄每次上电也会自己找静止的时机校准。"))
        let cal = button(t.busy && t.message.hasPrefix("校准中") ? "校准中…" : "重新校准", #selector(calibrate))
        cal.isEnabled = canTalk && !t.busy
        s.addArrangedSubview(row([cal]))

        s.addArrangedSubview(title("手感"))
        if let sens = t.sensitivity, let dz = t.deadzone, let inv = t.inverted {
            let slider = NSSlider(value: sens, minValue: 5, maxValue: 80, target: self, action: #selector(sensitivityChanged(_:)))
            slider.isContinuous = false
            slider.isEnabled = canTalk && !t.busy
            slider.translatesAutoresizingMaskIntoConstraints = false
            slider.widthAnchor.constraint(equalToConstant: 300).isActive = true
            s.addArrangedSubview(row([label("灵敏度", weight: .semibold), slider, label(String(format: "%.0f", sens))]))
            s.addArrangedSubview(note("手腕转 1° 光标走多少像素，出厂 28。太飘就调小，够不着屏幕边就调大。系统设置里的「鼠标跟踪速度」也会叠上去。"))
            let dzs = NSSlider(value: dz, minValue: 0, maxValue: 3, target: self, action: #selector(deadzoneChanged(_:)))
            dzs.isContinuous = false
            dzs.isEnabled = canTalk && !t.busy
            dzs.translatesAutoresizingMaskIntoConstraints = false
            dzs.widthAnchor.constraint(equalToConstant: 300).isActive = true
            s.addArrangedSubview(row([label("防抖", weight: .semibold), dzs, label(String(format: "%.1f", dz))]))
            s.addArrangedSubview(note("手抖时光标轻微乱晃就调大一点（出厂 0.7）；调太大细小移动会跟不上。"))
            let ix = NSButton(checkboxWithTitle: "左右反了", target: self, action: #selector(invertChanged(_:)))
            ix.state = inv.x ? .on : .off; ix.tag = 1; ix.isEnabled = canTalk && !t.busy
            let iy = NSButton(checkboxWithTitle: "上下反了", target: self, action: #selector(invertChanged(_:)))
            iy.state = inv.y ? .on : .off; iy.tag = 2; iy.isEnabled = canTalk && !t.busy
            s.addArrangedSubview(row([ix, iy]))
            let save = button(t.dirty ? "存到手柄（还没存）" : "存到手柄", #selector(saveParams))
            save.isEnabled = canTalk && !t.busy && t.dirty
            let reset = button("恢复出厂手感", #selector(restoreParams))
            reset.isEnabled = canTalk && !t.busy
            s.addArrangedSubview(row([save, reset]))
        } else {
            s.addArrangedSubview(note(app.hid.live ? "正在读手柄参数…" : "接上手柄后才能调"))
            if app.hid.live { s.addArrangedSubview(row([button("再读一次", #selector(readParams))])) }
        }
        if !t.message.isEmpty { s.addArrangedSubview(status(t.messageOK, t.message)) }

        s.addArrangedSubview(title("按键"))
        s.addArrangedSubview(note("四个键的作用在「按键」页改；这里可以重新测一遍四个键有没有反应。"))
        s.addArrangedSubview(row([button("测一下四个键", #selector(jumpToKeyTest)), button("打开日志", #selector(openLog))]))
    }

    @objc private func calibrate() { app?.tuner.calibrate() }
    @objc private func readParams() { app?.tuner.refresh(quiet: false) }
    @objc private func saveParams() { app?.tuner.save() }
    @objc private func restoreParams() { app?.tuner.restoreDefaults() }
    @objc private func sensitivityChanged(_ sender: NSSlider) {
        let v = sender.doubleValue.rounded()
        app?.tuner.apply({ AikeyConfig.withSensitivity($0, v) }, what: String(format: "灵敏度 %.0f", v))
    }
    @objc private func deadzoneChanged(_ sender: NSSlider) {
        let v = (sender.doubleValue * 10).rounded() / 10
        app?.tuner.apply({ AikeyConfig.withDeadzone($0, v) }, what: String(format: "防抖 %.1f", v))
    }
    @objc private func invertChanged(_ sender: NSButton) {
        guard let inv = app?.tuner.inverted else { return }
        let x = sender.tag == 1 ? sender.state == .on : inv.x
        let y = sender.tag == 2 ? sender.state == .on : inv.y
        app?.tuner.apply({ AikeyConfig.withInverted($0, x: x, y: y) }, what: "方向")
    }

    @objc private func jumpToKeyTest() { show(tab: .tutorial); startKeyTest() }
    @objc private func openLog() { NSWorkspace.shared.open(Log.shared.todayFile) }

    // MARK: 权限

    private func buildPermissions(_ s: NSStackView) {
        guard let app else { return }
        s.addArrangedSubview(title("权限"))
        s.addArrangedSubview(row([status(app.hid.inputMonitoringGranted, "输入监控：读手柄上的按键（不勾就听不到手柄）"), button("去打开", #selector(grantInput))]))
        s.addArrangedSubview(row([status(Deliver.trusted, "辅助功能：往别的软件里打字、贴图、回车、点亮输入框"), button("去打开", #selector(grantAccessibility))]))
        s.addArrangedSubview(row([status(CGPreflightScreenCaptureAccess(), "屏幕录制：长按 L 圈屏幕"), button("去打开", #selector(grantScreen))]))
        s.addArrangedSubview(row([status(VoiceRecorder.permission == .authorized, "麦克风：按住 V 说话（用电脑麦克风）"), button("去打开", #selector(grantMic))]))
        s.addArrangedSubview(note("这些都在 系统设置 → 隐私与安全性 里，勾上「AI品胜手柄助手」。屏幕录制要退出助手再打开才生效。助手是本机自签的，重新编译安装后系统可能要求重新勾一次。"))
        s.addArrangedSubview(title("开机"))
        let login = NSButton(checkboxWithTitle: "登录时自动启动助手", target: self, action: #selector(toggleLogin(_:)))
        login.state = SMAppService.mainApp.status == .enabled ? .on : .off
        s.addArrangedSubview(login)
        s.addArrangedSubview(note("工作台服务没开时，助手会在后台把它起起来（不弹浏览器）。"))
    }

    @objc private func grantAccessibility() {
        Deliver.promptTrust()
        NSWorkspace.shared.open(URL(string: "x-apple.systempreferences:com.apple.preference.security?Privacy_Accessibility")!)
    }
    @objc private func grantScreen() {
        CGRequestScreenCaptureAccess()
        NSWorkspace.shared.open(URL(string: "x-apple.systempreferences:com.apple.preference.security?Privacy_ScreenCapture")!)
    }
    @objc private func grantMic() {
        if VoiceRecorder.permission == .notDetermined {
            AVCaptureDevice.requestAccess(for: .audio) { _ in DispatchQueue.main.async { [weak self] in self?.rebuild() } }
        } else {
            NSWorkspace.shared.open(URL(string: "x-apple.systempreferences:com.apple.preference.security?Privacy_Microphone")!)
        }
    }
    @objc private func grantInput() {
        _ = IOHIDRequestAccess(kIOHIDRequestTypeListenEvent)
        NSWorkspace.shared.open(URL(string: "x-apple.systempreferences:com.apple.preference.security?Privacy_ListenEvent")!)
    }
    @objc private func toggleLogin(_ sender: NSButton) {
        do {
            if sender.state == .on { try SMAppService.mainApp.register() } else { try SMAppService.mainApp.unregister() }
        } catch {
            app?.hud.show("设置开机启动失败：\(error.localizedDescription)", .warn, hold: 4)
        }
    }
}

final class FlippedView: NSView { override var isFlipped: Bool { true } }
