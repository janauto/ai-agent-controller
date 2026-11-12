#!/usr/bin/env python3
"""把 spec/board.json 与嘉立创EDA 导出的网表比对，防止固件引脚和原理图对不上。

用法：
  python3 -I tools/check_board_vs_netlist.py [--board 另一份board.json] [网表.json]
不给网表时使用 board.json 里 source.netlist 指向的归档快照，并核对它的 SHA-256。--board 只给测试用。
网表可以是 sch_Netlist.getNetlist() 的 JSON，也可以是 bridge /execute 的返回包装。

ESP32-S3-PICO-1 的符号引脚名不统一（GPIO15 叫 XTAL_32K_P、GPIO39 叫 MTCK、GPIO48 叫 SPICLK_N……），
所以这里不看引脚名猜 GPIO，而是用封装引脚号 → GPIO 的固定表（手册 v1.2 第 29 页外围电路图）。

检查：
  1. U1 型号一致；每个封装引脚号上的符号引脚名在预期别名内（符号画错能当场发现）；
  2. board.json 每个引脚：U1 对应引脚号上的网络名一致；
  3. U1 上每个有网络的 GPIO 都在 board.json 里登记（防止硬件加了线固件不知道）；
  4. 内部占用的 GPIO26、33–37 以及保留脚必须悬空；
  5. non_gpio_pins（CHIP_PU、LNA_IN）一致；
  6. netlist_expect：固件依赖的外围接法（麦克风左槽、BMI270 地址脚、功放 CTRL、马达栅极、电池分压）。

待核对引脚：board.json 里标了 "netlist_pending": true 的引脚表示原理图已经定了、但带它的网表还没归档。
这些引脚不算通过：其余全部一致时结论是 PENDING、退出码 3（不是 0）。网表里一旦出现了对应网络，
继续留着这个标记会直接报错，逼着把它删掉、让这个脚回到正常比对。
退出码：0 = 全部一致；1 = 有不一致；3 = 除待核对引脚外一致。
"""
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT.parents[1]

# 封装引脚号 → (GPIO, 可接受的符号引脚名)。QFN56，57 = EP。
PIN_TO_GPIO = {
    5: (0, {"GPIO0"}),
    **{6 + i: (1 + i, {f"GPIO{1 + i}"}) for i in range(9)},        # 6–14 = GPIO1–9
    **{15 + i: (10 + i, {f"GPIO{10 + i}"}) for i in range(5)},     # 15–19 = GPIO10–14
    21: (15, {"GPIO15", "XTAL_32K_P"}),
    22: (16, {"GPIO16", "XTAL_32K_N"}),
    23: (17, {"GPIO17"}),
    24: (18, {"GPIO18"}),
    25: (19, {"GPIO19"}),
    26: (20, {"GPIO20"}),
    27: (21, {"GPIO21"}),
    28: (26, {"GPIO26", "SPICS1"}),
    36: (48, {"GPIO48", "SPICLK_N"}),
    37: (47, {"GPIO47", "SPICLK_P"}),
    **{38 + i: (33 + i, {f"GPIO{33 + i}"}) for i in range(5)},     # 38–42 = GPIO33–37
    43: (38, {"GPIO38"}),
    44: (39, {"GPIO39", "MTCK"}),
    45: (40, {"GPIO40", "MTDO"}),
    47: (41, {"GPIO41", "MTDI"}),
    48: (42, {"GPIO42", "MTMS"}),
    49: (43, {"GPIO43", "U0TXD"}),
    50: (44, {"GPIO44", "U0RXD"}),
    51: (45, {"GPIO45"}),
    52: (46, {"GPIO46"}),
}
INTERNAL_GPIO = {26, 33, 34, 35, 36, 37}     # N8R8：SPICS1 与 IO33–37 接内部 Octal PSRAM
POWER_PINS = {2: "3V3", 3: "3V3", 20: "3V3", 46: "3V3", 55: "3V3", 56: "3V3", 57: "GND"}


def load_netlist(path):
    data = json.loads(Path(path).read_text())
    if isinstance(data, dict) and "result" in data and isinstance(data["result"], str):
        data = json.loads(data["result"])
    elif isinstance(data, str):
        data = json.loads(data)
    return data


def component(netlist, designator):
    for comp in netlist["components"].values():
        if comp["props"].get("Designator") == designator:
            return comp
    return None


