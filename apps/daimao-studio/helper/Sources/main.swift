import AppKit
import AVFoundation
import Carbon.HIToolbox
import ServiceManagement

// AI品胜手柄助手：菜单栏常驻，在任何软件里用手柄——按住 V 说话打进去、长按 L 圈屏幕、R 跳到派活目标、S 取消。
// 大脑是工作台本机服务（127.0.0.1:8930）：密钥、模型、派活目标、按键设置都从那里来；助手是后台的耳朵和手。
// 工作台网页在最前（或接管了手柄）时助手让路，按键归网页。

let helperVersion = "1.0.0"
let defaults = UserDefaults.standard

final class AppDelegate: NSObject, NSApplicationDelegate, NSMenuDelegate {
    var statusItem: NSStatusItem!
    let hud = Hud()
    let hid = HidWatcher()
    let voice = VoiceRecorder()
    let lasso = Lasso()
    let server = ServerLauncher()
    lazy var tuner = DeviceTuner(hid: hid)
    var wb: Workbench!
    var keys = KeyMachine()
    var ownerHost = false
    var timers: [Timer] = []
    var autoStartTried = false
    var trustPrompted = false
    var settingsWindow: SettingsWindow?

    // 一次操作的状态
    var talkFrontApp: NSRunningApplication?
    var busy = false
    var shot: (png: Data, url: URL, at: Double)?
    var armed: (pid: pid_t, at: Double, label: String)?
    /// 教程里的按键测试：只报按键，不触发动作
    var keyTest: ((UInt8) -> Void)?
    private var testLast: UInt8 = 0

    var now: Double { Date().timeIntervalSince1970 }
    var yielding: Bool { shouldYield(pageFresh: wb.page.fresh, pageFocused: wb.page.focused, pageClaimed: wb.page.claimed, ownerHost: ownerHost) }
    var target: WBTool { wb.tool(wb.targetId).flatMap { $0.isDesktop ? $0 : nil } ?? WBTool.front }

    // MARK: 启动

    func applicationDidFinishLaunching(_ notification: Notification) {
        let port = Int(ProcessInfo.processInfo.environment["DAIMAO_PORT"] ?? "") ?? Workbench.defaultPort
        wb = Workbench(port: port)
        log("助手 \(helperVersion) 启动；工作台目录 \(Paths.appDir?.path ?? "（没写进来）")；端口 \(port)")

        statusItem = NSStatusBar.system.statusItem(withLength: NSStatusItem.squareLength)
        let menu = NSMenu()
        menu.delegate = self
        statusItem.menu = menu
        refreshIcon()

        wb.onChange = { [weak self] in
            guard let self else { return }
            self.keys.map = self.wb.helperKeys
            if self.wb.configLoaded { defaults.set(self.wb.autoStartServer, forKey: "autoStartServer") }
            self.refreshIcon()
            self.settingsWindow?.refresh()
        }
        hid.onFrame = { [weak self] f in self?.handle(frame: f) }
        tuner.onUpdate = { [weak self] in self?.settingsWindow?.refresh() }
        hid.onConnection = { [weak self] n in
            guard let self else { return }
            if n == 0 { self.keys.reset().forEach(self.perform); self.tuner.forget() }
            self.refreshIcon()
            self.settingsWindow?.refresh()
        }
        hid.start()

        voice.onLevel = { [weak self] p in if self?.voice.recording == true { self?.hud.level(p) } }
        lasso.isHeld = { [weak self] in
            guard let self else { return false }
            let lassoKeys = Aikey.keys.filter { self.keys.map[$0] == .lassoOrSend }.reduce(0, |)
            return NSEvent.pressedMouseButtons & 1 != 0 || self.keys.last & lassoKeys != 0
        }
        lasso.onDone = { [weak self] png, size in self?.lassoDone(png: png, size: size) }
        lasso.onCancel = { [weak self] in self?.hud.show("圈选取消了", .info, hold: 1.2) }
        lasso.onError = { [weak self] msg in self?.hud.show(msg, .warn, hold: 6); log(msg) }

        HotKeys.shared.register(keyCode: kVK_ANSI_S, id: 1) { [weak self] in self?.lasso.begin("⌃⌥S") }
        HotKeys.shared.register(keyCode: kVK_ANSI_V, id: 2) { [weak self] in self?.shortL(explicit: true) }
        HotKeys.shared.register(keyCode: kVK_ANSI_Y, id: 3) { [weak self] in self?.toggleVoice() }
        HotKeys.shared.register(keyCode: kVK_ANSI_D, id: 4) { [weak self] in self?.jumpToTarget() }

        let tick = Timer(timeInterval: 0.05, repeats: true) { [weak self] _ in
            guard let self else { return }
            self.keys.tick(at: self.now).forEach(self.perform)
        }
        let beat = Timer(timeInterval: 0.5, repeats: true) { [weak self] _ in self?.heartbeat() }
        for t in [tick, beat] { RunLoop.main.add(t, forMode: .common); timers.append(t) }
        heartbeat()

        log("权限：输入监控 \(hid.inputMonitoringGranted ? "有" : "没有")，辅助功能 \(Deliver.trusted ? "有" : "没有")，屏幕录制 \(CGPreflightScreenCaptureAccess() ? "有" : "没有")，麦克风 \(micText)")
        if !defaults.bool(forKey: "tutorialShown") {
            after(1.0) { [weak self] in self?.openSettings(tab: .tutorial) }
        }
    }

