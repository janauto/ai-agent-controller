import Foundation

// 路径与日志。数据目录和工作台同一个（~/.daimao-studio，可用 DAIMAO_HOME 改），日志进它的 logs/。

enum Paths {
    static let home = FileManager.default.homeDirectoryForCurrentUser
    static let dataDir: URL = {
        if let d = ProcessInfo.processInfo.environment["DAIMAO_HOME"], !d.isEmpty { return URL(fileURLWithPath: d, isDirectory: true) }
        return home.appendingPathComponent(".daimao-studio", isDirectory: true)
    }()
    static let logsDir = dataDir.appendingPathComponent("logs", isDirectory: true)
    static let shotsDir = dataDir.appendingPathComponent("shots", isDirectory: true)
    static let statusFile = dataDir.appendingPathComponent("helper-status.json")

    /// 工作台服务端从哪儿起：
    /// 1. 环境变量 DAIMAO_APP_DIR（调试用）
    /// 2. 助手包里打进去的一份（Contents/Resources/workbench）——源码在 iCloud 云盘里时，
    ///    系统不让助手起的子进程读 iCloud 里的文件（node 会一直卡住），所以 build.sh 把 server/ 和 public/ 拷进包里
    /// 3. 编译时写进 Info.plist 的源码目录
    static var appDir: URL? {
        if let d = ProcessInfo.processInfo.environment["DAIMAO_APP_DIR"], !d.isEmpty { return URL(fileURLWithPath: d, isDirectory: true) }
        if let r = Bundle.main.resourceURL?.appendingPathComponent("workbench", isDirectory: true),
           FileManager.default.fileExists(atPath: r.appendingPathComponent("server/main.mjs").path) {
            return r
        }
        return sourceDir
    }

    /// 编译时的工作台源码目录（只用来显示 / 兜底）
    static var sourceDir: URL? {
        if let d = Bundle.main.object(forInfoDictionaryKey: "DaimaoAppDir") as? String, !d.isEmpty, !d.contains("@") {
            return URL(fileURLWithPath: d, isDirectory: true)
        }
        return nil
    }

    static func stamp(_ date: Date = Date()) -> String {
        let f = DateFormatter()
        f.dateFormat = "yyyyMMdd-HHmmss"
        return f.string(from: date)
    }
}

final class Log {
    static let shared = Log()
    var echo = false
    private let q = DispatchQueue(label: "aipinsheng.helper.log")
    private let day: DateFormatter = { let f = DateFormatter(); f.dateFormat = "yyyy-MM-dd"; return f }()
    private let time: DateFormatter = { let f = DateFormatter(); f.dateFormat = "HH:mm:ss.SSS"; return f }()

    var todayFile: URL { Paths.logsDir.appendingPathComponent("helper-\(day.string(from: Date())).log") }

    static func redact(_ s: String) -> String {
        s.replacingOccurrences(of: "sk-[A-Za-z0-9_-]{8,}", with: "sk-***", options: .regularExpression)
    }

    func callAsFunction(_ s: String) {
        let now = Date()
        let line = "[\(time.string(from: now))] \(Log.redact(s))\n"
        if echo { FileHandle.standardError.write(Data(line.utf8)) }
        let file = Paths.logsDir.appendingPathComponent("helper-\(day.string(from: now)).log")
        q.async {
            try? FileManager.default.createDirectory(at: Paths.logsDir, withIntermediateDirectories: true)
            if let h = try? FileHandle(forWritingTo: file) {
                h.seekToEndOfFile(); h.write(Data(line.utf8)); try? h.close()
            } else {
                try? Data(line.utf8).write(to: file)
            }
        }
    }
}

let log = Log.shared

func after(_ seconds: Double, _ f: @escaping () -> Void) {
    DispatchQueue.main.asyncAfter(deadline: .now() + seconds, execute: f)
}