def main():
    args = sys.argv[1:]
    board_path = ROOT / "spec/board.json"
    if "--board" in args:
        i = args.index("--board")
        board_path = Path(args[i + 1])
        del args[i:i + 2]
    board = json.loads(board_path.read_text())
    archived = PROJECT / board["source"]["netlist"]
    src = Path(args[0]) if args else archived
    errors = []
    if src == archived:
        got = hashlib.sha256(src.read_bytes()).hexdigest()
        if got != board["source"]["netlist_sha256"]:
            errors.append(f"归档网表 SHA-256 变了：现在 {got}，board.json 记的是 {board['source']['netlist_sha256']}")
    netlist = load_netlist(src)
    ref = board["source"]["mcu_designator"]
    mcu = component(netlist, ref)
    if not mcu:
        raise SystemExit(f"网表里找不到 {ref}")
    part = mcu["props"].get("Manufacturer Part", "")
    if part != board["mcu"]:
        errors.append(f"主控型号不一致：网表 {part}，board.json {board['mcu']}")

    gpio_net, by_number = {}, {}
    for p in mcu["pinInfoMap"].values():
        num = int(p["number"])
        by_number[num] = p
        if num in PIN_TO_GPIO:
            gpio, names = PIN_TO_GPIO[num]
            if p["name"] not in names:
                errors.append(f"{ref} 第 {num} 脚符号名是 {p['name']}，按手册应为 {'/'.join(sorted(names))}（GPIO{gpio}）")
            gpio_net[gpio] = p["net"] or ""
    missing = sorted(set(PIN_TO_GPIO) - set(by_number))
    if missing:
        errors.append(f"{ref} 缺少引脚号 {missing}")

    declared, pending = {}, []
    for name, p in board["pins"].items():
        g, want = p["gpio"], p["net"]
        declared[g] = name
        got = gpio_net.get(g)
        if got is None:
            errors.append(f"{name}: {ref} 上没有 GPIO{g}")
        elif p.get("netlist_pending"):
            if got == "":
                pending.append(f"{name}（GPIO{g}，应接 {want}；这份网表里还是未连接）")
            elif got == want:
                errors.append(f"{name}: 这份网表里 GPIO{g} 已经是 {want}，请删掉 board.json 里的 netlist_pending 并把 source 指到这份网表")
            else:
                errors.append(f"{name}: GPIO{g} 网表是 {got}，board.json 写 {want}（待核对引脚也不能接到别的网络）")
        elif got != want:
            errors.append(f"{name}: GPIO{g} 网表是 {got or '未连接'}，board.json 写 {want}")

    for g, net in sorted(gpio_net.items()):
        if net and g not in declared:
            errors.append(f"GPIO{g} 在网表里接了 {net}，board.json 没登记")
        if net and g in INTERNAL_GPIO:
            errors.append(f"GPIO{g} 被 SiP 内部 PSRAM 占用，却接了 {net}")
        if net and g in board["reserved_gpio"]:
            errors.append(f"GPIO{g} 在保留列表里，却接了 {net}")

    for num, want in board["non_gpio_pins"].items():
        p = by_number.get(int(num))
        if not p or p["name"] != want["name"] or (p["net"] or "") != want["net"]:
            errors.append(f"第 {num} 脚应为 {want['name']} = {want['net']}，网表是 {p and p['name']} = {p and p['net']}")
    for num, want in POWER_PINS.items():
        p = by_number.get(num)
        if not p or (p["net"] or "") != want:
            errors.append(f"第 {num} 脚（{p and p['name']}）应接 {want}，网表是 {p and (p['net'] or '未连接')}")

    for e in board["netlist_expect"]:
        comp = component(netlist, e["ref"])
        pins = [p for p in comp["pinInfoMap"].values() if e["pin"] in (p["name"], p["number"])] if comp else []
        if not pins:
            errors.append(f"{e['ref']}.{e['pin']} 在网表里找不到（{e['why']}）")
        elif any((p["net"] or "") != e["net"] for p in pins):
            errors.append(f"{e['ref']}.{e['pin']} 应接 {e['net']}，网表是 {pins[0]['net'] or '未连接'}（{e['why']}）")

    print(f"网表：{src}")
    print(f"{ref} {part}：{sum(1 for n in gpio_net.values() if n)} 个 GPIO 有网络，board.json 登记 {len(board['pins'])} 个；"
          f"外围接法核对 {len(board['netlist_expect'])} 条")
    if errors:
        print("FAIL\n  " + "\n  ".join(errors))
        return 1
    if pending:
        print(f"PENDING {len(pending)} 个引脚待网表核对（没有比对，不算通过）；其余 {len(board['pins']) - len(pending)} 个引脚与网表一致\n  " + "\n  ".join(pending))
        return 3
    print("PASS 引脚与网表一致")
    return 0


if __name__ == "__main__":
    sys.exit(main())