    func applicationWillTerminate(_ notification: Notification) {
        server.stop()
        log("助手退出")
    }

    var micText: String {
        switch VoiceRecorder.permission {
        case .authorized: return "有"
        case .notDetermined: return "还没问过"
        default: return "没有"
        }
    }

    func heartbeat() {
        let wasOnline = wb.online
        wb.heartbeat(version: helperVersion)
        // 第一次心跳失败：服务没开 → 按设置在后台起一个（不弹浏览器）
        after(1.6) { [weak self] in
            guard let self, !self.wb.online, !wasOnline, !self.autoStartTried else { return }
            self.autoStartTried = true
            let allow = defaults.object(forKey: "autoStartServer") as? Bool ?? true
            guard allow else { return }
            if let err = self.server.start(port: self.wb.port) { log("没能自动起工作台服务：\(err)") }
            else { self.hud.show("正在后台启动工作台服务…", .info, hold: 2.5) }
        }
    }

    // MARK: 手柄帧 → 动作

    func handle(frame f: AikeyFrame) {
        if ownerHost != f.ownerHost {
            ownerHost = f.ownerHost
            log(ownerHost ? "手柄被工作台接管：助手让路" : "手柄回到鼠标模式")
            refreshIcon()
        }
        if let test = keyTest {
            let pressed = f.buttons & ~testLast
            testLast = f.buttons
            for k in Aikey.keys where pressed & k != 0 { test(k) }
            _ = keys.feed(buttons: f.buttons, yield: true, at: now) // 测试期间的按键整次作废
            return
        }
        testLast = f.buttons
        let y = yielding
        let actions = keys.feed(buttons: f.buttons, yield: y, at: now)
        if !actions.isEmpty { log("按键 \(f.buttons) → \(actions)") }
        actions.forEach(perform)
    }

    func perform(_ a: KeyAction) {
        switch a {
        case .voiceStart: startVoice()
        case .voiceStop: stopVoice()
        case .voiceCancel:
            voice.cancel()
            hud.show("手柄断开了，这句不要了", .warn)
        case .lassoBegin:
            if ownerHost { hud.show("手柄正被工作台接管，没法画圈", .warn); return }
            lasso.begin("手柄长按")
        case .shortL: shortL(explicit: false)
        case .jump: jumpToTarget()
        case .cycle: cycleTarget()
        case .cancel: cancelAll()
        }
    }

    // MARK: 说话

    func toggleVoice() { voice.recording ? stopVoice() : startVoice() }

    func startVoice() {
        if busy { hud.show("上一句还在处理，稍等", .warn, hold: 1.5); return }
        if lasso.isOpen { return }
        talkFrontApp = NSWorkspace.shared.frontmostApplication
        if let err = voice.start() {
            hud.show(err, .warn, hold: 6)
            log("录不了音：\(err)")
            return
        }
        hud.show("在听…　松开 V 结束", .listening, hold: nil)
        refreshIcon()
    }

