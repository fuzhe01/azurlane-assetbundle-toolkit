# -*- coding: utf-8 -*-
"""快速搜索 DSH 会话（read_across_frames 一次读完，几十秒）。"""
import io
import json
import sys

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
    print("解出 %.1f MB, %d 行" % (len(txt) / 1048576.0, txt.count("\n") + 1))
    print()
    hits = 0
    for i, ln in enumerate(txt.splitlines()):
        for k in keys:
            if k in ln:
                hits += 1
                s = ln
                try:
                    s = json.dumps(json.loads(ln), ensure_ascii=False)
                except Exception:
                    pass
                idx = s.find(k)
                a = max(0, idx - 700)
                b = min(len(s), idx + 1400)
                print("=" * 74)
                print("L%d  kw=%s" % (i + 1, k))
                print(s[a:b])
                print()
                break
    print("\n总命中:", hits)


if __name__ == "__main__":
    main()
