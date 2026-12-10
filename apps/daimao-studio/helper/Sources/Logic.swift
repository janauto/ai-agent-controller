import Foundation
import CoreGraphics

// 纯逻辑：不碰 AppKit / IOKit / 网络，`--selftest` 直接测。
// 手柄协议与 public/js/aikey-frames.js 一致（固件 aikey_core/protocol.c）。

// MARK: - 手柄帧

struct AikeyFrame: Equatable {
    let type: UInt8
    /// 被工作台接管（HOST）时手柄不当鼠标，助手让路
    let ownerHost: Bool
    let buttons: UInt8
    let faults: UInt8
    /// 第 16 字节：1 = 有主机会话，2 = 麦克风上电，8 = 画图中，32 = 陀螺仪已校准
    var flags: UInt8 = 0
    /// 第 4..7 字节：会话号（小端）；配置通道（报告 3）的请求要带上它
    var session: UInt32 = 0
    var calibrated: Bool { flags & 32 != 0 }
    /// 故障位（第 19 字节）：1 陀螺仪，2 音频，4 振动（这版没装振动，常亮）
    var imuFault: Bool { faults & 1 != 0 }
    var audioFault: Bool { faults & 2 != 0 }
}

enum Aikey {
    static let L: UInt8 = 1   // 兼做鼠标左键
    static let R: UInt8 = 2   // 兼做鼠标右键
    static let V: UInt8 = 4
    static let S: UInt8 = 8
    static let keys: [UInt8] = [L, R, V, S]

    static func name(_ key: UInt8) -> String {
        switch key { case L: return "L"; case R: return "R"; case V: return "V"; case S: return "S"; default: return "?" }
    }

    static func crc16(_ b: [UInt8], _ n: Int) -> UInt16 {
        var crc: UInt16 = 0xffff
        for i in 0..<n {
            crc ^= UInt16(b[i]) << 8
            for _ in 0..<8 { crc = (crc & 0x8000) != 0 ? (crc << 1) ^ 0x1021 : crc << 1 }
        }
        return crc
    }

    /// 报告 2 的内容；可能带报告号前缀（33 字节、首字节 2）。版本 / 长度 / CRC 不对 → nil，不猜。
    static func parse(_ report: [UInt8]) -> AikeyFrame? {
        let b: [UInt8] = (report.count >= 33 && report[0] == 2) ? Array(report[1...32]) : Array(report.prefix(32))
        guard b.count == 32, b[0] == 1 else { return nil }
        let crc = crc16(b, 30)
        guard b[30] == UInt8(crc & 0xff), b[31] == UInt8(crc >> 8) else { return nil }
        return AikeyFrame(type: b[1], ownerHost: b[2] != 0, buttons: b[3], faults: b[19], flags: b[16], session: le32(b, 4))
    }

    /// 拼一帧「设备 → 主机」状态帧：只给自测用
    static func encode(ownerHost: Bool = false, buttons: UInt8, type: UInt8 = 0x80) -> [UInt8] {
        var b = [UInt8](repeating: 0, count: 32)
        b[0] = 1; b[1] = type; b[2] = ownerHost ? 1 : 0; b[3] = buttons
        let crc = crc16(b, 30)
        b[30] = UInt8(crc & 0xff); b[31] = UInt8(crc >> 8)
        return b
    }
}

func le32(_ b: [UInt8], _ i: Int) -> UInt32 { UInt32(b[i]) | UInt32(b[i + 1]) << 8 | UInt32(b[i + 2]) << 16 | UInt32(b[i + 3]) << 24 }
func putLE32(_ b: inout [UInt8], _ i: Int, _ v: UInt32) { for k in 0..<4 { b[i + k] = UInt8((v >> (8 * k)) & 0xff) } }

// MARK: - 配置通道（报告 3）：陀螺仪校准、指向参数
// 固件 aikey_core/include/devcfg.h：请求 [0]=1 [1]=op [4..7]=会话号 [8..11]=事务号 [12..27]=负载 [30..31]=CRC；
// 回复 [1]=op|0x80 [2]=结果码 [3]=指向状态（0 未校准 / 1 校准中 / 2 可用）[12..27]=当前参数。不用接管手柄，只核会话号。

enum AikeyConfig {
    static let get: UInt8 = 0x10, set: UInt8 = 0x11, save: UInt8 = 0x12, calibrate: UInt8 = 0x13, defaults: UInt8 = 0x16

