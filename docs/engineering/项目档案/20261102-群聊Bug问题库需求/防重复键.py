def main(params: dict):
    import hashlib
    import json
    values = [params.get(k) for k in ("session_id", "raw_text", "title")]
    if any(not isinstance(v, str) or not v.strip() for v in values):
        raise ValueError("缺少会话、消息原文或问题标题，停止登记以免丢失来源")
    payload = json.dumps(values, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return "AISESSION-SHA256:" + hashlib.sha256(payload).hexdigest()
