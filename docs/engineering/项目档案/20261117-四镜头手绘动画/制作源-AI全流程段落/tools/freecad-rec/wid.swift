import CoreGraphics
import Foundation
// 列出属于 FreeCAD 进程（owner 名含 freecad）的屏上窗口：id 宽 高 标题
let opts = CGWindowListOption(arrayLiteral: .optionOnScreenOnly, .excludeDesktopElements)
let list = CGWindowListCopyWindowInfo(opts, kCGNullWindowID) as? [[String: Any]] ?? []
for w in list {
    let owner = (w[kCGWindowOwnerName as String] as? String ?? "")
    if owner.lowercased().contains("freecad") {
        let b = w[kCGWindowBounds as String] as? [String: Any] ?? [:]
        let id = w[kCGWindowNumber as String] as? Int ?? 0
        let layer = w[kCGWindowLayer as String] as? Int ?? 0
        print(id, layer, b["Width"] ?? 0, b["Height"] ?? 0, w[kCGWindowName as String] as? String ?? "")
    }
}
