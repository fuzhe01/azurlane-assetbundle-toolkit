"""只读诊断：三个 undefined 出口的共同根因。

出口：__l2ClickCdState(L12287) / __l2ApplyDownTarget(L12362) / __l2Type3HoldTest(L12532)
文档推测：同一 try 块里某处抛错 ⇒ 后面的赋值全跳过（TDZ / ReferenceError）
本脚本只读源码，定位：
  ① 三个出口各自在哪个 try 块
  ② 它们之前最近的 try 起点与 catch
  ③ 块内是否有「定义在后、引用在前」的 const（TDZ 高风险）
"""
import io
import re
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'
lines = io.open(P, encoding='utf-8', errors='replace').read().split('\n')

targets = {
    '__l2ClickCdState': None,
    '__l2ApplyDownTarget': None,
    '__l2Type3HoldTest': None,
}
for i, l in enumerate(lines, 1):
    for t in targets:
        if targets[t] is None and ('window.' + t) in l and '=' in l:
            targets[t] = i

print('=== 三个出口的定义行 ===')
for t, ln in targets.items():
    print('  %-24s L%s' % (t, ln))

print()
print('=== 每个出口所在的最近 try 块（向前找未闭合的 try{）===')
for t, ln in targets.items():
    if ln is None:
        continue
    # 向前扫，找最近的 `try{` 到它的配对
    depth = 0
    start_try = None
    for j in range(ln - 1, max(0, ln - 400), -1):
        s = lines[j]
        # 简单计数（这一带无模板串，够用）
        opens = s.count('{')
        closes = s.count('}')
        if re.search(r'\btry\s*\{', s) and depth == 0:
            start_try = j + 1
            break
        depth += closes - opens
    print('  %-24s 定义L%-6s 最近try起点L%s' % (t, ln, start_try))

print()
print('=== L12270..L12300（ClickCdState 周围）===')
for i in range(12269, min(12301, len(lines))):
    print('%5d| %s' % (i + 1, lines[i][:100]))

print()
print('=== L12350..L12375（ApplyDownTarget 周围）===')
for i in range(12349, min(12376, len(lines))):
    print('%5d| %s' % (i + 1, lines[i][:100]))

print()
print('=== L12520..L12540（Type3HoldTest 周围）===')
for i in range(12519, min(12541, len(lines))):
    print('%5d| %s' % (i + 1, lines[i][:100]))