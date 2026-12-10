import Foundation

// 和工作台本机服务（127.0.0.1:8930）说话：心跳 / 在场、配置里的派活目标、语音识别、翻译、导入作品图。
// 服务是大脑（密钥、模型、目标配置都在那里），助手只负责后台的耳朵和手。

struct WBTool: Equatable {
    let id: String
    let name: String
    let kind: String
    let bundleId: String
    let appName: String
    let hasLaunch: Bool
    var isDesktop: Bool { kind == "desktop" }
    /// 不切应用，跟着说话那一刻的前台走
    var followsFront: Bool { bundleId.isEmpty && appName.isEmpty }

    static let front = WBTool(id: "frontmost", name: "当前窗口", kind: "desktop", bundleId: "", appName: "", hasLaunch: false)
}

struct PageState: Equatable {
    var fresh = false
    var focused = false
    var claimed = false
    var connected = false
}

struct TranslateDone {
    let tag: String
    let text: String
    let target: String?
    let targetSaid: Bool
}

struct WBError: Error {
    let message: String
    let kind: String
    let offline: Bool
}

final class Workbench {
    static let defaultPort = 8930
    let port: Int
    let base: URL
    private(set) var online = false
    private(set) var page = PageState()
    private(set) var tools: [WBTool] = [WBTool.front]
    private(set) var keyReady = false
    /// 工作台配置里的 helper 段：后台四键、原话 / 翻译、派活目标、要不要自动起服务
    private(set) var helperKeys: KeyMap = defaultKeyMap
    private(set) var mode = "raw"
    private(set) var targetId = "frontmost"
    private(set) var autoStartServer = true
    private(set) var configLoaded = false
    var onChange: (() -> Void)?

    private let quick: URLSession
    private let slow: URLSession
    private var beatInFlight = false

    init(port: Int) {
        self.port = port
        base = URL(string: "http://127.0.0.1:\(port)")!
        let q = URLSessionConfiguration.ephemeral
        q.timeoutIntervalForRequest = 1.5
        q.connectionProxyDictionary = [:]
        quick = URLSession(configuration: q)
        let s = URLSessionConfiguration.ephemeral
        s.timeoutIntervalForRequest = 90
        s.timeoutIntervalForResource = 180
        s.connectionProxyDictionary = [:]
        slow = URLSession(configuration: s)
    }

    var desktopTools: [WBTool] { tools.filter(\.isDesktop) }
    func tool(_ id: String) -> WBTool? { tools.first { $0.id == id } }

    // MARK: 在场

    func heartbeat(version: String) {
        guard !beatInFlight else { return }
        beatInFlight = true
        request("POST", "/api/presence", body: ["who": "helper", "version": version], session: quick) { [weak self] r in
            guard let self else { return }
            self.beatInFlight = false
            switch r {
            case .success(let obj):
                let p = obj["page"] as? [String: Any] ?? [:]
                let next = PageState(fresh: p["fresh"] as? Bool ?? false, focused: p["focused"] as? Bool ?? false,
                                     claimed: p["claimed"] as? Bool ?? false, connected: p["connected"] as? Bool ?? false)
                let wasOnline = self.online
                let changed = !wasOnline || next != self.page
                self.online = true
                self.page = next
                if !wasOnline {
                    log("工作台服务在线：\(self.base.absoluteString)")
                    self.fetchState()
                }
                if changed { self.onChange?() }
            case .failure:
                if self.online {
                    self.online = false
                    self.page = PageState()
                    log("工作台服务连不上了")
                    self.onChange?()
                }
            }
        }
    }

    func fetchState(_ done: (() -> Void)? = nil) {
        request("GET", "/api/state", body: nil, session: quick) { [weak self] r in
            guard let self else { return }
            if case .success(let obj) = r {
                let cfg = obj["config"] as? [String: Any] ?? [:]
                let list = (cfg["tools"] as? [[String: Any]] ?? []).compactMap { t -> WBTool? in
                    guard let id = t["id"] as? String, (t["enabled"] as? Bool ?? true) else { return nil }
                    let app = t["app"] as? [String: Any] ?? [:]
                    let launch = t["launch"] as? [String: Any] ?? [:]
                    return WBTool(id: id, name: t["name"] as? String ?? id, kind: t["kind"] as? String ?? "",
                                  bundleId: app["bundleId"] as? String ?? "", appName: app["name"] as? String ?? "",
                                  hasLaunch: !((launch["command"] as? String ?? "").trimmingCharacters(in: .whitespaces).isEmpty))
                }
                if !list.isEmpty { self.tools = list.contains { $0.followsFront && $0.isDesktop } ? list : [WBTool.front] + list }
                let helper = cfg["helper"] as? [String: Any] ?? [:]
                self.helperKeys = keyMap(from: helper["keys"] as? [String: Any])
                self.mode = helper["mode"] as? String ?? "raw"
                self.targetId = helper["target"] as? String ?? "frontmost"
                self.autoStartServer = helper["autoStartServer"] as? Bool ?? true
                self.configLoaded = true
                let keys = (obj["keys"] as? [String: Any])?["dashscope"] as? [String: Any]
                self.keyReady = keys?["has"] as? Bool ?? false
                self.onChange?()
            }
            done?()
        }
    }

