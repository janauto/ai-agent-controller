import Foundation
import IOKit.hid
import IOKit

/// 只听手柄：VID 0xCAFE / PID 0x4031 的报告 2（10 Hz 状态帧 + 按键事件帧）。
/// 不发 HELLO / CLAIM，手柄照常当鼠标用；打开方式是非独占的（kIOHIDOptionsTypeNone），不抢工作台网页的 WebHID。
/// 改编自 11-18 版「屏幕圈选」的 HidWatcher。
final class HidWatcher {
    var onFrame: ((AikeyFrame) -> Void)?
    var onConnection: ((Int) -> Void)?
    /// 配置通道（报告 3）的回复
    var onConfigReply: ((AikeyConfig.Reply) -> Void)?

    private var manager: IOHIDManager?
    private(set) var devices = 0
    private(set) var lastFrameAt: Date?
    private(set) var lastFrame: AikeyFrame?
    private(set) var openResult: IOReturn = kIOReturnSuccess
    private var retrying = false
    private var badFrames = 0
    private var device: IOHIDDevice?
    private var nextTx: UInt32 = 1
    /// 输出报告要不要在数据前带报告号：Chrome / hidapi 在 macOS 上带（固件两种都收）。
    /// 收不到回复时由 DeviceTuner 换另一种再试一次，试通了就记住。
    var prefixReportID = true
    var configFormatConfirmed = false

    var connected: Bool { devices > 0 }
    /// 最近 1.5 秒收到过状态帧：设备在、而且报告真的在到
    var live: Bool { lastFrameAt.map { Date().timeIntervalSince($0) < 1.5 } ?? false }

    func start() {
        guard manager == nil else { return }
        let m = IOHIDManagerCreate(kCFAllocatorDefault, IOOptionBits(kIOHIDOptionsTypeNone))
        let match: [String: Any] = [kIOHIDVendorIDKey: 0xCAFE, kIOHIDProductIDKey: 0x4031]
        IOHIDManagerSetDeviceMatching(m, match as CFDictionary)
        let ctx = Unmanaged.passUnretained(self).toOpaque()

        IOHIDManagerRegisterDeviceMatchingCallback(m, { ctx, _, _, dev in
            guard let ctx else { return }
            let me = Unmanaged<HidWatcher>.fromOpaque(ctx).takeUnretainedValue()
            me.devices += 1
            me.device = dev
            log("手柄接上了（设备数 \(me.devices)）")
            me.onConnection?(me.devices)
        }, ctx)
        IOHIDManagerRegisterDeviceRemovalCallback(m, { ctx, _, _, _ in
            guard let ctx else { return }
            let me = Unmanaged<HidWatcher>.fromOpaque(ctx).takeUnretainedValue()
            me.devices = max(0, me.devices - 1)
            me.lastFrameAt = nil
            if me.devices == 0 { me.device = nil; me.lastFrame = nil }
            log("手柄拔掉了（设备数 \(me.devices)）")
            me.onConnection?(me.devices)
        }, ctx)
        IOHIDManagerRegisterInputReportCallback(m, { ctx, _, _, _, reportID, report, length in
            guard let ctx, reportID == 2 || reportID == 3, length >= 32 else { return }
            let me = Unmanaged<HidWatcher>.fromOpaque(ctx).takeUnretainedValue()
            let bytes = Array(UnsafeBufferPointer(start: report, count: length))
            if reportID == 3 {
                if let r = AikeyConfig.parseReply(bytes) {
                    if !me.configFormatConfirmed { me.configFormatConfirmed = true; log("配置通道通了（输出报告\(me.prefixReportID ? "带" : "不带")报告号）") }
                    me.onConfigReply?(r)
                } else { log("配置回复解析不了（\(length) 字节）") }
                return
            }
            guard let frame = Aikey.parse(bytes) else {
                me.badFrames += 1
                if me.badFrames == 1 || me.badFrames % 100 == 0 { log("丢掉 \(me.badFrames) 个坏帧（CRC / 版本不对）") }
                return
            }
            me.lastFrameAt = Date()
            me.lastFrame = frame
            me.onFrame?(frame)
        }, ctx)

        IOHIDManagerScheduleWithRunLoop(m, CFRunLoopGetMain(), CFRunLoopMode.commonModes.rawValue)
        manager = m
        open()
    }

    private func open() {
        guard let m = manager else { return }
        let r = IOHIDManagerOpen(m, IOOptionBits(kIOHIDOptionsTypeNone))
        openResult = r
        let found = IOHIDManagerCopyDevices(m).map { CFSetGetCount($0) } ?? 0
        if r == kIOReturnSuccess {
            log("手柄 HID 已打开（只听，不接管），设备数 \(found)")
            return
        }
        log(String(format: "手柄 HID 打不开：0x%08x，设备数 %d%@", r, found,
                   r == kIOReturnNotPermitted ? "（要在 系统设置 → 隐私与安全性 → 输入监控 里勾上本助手）" : ""))
        if r == kIOReturnNotPermitted { _ = IOHIDRequestAccess(kIOHIDRequestTypeListenEvent) }
        scheduleRetry()
    }

    private func scheduleRetry() {
        guard !retrying else { return }
        retrying = true
        after(3) { [weak self] in
            guard let self else { return }
            self.retrying = false
            self.open()
        }
    }

    /// 没有「输入监控」权限时 HID 有时也能打开，但收不到报告：以系统的授权结果为准
    var inputMonitoringGranted: Bool { IOHIDCheckAccess(kIOHIDRequestTypeListenEvent) == kIOHIDAccessTypeGranted }
    var needsInputMonitoring: Bool { openResult == kIOReturnNotPermitted || !inputMonitoringGranted }

    /// 发一条配置命令（报告 3）。要先收到过状态帧（拿会话号）。返回事务号，失败返回出错原因。
    func sendConfig(op: UInt8, payload: [UInt8] = []) -> Result<UInt32, WBError> {
        guard let dev = device, let f = lastFrame, live else { return .failure(WBError("手柄没连上，或还没收到状态帧")) }
        let tx = nextTx
        nextTx &+= 1
        let body = AikeyConfig.request(op: op, session: f.session, tx: tx, payload: payload)
        let frame = prefixReportID ? [UInt8(3)] + body : body
        let r = frame.withUnsafeBufferPointer { IOHIDDeviceSetReport(dev, kIOHIDReportTypeOutput, 3, $0.baseAddress!, $0.count) }
        guard r == kIOReturnSuccess else {
            log(String(format: "配置命令 0x%02x 发不出去：0x%08x", op, r))
            return .failure(WBError(String(format: "发不到手柄（0x%08x）", r)))
        }
        return .success(tx)
    }
}
