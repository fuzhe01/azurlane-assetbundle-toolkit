#!/usr/bin/env python3
"""S466c 扩展守护：`verify_blend_equivalence.py` 必须**同时守两件事**（审核的纠正）。

## 审核的纠正（我接受）
```
我原来的守护只守：mode=2 全部 start_value == 0
审核指出：这只守了「Additive 不必实现」，**漏了真正会丢的那批** —
         mode=1 且有 start_value != 0 的行（4 行），它们的初值**必须被应用**
⇒ 守护要分两支：
   ① mode=2（Additive）: 全部 start_value == 0 ⇒ 等价成立
      （若出现非 0 ⇒ Additive 必须真实现）
   ② mode=1（Override）: start_value != 0 的行 ⇒ **必须在前端被初始化应用**
      （判据：前端有「初始化 Override」实现 + 有端到端脚本守着那 4 行）
```
"""
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\verify_blend_equivalence.py'

NEW_TAIL = '''
    # ── S466c 第二支守护：mode=1 且有 start_value != 0 的行「必须被应用」 ──
    m1_nonzero = []
    for k, v in rows.items():
        if not isinstance(v, dict):
            continue
        if v.get('mode') == 1:
            sv = v.get('start_value')
            if sv not in (0, 0.0, None, ''):
                m1_nonzero.append((k, str(v.get('draw_able_name') or ''),
                                   str(v.get('parameter') or ''), sv,
                                   v.get('revert')))
    print('')
    print("  ③ mode=1 且 start_value != 0 : **%d 行**" % len(m1_nonzero))
    for k, draw, param, sv, rv in m1_nonzero:
        print('       id=%-11s %-14s %-14s start_value=%-6s revert=%s'
              % (k, draw, param, sv, rv))
    # 这些行必须由「初始化 Override」覆盖；前端应有对应实现
    has_init_impl = 'S461' in src and '_initOvDone' in src
    print("    前端有「初始化 Override」实现 : %s"
          % ('✅' if has_init_impl else '❌ **缺失 ⇒ 这些初值不会被应用**'))
    if m1_nonzero and not has_init_impl:
        ok = False
        print("    ⚠️ 有 %d 行初值却无实现 ⇒ 判失效" % len(m1_nonzero))
    return 0 if ok else 1
'''


def main():
    text = io.open(P, encoding='utf-8', newline='').read()
    if 'S466c' in text:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'

    # 把原来的结尾 `return 0 if ok else 1` 换成新尾
    old_tail = "    return 0 if ok else 1"
    idx = text.rfind(old_tail)
    if idx < 0:
        print('FAIL: cannot find tail')
        return 1
    text = text[:idx] + NEW_TAIL.replace('\n', nl).lstrip('\r\n')
    io.open(P, 'w', encoding='utf-8', newline='').write(text)
    print('OK extended guard to cover mode=1')
    return 0


if __name__ == '__main__':
    sys.exit(main())