    /// 改 helper 段（部分字段），服务端校验后回完整配置
    func saveHelper(_ patch: [String: Any], done: ((WBError?) -> Void)? = nil) {
        request("PUT", "/api/config", body: ["helper": patch], session: quick) { [weak self] r in
            switch r {
            case .success: self?.fetchState { done?(nil) }
            case .failure(let e): log("改设置失败：\(e.message)"); done?(e)
            }
        }
    }

    // MARK: 识别 / 翻译 / 导入

    func asr(pcm16k: Data, completion: @escaping (Result<String, WBError>) -> Void) {
        let body: [String: Any] = ["pcmBase64": pcm16k.base64EncodedString(), "sampleRate": 16000, "source": "helper"]
        request("POST", "/api/asr", body: body, session: slow) { r in
            completion(r.flatMap { obj in
                let text = (obj["text"] as? String ?? "").trimmingCharacters(in: .whitespacesAndNewlines)
                return text.isEmpty ? .failure(WBError(message: "没听清，再说一遍", kind: "empty", offline: false)) : .success(text)
            })
        }
    }

    func translate(_ utterance: String, completion: @escaping (Result<TranslateDone, WBError>) -> Void) {
        raw("POST", "/api/translate", body: ["utterance": utterance, "source": "helper"], session: slow) { r in
            switch r {
            case .failure(let e): completion(.failure(e))
            case .success(let (data, status)):
                let text = String(decoding: data, as: UTF8.self)
                if status != 200 {
                    completion(.failure(Self.errorFrom(data) ?? WBError(message: "翻译失败（\(status)）", kind: "http", offline: false)))
                    return
                }
                let events = parseSSE(text)
                if let done = events.last(where: { $0.event == "done" }),
                   let obj = try? JSONSerialization.jsonObject(with: Data(done.data.utf8)) as? [String: Any] {
                    completion(.success(TranslateDone(tag: obj["tag"] as? String ?? "", text: obj["text"] as? String ?? "",
                                                      target: obj["target"] as? String, targetSaid: obj["targetSaid"] as? Bool ?? false)))
                } else if let err = events.last(where: { $0.event == "error" }),
                          let obj = try? JSONSerialization.jsonObject(with: Data(err.data.utf8)) as? [String: Any] {
                    completion(.failure(WBError(message: obj["message"] as? String ?? "翻译失败", kind: obj["kind"] as? String ?? "", offline: false)))
                } else {
                    completion(.failure(WBError(message: "翻译中途断了，再说一遍试试", kind: "network", offline: false)))
                }
            }
        }
    }

    func importImage(png: Data, name: String, completion: @escaping (Result<String, WBError>) -> Void) {
        let body: [String: Any] = ["dataUrl": "data:image/png;base64," + png.base64EncodedString(), "name": name]
        request("POST", "/api/import-image", body: body, session: slow) { r in
            completion(r.map { obj in ((obj["version"] as? [String: Any])?["id"] as? String) ?? "" })
        }
    }

    // MARK: 底层

    static func errorFrom(_ data: Data) -> WBError? {
        guard let obj = try? JSONSerialization.jsonObject(with: data) as? [String: Any],
              let e = obj["error"] as? [String: Any] else { return nil }
        return WBError(message: e["message"] as? String ?? "出错了", kind: e["kind"] as? String ?? "", offline: false)
    }