    static func request(op: UInt8, session: UInt32, tx: UInt32, payload: [UInt8] = []) -> [UInt8] {
        var b = [UInt8](repeating: 0, count: 32)
        b[0] = 1; b[1] = op
        putLE32(&b, 4, session); putLE32(&b, 8, tx)
        for (i, v) in payload.prefix(16).enumerated() { b[12 + i] = v }
        let crc = Aikey.crc16(b, 30)
        b[30] = UInt8(crc & 0xff); b[31] = UInt8(crc >> 8)
        return b
    }

    struct Reply: Equatable {
        let op: UInt8, code: UInt8, pointerState: UInt8, session: UInt32, tx: UInt32
        let params: [UInt8]
        var ok: Bool { code == 0 }
        var codeText: String {
            switch code {
            case 0: return "好了"
            case 1: return "帧格式不对"
            case 2: return "会话号对不上（手柄刚重启？再试一次）"
            case 3: return "参数超出范围"
            case 4: return "存不进手柄"
            case 5: return "手柄正忙"
            default: return "这版固件不支持"
            }
        }
    }

    /// 回复帧；可能带报告号前缀（33 字节、首字节 3）
    static func parseReply(_ report: [UInt8]) -> Reply? {
        let b: [UInt8] = (report.count >= 33 && report[0] == 3) ? Array(report[1...32]) : Array(report.prefix(32))
        guard b.count == 32, b[0] == 1, b[1] & 0x80 != 0, (0x10...0x19).contains(b[1] & 0x7f) else { return nil }
        let crc = Aikey.crc16(b, 30)
        guard b[30] == UInt8(crc & 0xff), b[31] == UInt8(crc >> 8) else { return nil }
        return Reply(op: b[1] & 0x7f, code: b[2], pointerState: b[3], session: le32(b, 4), tx: le32(b, 8), params: Array(b[12..<28]))
    }

    /// 灵敏度：参数第 0..1 字节 = 每转 1° 多少像素 ×100（固件允许 1..200，出厂 28）
    static func sensitivity(_ p: [UInt8]) -> Double { p.count >= 2 ? Double(UInt16(p[0]) | UInt16(p[1]) << 8) / 100 : 0 }
    static func withSensitivity(_ p: [UInt8], _ v: Double) -> [UInt8] {
        var o = p
        let q = UInt16(max(1, min(200, v)) * 100 + 0.5)
        o[0] = UInt8(q & 0xff); o[1] = UInt8(q >> 8)
        return o
    }
    /// 防抖死区：第 6 字节 = 度/秒 ×10（0..5）
    static func deadzone(_ p: [UInt8]) -> Double { p.count > 6 ? Double(p[6]) / 10 : 0 }
    static func withDeadzone(_ p: [UInt8], _ v: Double) -> [UInt8] { var o = p; o[6] = UInt8(max(0, min(5, v)) * 10 + 0.5); return o }
    /// 第 11 字节 bit0 / bit1：左右 / 上下反向
    static func inverted(_ p: [UInt8]) -> (x: Bool, y: Bool) { p.count > 11 ? (p[11] & 1 != 0, p[11] & 2 != 0) : (false, false) }
    static func withInverted(_ p: [UInt8], x: Bool, y: Bool) -> [UInt8] {
        var o = p
        o[11] = (o[11] & ~3) | (x ? 1 : 0) | (y ? 2 : 0)
        return o
    }

    static func stateText(_ s: UInt8) -> String {
        switch s { case 0: return "还没校准（放平别动一会儿就好）"; case 1: return "校准中…别动"; case 2: return "已校准"; default: return "状态 \(s)" }
    }
}

// MARK: - 按键状态机

/// 后台四键可选的动作（与 server/config.mjs 的 HELPER_ACTIONS 一致）
enum HelperKeyAction: String, CaseIterable {
    case talk, lassoOrSend = "lasso-or-send", jump, cycle, cancel, none

    var label: String {
        switch self {
        case .talk: return "按住说话"
        case .lassoOrSend: return "长按圈选 · 短按贴图/发送"
        case .jump: return "跳到派活目标"
        case .cycle: return "换派活目标"
        case .cancel: return "取消"
        case .none: return "不用"
        }
    }
}

typealias KeyMap = [UInt8: HelperKeyAction]

let defaultKeyMap: KeyMap = [Aikey.V: .talk, Aikey.L: .lassoOrSend, Aikey.R: .jump, Aikey.S: .cancel]

func keyMap(from json: [String: Any]?) -> KeyMap {
    var m = defaultKeyMap
    for key in Aikey.keys {
        if let raw = json?[Aikey.name(key)] as? String, let a = HelperKeyAction(rawValue: raw) { m[key] = a }
    }
    return m
}

