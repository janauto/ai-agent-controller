import Foundation
import CoreGraphics

/// `AIPinshengHelper --selftest`：只测纯逻辑（帧解析、按键状态机、让路、短按 L、麦克风挑选、重采样、SSE），不碰硬件和网络。
enum SelfTest {
    private static var failed = 0
    private static var passed = 0

    private static func check(_ cond: Bool, _ name: String, file: String = #file, line: Int = #line) {
        if cond { passed += 1 } else { failed += 1; print("✗ \(name)（\((file as NSString).lastPathComponent):\(line)）") }
    }

    static func run() -> Int32 {
        frames(); config(); keys(); customKeys(); yielding(); shortL(); mics(); audio(); sse(); geometry()
        print(failed == 0 ? "自测通过：\(passed) 项" : "自测失败：\(failed) 项不对，\(passed) 项通过")
        return failed == 0 ? 0 : 1
    }

    static func frames() {
        let f = Aikey.encode(ownerHost: false, buttons: Aikey.V | Aikey.L)
        check(Aikey.parse(f) == AikeyFrame(type: 0x80, ownerHost: false, buttons: 5, faults: 0), "状态帧解析")
        check(Aikey.parse([2] + f)?.buttons == 5, "带报告号前缀也能解析")
        var bad = f; bad[30] ^= 0xff
        check(Aikey.parse(bad) == nil, "CRC 不对丢掉")
        var v2 = f; v2[0] = 2
        check(Aikey.parse(v2) == nil, "版本不对丢掉")
        check(Aikey.parse(Array(f.prefix(20))) == nil, "长度不够丢掉")
        check(Aikey.parse(Aikey.encode(ownerHost: true, buttons: 0))?.ownerHost == true, "接管位")
        // 真板抓到的帧（README 2026-11-16）
        let real: [UInt8] = stride(from: 0, to: 64, by: 2).map { i in
            let hex = Array("01800000cb0c39e21800000010780b000000000500000000000000000000b4ef")
            return UInt8(String(hex[i...i + 1]), radix: 16)!
        }
        let rf = Aikey.parse(real)
        check(rf?.type == 0x80 && rf?.buttons == 0 && rf?.faults == 5 && rf?.ownerHost == false, "真板状态帧")
        check(rf?.session == 0xe2390ccb, "真板会话号（小端）")
        check(rf?.imuFault == true && rf?.calibrated == false, "真板故障位：陀螺仪")
    }

    static func config() {
        let req = AikeyConfig.request(op: AikeyConfig.calibrate, session: 0xe2390ccb, tx: 7)
        check(req.count == 32 && req[0] == 1 && req[1] == 0x13, "校准请求头")
        check(Array(req[4..<8]) == [0xcb, 0x0c, 0x39, 0xe2] && req[8] == 7, "会话号 / 事务号小端")
        let crc = Aikey.crc16(req, 30)
        check(req[30] == UInt8(crc & 0xff) && req[31] == UInt8(crc >> 8), "请求 CRC")
        // 拼一帧固件回复：出厂参数（灵敏度 28、死区 0.7、重力补偿）
        var r = [UInt8](repeating: 0, count: 32)
        r[0] = 1; r[1] = 0x90; r[2] = 0; r[3] = 2
        putLE32(&r, 4, 0xe2390ccb); putLE32(&r, 8, 9)
        let params: [UInt8] = [0xf0, 0x0a, 0xb4, 0x00, 30, 125, 7, 4, 15, 40, 70, 4, 0x24, 0, 0, 0]
        for (i, v) in params.enumerated() { r[12 + i] = v }
        let c = Aikey.crc16(r, 30); r[30] = UInt8(c & 0xff); r[31] = UInt8(c >> 8)
        let rep = AikeyConfig.parseReply([3] + r)
        check(rep?.op == 0x10 && rep?.ok == true && rep?.pointerState == 2 && rep?.tx == 9, "回复解析")
        check(rep.map { AikeyConfig.sensitivity($0.params) } == 28, "灵敏度 28")
        check(rep.map { abs(AikeyConfig.deadzone($0.params) - 0.7) < 0.001 } == true, "死区 0.7")
        let p2 = AikeyConfig.withSensitivity(params, 35.5)
        check(AikeyConfig.sensitivity(p2) == 35.5 && Array(p2[2...]) == Array(params[2...]), "只改灵敏度两字节")
        check(AikeyConfig.sensitivity(AikeyConfig.withSensitivity(params, 999)) == 200, "灵敏度封顶 200")
        let p3 = AikeyConfig.withInverted(params, x: true, y: false)
        check(p3[11] == 5 && AikeyConfig.inverted(p3).x && !AikeyConfig.inverted(p3).y, "反向位不动重力补偿位")
        var badR = r; badR[30] ^= 1
        check(AikeyConfig.parseReply(badR) == nil, "回复 CRC 不对丢掉")
        check(AikeyConfig.parseReply(Aikey.encode(buttons: 0)) == nil, "状态帧不当回复")
    }

