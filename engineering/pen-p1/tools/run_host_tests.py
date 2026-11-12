#!/usr/bin/env python3
"""电脑端检查：引脚生成、网表比对（含反例）、分区表、协议与控制核心单元测试（ASan/UBSan）、
P1 新增的电量 / 振动 / 状态灯逻辑、调参工具、全链路模拟。
只证明纯逻辑和配置一致，不代表芯片或实物通过。"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CORE = ROOT / "firmware/components/aikey_core"
results = []
STEP_TIMEOUT_S = 900


def step(name, cmd, expect_fail=False, expect_text=None, pending_exit=None):
    try:
        r = subprocess.run(cmd, text=True, capture_output=True, timeout=STEP_TIMEOUT_S)
    except subprocess.TimeoutExpired as e:     # 卡住算失败，不能让整套测试无限等下去
        results.append({"name": name, "status": "FAIL", "exit": None, "log": f"超过 {STEP_TIMEOUT_S} 秒没结束\n{e.stdout or ''}"[-2000:]})
        print(f"FAIL  {name}（超过 {STEP_TIMEOUT_S} 秒没结束）")
        return
    out = r.stdout + r.stderr
    ok = (r.returncode != 0) if expect_fail else (r.returncode == 0)
    if ok and expect_text and expect_text not in out:
        ok = False                      # 反例必须因为预期的原因失败，不能是脚本自己崩了
    status = "PASS" if ok else "FAIL"
    if pending_exit is not None and not expect_fail and r.returncode == pending_exit:
        status = "PENDING"              # 没有比对完，不算通过，也不是不一致
    results.append({"name": name, "status": status, "exit": r.returncode, "log": out[-2000:]})
    print(f"{status}  {name}")
    if status != "PASS":
        print(out)


py = [sys.executable, "-I"]
CHECK = str(ROOT / "tools/check_board_vs_netlist.py")
step("board.json 生成文件一致", py + [str(ROOT / "tools/gen_board.py"), "--check"])
# 退出码 3 = 有引脚标了 netlist_pending（带它的网表还没归档）：记为 PENDING，不计入通过
step("board.json 与 EDA 网表一致（PICO-1 引脚号表 + 外围接法）", py + [CHECK], pending_exit=3)
step("分区表", py + [str(ROOT / "tools/check_partitions.py")])
step("音频 FIR 系数一致", py + [str(ROOT / "tools/gen_audio_fir.py"), "--check"])

board = json.loads((ROOT / "spec/board.json").read_text())
src = ROOT.parents[1] / board["source"]["netlist"]
raw = src.read_text()


def u1_pin(netlist, number):
    for comp in netlist["components"].values():
        if comp["props"].get("Designator") == "U1":
            return next(p for p in comp["pinInfoMap"].values() if p["number"] == str(number))
    raise SystemExit("网表里找不到 U1")


with tempfile.TemporaryDirectory(prefix="pen-host-") as tmp:
    # 反例 1：网表里 AMP_EN 改名（功放使能和 U7.CTRL 都对不上）
    bad = Path(tmp) / "bad-rename.json"
    assert '"AMP_EN"' in raw
    bad.write_text(raw.replace('"AMP_EN"', '"AMP_EN_X"'))
    step("反例：网表改名应失败", py + [CHECK, str(bad)], expect_fail=True, expect_text="AMP_EN")
    # 反例 2：硬件在空脚 GPIO4（封装第 9 脚）上加了线，固件没登记
    n = json.loads(raw)
    u1_pin(n, 9)["net"] = "NEW_SIGNAL"
    bad = Path(tmp) / "bad-extra.json"
    bad.write_text(json.dumps(n))
    step("反例：网表多接一根线应失败", py + [CHECK, str(bad)], expect_fail=True, expect_text="GPIO4 在网表里接了 NEW_SIGNAL")
    # 反例 3：KEY_R 和 IMU_INT 接反（封装第 21/22 脚 = GPIO15/16，符号名是 XTAL_32K_P/N，只有引脚号表查得出来）
    n = json.loads(raw)
    a, b = u1_pin(n, 21), u1_pin(n, 22)
    a["net"], b["net"] = b["net"], a["net"]
    bad = Path(tmp) / "bad-swap.json"
    bad.write_text(json.dumps(n))
    step("反例：GPIO15/16 两根线接反应失败", py + [CHECK, str(bad)], expect_fail=True, expect_text="GPIO15 网表是 IMU_INT")
    # 反例 4：麦克风 LR 脚改接 3V3（会输出右槽，固件取左槽就全是零）
    n = json.loads(raw)
    for comp in n["components"].values():
        if comp["props"].get("Designator") == "U6":
            next(p for p in comp["pinInfoMap"].values() if p["name"] == "LR")["net"] = "3V3"
    bad = Path(tmp) / "bad-mic.json"
    bad.write_text(json.dumps(n))
    step("反例：麦克风 LR 脚改接 3V3 应失败", py + [CHECK, str(bad)], expect_fail=True, expect_text="U6.LR")

    # 待核对标记：原理图定了、带它的网表还没归档时，在 board.json 的引脚上写 "netlist_pending": true。
    # 用加压感之前的旧网表（GPIO1、GPIO41 还没接线）加一份带标记的 board.json 副本，确认结论是 PENDING（退出码 3）而不是 PASS
    old_netlist = src.with_name("网表回读-加R19后.json")
    pend = json.loads((ROOT / "spec/board.json").read_text())
    pend["pins"]["PRESS_ADC"]["netlist_pending"] = pend["pins"]["HALL_PWR"]["netlist_pending"] = True
    pend["netlist_expect"] = [e for e in pend["netlist_expect"] if e["ref"] not in ("U8", "C22")]
    pend_board = Path(tmp) / "board-pending.json"
    pend_board.write_text(json.dumps(pend, ensure_ascii=False))
    r = subprocess.run(py + [CHECK, "--board", str(pend_board), str(old_netlist)], text=True, capture_output=True)
    ok = r.returncode == 3 and "PENDING 2 个引脚待网表核对" in r.stdout and "PASS" not in r.stdout
    results.append({"name": "待核对引脚不算通过（旧网表 + netlist_pending → 退出码 3）", "status": "PASS" if ok else "FAIL",
                    "exit": r.returncode, "log": (r.stdout + r.stderr)[-2000:]})
    print(f"{'PASS' if ok else 'FAIL'}  待核对引脚不算通过（旧网表 + netlist_pending → 退出码 3）")
    # 同一份带标记的 board.json 对着新网表：网表里已经有了还留着标记，必须报错
    step("反例：网表已到位却没删 netlist_pending 应失败", py + [CHECK, "--board", str(pend_board), str(src)],
         expect_fail=True, expect_text="请删掉 board.json 里的 netlist_pending")
    # 反例 5：霍尔输出和供电两根线接反
    n = json.loads(raw)
    a, b = u1_pin(n, 6), u1_pin(n, 47)
    a["net"], b["net"] = b["net"], a["net"]
    bad = Path(tmp) / "bad-hall.json"
    bad.write_text(json.dumps(n))
    step("反例：PRESS_ADC 与 HALL_PWR 接反应失败", py + [CHECK, str(bad)], expect_fail=True, expect_text="GPIO1 网表是 HALL_PWR")

    for test, srcs in (("protocol_test", ["protocol.c", "controller.c"]), ("controller_test", ["controller.c"]),
                       ("pointer_test", ["pointer.c"]),
                       ("audio_test", ["audio_dsp.c"]),
                       ("devcfg_test", ["devcfg.c", "pointer.c", "protocol.c", "controller.c"]),
                       ("battery_test", ["battery.c"]),
                       ("haptic_test", ["haptic.c"]),
                       ("ledfx_test", ["ledfx.c"]),
                       ("tip_test", ["tip.c"])):
        exe = Path(tmp) / test
        cc = ["cc", "-std=c11", "-Wall", "-Wextra", "-Werror", "-pedantic", "-g",
              "-fsanitize=address,undefined", f"-I{CORE / 'include'}",
              *[str(CORE / s) for s in srcs], str(ROOT / "tests/host" / f"{test}.c"), "-lm", "-o", str(exe)]
        step(f"编译 {test}", cc)
        if exe.exists():
            step(f"运行 {test}", [str(exe)])

    # 调参小工具：对端是固件同一份 C 代码
    shim = Path(tmp) / "devcfg_shim"
    step("编译 devcfg_shim", ["cc", "-std=c11", "-Wall", "-Wextra", "-Werror", "-pedantic", "-g",
                              "-fsanitize=address,undefined", f"-I{CORE / 'include'}",
                              *[str(CORE / s) for s in ("devcfg.c", "pointer.c", "protocol.c", "controller.c", "tip.c")],
                              str(ROOT / "tests/host/devcfg_shim.c"), "-lm", "-o", str(shim)])
    if shim.exists():
        step("运行 penctl_test（调参工具 × 固件 C 代码）", py + [str(ROOT / "tests/host/penctl_test.py"), str(shim)])
    step("penctl list（hidapi 可加载）", [sys.executable, str(ROOT / "tools/penctl.py"), "list"])
    # 向后兼容：E24 原版调参工具的测试（不改它的任何文件）对着 P1 的固件 C 代码跑，证明 0x10–0x19 的含义没变
    e24_test = ROOT.parents[0] / "e24/tests/host/e24ctl_test.py"
    if shim.exists():
        step("兼容性：E24 原版 e24ctl 测试 × P1 固件 C 代码", py + ["-B", str(e24_test), str(shim)])

# 全链路：真实固件 C 代码接真实上位机 JS（需要 node）
step("全链路模拟（固件 × 上位机）", ["node", str(ROOT / "tests/link_sim/run.mjs")])

out = ROOT / "reports"
out.mkdir(exist_ok=True)
(out / "host-tests.json").write_text(json.dumps(
    {"scope": "电脑端纯逻辑与配置检查；非 MCU 执行、非实物验证", "board": board["revision"], "results": results},
    ensure_ascii=False, indent=2) + "\n")
failed = [r for r in results if r["status"] == "FAIL"]
pending = [r for r in results if r["status"] == "PENDING"]
passed = len(results) - len(failed) - len(pending)
print(f"{passed}/{len(results)} 通过" + (f"，{len(pending)} 项待核对（不算通过）：" + "；".join(r["name"] for r in pending) if pending else "")
      + (f"，{len(failed)} 项失败" if failed else ""))
sys.exit(1 if failed else (3 if pending else 0))
