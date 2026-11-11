import re
p = r"Output\Live2D\kelifulan_8\kelifulan_8.moc3"
b = open(p,"rb").read()
print("size:", len(b))
print("magic:", b[:4])
# 找所有 4 字节可打印 ASCII 块并统计
toks = re.findall(rb"[A-Za-z0-9_\-]{4,6}", b[:200000])
import collections
c = collections.Counter(toks)
# 只看像 section 标签的短 token
cand = [(v,k) for k,v in c.items() if 2 <= len(k) <= 6 and v <= 3]
print("rare ascii tokens near head:", sorted((x for x in cand if len(x[1])<=4), reverse=True)[:40])
# 常见 moc3 section 标签探测
for tag in [b"MOC3", b"ACON", b"CANV", b"ARTP", b"Part", b"PosP", b"Pose", b"POSE", b"KEYP", b"KEYS"]:
    print(tag, "->", b.count(tag))