    static func keys() {
        var m = KeyMachine()
        check(m.feed(buttons: Aikey.V, yield: false, at: 0) == [.voiceStart], "V 按下开始说话")
        check(m.feed(buttons: Aikey.V, yield: false, at: 0.1) == [], "V 按着不重复")
        check(m.feed(buttons: 0, yield: false, at: 1) == [.voiceStop], "V 松开结束")
        check(m.feed(buttons: Aikey.L, yield: false, at: 2) == [], "L 按下先不动作")
        check(m.feed(buttons: 0, yield: false, at: 2.2) == [.shortL], "L 短按")
        _ = m.feed(buttons: Aikey.L, yield: false, at: 3)
        check(m.tick(at: 3.3) == [], "L 0.3 秒还不算长按")
        check(m.tick(at: 3.46) == [.lassoBegin], "L 0.45 秒进圈选")
        check(m.tick(at: 3.6) == [], "圈选只触发一次")
        check(m.feed(buttons: 0, yield: false, at: 4) == [], "长按后松开不再算短按")
        _ = m.feed(buttons: Aikey.R, yield: false, at: 5)
        check(m.tick(at: 5.3) == [], "R 短按是右键，不跳")
        check(m.feed(buttons: 0, yield: false, at: 5.3) == [], "R 短按松开什么都不做")
        _ = m.feed(buttons: Aikey.R, yield: false, at: 6)
        check(m.tick(at: 6.5) == [.jump], "R 按住 0.5 秒跳转")
        _ = m.feed(buttons: 0, yield: false, at: 7)
        check(m.feed(buttons: Aikey.S, yield: false, at: 8) == [.cancel], "S 取消")
        _ = m.feed(buttons: 0, yield: false, at: 8.1)
        // 让路：按下时让路 → 整次作废
        check(m.feed(buttons: Aikey.V, yield: true, at: 9) == [], "让路时按 V 不说话")
        check(m.feed(buttons: 0, yield: false, at: 9.5) == [], "让路时按下的 V 松开也不补")
        check(m.feed(buttons: Aikey.L, yield: true, at: 10) == [], "让路时按 L")
        check(m.tick(at: 11) == [], "让路时按住 L 不进圈选")
        check(m.feed(buttons: 0, yield: false, at: 11.1) == [], "让路时按下的 L 松开不算短按")
        // 说到一半断开
        _ = m.feed(buttons: Aikey.V, yield: false, at: 12)
        check(m.reset() == [.voiceCancel], "说话中断开 → 丢掉")
        check(m.reset() == [], "空闲时断开没动作")
    }

    static func customKeys() {
        var m = KeyMachine(map: [Aikey.V: .cancel, Aikey.S: .talk, Aikey.R: .cycle, Aikey.L: .none])
        check(m.feed(buttons: Aikey.S, yield: false, at: 0) == [.voiceStart], "自定义：S 说话")
        check(m.feed(buttons: Aikey.S | Aikey.V, yield: false, at: 0.1) == [.cancel], "自定义：V 取消")
        check(m.feed(buttons: Aikey.V, yield: false, at: 0.2) == [.voiceStop], "自定义：S 松开结束")
        _ = m.feed(buttons: 0, yield: false, at: 0.3)
        _ = m.feed(buttons: Aikey.L, yield: false, at: 1)
        check(m.tick(at: 2) == [] && m.feed(buttons: 0, yield: false, at: 2) == [], "自定义：L 不用")
        _ = m.feed(buttons: Aikey.R, yield: false, at: 3)
        check(m.tick(at: 3.6) == [.cycle], "自定义：R 按住换目标")
        var j = KeyMachine(map: [Aikey.V: .jump, Aikey.S: .cycle])
        check(j.feed(buttons: Aikey.V, yield: false, at: 0) == [.jump], "非鼠标键上的跳转按下就算")
        check(j.feed(buttons: Aikey.V | Aikey.S, yield: false, at: 0.1) == [.cycle], "非鼠标键上的换目标按下就算")
        check(keyMap(from: ["V": "cancel", "L": "fly"])[Aikey.V] == .cancel, "从配置读键位")
        check(keyMap(from: ["L": "fly"])[Aikey.L] == .lassoOrSend, "认不出的动作回默认")
    }

