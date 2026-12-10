import Foundation

extension WBError {
    init(_ message: String) { self.init(message: message, kind: "device", offline: false) }
}

/// 配置通道（报告 3）的调用方：发命令、按事务号对回复、超时报错；记住手柄当前的指向参数。
/// 固件只核会话号，不用接管手柄，工作台网页在不在都能调。
final class DeviceTuner {
    private let hid: HidWatcher
    var onUpdate: (() -> Void)?
    private(set) var params: [UInt8]?
    private(set) var pointerState: UInt8?
    /// 改了参数还没「存到手柄」：重插或重启后会回到存过的值
    private(set) var dirty = false
    private(set) var busy = false
    private(set) var message = ""
    private(set) var messageOK = true
    private var pending: [UInt32: (Result<AikeyConfig.Reply, WBError>) -> Void] = [:]

    init(hid: HidWatcher) {
        self.hid = hid
        hid.onConfigReply = { [weak self] r in self?.receive(r) }
    }

    var sensitivity: Double? { params.map(AikeyConfig.sensitivity) }
    var deadzone: Double? { params.map(AikeyConfig.deadzone) }
    var inverted: (x: Bool, y: Bool)? { params.map(AikeyConfig.inverted) }

    func forget() {
        params = nil; pointerState = nil; dirty = false; busy = false; message = ""
        pending.removeAll()
    }

    private func say(_ text: String, ok: Bool) {
        message = text; messageOK = ok
        onUpdate?()
    }

    private func send(_ op: UInt8, payload: [UInt8] = [], retried: Bool = false, done: @escaping (Result<AikeyConfig.Reply, WBError>) -> Void) {
        switch hid.sendConfig(op: op, payload: payload) {
        case .failure(let e): done(.failure(e))
        case .success(let tx):
            pending[tx] = done
            after(1.5) { [weak self] in
                guard let self, let cb = self.pending.removeValue(forKey: tx) else { return }
                // 还没试通过：换一种输出报告格式（带 / 不带报告号）再发一次
                if !self.hid.configFormatConfirmed && !retried {
                    self.hid.prefixReportID.toggle()
                    log("配置命令 0x\(String(op, radix: 16)) 没回，换成\(self.hid.prefixReportID ? "带" : "不带")报告号再试")
                    self.send(op, payload: payload, retried: true, done: cb)
                    return
                }
                cb(.failure(WBError("手柄没回话（这块板子的固件可能还没有配置通道）")))
            }
        }
    }

    private func receive(_ r: AikeyConfig.Reply) {
        if r.op >= AikeyConfig.get && r.op <= AikeyConfig.defaults && r.op != 0x14 && r.op != 0x15 {
            params = r.params
        }
        pointerState = r.pointerState
        if let cb = pending.removeValue(forKey: r.tx) {
            cb(r.ok ? .success(r) : .failure(WBError(r.codeText)))
        } else {
            onUpdate?()
        }
    }

    /// 读一次当前参数和校准状态
    func refresh(quiet: Bool = true) {
        send(AikeyConfig.get) { [weak self] r in
            guard let self else { return }
            if case .failure(let e) = r, !quiet { self.say("读不到手柄参数：\(e.message)", ok: false) } else { self.onUpdate?() }
        }
    }

    /// 重新校准陀螺仪零点：手柄要静止约 1.2 秒；每 0.3 秒问一次状态，最多等 10 秒
    func calibrate() {
        guard !busy else { return }
        busy = true
        say("校准中：把手柄平放在桌上，别碰它…", ok: true)
        log("陀螺仪校准：开始")
        send(AikeyConfig.calibrate) { [weak self] r in
            guard let self else { return }
            if case .failure(let e) = r {
                self.busy = false
                self.say("校准没开始：\(e.message)", ok: false)
                log("陀螺仪校准：没开始（\(e.message)）")
                return
            }
            self.poll(started: Date())
        }
    }

