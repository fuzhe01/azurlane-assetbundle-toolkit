"""从 stash@{0} 恢复「待机动作轮播池」到 HEAD（跳过已并入的 merge 回归注释）。

## 为什么需要手工挑
stash 相对其父提交有 6 个 hunk，其中：
  · hunk 1（L691 `<script>spine-all.js` 删除 + 注释）—— **HEAD 已用别的形式实现**
    （HEAD 里那是纯注释说明，位置和措辞都不同），不能重复插入
  · 其余 5 个 hunk 是轮播池逻辑 —— HEAD 完全没有，要恢复

## 做法
不整体 `git stash apply`（会冲突），改为：
  ① 从 stash 版本抽出「轮播池相关代码块」原文
  ② 按内容锚点插进 HEAD 对应位置
  ③ 逐块校验插入成功

## 恢复的 5 块
A. `_l2Pool` / `_l2PoolLast` / `_l2IdleGroup` 声明 + `_idleGroupFallback` 兜底
B. `_buildPool()` 定义（读 `__L2_MOTION_POOL`，按运动量加权）
C. `_pickNext()` / `_rotateIdle()` + `__l2IdleGroupInit` 出口
D. `_startMotion` 里首播走池子
E. 播放完成回调里触发轮换
"""
import io
import re
import subprocess
import sys

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

ROOT = r'D:\azurlane-assetbundle-toolkit'
F = 'gallery_src/index.html'
P = ROOT + '\\' + F.replace('/', '\\')


def git(*a):
    r = subprocess.run(['git'] + list(a), cwd=ROOT, capture_output=True)
    return r.stdout.decode('utf-8', 'replace'), r.returncode


stash_text, _ = git('show', 'stash@{0}:%s' % F)
if not stash_text:
    print('读不到 stash 版本')
    sys.exit(1)

head_text = io.open(P, encoding='utf-8').read()

# 先确认 HEAD 里确实缺这些
FORBID = ['_buildPool', '_pickNext', '_rotateIdle', '_l2PoolLast']
present = [k for k in FORBID if k in head_text]
if present:
    print('⚠️ HEAD 里已存在: %s —— 可能已恢复过，中止' % present)
    sys.exit(1)
print('✅ 确认 HEAD 缺轮播池逻辑，开始恢复')

# ── 抽 A+B+C 块：从 `_l2Pool` 声明到 `_rotateIdle` 结束 ──
m_start = stash_text.find('    let _l2Pool=null;')
if m_start < 0:
    print('找不到 A 块起点')
    sys.exit(1)
# 找 B/C 块的终点：`_rotateIdle` 之后第一个 `};` 后跟空行的位置
m_rot = stash_text.find('const _rotateIdle=', m_start)
if m_rot < 0:
    print('找不到 _rotateIdle')
    sys.exit(1)
# 从 _rotateIdle 起往后找平衡的 `};`
depth = 0
i = stash_text.find('{', m_rot)
j = i
while j < len(stash_text):
    if stash_text[j] == '{':
        depth += 1
    elif stash_text[j] == '}':
        depth -= 1
        if depth == 0:
            j += 1
            break
    j += 1
# 吃掉尾部 `;` 与换行
while j < len(stash_text) and stash_text[j] in ';\n':
    j += 1
BLOCK = stash_text[m_start:j]
print('  抽出块长度: %d 字符 / %d 行' % (len(BLOCK), BLOCK.count('\n')))

# ── 插入位置：HEAD 里 `const idleGroup=` 那一行之后 ──
anchor = '    const idleGroup=[\'idle\',\'main\',\'home\'].find(g=>groups.includes(g))||groups[0]||null;'
if anchor not in head_text:
    # 试 HEAD 里的实际写法
    m = re.search(r'^(\s*)const idleGroup=.*$', head_text, re.M)
    if not m:
        print('找不到 idleGroup 定义')
        sys.exit(1)
    anchor = m.group(0)
    print('  用实际 anchor: %s' % anchor.strip()[:80])

head_text = head_text.replace(anchor, anchor + '\n' + BLOCK.rstrip('\n'), 1)

io.open(P, 'w', encoding='utf-8', newline='\n').write(head_text)
print('  已插入 A+B+C 块')

# 报告剩余要手工处理的块
print()
print('  剩余待插入的块（D: _startMotion / E: 完成回调）需另处理')
for k, pat in (('D _startMotion', r'mm\._startMotion'),
               ('E 完成回调', r'setFinishedMotionHandler')):
    st = stash_text.count(pat) if pat.replace('\\', '') in stash_text else 0
    print('    %-16s stash 出现 %d 次' % (k, len(re.findall(pat, stash_text))))
