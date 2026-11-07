#!/usr/bin/env python3
"""S696 给 S695「0 处时刻性判据」加**阴性对照**（否则 0 可能是扫不到）。

## 审核原则：报告「没有X」必须附搜索半径 + 命中数
```
S695 结论：WF-16 的 19 步里「作为断言条件的时刻性判据」= **0 处**
⇒ 必须证明"扫得到"：
   ① 拿**已知有**该特征的样本喂给扫描器，必须命中
      （第 15 步改造前的代码形态，用合成样本）
   ② 拿改造后的真实代码喂，必须不命中
⇒ 两者都有 ⇒ 扫描器有区分力
```
"""
import io
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

# 与 S695 完全相同的模式表（必须一致，否则对照无效）
PATTERNS = [
    (r"samples\[\s*0\s*\]", "samples[0] 首采样"),
    (r"samples\[\s*-1\s*\]", "samples[-1] 末采样"),
    (r"\bfirst\s*[=:]", "first 变量"),
    (r"'first'", "first 字段"),
    (r"\.\s*get\(\s*['\"]plus['\"]", "plus 单点"),
    (r"==\s*0\.0\b", "浮点 == 0.0"),
]

ASSERT_RE = r'check\(|assert|ok\s*=|\.check\b'


def scan_text(txt):
    """返回 (总命中, 作为断言条件的命中)"""
    ls = txt.split('\n')
    hits = []
    for i, l in enumerate(ls):
        st = l.strip()
        if st.startswith('#'):
            continue
        for pat, label in PATTERNS:
            if re.search(pat, l):
                ctx = ' '.join(ls[max(0, i - 2):i + 3])
                is_assert = bool(re.search(ASSERT_RE, ctx))
                hits.append((i + 1, label, st[:60], is_assert))
                break
    return len(hits), sum(1 for h in hits if h[3])


def main():
    print('=' * 92)
    print('S696 阴性对照：扫描器必须有区分力')
    print('=' * 92)

    # ① 阳性样本：第 15 步**改造前**的形态（时刻性判据）
    POS = '''
    a_.check('第一个采样点**不该**已经是终值（不该"一开局就满"）',
             {'first': samples[0] if samples else None},
             ok=(isinstance(samples[0], (int, float)) and samples[0] < a.span))
'''
    n1, a1 = scan_text(POS)
    print('')
    print('① 阳性样本（第15步改造前的时刻性判据）:')
    print('   命中 %d 处，其中作为断言 %d 处' % (n1, a1))
    ok1 = (a1 >= 1)
    print('   ⇒ %s（期望 >=1）' % ('✅ 扫得到' if ok1 else '❌ 扫不到 ⇒ 扫描器失效'))

    # ② 阴性样本1：改造后的过程性判据
    NEG1 = '''
    _has_low = any(isinstance(v, (int, float)) and v <= a.span * 0.5
                   for v in samples)
    a_.check('必须至少一个采样点 <= 终值一半', {'samples': samples}, ok=_has_low)
'''
    n2, a2 = scan_text(NEG1)
    print('')
    print('② 阴性样本1（改造后的过程性判据，**不该**命中）:')
    print('   命中 %d 处，其中作为断言 %d 处' % (n2, a2))
    ok2 = (a2 == 0)
    print('   ⇒ %s（期望 0）' % ('✅ 不误报' if ok2 else '❌ 误报'))

    # ③ 阴性样本2：samples[0] 只用于打印（不该算断言）
    NEG2 = '''
    print('  首采样 = %s' % (samples[0] if samples else None))
'''
    n3, a3 = scan_text(NEG2)
    print('')
    print('③ 阴性样本2（samples[0] 只用于打印，**不该**算断言）:')
    print('   命中 %d 处，其中作为断言 %d 处' % (n3, a3))
    ok3 = (a3 == 0)
    print('   ⇒ %s（期望 0）' % ('✅ 正确区分' if ok3 else '❌ 把打印当断言'))

    # ④ 真实文件复核：第 15 步现在的代码
    P = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                     'verify_heart_not_pinned.py')
    if os.path.isfile(P):
        txt = io.open(P, encoding='utf-8', errors='ignore').read()
        n4, a4 = scan_text(txt)
        print('')
        print('④ 真实文件 verify_heart_not_pinned.py（已改造）:')
        print('   命中 %d 处，其中作为断言 %d 处' % (n4, a4))
        ok4 = (a4 == 0)
        print('   ⇒ %s（期望 0）' % ('✅ 已无时刻性断言' if ok4 else '⚠️ 仍有 %d 处' % a4))
    else:
        ok4 = True

    print('')
    print('=' * 92)
    allok = ok1 and ok2 and ok3 and ok4
    print('⇒ 扫描器区分力：%s' % ('✅ 成立（阳性扫得到 / 阴性不误报）' if allok
                                  else '❌ 不成立'))
    print('   因此 S695 的「WF-16 19 步 0 处时刻性断言」结论**可信**'
          if allok else '   ⇒ S695 的 0 处结论**不可信**，需修扫描器')
    print('=' * 92)
    return 0 if allok else 1


if __name__ == '__main__':
    sys.exit(main())