    static func yielding() {
        check(shouldYield(pageFresh: true, pageFocused: true, pageClaimed: false, ownerHost: false), "页面在最前 → 让路")
        check(shouldYield(pageFresh: true, pageFocused: false, pageClaimed: true, ownerHost: false), "页面接管着 → 让路")
        check(!shouldYield(pageFresh: true, pageFocused: false, pageClaimed: false, ownerHost: false), "页面在后台 → 助手管")
        check(!shouldYield(pageFresh: false, pageFocused: true, pageClaimed: true, ownerHost: false), "页面状态过期不算")
        check(shouldYield(pageFresh: false, pageFocused: false, pageClaimed: false, ownerHost: true), "手柄被接管 → 让路")
    }

    static func shortL() {
        check(decideShortL(hasShot: true, armed: false, frontIsArmedApp: false) == .pasteShot, "有图先贴图")
        check(decideShortL(hasShot: false, armed: true, frontIsArmedApp: true) == .send, "刚打进去 → 发送")
        check(decideShortL(hasShot: false, armed: true, frontIsArmedApp: false) == .none, "换了软件就不替人回车")
        check(decideShortL(hasShot: false, armed: false, frontIsArmedApp: true) == .none, "平时就是普通点击")
        check(isFresh(100, now: 150, window: armedWindow), "90 秒内算刚打进去")
        check(!isFresh(100, now: 200, window: armedWindow), "超过 90 秒作废")
        check(!isFresh(nil, now: 1, window: 10), "没有就不算")
    }

    static func mics() {
        check(MicPick.pick(names: ["Held-key microphone", "MacBook Pro麦克风"], defaultIndex: 0) == 1, "内置优先，板载不用")
        check(MicPick.pick(names: ["Held-key microphone", "USB Mic"], defaultIndex: 0) == 1, "默认是板载 → 换别的")
        check(MicPick.pick(names: ["BlackHole 2ch", "USB Mic"], defaultIndex: 0) == 1, "默认是虚拟设备 → 换别的")
        check(MicPick.pick(names: ["Held-key microphone"], defaultIndex: 0) == nil, "只有板载 → 不录")
        check(MicPick.pick(names: ["Studio Mic", "外接"], defaultIndex: 1) == 1, "没有内置用系统默认")
    }

    static func audio() {
        let one = [Float](repeating: 0.5, count: 48000)
        let pcm = Audio.resample(one, from: 48000)
        check(pcm.count == 16000 * 2, "48k 一秒 → 16k 一秒")
        let first = pcm.withUnsafeBytes { $0.load(as: Int16.self) }
        check(first == 16000, "幅度换算")
        check(Audio.resample([], from: 48000).isEmpty, "空录音")
        check(abs(Audio.peak([0.1, -0.4, 0.2]) - 0.4) < 1e-6, "峰值取绝对值")
    }

    static func sse() {
        let text = "event: tag\ndata: {\"tag\":\"编程\"}\n\nevent: delta\ndata: {\"text\":\"写\"}\n\n: ping\n\nevent: done\ndata: {\"tag\":\"编程\",\"text\":\"写脚本\"}\n\n"
        let ev = parseSSE(text)
        check(ev.map(\.event) == ["tag", "delta", "done"], "SSE 事件顺序，注释行跳过")
        check(ev.last?.data == "{\"tag\":\"编程\",\"text\":\"写脚本\"}", "SSE 数据")
    }

    static func geometry() {
        check(captureRect(screenFrame: CGRect(x: 0, y: 0, width: 1512, height: 982), primaryHeight: 982) == CGRect(x: 0, y: 0, width: 1512, height: 982), "主屏坐标")
        check(captureRect(screenFrame: CGRect(x: 1512, y: 100, width: 1920, height: 1080), primaryHeight: 982) == CGRect(x: 1512, y: -198, width: 1920, height: 1080), "副屏左下原点换左上原点")
        check(preview("一二三四五六", 3) == "一二三…", "长文字截断")
    }
}
