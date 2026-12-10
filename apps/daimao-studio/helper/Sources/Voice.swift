import Foundation
import AVFoundation
import CoreAudio

/// 输入设备：列举 + 挑一个（规则见 MicPick）。改编自 11-18 版「屏幕圈选」的 AudioInput。
enum AudioInput {
    struct Device { let id: AudioDeviceID; let name: String }

    static func devices() -> [Device] {
        var addr = AudioObjectPropertyAddress(mSelector: kAudioHardwarePropertyDevices,
                                              mScope: kAudioObjectPropertyScopeGlobal,
                                              mElement: kAudioObjectPropertyElementMain)
        var size: UInt32 = 0
        guard AudioObjectGetPropertyDataSize(AudioObjectID(kAudioObjectSystemObject), &addr, 0, nil, &size) == noErr else { return [] }
        var ids = [AudioDeviceID](repeating: 0, count: Int(size) / MemoryLayout<AudioDeviceID>.size)
        guard AudioObjectGetPropertyData(AudioObjectID(kAudioObjectSystemObject), &addr, 0, nil, &size, &ids) == noErr else { return [] }
        return ids.compactMap { id in
            var cfg = AudioObjectPropertyAddress(mSelector: kAudioDevicePropertyStreamConfiguration,
                                                 mScope: kAudioObjectPropertyScopeInput,
                                                 mElement: kAudioObjectPropertyElementMain)
            var cfgSize: UInt32 = 0
            guard AudioObjectGetPropertyDataSize(id, &cfg, 0, nil, &cfgSize) == noErr, cfgSize > 0 else { return nil }
            let buf = UnsafeMutableRawPointer.allocate(byteCount: Int(cfgSize), alignment: 16)
            defer { buf.deallocate() }
            guard AudioObjectGetPropertyData(id, &cfg, 0, nil, &cfgSize, buf) == noErr else { return nil }
            let list = UnsafeMutableAudioBufferListPointer(buf.bindMemory(to: AudioBufferList.self, capacity: 1))
            guard list.reduce(0, { $0 + Int($1.mNumberChannels) }) > 0 else { return nil }
            var nameAddr = AudioObjectPropertyAddress(mSelector: kAudioObjectPropertyName,
                                                      mScope: kAudioObjectPropertyScopeGlobal,
                                                      mElement: kAudioObjectPropertyElementMain)
            var name: Unmanaged<CFString>?
            var nSize = UInt32(MemoryLayout<Unmanaged<CFString>?>.size)
            guard AudioObjectGetPropertyData(id, &nameAddr, 0, nil, &nSize, &name) == noErr, let n = name else { return nil }
            return Device(id: id, name: n.takeRetainedValue() as String)
        }
    }

    static func defaultInputID() -> AudioDeviceID? {
        var addr = AudioObjectPropertyAddress(mSelector: kAudioHardwarePropertyDefaultInputDevice,
                                              mScope: kAudioObjectPropertyScopeGlobal,
                                              mElement: kAudioObjectPropertyElementMain)
        var id = AudioDeviceID(0)
        var size = UInt32(MemoryLayout<AudioDeviceID>.size)
        guard AudioObjectGetPropertyData(AudioObjectID(kAudioObjectSystemObject), &addr, 0, nil, &size, &id) == noErr, id != 0 else { return nil }
        return id
    }

    static func preferred() -> Device? {
        let all = devices()
        let def = defaultInputID().flatMap { d in all.firstIndex { $0.id == d } }
        return MicPick.pick(names: all.map(\.name), defaultIndex: def).map { all[$0] }
    }

    static func attach(_ device: Device, to engine: AVAudioEngine) -> Bool {
        guard let au = engine.inputNode.audioUnit else { return false }
        var devID = device.id
        return AudioUnitSetProperty(au, kAudioOutputUnitProperty_CurrentDevice, kAudioUnitScope_Global, 0,
                                    &devID, UInt32(MemoryLayout<AudioDeviceID>.size)) == noErr
    }
}

/// 按住说话：录在内存里，松开交出 16 kHz PCM。不落盘。改编自 11-18 版「屏幕圈选」的 VoiceRecorder。
final class VoiceRecorder {
    struct Take { let pcm16k: Data; let seconds: Double; let peak: Float; let mic: String }

    var onLevel: ((Float) -> Void)?
    private var engine: AVAudioEngine?
    private var samples: [Float] = []
    private let lock = NSLock()
    private var rate: Double = 48000
    private var micName = ""
    private var lastLevelAt = Date.distantPast
    private(set) var recording = false

    static var permission: AVAuthorizationStatus { AVCaptureDevice.authorizationStatus(for: .audio) }

    /// 返回 nil 表示开始录了；否则是给人看的错误
    func start() -> String? {
        guard !recording else { return nil }
        switch Self.permission {
        case .authorized: break
        case .notDetermined:
            AVCaptureDevice.requestAccess(for: .audio) { granted in log("麦克风权限：\(granted ? "已允许" : "被拒绝")") }
            return "第一次用要允许麦克风：点弹窗里的「好」，再按住 V 说一次"
        default:
            return "没有麦克风权限：系统设置 → 隐私与安全性 → 麦克风 → 勾上「AI品胜手柄助手」"
        }
        let eng = AVAudioEngine()
        if let dev = AudioInput.preferred() {
            micName = AudioInput.attach(dev, to: eng) ? dev.name : "系统默认"
        } else {
            return "没找到能用的麦克风（板载麦克风要接管手柄才出声，后台不用它）"
        }
        let input = eng.inputNode
        let format = input.inputFormat(forBus: 0)
        guard format.sampleRate > 0, format.channelCount > 0 else { return "麦克风不可用（\(micName)）" }
        rate = format.sampleRate
        lock.lock(); samples = []; lock.unlock()
        input.installTap(onBus: 0, bufferSize: 1024, format: format) { [weak self] buf, _ in
            guard let self, let ch = buf.floatChannelData else { return }
            let n = Int(buf.frameLength), c = Int(buf.format.channelCount)
            var chunk = [Float](repeating: 0, count: n)
            var peak: Float = 0
            for i in 0..<n {
                var v: Float = 0
                for k in 0..<c { v += ch[k][i] }
                v /= Float(c)
                chunk[i] = v
                peak = max(peak, abs(v))
            }
            self.lock.lock(); self.samples.append(contentsOf: chunk); self.lock.unlock()
            if Date().timeIntervalSince(self.lastLevelAt) > 0.08 {
                self.lastLevelAt = Date()
                DispatchQueue.main.async { self.onLevel?(peak) }
            }
        }
        do {
            eng.prepare()
            try eng.start()
        } catch {
            input.removeTap(onBus: 0)
            return "麦克风打不开：\(error.localizedDescription)"
        }
        engine = eng
        recording = true
        log("开始录音：\(micName)，\(Int(rate)) Hz")
        return nil
    }

    /// 停下并交出这段；cancel 时直接丢掉
    func stop() -> Take? {
        guard recording, let eng = engine else { return nil }
        recording = false
        eng.inputNode.removeTap(onBus: 0)
        eng.stop()
        engine = nil
        lock.lock(); let raw = samples; samples = []; lock.unlock()
        let seconds = Double(raw.count) / rate
        return Take(pcm16k: Audio.resample(raw, from: rate), seconds: seconds, peak: Audio.peak(raw), mic: micName)
    }

    func cancel() { _ = stop() }
}