    private func poll(started: Date) {
        after(0.3) { [weak self] in
            guard let self else { return }
            self.send(AikeyConfig.get) { r in
                let waited = Date().timeIntervalSince(started)
                if case .success(let rep) = r, rep.pointerState == 2, waited > 0.5 {
                    self.busy = false
                    self.say(String(format: "校准好了（用了 %.1f 秒）", waited), ok: true)
                    log(String(format: "陀螺仪校准：完成，%.1f 秒", waited))
                } else if waited > 10 {
                    self.busy = false
                    self.say("10 秒还没校准好：手柄一直在动？平放在桌上别碰，再点一次", ok: false)
                    log("陀螺仪校准：超时")
                } else {
                    self.onUpdate?()
                    self.poll(started: started)
                }
            }
        }
    }

    /// 改参数（立即生效，先不存）
    func apply(_ change: ([UInt8]) -> [UInt8], what: String) {
        guard let p = params, !busy else { say("还没读到手柄参数", ok: false); return }
        let next = change(p)
        guard next != p else { return }
        busy = true
        send(AikeyConfig.set, payload: next) { [weak self] r in
            guard let self else { return }
            self.busy = false
            switch r {
            case .success: self.dirty = true; self.say("\(what)：已生效，满意就点「存到手柄」", ok: true)
            case .failure(let e): self.say("\(what)没改成：\(e.message)", ok: false)
            }
            log("指向参数 \(what)：\(self.message)")
        }
    }

    func save() {
        guard !busy else { return }
        busy = true
        send(AikeyConfig.save) { [weak self] r in
            guard let self else { return }
            self.busy = false
            switch r {
            case .success: self.dirty = false; self.say("已存进手柄：拔插、重启都保留", ok: true)
            case .failure(let e): self.say("没存进去：\(e.message)", ok: false)
            }
            log("指向参数存盘：\(self.message)")
        }
    }

    func restoreDefaults() {
        guard !busy else { return }
        busy = true
        send(AikeyConfig.defaults) { [weak self] r in
            guard let self else { return }
            self.busy = false
            switch r {
            case .success: self.dirty = true; self.say("已恢复出厂手感（还没存，点「存到手柄」才保留）", ok: true)
            case .failure(let e): self.say("没恢复成：\(e.message)", ok: false)
            }
        }
    }
}

/// 手柄页上的说明文字：只写这块板子（E24 有线版、link 固件）真做得到的事
enum DeviceGuide {
    static let connect = "现在这版手柄（E24）走 USB 线：插上就能用，不用配对。助手只读按键，不抢鼠标；第一次读手柄时系统可能要「输入监控」权限。"

    static let wireless = [
        "这块板子的固件里还没有蓝牙，所以现在没有「配对」这一步，只能插线用。",
        "无线版固件（规划里的 M4）做好后，这里会出现：配对新手柄、换一台电脑、忘记配对。",
        "参考设计已经定了：蓝牙名「AIKEY-xxxxxx」、免输配对码、只记一台电脑；插 USB 线时可以清掉配对。",
    ]

    static func faults(_ f: UInt8) -> String {
        var out: [String] = []
        if f & 1 != 0 { out.append("陀螺仪没响应") }
        if f & 2 != 0 { out.append("麦克风采集出错") }
        return out.isEmpty ? "无" : out.joined(separator: "、")
    }

    static func gyroLine(frame: AikeyFrame?, tuner: DeviceTuner) -> (ok: Bool, text: String) {
        guard let f = frame else { return (false, "陀螺仪：手柄没连上") }
        if f.imuFault { return (false, "陀螺仪没响应：光标不会动，也校准不了。拔线重插；还不行多半是陀螺仪芯片供电或焊接问题") }
        if let s = tuner.pointerState { return (s == 2, "陀螺仪：" + AikeyConfig.stateText(s)) }
        return (f.calibrated, f.calibrated ? "陀螺仪：已校准" : "陀螺仪：还没校准（放平别动一会儿就好）")
    }
}