    private func raw(_ method: String, _ path: String, body: [String: Any]?, session: URLSession,
                     completion: @escaping (Result<(Data, Int), WBError>) -> Void) {
        var req = URLRequest(url: base.appendingPathComponent(String(path.dropFirst())))
        req.httpMethod = method
        if let body {
            req.setValue("application/json", forHTTPHeaderField: "Content-Type")
            req.httpBody = try? JSONSerialization.data(withJSONObject: body)
        }
        session.dataTask(with: req) { data, resp, err in
            DispatchQueue.main.async {
                if let err {
                    completion(.failure(WBError(message: "工作台服务连不上：\(err.localizedDescription)", kind: "offline", offline: true)))
                    return
                }
                completion(.success((data ?? Data(), (resp as? HTTPURLResponse)?.statusCode ?? 0)))
            }
        }.resume()
    }

    private func request(_ method: String, _ path: String, body: [String: Any]?, session: URLSession,
                         completion: @escaping (Result<[String: Any], WBError>) -> Void) {
        raw(method, path, body: body, session: session) { r in
            completion(r.flatMap { pair in
                let (data, status) = pair
                guard let obj = try? JSONSerialization.jsonObject(with: data) as? [String: Any] else {
                    return .failure(WBError(message: "工作台回的东西看不懂（\(status)）", kind: "bad", offline: false))
                }
                if status >= 400 || (obj["ok"] as? Bool) == false {
                    return .failure(Self.errorFrom(data) ?? WBError(message: "工作台报错（\(status)）", kind: "http", offline: false))
                }
                return .success(obj)
            })
        }
    }
}

/// 服务没开时由助手在后台把它起起来（不弹浏览器）；助手退出时顺手关掉自己起的那个。
final class ServerLauncher {
    private(set) var process: Process?
    var running: Bool { process?.isRunning == true }

    static func nodePath() -> String? {
        let fm = FileManager.default
        var candidates = ["\(Paths.home.path)/.local/bin/node", "/opt/homebrew/bin/node", "/usr/local/bin/node"]
        let nvm = Paths.home.appendingPathComponent(".nvm/versions/node")
        if let vs = try? fm.contentsOfDirectory(atPath: nvm.path) {
            candidates += vs.sorted(by: >).map { nvm.appendingPathComponent($0).appendingPathComponent("bin/node").path }
        }
        if let hit = candidates.first(where: { fm.isExecutableFile(atPath: $0) }) { return hit }
        // 兜底：登录 shell 里的 PATH
        let p = Process()
        p.executableURL = URL(fileURLWithPath: "/bin/zsh")
        p.arguments = ["-lc", "command -v node"]
        let out = Pipe()
        p.standardOutput = out
        p.standardError = FileHandle.nullDevice
        do { try p.run(); p.waitUntilExit() } catch { return nil }
        let s = String(decoding: out.fileHandleForReading.readDataToEndOfFile(), as: UTF8.self).trimmingCharacters(in: .whitespacesAndNewlines)
        return s.isEmpty || !fm.isExecutableFile(atPath: s) ? nil : s
    }

    /// 返回 nil = 已经在起了；否则是给人看的原因
    func start(port: Int) -> String? {
        if running { return nil }
        guard let dir = Paths.appDir, FileManager.default.fileExists(atPath: dir.appendingPathComponent("server/main.mjs").path) else {
            return "找不到工作台程序目录（重新运行 helper/build.sh 安装一次）"
        }
        guard let node = Self.nodePath() else { return "没找到 Node.js（要 20 或更高）" }
        try? FileManager.default.createDirectory(at: Paths.logsDir, withIntermediateDirectories: true)
        let logURL = Paths.logsDir.appendingPathComponent("server-from-helper.log")
        if !FileManager.default.fileExists(atPath: logURL.path) { FileManager.default.createFile(atPath: logURL.path, contents: nil) }
        let out = try? FileHandle(forWritingTo: logURL)
        out?.seekToEndOfFile()
        let p = Process()
        p.executableURL = URL(fileURLWithPath: node)
        p.arguments = ["server/main.mjs", "--port", String(port)]
        p.currentDirectoryURL = dir
        p.standardOutput = out ?? FileHandle.nullDevice
        p.standardError = out ?? FileHandle.nullDevice
        p.terminationHandler = { proc in log("助手起的工作台服务退出了（\(proc.terminationStatus)）") }
        do { try p.run() } catch { return "起服务失败：\(error.localizedDescription)" }
        process = p
        log("助手在后台起了工作台服务：\(node) server/main.mjs（日志 \(logURL.lastPathComponent)）")
        return nil
    }

    func stop() {
        guard let p = process, p.isRunning else { return }
        p.terminate()
        log("已关掉助手起的工作台服务")
    }
}
