# -*- coding: utf-8 -*-
"""在指定 DSH 会话里搜索关键词（流式解压，不落盘）。

DSH 会话文件是多帧 zstd 的 jsonl。这里按 zstd 帧流式解压，
逐行扫描 JSON，命中关键词就打印上下文。

用法：
  py -3 scripts/diag/search_session.py <session-file> "关键词1" "关键词2" ...
"""
import io, json, os, re, sys

sys.stdout.reconfigure(encoding="utf-8")

def iter_text(path):
    """流式解压多帧 zstd，返回文本块。"""
    try:
        import zstandard as zstd
    except ImportError:
        sys.stderr.write("缺少 zstandard，尝试 pip 安装\n")
        raise
    dctx = zstd.ZstdDecompressor()
    buf = bytearray()
    with open(path, "rb") as f:
        data = f.read()
    # 逐帧解压
    pos = 0
    n = len(data)
    while pos < n:
        # 找 zstd magic 0x28 B5 2F FD
        if data[pos:pos+4] != b'\x28\xb5\x2f\xfd':
            nxt = data.find(b'\x28\xb5\x2f\xfd', pos+1)
            if nxt < 0:
                break
            pos = nxt
            continue
        try:
            obj = dctx.decompressobj()
            chunk = obj.decompress(data[pos:])
            buf.extend(chunk)
            used = obj.unused_data
            if used:
                pos = n - len(used)
            else:
                break
        except Exception:
            pos += 4
    return bytes(buf).decode('utf-8', 'replace')

def main():
    if len(sys.argv) < 3:
        print(__doc__); return 2
    path = sys.argv[1]
    keys = sys.argv[2:]
    print("解压中:", path)
    txt = iter_text(path)
    print("解压后大小: %.1f MB" % (len(txt)/1048576.0))
    lines = txt.splitlines()
    print("行数:", len(lines))
    print()
    for i, ln in enumerate(lines):
        for k in keys:
            if k in ln:
                # 尽量解析成可读文本
                try:
                    o = json.loads(ln)
                    s = json.dumps(o, ensure_ascii=False)
                except Exception:
                    s = ln
                # 截取关键词附近
                idx = s.find(k)
                a = max(0, idx-400); b = min(len(s), idx+900)
                print("="*70)
                print("L%d [%s]" % (i+1, k))
                print(s[a:b])
                print()
                break
    return 0

if __name__ == "__main__":
    sys.exit(main())