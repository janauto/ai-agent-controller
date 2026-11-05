#!/usr/bin/env python3
"""Offline, fail-closed schematic/Layout evidence gate. Never edits CAD or signs off hardware."""
import argparse
import collections
import hashlib
import json
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[2]
POLICY_VERSION = "controller-layout-gate-1.0"
# These are required gates, not a user-supplied list that can omit failed checks.
AUTO = [
    ("A01", "工程身份、输入文件与版本完整性", "schematic", "项目工作台/版本管理"),
    ("A02", "非空器件集、唯一位号", "schematic", "原始网表"),
    ("A03", "封装引用与转板属性", "schematic", "EDA符号/封装映射规则"),
    ("A04", "严格原理图DRC", "schematic", "SCH_Drc.check 官方定义"),
    ("A05", "引脚电气类型覆盖", "schematic", "EDA引脚连接矩阵；M07补充语义复核"),
    ("A06", "USB源网络至少有外部器件端点", "schematic", "当前原理图；M03/M04复核完整电源路径"),
    ("A07", "电池连接器信号针连接完整性", "schematic", "JST SH图纸；M04复核极性和NTC"),
    ("A08", "指定模组USB引脚网络", "schematic", "ESP32-S3-WROOM规格书；当前网络命名约定"),
    ("A09", "产品PCB非空转入", "layout", "实际产品PCB回读；M13复核网络一致性"),
]
MANUAL = [
    ("M01", "需求与冲突关闭", "schematic", "当前需求/结构资料", "功能、准确型号、负载、接口、温度与版本已冻结；冲突有决定及依据"),
    ("M02", "规格书与BOM覆盖", "schematic", "每个准确订货型号的原厂资料", "所有器件含无源件的额定/公差/封装和资料版本可追溯；厂商与型号正确"),
    ("M03", "电源最坏工况计算", "schematic", "稳压器、负载、连接器、电池规格书", "各供电模式下最小输入/最大负载/瞬态/压差/容差/损耗/温升与有效电容有计算和依据"),
    ("M04", "充电、保护与上电默认状态", "schematic", "BQ25180、电池、NTC、USB及保护器件资料", "电源路径、电压/电流限制、NTC、热、固件未启动时默认值和异常恢复均可接受"),
    ("M05", "GPIO、启动、按键与固件接口", "schematic", "ESP32-S3模组、GPIO及产品按键需求", "PSRAM/绑带占用、EN、下载恢复、按键数和功能、GPIO分配与固件接口逐项一致"),
    ("M06", "外设接口电气与拓扑", "schematic", "BMI270/SPH0645/MAX98357A/DRV2605L原厂资料", "电平阈值、时序、I2C地址/上拉、I2S主从、去耦、音频及马达负载/参数逐项验证"),
    ("M07", "全引脚语义及未用脚处置", "schematic", "各器件引脚表和原始网表", "所有引脚分类；NC、未用IO和机械焊盘均有依据；不得以批量NC或修改规则掩盖缺线"),
    ("M08", "符号到焊盘完整映射", "schematic", "原厂封装图/推荐焊盘图", "全部信号、EP、外壳焊盘编号与尺寸/方向/间距/阻焊/钢网核验，替代封装单独复核"),
    ("M09", "结构与天线约束冻结", "layout", "当前C背键结构、模组天线指南、连接器图纸", "板框/孔位/厚度/定位/坐标/高度/插拔包络与天线禁布区有版本化原生依据"),
    ("M10", "可执行PCB约束", "layout", "芯片布局指南、板厂能力与真实叠层", "电源线宽/铜厚/温升、USB差分阻抗/间距/回流、间隙/过孔/禁布区写入规则并回读"),
    ("M11", "原生工程保存重开", "schematic", "本次原生工程", "重开后器件、库依赖、网络和规则与同版证据一致；保留原生备份"),
    ("M12", "审阅与变更影响记录", "schematic", "本准则与全部规则结果", "工程审阅者逐项复核适用条件与证据；问题有修复和复测，变更使受影响证据失效"),
    ("M13", "转板器件与网表一致", "layout", "同版原理图/PCB原始回读", "位号、器件、焊盘网络、DNP策略和规则一致；数量相同不足以证明通过"),
]
REQUIRED_INPUTS = {"schematic", "pcb", "requirements", "bom", "constraints", "sources", "pin_semantics"}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def local_path(root, value):
    path = (root / value).resolve()
    if not path.is_relative_to(root.resolve()):
        raise ValueError("输入/证据路径超出项目：" + value)
    return path


def input_digest(bundle, root=PROJECT):
    inputs = bundle.get("inputs", [])
    roles = [i["role"] for i in inputs]
    if not REQUIRED_INPUTS.issubset(roles) or len(roles) != len(set(roles)):
        raise ValueError("缺少必需输入或存在重复输入角色")
    rows = []
    for item in inputs:
        actual = sha(local_path(root, item["path"]).read_bytes())
        if actual != item["sha256"]:
            raise ValueError("输入哈希不匹配：" + item["role"])
        rows.append({"role": item["role"], "sha256": actual, "path": item["path"]})
    policy_sha = sha(Path(__file__).read_bytes())
    identity = {k: bundle[k] for k in ("project_uuid", "schematic_uuid", "pcb_uuid", "revision")}
    return sha(json.dumps({"policy": POLICY_VERSION, "code": policy_sha, "identity": identity,
                           "inputs": sorted(rows, key=lambda i: i["role"])},
                          sort_keys=True).encode())


