# -*- coding: utf-8 -*-
"""从 DSH 会话中提取所有「用户消息」原文，可选按关键词过滤。

用法：
  py -3 scripts/diag/dump_user_msgs.py <session.zstd> [关键词...]
"""
import io, json, sys

sys.stdout.reconfigure(encoding="utf-8")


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
    keys = sys.argv[2:]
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
        if t:
            msgs.append((o.get("seq"), o.get("time"), t))
    print("用户消息总数:", len(msgs))
    print()
    for seq, t_, t in msgs:
        if keys and not any(k in t for k in keys):
            continue
        print("=" * 70)
        print("seq=%s" % seq)
        print(t[:1200])
        print()


if __name__ == "__main__":
    main()
