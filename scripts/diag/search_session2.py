# -*- coding: utf-8 -*-
"""更快地在 DSH 会话里搜关键词：zstd 流式读取（支持多帧连续）。

DSH 的 session.v4.jsonl.zstd 是多帧 zstd 串接；zstandard 的
stream_reader 默认只能读第一帧，这里用 decompressobj 循环 + 大块读取。

用法：py -3 scripts/diag/search_session2.py <file> "kw1" "kw2" ...
输出：命中的行号 + 关键词前后 600 字
"""
import json
import os
import sys

sys.stdout.reconfigure(encoding="utf-8")


def decompress_all(path, max_bytes=None):
    import zstandard as zstd
    dctx = zstd.ZstdDecompressor()
    out = bytearray()
    with open(path, "rb") as f:
        raw = f.read()
    n = len(raw)
    pos = 0
    frames = 0
    MAGIC = b"\x28\xb5\x2f\xfd"
    while pos < n:
        if raw[pos:pos + 4] != MAGIC:
            nxt = raw.find(MAGIC, pos + 1)
            if nxt < 0:
                break
            pos = nxt
            continue
        try:
            dobj = dctx.decompressobj()
            # 一次喂完剩余数据；decompressobj 会在帧结束时给出 unused_data
            chunk = dobj.decompress(raw[pos:])
            out.extend(chunk)
            frames += 1
            used = dobj.unused_data
            if used:
                pos = n - len(used)
            else:
                break
        except Exception as e:
            sys.stderr.write("frame@%d err %s\n" % (pos, e))
            pos += 4
        if max_bytes and len(out) > max_bytes:
            break
    sys.stderr.write("frames=%d, out=%.1f MB\n" % (frames, len(out) / 1048576.0))
    return bytes(out)


def main():
    if len(sys.argv) < 3:
        print(__doc__)
        return 2
    path = sys.argv[1]
    keys = sys.argv[2:]
    txt = decompress_all(path)
    text = txt.decode("utf-8", "replace")
    hits = 0
    for i, ln in enumerate(text.splitlines()):
        for k in keys:
            if k in ln:
                hits += 1
                s = ln
                try:
                    o = json.loads(ln)
                    s = json.dumps(o, ensure_ascii=False)
                except Exception:
                    pass
                idx = s.find(k)
                a = max(0, idx - 600)
                b = min(len(s), idx + 1200)
                print("=" * 72)
                print("L%d  kw=%s  (line len %d)" % (i + 1, k, len(s)))
                print(s[a:b])
                print()
                break
    print("\n总命中行数:", hits)
    return 0


if __name__ == "__main__":
    sys.exit(main())