enum KeyAction: Equatable {
    case voiceStart, voiceStop, voiceCancel
    case lassoBegin       // 「长按圈选」键按住 ≥ 0.45 秒
    case shortL           // 「长按圈选 · 短按贴图/发送」键短按松开（贴不贴、发不发由 decideShortL 定）
    case jump             // 跳到派活目标
    case cycle            // 换下一个派活目标
    case cancel
}

/// 只看四键的边沿和按住时长，按 KeyMap 翻成动作；谁该处理（让路）由调用方算好传进来。
/// 让路时按下的键整次作废：松开也不补动作，免得在工作台里按的键松开时被助手接走。
/// L / R 兼做鼠标左右键，所以它们上面的「跳转 / 换目标」要按住 0.5 秒才算；V / S 不是鼠标键，按下就算。
struct KeyMachine {
    var map: KeyMap = defaultKeyMap
    var lassoHold = 0.45
    var mouseHold = 0.5
    private(set) var last: UInt8 = 0
    private(set) var ignored: UInt8 = 0
    private var downAt: [UInt8: Double] = [:]
    private var fired: UInt8 = 0          // 这次按下已经触发过长按动作
    private(set) var talkKey: UInt8 = 0   // 正在按住说话的那个键

    init(map: KeyMap = defaultKeyMap) { self.map = map }

    static func isMouseKey(_ key: UInt8) -> Bool { key == Aikey.L || key == Aikey.R }

    var voiceActive: Bool { talkKey != 0 }

    mutating func feed(buttons: UInt8, yield: Bool, at t: Double) -> [KeyAction] {
        var out: [KeyAction] = []
        let pressed = buttons & ~last
        let released = last & ~buttons
        last = buttons
        for key in Aikey.keys where pressed & key != 0 {
            if yield { ignored |= key; continue }
            downAt[key] = t
            fired &= ~key
            switch map[key] ?? .none {
            case .talk:
                if talkKey == 0 { talkKey = key; out.append(.voiceStart) }
            case .cancel: out.append(.cancel)
            case .jump: if !Self.isMouseKey(key) { fired |= key; out.append(.jump) }
            case .cycle: if !Self.isMouseKey(key) { fired |= key; out.append(.cycle) }
            case .lassoOrSend, .none: break
            }
        }
        for key in Aikey.keys where released & key != 0 {
            if ignored & key != 0 { ignored &= ~key; continue }
            let wasFired = fired & key != 0
            downAt[key] = nil
            fired &= ~key
            switch map[key] ?? .none {
            case .talk: if talkKey == key { talkKey = 0; out.append(.voiceStop) }
            case .lassoOrSend: if !wasFired { out.append(.shortL) }
            default: break
            }
        }
        out += tick(at: t)
        return out
    }

    /// 50 ms 看门狗也调它：长按判定只看真实时长和当前按键状态
    mutating func tick(at t: Double) -> [KeyAction] {
        var out: [KeyAction] = []
        for key in Aikey.keys where last & key != 0 && fired & key == 0 && ignored & key == 0 {
            guard let d = downAt[key] else { continue }
            switch map[key] ?? .none {
            case .lassoOrSend where t - d >= lassoHold: fired |= key; out.append(.lassoBegin)
            case .jump where Self.isMouseKey(key) && t - d >= mouseHold: fired |= key; out.append(.jump)
            case .cycle where Self.isMouseKey(key) && t - d >= mouseHold: fired |= key; out.append(.cycle)
            default: break
            }
        }
        return out
    }

    /// 手柄断开：按着的键全部作废；正在说话 → 丢掉这段，不送识别
    mutating func reset() -> [KeyAction] {
        let wasTalking = voiceActive
        var fresh = KeyMachine(map: map)
        fresh.lassoHold = lassoHold
        fresh.mouseHold = mouseHold
        self = fresh
        return wasTalking ? [.voiceCancel] : []
    }
}

/// 助手什么时候让路：手柄被接管（HOST），或工作台页面在最前 / 接管着手柄（页面状态 4 秒内报过才算数）
func shouldYield(pageFresh: Bool, pageFocused: Bool, pageClaimed: Bool, ownerHost: Bool) -> Bool {
    if ownerHost { return true }
    return pageFresh && (pageFocused || pageClaimed)
}

// MARK: - 短按 L 做什么

enum ShortLAction: Equatable { case pasteShot, send, none }

