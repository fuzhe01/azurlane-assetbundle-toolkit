"""列出 `onUp` 里全部「静默丢弃」路径及其条件 —— 判断原因三能否低风险治理。

## 判据
对 `onUp`（index.html:13877 起）范围内的每条 `return;`：
  ① 它在哪个缩进/嵌套块里
  ② 它的**直接触发条件**（向上找最近的 if/else 分支头）
  ③ 丢弃后有没有任何可观测痕迹（写 window.* / 改 pill / console）

有痕迹的 = 可诊断；无痕迹的 = **静默**（用户和探针都看不出发生了什么）。
"""
import io
import re

HTML = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'
L = io.open(HTML, encoding='utf-8', errors='replace').read().split('\n')

START = 13877 - 1            # onUp 定义行（0-based）
d = 0
end = None
for j in range(START, len(L)):
    d += L[j].count('{') - L[j].count('}')
    if j > START and d <= 0:
        end = j
        break

print('onUp: L%d .. L%d（%d 行）' % (START + 1, end + 1, end - START + 1))
print()

rets = []
for j in range(START, end + 1):
    t = L[j]
    if re.search(r'\breturn;\s*$', t.rstrip()) or re.search(r'\breturn;\s*(/\*|\*/|//)', t):
        ind = len(t) - len(t.lstrip())
        rets.append((j + 1, ind, t.strip()))

print('=== 共 %d 条 `return;` ===' % len(rets))
seen = 0
for ln, ind, txt in rets:
    # 向上找最近的 if 头（缩进不大于当前，且以 if/}else 开头）
    cond = '(未找到条件头)'
    for k in range(ln - 2, START - 1, -1):
        s = L[k]
        sd = len(s) - len(s.lstrip())
        st = s.strip()
        if sd <= ind and (st.startswith('if(') or st.startswith('if (')
                          or st.startswith('}else') or st.startswith('else if')):
            cond = st[:120]
            break
    # 该行前后 3 行内有没有可观测痕迹
    ctx = ' '.join(L[max(0, ln - 4):min(len(L), ln + 1)])
    trace = []
    if 'pill.textContent' in ctx or "getElementById('l2Hit')" in ctx:
        trace.append('pill')
    if 'window.__' in ctx:
        trace.append('window出口')
    if 'console.' in ctx:
        trace.append('console')
    tag = ('可观测:' + '/'.join(trace)) if trace else '★ 静默（无任何痕迹）'
    print('  L%-6d 缩进%-3d %-16s ｜ 条件: %s' % (ln, ind, tag, cond))
    if not trace:
        seen += 1

print()
print('静默丢弃路径：%d / %d（%.0f%%）' % (seen, len(rets), 100.0 * seen / len(rets)))