    func stopVoice() {
        guard let take = voice.stop() else { return }
        refreshIcon()
        log(String(format: "录音 %.1f 秒，峰值 %.3f（%@）", take.seconds, take.peak, take.mic))
        if take.seconds < Audio.minSeconds { hud.show("太短了：按住 V 说完再松开", .warn); return }
        if take.peak < Audio.silentPeak { hud.show("没录到声音（麦克风：\(take.mic)）", .warn, hold: 4); return }
        guard wb.online else { hud.show("工作台服务没开：菜单里点「启动工作台服务」", .warn, hold: 5); return }
        busy = true
        refreshIcon()
        hud.show("听懂中…", .info, hold: nil)
        wb.asr(pcm16k: take.pcm16k) { [weak self] r in
            guard let self else { return }
            switch r {
            case .failure(let e):
                self.finish(warn: e.message)
            case .success(let text):
                log("听：「\(text)」")
                if self.wb.mode == "translate" { self.translateThenDeliver(text) } else { self.deliver(text: text, toolId: self.wb.targetId) }
            }
        }
    }

    func translateThenDeliver(_ utterance: String) {
        hud.show("翻译中：\(preview(utterance))", .info, hold: nil)
        wb.translate(utterance) { [weak self] r in
            guard let self else { return }
            switch r {
            case .failure(let e): self.finish(warn: "翻译失败：\(e.message)")
            case .success(let done):
                log("译：[\(done.tag)] \(preview(done.text, 60))")
                if done.tag == "反问" {
                    self.finish(info: "翻译官想确认：\(done.text)", hold: 7)
                    return
                }
                let said = done.targetSaid ? done.target.flatMap { self.wb.tool($0) }.flatMap { $0.isDesktop ? $0.id : nil } : nil
                self.deliver(text: done.text, toolId: said ?? self.wb.targetId)
            }
        }
    }

    func deliver(text: String, toolId: String) {
        busy = true
        let tool = wb.tool(toolId).flatMap { $0.isDesktop ? $0 : nil } ?? WBTool.front
        guard Deliver.trusted else {
            Deliver.copy(text: text)
            if !trustPrompted { trustPrompted = true; Deliver.promptTrust() }
            finish(warn: "没有辅助功能权限，打不进去：文字已复制，按 ⌘V 粘贴")
            return
        }
        Deliver.bringFront(tool, fallback: talkFrontApp) { [weak self] r in
            guard let self else { return }
            switch r {
            case .failure(let e):
                Deliver.copy(text: text)
                self.finish(warn: "\(e.message)；文字已复制")
            case .success(let app):
                Deliver.paste(text: text)
                let label = tool.followsFront ? (app.localizedName ?? "当前窗口") : tool.name
                self.armed = (app.processIdentifier, self.now, label)
                log("已打进 \(label)：\(text.count) 个字")
                self.finish(ok: "已打进 \(label)：\(preview(text))　短按 L 发送", hold: 3.5)
            }
        }
    }

    func finish(ok: String? = nil, warn: String? = nil, info: String? = nil, hold: Double = 3) {
        busy = false
        refreshIcon()
        if let ok { hud.show(ok, .ok, hold: hold) }
        if let warn { hud.show(warn, .warn, hold: max(hold, 4.5)); log(warn) }
        if let info { hud.show(info, .info, hold: hold) }
    }

    // MARK: 圈选 / 贴图 / 发送

    func lassoDone(png: Data, size: CGSize) {
        try? FileManager.default.createDirectory(at: Paths.shotsDir, withIntermediateDirectories: true)
        let url = Paths.shotsDir.appendingPathComponent("shot-\(Paths.stamp()).png")
        try? png.write(to: url)
        Deliver.copy(png: png)
        shot = (png, url, now)
        log("圈好了 \(Int(size.width))×\(Int(size.height)) → \(url.lastPathComponent)")
        let to = target.followsFront ? "点哪儿贴哪儿" : "贴给 \(target.name)"
        hud.show("圈好了 \(Int(size.width))×\(Int(size.height))：短按 L \(to)（也已复制，可 ⌘V）", .ok, hold: 4.5)
    }

