# -*- coding: utf-8 -*-
"""按时间列出 DSH 会话里的用户消息（含日期），支持时间范围过滤。

用法：
  py -3 scripts/diag/list_user_msgs_by_date.py <session.zstd> [--from YYYY-MM-DD] [--to YYYY-MM-DD] [--grep 关键词]
"""
import io
import json
import sys
from datetime import datetime, timezone, timedelta

sys.stdout.reconfigure(encoding="utf-8")

CST = timezone(timedelta(hours=8))


def load(path):
    import zstandard as zstd
    raw = open(path, "rb").read()
    out = bytearray()
    dctx = zstd.ZstdDecompressor()
    with dctx.stream_reader(io.BytesIO(raw), read_across_frames=True) as r:
        while True:
            b = r.read(1 << 20)
            if not b:
                break
            out.extend(b)
    return bytes(out).decode("utf-8", "replace")


def main():
    path = sys.argv[1]
    args = sys.argv[2:]
    d_from = d_to = None
    grep = None
    i = 0
    while i < len(args):
        if args[i] == "--from":
            d_from = args[i + 1]; i += 2
        elif args[i] == "--to":
            d_to = args[i + 1]; i += 2
        elif args[i] == "--grep":
            grep = args[i + 1]; i += 2
        else:
            i += 1

    txt = load(path)
    msgs = []
    for ln in txt.splitlines():
        ln = ln.strip()
        if not ln.startswith("{"):
            continue
        try:
            o = json.loads(ln)
        except Exception:
            continue
        if o.get("type") != "user/message":
            continue
        data = o.get("data") or {}
        content = data.get("content") or []
        texts = []
        for c in content:
            if isinstance(c, dict) and c.get("type") == "text":
                texts.append(c.get("text") or "")
        t = "\n".join(texts).strip()
        if not t:
            continue
        # 过滤系统注入（checkpoint/goal_round/subagent）
        if t.startswith("This is an automatically generated checkpoint") or "<goal_round>" in t or "sent a message:" in t or "Background subagent" in t:
            continue
        ts = o.get("time")
        dt = datetime.fromtimestamp(ts / 1000, CST) if ts else None
        msgs.append((ts, dt, o.get("seq"), t))

    # 按时间排序
    msgs.sort(key=lambda m: m[0] or 0)

    # 时间分布
    from collections import Counter
    cnt = Counter(m[1].strftime("%Y-%m-%d") for m in msgs if m[1])
    print("用户消息总数(已滤系统注入):", len(msgs))
    print("按日期分布:")
    for d in sorted(cnt):
        print("  %s  %d 条" % (d, cnt[d]))
    print()

    for ts, dt, seq, t in msgs:
        ds = dt.strftime("%Y-%m-%d %H:%M") if dt else "?"
        if d_from and ds < d_from:
            continue
        if d_to and ds > d_to + " 23:59":
            continue
        if grep and grep not in t:
            continue
        print("=" * 70)
        print("[%s] seq=%s" % (ds, seq))
        print(t[:900])
        print()


if __name__ == "__main__":
    main()
