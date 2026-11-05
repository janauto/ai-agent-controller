#!/usr/bin/env python3
"""Read-only JLC PCB project order query. Local use; not a network service."""
import argparse
import base64
import datetime as dt
import hashlib
import hmac
import json
import os
import re
import secrets
import string
import sys
import urllib.error
import urllib.request
from pathlib import Path

API = "https://open-api.jlc.com"
PATHS = frozenset(("/pcb/order/getOrderPageList", "/pcb/order/progress/get", "/pcb/order/getExpressSchedule"))
KEYFILE = Path(os.environ.get("JLC_PCB_CREDENTIALS_FILE", Path.home() / ".compdb/jlc_credentials.json"))
ZONE = dt.timezone(dt.timedelta(hours=8))


def post(path, payload):
    if path not in PATHS:
        raise ValueError("只允许 PCB 订单只读接口")
    with KEYFILE.open(encoding="utf-8") as f:
        creds = json.load(f)
    body = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode()
    now = str(int(dt.datetime.now(dt.timezone.utc).timestamp()))
    nonce = "".join(secrets.choice(string.ascii_letters + string.digits) for _ in range(32))
    signing = b"POST\n" + path.encode() + b"\n" + now.encode() + b"\n" + nonce.encode() + b"\n" + body + b"\n"
    sig = base64.b64encode(hmac.new(creds["secret_key"].encode(), signing, hashlib.sha256).digest()).decode()
    auth = 'JOP appid="{}",accesskey="{}",nonce="{}",timestamp="{}",signature="{}"'.format(
        creds["app_id"], creds["access_key"], nonce, now, sig)
    req = urllib.request.Request(API + path, data=body, headers={"Authorization": auth, "Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=20) as response:
        return json.load(response)


def ok(response):
    return response.get("success") is True or response.get("successful") is True


def safe_event(text):
    text = re.sub(r"快递员[：:].*", "", str(text or ""))
    text = re.sub(r"【[^】]*】", "【地点已隐藏】", text)
    return re.sub(r"(?<!\d)1\d{10}(?!\d)", "[电话已隐藏]", text)


def production_info(item, progress):
    stages = item.get("allTechInfoList") or []
    begun = [{"工序": str(s.get("techName") or "未知工序"), "开始时间": s.get("techBeginTime")}
             for s in stages if isinstance(s, dict) and s.get("techBeginTime")]
    no_time = [str(s.get("techName") or "未知工序") for s in stages
               if isinstance(s, dict) and not s.get("techBeginTime")]
    latest = max(begun, key=lambda s: str(s["开始时间"]), default=None)
    return {"当前工序": item.get("currentTech") or "接口未提供",
            "最近有开始记录的工序": latest,
            "工序开始记录": sorted(begun, key=lambda s: str(s["开始时间"])),
            "未提供开始时间的工序": no_time,
            "工序预计耗时": "平台接口未提供",
            "说明": "开始记录不代表工序完成；无开始时间不代表一定未开始。" if stages else
                    (progress.get("message") or "接口未提供工序记录")}


def shipping_times(item, logistics):
    plan = item.get("achieveTime")
    # The live JLC order pages for Y21/Y22 render 20:00 as “晚上”, not an exact time.
    display_plan = str(plan)[:10] + " 晚上" if plan and str(plan).endswith(" 20:00:00") else plan
    stages = item.get("allTechInfoList") or []
    sent = next((s.get("techBeginTime") for s in stages if isinstance(s, dict)
                 and s.get("techName") == "发货" and s.get("techBeginTime")), None)
    data = logistics.get("data") if ok(logistics) else None
    events = data.get("expressDetailList") or [] if isinstance(data, dict) else []
    latest = max((e for e in events if isinstance(e, dict)), key=lambda e: str(e.get("acceptTime") or ""), default={})
    text = str(latest.get("acceptAddress") or "")
    delivered = latest.get("acceptTime") if any(w in text for w in ("已送达", "已签收")) else None
    return {"平台预计最快发货时间": display_plan or "平台接口未提供",
            "预计时间精度": "接口时间值；平台网页可能只显示日期和时段，实际发货以物流为准" if plan else "无平台预计时间",
            "实际发货工序时间": sent or "平台接口未提供",
            "预计到货时间": "物流接口未提供",
            "物流显示送达时间": delivered or "物流暂无送达记录"}


def timeline_summary(item, logistics, now, order_code=""):
    stages = [x for x in (item.get("allTechInfoList") or []) if isinstance(x, dict)]
    recorded = []
    missing = []
    for stage in stages:
        name = str(stage.get("techName") or "未知工序")
        value = stage.get("techBeginTime")
        try:
            when = dt.datetime.strptime(value, "%Y-%m-%d %H:%M:%S").replace(tzinfo=ZONE) if value else None
        except (TypeError, ValueError):
            when = None
        (recorded if when else missing).append((name, when))
    recorded.sort(key=lambda x: x[1])
    parts = []
    for n, (name, when) in enumerate(recorded):
        parts.append(f"**{name}（最近记录）**" if n == len(recorded) - 1 else name)
    parts.extend(name for name, _ in missing)
    times = shipping_times(item, logistics)
    status = "订单未发货" if str(logistics.get("code")) == "1001" and "未发货" in (logistics.get("message") or "") else ("已有物流记录" if ok(logistics) else "物流暂无数据")
    first = (f"{order_code}｜" if order_code else "") + "工序：" + (" → ".join(parts) if parts else "平台暂无工序记录")
    second = (f"预计最快发货：{times['平台预计最快发货时间']}｜物流：{status}｜预计到货：{times['预计到货时间']}。"
              "加粗为最近有记录的工序。")
    return first + "\n" + second


def query(days=365, send=post):
    end = dt.datetime.now(ZONE)
    begin = end - dt.timedelta(days=days)
    result = []
    issues = []
    logistics_calls = 0
    for order_type in ("examples", "batch"):
      for page in range(1, 6):
        params = {"orderType": order_type, "pageNum": page, "pageSize": 20,
                  "orderDateBegin": begin.strftime("%Y-%m-%d %H:%M:%S"),
                  "orderDateEnd": end.strftime("%Y-%m-%d %H:%M:%S")}
        listing = send("/pcb/order/getOrderPageList", params)
        if not ok(listing):
            raise RuntimeError("订单列表查询失败：" + str(listing.get("message") or listing.get("code")))
        data = listing.get("data") or {}
        for row in data.get("list") or []:
            arg = {"customerOrderId": row.get("customerOrderId"), "orderType": row.get("orderType")}
            progress = send("/pcb/order/progress/get", arg)
            items = progress.get("data") or [] if ok(progress) else []
            entries = items if isinstance(items, list) and items else [{}]
            for item in entries:
                filename = item.get("pcbFile") or "接口未提供"
                if logistics_calls >= 100:
                    result.append({"订单标识": str(row.get("produceCode") or row.get("customerOrderId") or "未知"), "文件名": filename, "下单时间": item.get("orderDate") or None,
                                   "生产进度": production_info(item, progress),
                                   "订单状态代码": item.get("orderStatus"), "物流": "为控制接口额度，本次未查询",
                                   "时间信息": shipping_times(item, {})})
                    issues.append("物流查询达到单次 100 笔上限")
                    continue
                logistics = send("/pcb/order/getExpressSchedule", arg)
                logistics_calls += 1
                if ok(logistics):
                    info = logistics.get("data") or {}
                    events = info.get("expressDetailList") or []
                    latest = max((e for e in events if isinstance(e, dict)), key=lambda e: str(e.get("acceptTime") or ""), default={})
                    status = {"时间": latest.get("acceptTime"), "进度": safe_event(latest.get("acceptAddress"))} if latest else "已查询，暂无物流轨迹"
                elif str(logistics.get("code")) == "1001" and "未发货" in (logistics.get("message") or ""):
                    status = "订单未发货"
                else:
                    status = "物流查询失败：" + str(logistics.get("message") or logistics.get("code"))
                result.append({"订单标识": str(row.get("produceCode") or row.get("customerOrderId") or "未知"), "订单类别": "样板" if order_type == "examples" else "小批量",
                               "文件名": filename, "下单时间": item.get("orderDate") or None, "订单状态代码": item.get("orderStatus"),
                               "生产进度": production_info(item, progress),
                               "物流": status, "时间信息": shipping_times(item, logistics),
                               "两行工序速览": timeline_summary(item, logistics, end, str(row.get("produceCode") or row.get("customerOrderId") or "未知"))})
        if not data.get("hasNextPage"):
            break
      else:
        issues.append(f"{order_type} 列表达到 5 页上限，结果可能不完整")
    dated = [row for row in result if row.get("下单时间")]
    latest = max(dated, key=lambda row: row["下单时间"], default=None)
    return {"查询时间": end.strftime("%Y-%m-%d %H:%M:%S %z"), "范围": f"最近 {days} 天全部 PCB 样板与小批量订单",
            "最新可排序订单": latest, "缺少下单时间订单数": len(result) - len(dated),
            "排序说明": "最新可排序订单仅在有下单时间的返回记录中比较；未核实其项目归属。",
            "订单": result, "提示": sorted(set(issues))}


def main():
    parser = argparse.ArgumentParser(description="只读查询 PCB 样板与小批量订单")
    parser.add_argument("--days", type=int, default=365, choices=range(1, 366), metavar="1..365")
    args = parser.parse_args()
    try:
        print(json.dumps(query(args.days), ensure_ascii=False, indent=2))
    except (OSError, ValueError, KeyError, RuntimeError, urllib.error.URLError) as exc:
        print("查询失败：", type(exc).__name__, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