def review(rule_id, bundle, digest, root):
    evidence = bundle.get("reviews", {}).get(rule_id)
    if not evidence:
        return "UNKNOWN", "缺少同版工程审阅证据"
    if evidence.get("input_digest") != digest:
        return "UNKNOWN", "审阅证据版本不符，需重新复核"
    if evidence.get("status") != "PASS":
        return "FAIL", "审阅尚未通过：" + str(evidence.get("finding", "未说明"))
    if not evidence.get("reviewer") or evidence.get("role") != "engineering_reviewer":
        return "UNKNOWN", "缺少具名工程审阅者记录"
    artifacts = evidence.get("artifacts", [])
    if not artifacts:
        return "UNKNOWN", "只有通过声明，没有证据文件"
    try:
        for artifact in artifacts:
            if sha(local_path(root, artifact["path"]).read_bytes()) != artifact["sha256"]:
                return "UNKNOWN", "审阅附件哈希不符"
    except (OSError, KeyError, ValueError):
        return "UNKNOWN", "审阅附件缺失或无效"
    return "PASS", "同版审阅记录和附件存在；内容仍需工程审阅，身份未经本脚本认证"


def prerequisites(rule_id, paths):
    """A reviewer assertion cannot freeze explicitly incomplete design inputs."""
    requirements = json.loads(paths['requirements'].read_text())
    constraints = json.loads(paths['constraints'].read_text())
    if rule_id == 'M01':
        items = requirements.get('requirements', [])
        if (requirements.get('baseline_status') != 'FROZEN' or not items or
                any(i.get('status') != 'FROZEN' or not i.get('decision') for i in items)):
            return '需求尚未冻结或冲突没有有依据的决定'
    if rule_id == 'M03':
        cases = constraints.get('power_cases', [])
        if len(cases) < 6 or any(not c.get('inputs') or not c.get('calculations') or
                                not c.get('datasheet_locators') or c.get('verdict') != 'PASS' for c in cases):
            return '至少6类电源工况的输入、计算、规格书定位或结果未补齐'
    if rule_id == 'M09':
        fields = ('board_outline', 'stackup', 'copper_thickness_um', 'antenna_keepout',
                  'coordinate_system', 'connector_poses', 'max_component_heights')
        if constraints.get('status') != 'FROZEN' or any(not constraints.get(k) for k in fields):
            return '结构/叠层/天线输入未冻结或含缺值'
    if rule_id == 'M10':
        def incomplete(value):
            if isinstance(value, dict):
                return not value or any(incomplete(v) for v in value.values())
            if isinstance(value, list):
                return not value or any(incomplete(v) for v in value)
            return value is None or value == ''
        if incomplete(constraints.get('net_classes')):
            return 'PCB网络约束仍有缺值，需补充真实叠层计算与规则回读'
    return None


