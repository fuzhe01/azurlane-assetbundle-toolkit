# -*- coding: utf-8 -*-
"""全库扫描：在所有 DSH 会话里找含指定关键词的「用户消息」。

用法：py -3 scripts/diag/scan_all_sessions.py "关键词1" "关键词2"
"""
import io
import json
import os
import sys
from datetime import datetime, timezone, timedelta

sys.stdout.reconfigure(encoding="utf-8")
CST = timezone(timedelta(hours=8))
ROOT = os.path.expanduser(r"~\.dsh\sessions")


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
    keys = sys.argv[1:]
    if not keys:
        print(__doc__)
        return 2
    hits = []
    for dirpath, _, files in os.walk(ROOT):
        for fn in files:
            if not fn.endswith(".zstd"):
                continue
            p = os.path.join(dirpath, fn)
            try:
                sz = os.path.getsize(p)
            except OSError:
                continue
            if sz < 100 * 1024:
                continue
            try:
                txt = load(p)
            except Exception:
                continue
            if not any(k in txt for k in keys):
                continue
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
                c = (o.get("data") or {}).get("content") or []
                t = "\n".join(x.get("text", "") for x in c
                              if isinstance(x, dict) and x.get("type") == "text").strip()
                if not t:
                    continue
                if t.startswith("This is an automatically") or "<goal_round>" in t:
                    continue
                if "sent a message:" in t or "Background subagent" in t:
                    continue
                if "AssetBundle 立绘数据驱动还原" in t:
                    continue
                if not any(k in t for k in keys):
                    continue
                ts = o.get("time")
                dt = datetime.fromtimestamp(ts / 1000, CST) if ts else None
                hits.append((dt, os.path.basename(dirpath), o.get("seq"), t))
    hits.sort(key=lambda x: x[0] or datetime.min.replace(tzinfo=CST))
    print("命中 %d 条" % len(hits))
    print()
    for dt, sess, seq, t in hits:
        print("=" * 72)
        print("[%s] %s seq=%s" % (dt.strftime("%Y-%m-%d %H:%M") if dt else "?", sess, seq))
        print(t[:800])
        print()
    return 0


if __name__ == "__main__":
    sys.exit(main())