    func shortL(explicit: Bool) {
        let hasShot = shot.map { isFresh($0.at, now: now, window: shotWindow) } ?? false
        let armedOK = armed.map { isFresh($0.at, now: now, window: armedWindow) } ?? false
        let frontIsArmed = armed.map { NSWorkspace.shared.frontmostApplication?.processIdentifier == $0.pid } ?? false
        var action = decideShortL(hasShot: hasShot, armed: armedOK, frontIsArmedApp: frontIsArmed)
        if explicit && action == .none { action = .send } // ⌃⌥V 是明确要发送
        guard action != .none else { return }
        guard Deliver.trusted else {
            if !trustPrompted { trustPrompted = true; Deliver.promptTrust() }
            hud.show("没有辅助功能权限：贴图和发送都做不了", .warn, hold: 5)
            return
        }
        switch action {
        case .send:
            Deliver.pressReturn()
            log("短按 L：回车发送（\(armed?.label ?? "当前窗口")）")
            armed = nil
            hud.show("已发送", .ok, hold: 1.2)
        case .pasteShot:
            guard let s = shot else { return }
            let tool = target
            let pasteNow = { [weak self] (app: NSRunningApplication) in
                guard let self else { return }
                Deliver.paste(png: s.png)
                self.shot = nil
                let label = tool.followsFront ? (app.localizedName ?? "当前窗口") : tool.name
                self.armed = (app.processIdentifier, self.now, label)
                log("短按 L：图贴进 \(label)")
                self.hud.show("图已贴进 \(label)：再短按 L 发送", .ok, hold: 3)
            }
            if tool.followsFront {
                // 跟着前台：L 这一下本身就是鼠标点击，点哪儿贴哪儿
                after(0.12) { if let app = NSWorkspace.shared.frontmostApplication { pasteNow(app) } }
            } else {
                Deliver.bringFront(tool, fallback: nil) { [weak self] r in
                    switch r {
                    case .failure(let e): self?.hud.show(e.message, .warn, hold: 4)
                    case .success(let app): Deliver.focusInput(of: app) { msg in log("点亮输入框：\(msg)"); pasteNow(app) }
                    }
                }
            }
        case .none: break
        }
    }

    // MARK: 跳转 / 换目标 / 取消

    func jumpToTarget() {
        let tool = target
        if tool.followsFront {
            hud.show("派活目标是「当前窗口」，不用跳；菜单里可以换目标", .info, hold: 3)
            return
        }
        guard Deliver.trusted || !tool.bundleId.isEmpty else { return }
        Deliver.bringFront(tool, fallback: nil) { [weak self] r in
            guard let self else { return }
            switch r {
            case .failure(let e): self.hud.show(e.message, .warn, hold: 4)
            case .success(let app):
                guard Deliver.trusted else { self.hud.show("已切到 \(tool.name)（没有辅助功能权限，点不亮输入框）", .info); return }
                Deliver.focusInput(of: app) { msg in
                    log("跳到 \(tool.name)：\(msg)")
                    self.hud.show("已跳到 \(tool.name)", .ok, hold: 1.5)
                }
            }
        }
    }

    func cycleTarget() {
        let list = wb.desktopTools
        guard !list.isEmpty else { return }
        let i = list.firstIndex { $0.id == wb.targetId } ?? -1
        let next = list[(i + 1) % list.count]
        wb.saveHelper(["target": next.id]) { [weak self] err in
            self?.hud.show(err == nil ? "派活目标：\(next.name)" : "换目标失败：\(err!.message)", err == nil ? .ok : .warn, hold: 2)
        }
    }

    func cancelAll() {
        var what: [String] = []
        if lasso.isOpen { lasso.cancel(); what.append("圈选") }
        if voice.recording { voice.cancel(); refreshIcon(); what.append("录音") }
        if shot != nil { shot = nil; what.append("待贴的图") }
        if armed != nil { armed = nil; what.append("待发送") }
        hud.show(what.isEmpty ? "没有要取消的" : "已取消：" + what.joined(separator: "、"), .info, hold: 1.4)
    }