def evaluate(bundle, root=PROJECT):
    rows = []
    def add(rule, status, detail):
        rid, title, stage, source = rule[:4]
        rows.append(dict(id=rid, title=title, stage=stage, status=status, basis=source, finding=detail))
    try:
        digest = input_digest(bundle, root)
        paths = {i["role"]: local_path(root, i["path"]) for i in bundle["inputs"]}
        sr = json.loads(paths["schematic"].read_text())
        pr = json.loads(paths["pcb"].read_text())
        if sr.get("type") != "result" or pr.get("type") != "result":
            raise ValueError("回读接口没有返回成功结果")
        s, p = sr["result"], pr["result"]
        if (s["doc"]["parentProjectUuid"] != bundle["project_uuid"] or
            s["doc"]["uuid"] != bundle["schematic_uuid"] or
            p["doc"]["uuid"] != bundle["pcb_uuid"] or
            p["doc"]["parentProjectUuid"] != bundle["project_uuid"]):
            raise ValueError("工程或图页身份不符")
        if not s.get("timestamp"):
            raise ValueError("缺少快照时间")
        add(AUTO[0], "PASS", "输入哈希及工程身份相符；结论仅适用于此离线快照")
        components = list(s["netlist"]["components"].values())
        refs = [c["props"]["Designator"] for c in components]
        by_ref = {c["props"]["Designator"]: c for c in components}
        ok = bool(refs) and len(refs) == len(set(refs)) and all(r and "?" not in r for r in refs)
        add(AUTO[1], "PASS" if ok else "FAIL", f"器件数 {len(refs)}；位号完整且唯一：{ok}")
        bad = [c["props"]["Designator"] for c in components if not c["props"].get("Footprint") or
               c["props"].get("Convert to PCB") != "yes" or c["props"].get("Add into BOM") != "yes"]
        add(AUTO[2], "FAIL" if bad else "PASS", f"缺失引用/排除器件：{bad}；完整封装验收见M08")
        counts = collections.Counter()
        for group in s["drc"]:
            counts[group["rule"]] += len(group.get("primitives", []))
        drc_ok = s.get("passed") is True and not any(counts.values())
        add(AUTO[3], "PASS" if drc_ok else "FAIL", f"严格布尔值={s.get('passed')}；对象计数={dict(counts)}")
        devices = s["devices"]
        pins = [pin for d in devices for pin in d["pins"]]
        types = collections.Counter(pin.get("pinType", "MISSING") for pin in pins)
        semantics = json.loads(paths["pin_semantics"].read_text())
        allowed = {"input", "output", "bidirectional", "power_in", "power_out", "passive",
                   "ground", "nc", "mechanical", "open_drain"}
        supplements = []
        for device in devices:
            for pin in device['pins']:
                if pin.get('pinType') in (None, '', 'Undefined'):
                    key = f"{device['ref']}.{pin['pinNumber']}"
                    semantic = semantics.get(key, {})
                    if (semantic.get('type') in allowed and semantic.get('source_id') and
                            semantic.get('locator') and semantic.get('disposition')):
                        supplements.append(key)
        coverage = (len(devices) == len(refs) and {d['ref'] for d in devices} == set(refs)
                    and all({str(pin['pinNumber']) for pin in d['pins']} ==
                            set(by_ref[d['ref']]['pinInfoMap']) for d in devices))
        missing_types = sum(types[t] for t in ("Undefined", "MISSING", "", None))
        typed = bool(pins) and coverage and len(supplements) == missing_types
        add(AUTO[4], "PASS" if typed else "FAIL", f"类型统计={dict(types)}；补充分类={len(supplements)}；完整引脚覆盖={coverage}；独立分类和准确性仍需M07")
        def net(ref, pin):
            return by_ref.get(ref, {}).get("pinInfoMap", {}).get(pin, {}).get("net", "")
        members = [(ref, pin) for ref, c in by_ref.items() for pin, value in c["pinInfoMap"].items()
                   if value.get("net") == "USB_VBUS_RAW"]
        outgoing = any(ref != "J1" for ref, _ in members)
        add(AUTO[5], "PASS" if outgoing else "FAIL", f"USB_VBUS_RAW端点={members}；本项不证明保护链路可导通")
        batt = {pin: net("J2", pin) for pin in ("1", "2", "3")}
        add(AUTO[6], "PASS" if all(batt.values()) else "FAIL", f"J2信号针={batt}；极性和NTC见M04")
        usb = {"13": "USB_D_MINUS", "14": "USB_D_PLUS"}
        ok = by_ref.get("U1", {}).get("props", {}).get("Manufacturer Part") == "ESP32-S3-WROOM-1-N8R8"
        ok = ok and all(net("U1", pin) == name for pin, name in usb.items())
        ok = ok and all(net("J1", pin) == name for pin, name in
                        [("A6", "USB_D_PLUS"), ("B6", "USB_D_PLUS"),
                         ("A7", "USB_D_MINUS"), ("B7", "USB_D_MINUS")])
        add(AUTO[7], "PASS" if ok else "FAIL", "按当前准确模组型号和网络约定核对USB映射；信号品质见M10")
        pcb_count = len(p["componentIds"])
        add(AUTO[8], "PASS" if pcb_count > 0 else "FAIL", f"产品PCB器件数={pcb_count}；完整网络一致性见M13")
        for rule in MANUAL:
            missing = prerequisites(rule[0], paths)
            status, detail = ('UNKNOWN', missing) if missing else review(rule[0], bundle, digest, root)
            add(rule, status, detail)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        digest = None
        rows = []
        add(AUTO[0], "FAIL", str(exc))
        for rule in AUTO[1:] + MANUAL:
            add(rule, "UNKNOWN", "输入不完整，禁止推断通过")
    def stage_status(stage):
        selected = [r for r in rows if stage == "layout" or r["stage"] == "schematic"]
        return "READY_FOR_ENGINEERING_REVIEW" if all(r["status"] == "PASS" for r in selected) else "BLOCKED"
    return dict(policy=POLICY_VERSION, input_digest=digest, revision=bundle.get("revision"),
                basis="保存的版本化快照；不是网页当前状态或实物认证", final_release=False,
                schematic_ready=stage_status("schematic"), layout_start=stage_status("layout"),
                pcb_output="NOT_EVALUATED", rules=rows,
                counts=dict(collections.Counter(r["status"] for r in rows)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        result = evaluate(json.loads(args.bundle.read_text()))
    except (OSError, ValueError) as exc:
        result = {"schematic_ready": "BLOCKED", "layout_start": "BLOCKED", "error": str(exc)}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({k: result.get(k) for k in ("schematic_ready", "layout_start", "counts", "error")}, ensure_ascii=False))
    return 0 if result["layout_start"] == "READY_FOR_ENGINEERING_REVIEW" else 2


if __name__ == "__main__":
    raise SystemExit(main())