/// L 同时是鼠标左键：平时点一下就是普通点击，助手不插手。
/// 只有两种情况接管这一下：刚圈好还没贴的图 → 贴；刚打进去还没发的话、而且前台还是那个软件 → 回车发送。
func decideShortL(hasShot: Bool, armed: Bool, frontIsArmedApp: Bool) -> ShortLAction {
    if hasShot { return .pasteShot }
    if armed && frontIsArmedApp { return .send }
    return .none
}

/// 「刚打进去」的有效期：超过就不再把 L 当发送键
let armedWindow: Double = 90
/// 圈好的图等多久没贴就作废
let shotWindow: Double = 180

func isFresh(_ at: Double?, now: Double, window: Double) -> Bool {
    guard let at else { return false }
    return now - at >= 0 && now - at <= window
}

// MARK: - 麦克风挑选

enum MicPick {
    /// 板载麦克风有固件闸门：不接管手柄就是全零，后台不用它
    static let gated = ["Held-key microphone", "AI KEY Mic POC"]
    static let virtualHints = ["BlackHole", "Aggregate", "聚合", "Microsoft Teams", "ZoomAudio", "Soundflower", "Loopback"]

    static func isGated(_ name: String) -> Bool { gated.contains { name.localizedCaseInsensitiveContains($0) } }
    static func isVirtual(_ name: String) -> Bool { virtualHints.contains { name.localizedCaseInsensitiveContains($0) } }
    static func isBuiltIn(_ name: String) -> Bool {
        name.contains("MacBook") || name.contains("内置") || name.localizedCaseInsensitiveContains("Built-in")
    }

    /// 内置 > 系统默认（不是板载 / 虚拟设备时）> 第一个正常的输入设备；都没有 → nil
    static func pick(names: [String], defaultIndex: Int?) -> Int? {
        if let i = names.firstIndex(where: { isBuiltIn($0) && !isGated($0) }) { return i }
        if let d = defaultIndex, names.indices.contains(d), !isGated(names[d]), !isVirtual(names[d]) { return d }
        return names.firstIndex { !isGated($0) && !isVirtual($0) }
    }
}

// MARK: - 音频

enum Audio {
    /// 线性重采样到 16 kHz，转 16 bit 小端 PCM（和旧版屏幕圈选一致）
    static func resample(_ input: [Float], from: Double, to: Double = 16000) -> Data {
        guard !input.isEmpty, from > 0 else { return Data() }
        let ratio = from / to
        let outCount = max(1, Int(Double(input.count) / ratio))
        var out = Data(capacity: outCount * 2)
        for i in 0..<outCount {
            let pos = Double(i) * ratio
            let i0 = Int(pos)
            let frac = Float(pos - Double(i0))
            let a = input[min(i0, input.count - 1)]
            let b = input[min(i0 + 1, input.count - 1)]
            let v = max(-1, min(1, a + (b - a) * frac))
            var s = Int16(v * 32000)
            withUnsafeBytes(of: &s) { out.append(contentsOf: $0) }
        }
        return out
    }

    static func peak(_ input: [Float]) -> Float { input.reduce(0) { max($0, abs($1)) } }

    /// 和工作台一样：峰值低于这个就当没声音，不送云端识别
    static let silentPeak: Float = 0.002
    static let minSeconds = 0.3
}

// MARK: - SSE

struct SSEEvent: Equatable { let event: String; let data: String }

func parseSSE(_ text: String) -> [SSEEvent] {
    text.replacingOccurrences(of: "\r\n", with: "\n").components(separatedBy: "\n\n").compactMap { block in
        var event = "message"
        var data: [String] = []
        for line in block.split(separator: "\n", omittingEmptySubsequences: true) {
            if line.hasPrefix(":") { continue }
            if line.hasPrefix("event:") { event = line.dropFirst(6).trimmingCharacters(in: .whitespaces) }
            else if line.hasPrefix("data:") { data.append(String(line.dropFirst(5)).trimmingCharacters(in: .whitespaces)) }
        }
        return data.isEmpty ? nil : SSEEvent(event: event, data: data.joined(separator: "\n"))
    }
}

// MARK: - 屏幕坐标

/// NSScreen.frame（左下原点）→ screencapture -R 要的全局坐标（左上原点，以主屏为准）
func captureRect(screenFrame f: CGRect, primaryHeight: CGFloat) -> CGRect {
    CGRect(x: f.origin.x, y: primaryHeight - (f.origin.y + f.height), width: f.width, height: f.height)
}

/// 文字太长时 HUD 里只放开头
func preview(_ text: String, _ n: Int = 24) -> String {
    let t = text.replacingOccurrences(of: "\n", with: " ")
    return t.count > n ? String(t.prefix(n)) + "…" : t
}