    func sendShotToWorkbench() {
        guard let s = shot else { hud.show("先长按 L 圈一块", .warn); return }
        wb.importImage(png: s.png, name: s.url.lastPathComponent) { [weak self] r in
            switch r {
            case .success: self?.hud.show("已送进工作台，成了当前作品", .ok)
            case .failure(let e): self?.hud.show("送进工作台失败：\(e.message)", .warn, hold: 4)
            }
        }
    }

    // MARK: 图标

    func refreshIcon() {
        let symbol: String
        if voice.recording { symbol = "mic.fill" }
        else if busy { symbol = "ellipsis.circle" }
        else if !hid.connected || !wb.online { symbol = "exclamationmark.triangle" }
        else if yielding { symbol = "rectangle.on.rectangle" }
        else { symbol = "computermouse.fill" }
        let img = NSImage(systemSymbolName: symbol, accessibilityDescription: "AI品胜手柄助手")
        img?.isTemplate = true
        statusItem.button?.image = img
        statusItem.button?.toolTip = "AI品胜手柄助手"
    }

    // MARK: 菜单

    func menuNeedsUpdate(_ menu: NSMenu) {
        menu.removeAllItems()
        if wb.online { wb.fetchState() }
        func info(_ t: String) { let i = NSMenuItem(title: t, action: nil, keyEquivalent: ""); i.isEnabled = false; menu.addItem(i) }
        func item(_ t: String, _ sel: Selector, _ key: String = "", on: Bool = false, enabled: Bool = true) {
            let i = NSMenuItem(title: t, action: sel, keyEquivalent: key)
            i.target = self; i.state = on ? .on : .off; i.isEnabled = enabled
            menu.addItem(i)
        }
        info("AI品胜手柄助手 \(helperVersion)")
        if !hid.connected { info("手柄：没找到（插上 USB 线）") }
        else if !hid.inputMonitoringGranted { info("手柄：没有「输入监控」权限，听不到按键") }
        else if ownerHost { info("手柄：被工作台接管中，助手让路") }
        else { info(hid.live ? "手柄：已连接 · 只听，不抢鼠标" : "手柄：已连接，等状态帧…") }
        info(wb.online ? "工作台服务：在线" : "工作台服务：没开")
        if !wb.online { item("启动工作台服务", #selector(startServer)) }
        if yielding && !ownerHost { info("工作台网页在最前：按键归它") }
        menu.addItem(.separator())

        let targets = NSMenu()
        for t in wb.desktopTools {
            let i = NSMenuItem(title: t.name, action: #selector(pickTarget(_:)), keyEquivalent: "")
            i.target = self; i.representedObject = t.id; i.state = t.id == target.id ? .on : .off
            i.isEnabled = wb.online
            targets.addItem(i)
        }
        let ti = NSMenuItem(title: "派活目标：\(target.name)", action: nil, keyEquivalent: "")
        ti.submenu = targets
        menu.addItem(ti)

        let modes = NSMenu()
        for (id, name) in [("raw", "直接打原话"), ("translate", "先翻译成给 AI 的提示词")] {
            let i = NSMenuItem(title: name, action: #selector(pickMode(_:)), keyEquivalent: "")
            i.target = self; i.representedObject = id; i.state = wb.mode == id ? .on : .off; i.isEnabled = wb.online
            modes.addItem(i)
        }
        let mi = NSMenuItem(title: "说完以后：\(wb.mode == "translate" ? "先翻译" : "直接打原话")", action: nil, keyEquivalent: "")
        mi.submenu = modes
        menu.addItem(mi)

        let keyMenu = NSMenu()
        for k in [Aikey.V, Aikey.L, Aikey.R, Aikey.S] {
            let sub = NSMenu()
            for a in HelperKeyAction.allCases {
                let i = NSMenuItem(title: a.label, action: #selector(pickKey(_:)), keyEquivalent: "")
                i.target = self; i.representedObject = [Aikey.name(k), a.rawValue]
                i.state = keys.map[k] == a ? .on : .off; i.isEnabled = wb.online
                sub.addItem(i)
            }
            let ki = NSMenuItem(title: "\(Aikey.name(k)) 键：\((keys.map[k] ?? .none).label)", action: nil, keyEquivalent: "")
            ki.submenu = sub
            keyMenu.addItem(ki)
        }
        let kmi = NSMenuItem(title: "按键设置", action: nil, keyEquivalent: "")
        kmi.submenu = keyMenu
        menu.addItem(kmi)
        menu.addItem(.separator())

        item("圈选截图　⌃⌥S", #selector(menuLasso))
        item("贴图 / 发送　⌃⌥V", #selector(menuSend))
        item(voice.recording ? "结束说话　⌃⌥Y" : "开始说话　⌃⌥Y", #selector(menuVoice))
        item("跳到派活目标　⌃⌥D", #selector(menuJump), enabled: !target.followsFront)
        item("把刚圈的图送进工作台", #selector(menuShotToWorkbench), enabled: shot != nil && wb.online)
        menu.addItem(.separator())

        item("新手教程…", #selector(menuTutorial))
        item("手柄、校准与权限…", #selector(menuSettings))
        item("打开工作台", #selector(openWorkbench), enabled: wb.online)
        item("打开日志", #selector(openLog))
        item("登录时自动启动", #selector(toggleLogin), on: SMAppService.mainApp.status == .enabled)
        menu.addItem(.separator())
        item("退出助手", #selector(quit), "q")
    }

    @objc func startServer() {
        if let err = server.start(port: wb.port) { hud.show(err, .warn, hold: 5) } else { hud.show("正在后台启动工作台服务…", .info) }
    }
    @objc func pickTarget(_ sender: NSMenuItem) {
        guard let id = sender.representedObject as? String else { return }
        wb.saveHelper(["target": id]) { [weak self] err in if let err { self?.hud.show(err.message, .warn) } }
    }
    @objc func pickMode(_ sender: NSMenuItem) {
        guard let id = sender.representedObject as? String else { return }
        wb.saveHelper(["mode": id]) { [weak self] err in if let err { self?.hud.show(err.message, .warn) } }
    }
    @objc func pickKey(_ sender: NSMenuItem) {
        guard let pair = sender.representedObject as? [String], pair.count == 2 else { return }
        wb.saveHelper(["keys": [pair[0]: pair[1]]]) { [weak self] err in if let err { self?.hud.show(err.message, .warn) } }
    }
    @objc func menuLasso() { after(0.25) { [weak self] in self?.lasso.begin("菜单") } }
    @objc func menuSend() { shortL(explicit: true) }
    @objc func menuVoice() { toggleVoice() }
    @objc func menuJump() { jumpToTarget() }
    @objc func menuShotToWorkbench() { sendShotToWorkbench() }
    @objc func menuTutorial() { openSettings(tab: .tutorial) }
    @objc func menuSettings() { openSettings(tab: .device) }
    @objc func openWorkbench() {
        let p = Process()
        p.executableURL = URL(fileURLWithPath: "/usr/bin/open")
        p.arguments = ["-na", "Google Chrome", "--args", "--app=\(wb.base.absoluteString)/"]
        do { try p.run() } catch { NSWorkspace.shared.open(wb.base) }
    }
    @objc func openLog() { NSWorkspace.shared.open(Log.shared.todayFile) }
    @objc func toggleLogin() {
        do {
            if SMAppService.mainApp.status == .enabled { try SMAppService.mainApp.unregister() } else { try SMAppService.mainApp.register() }
        } catch { hud.show("设置开机启动失败：\(error.localizedDescription)", .warn, hold: 4) }
    }
    @objc func quit() { NSApp.terminate(nil) }

    func openSettings(tab: SettingsWindow.Tab) {
        if settingsWindow == nil { settingsWindow = SettingsWindow(app: self) }
        settingsWindow?.show(tab: tab)
    }

    // MARK: 状态 / 测试入口

    func statusJSON() -> [String: Any] {
        [
            "version": helperVersion,
            "hid": ["devices": hid.devices, "live": hid.live, "ownerHost": ownerHost, "buttons": Int(hid.lastFrame?.buttons ?? 0),
                    "faults": Int(hid.lastFrame?.faults ?? 0), "needsInputMonitoring": hid.needsInputMonitoring],
            "server": ["online": wb.online, "page": ["fresh": wb.page.fresh, "focused": wb.page.focused, "claimed": wb.page.claimed],
                       "startedByHelper": server.running],
            "gyro": ["calibrated": hid.lastFrame?.calibrated ?? false, "imuFault": hid.lastFrame?.imuFault ?? false,
                     "pointerState": Int(tuner.pointerState ?? 255), "sensitivity": tuner.sensitivity ?? 0, "dirty": tuner.dirty, "message": tuner.message],
            "permissions": ["inputMonitoring": hid.inputMonitoringGranted, "accessibility": Deliver.trusted, "screenRecording": CGPreflightScreenCaptureAccess(), "microphone": micText],
            "target": target.id, "mode": wb.mode, "yield": yielding,
            "keys": Dictionary(uniqueKeysWithValues: Aikey.keys.map { (Aikey.name($0), (keys.map[$0] ?? .none).rawValue) }),
            "recording": voice.recording, "busy": busy, "hasShot": shot != nil, "armed": armed?.label ?? "",
        ]
    }

    func application(_ application: NSApplication, open urls: [URL]) {
        for url in urls where url.scheme == "aipinsheng-helper" {
            let host = url.host ?? ""
            let q = Dictionary(uniqueKeysWithValues: (URLComponents(url: url, resolvingAgainstBaseURL: false)?.queryItems ?? []).map { ($0.name, $0.value ?? "") })
            switch host {
            case "lasso": lasso.begin("链接")
            case "tutorial": openSettings(tab: .tutorial)
            case "settings": openSettings(tab: .device)
            case "status":
                if let data = try? JSONSerialization.data(withJSONObject: statusJSON(), options: [.prettyPrinted, .sortedKeys]) {
                    try? data.write(to: Paths.statusFile)
                }
            default:
                // 会动键盘 / 剪贴板的入口只在自测时打开（defaults write local.aipinsheng.helper testHooks -bool true），
                // 免得别的网页用链接让助手往前台软件里打字
                guard defaults.bool(forKey: "testHooks") else { log("忽略链接 \(host)：testHooks 没开"); continue }
                testHook(host, q)
            }
        }
    }

    func testHook(_ host: String, _ q: [String: String]) {
        log("测试入口：\(host) \(q.keys.sorted())")
        switch host {
        case "frame":
            // 模拟一帧手柄状态：b=按键位，owner=1 表示被接管
            handle(frame: AikeyFrame(type: 0x80, ownerHost: q["owner"] == "1", buttons: UInt8(q["b"] ?? "0") ?? 0, faults: 0))
        case "say": deliver(text: q["text"] ?? "", toolId: q["tool"] ?? wb.targetId)
        case "asr-file":
            guard let path = q["path"], let wav = FileManager.default.contents(atPath: path), wav.count > 44 else { log("asr-file：读不到文件"); return }
            // 只认 16 bit 单声道 WAV：跳过 44 字节头，按文件里的采样率送
            let rate = wav.subdata(in: 24..<28).withUnsafeBytes { $0.load(as: UInt32.self) }
            let samples: [Float] = wav.subdata(in: 44..<wav.count).withUnsafeBytes { raw in
                raw.bindMemory(to: Int16.self).map { Float($0) / 32768 }
            }
            let pcm = Audio.resample(samples, from: Double(rate))
            wb.asr(pcm16k: pcm) { [weak self] r in
                switch r {
                case .success(let text):
                    log("asr-file 听：「\(text)」")
                    if q["deliver"] == "1" { self?.deliver(text: text, toolId: self?.wb.targetId ?? "frontmost") }
                    else { self?.hud.show("听：\(preview(text, 40))", .ok, hold: 3) }
                case .failure(let e): log("asr-file 失败：\(e.message)")
                }
            }
        case "hud": hud.show(q["text"] ?? "测试", .info, hold: 2)
        case "calibrate": tuner.calibrate()
        case "read-params": tuner.refresh(quiet: false)
        default: log("没有这个测试入口：\(host)")
        }
    }
}

// MARK: - 入口

if CommandLine.arguments.contains("--selftest") {
    exit(SelfTest.run())
}
if CommandLine.arguments.contains("--echo-log") { Log.shared.echo = true }

let app = NSApplication.shared
let delegate = AppDelegate()
app.delegate = delegate
app.setActivationPolicy(.accessory)
app.run()
