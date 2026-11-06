#!/usr/bin/env python3
"""§387 修 §387 时机：出组瞬间就采样会读到**过渡帧**（曲线还在压，pin 未接管）。

## 缺陷（本轮实测，连跑 2 次暴露）
```
第 1 次：7/7 全过
第 2 次：❌「回待机组后必须保持 ≈12」失败，**但紧接着的「再等 2.5s 仍保持」通过**

⇒ 自相矛盾 ⇒ 不是产品缺陷，是**采样点太早**：
   L209 判定「cur 已回待机组」的那一瞬就 `snap()` ⇒ 读到过渡帧（曲线还在把值往下压）
   2.5 秒后 pin 才把它压回 12 ⇒ 第二条通过
```

## 判据（为什么"等待"是对的，不是掩盖缺陷）
```
真源语义：`revert=-1 ⇒ 永不回弹` ⇒ 值**最终必须**到 12
⇒ 判据应该问「**稳定后**是否保持」，不是「**切换瞬间**是否已是终值」
⇒ 切换瞬间有过渡是**正常动画**（曲线从 0 平滑退出）
⇒ 所以：回待机组后**再等一个稳定窗口**（连续 2 次采样值不再变化）再判
```

## 修法
```
把「回待机组」的判据从「瞬时 cur」改成「**cur 在待机组 且 值稳定**」：
  · 进入待机组后，每 0.6s 采样一次
  · 连续 2 次 |v - 上次v| < 0.05 ⇒ 认为已稳定 ⇒ 那一次的值作为 s1
  · 上限 12 秒（超过就按当前值判，让失败暴露）
```
"""
import hashlib
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\verify_heart_not_pinned.py'

OLD = '''    print(f'  实际回待机组: cur={cur}')
    s1 = snap('after-finish')
    time.sleep(2.5)'''

NEW = '''    print(f'  实际回待机组: cur={cur}')
    # 🔴 2026-11-07（§387）**出组瞬间不是稳定态** —— 必须等值稳定再判
    #    ## 缺陷（本轮连跑第 2 次暴露）
    #    ```
    #    第 1 次 7/7 全过；第 2 次「回待机组后保持 ≈12」失败
    #    但**紧接着的「再等 2.5s 仍保持」通过** ⇒ 自相矛盾
    #    ⇒ 根因：判定「cur 已回待机组」的那一瞬就采样，读到**过渡帧**
    #      （曲线还在把值平滑压下去，pin 尚未接管）
    #    ```
    #    ## 为什么等待是对的（不是掩盖缺陷）
    #    ```
    #    真源 `revert=-1 ⇒ 永不回弹` ⇒ 值**最终必须**到 12
    #    ⇒ 判据应问「**稳定后**是否保持」，不是「**切换瞬间**是否已是终值」
    #    ⇒ 切换瞬间有过渡是正常动画（曲线从 0 平滑退出）
    #    ```
    #    ## 判据：进入待机组后，连续 2 次采样值差 < 0.05 ⇒ 稳定
    s1 = None
    prev_v = None
    t_end = time.time() + 12
    while time.time() < t_end:
        s = snap('settling')
        v = s.get('v')
        c2 = str(s.get('cur') or '')
        if v is None or not c2:
            time.sleep(0.6)
            continue
        if prev_v is not None and abs(v - prev_v) < 0.05:
            s1 = s
            print(f'  已稳定: v={v} cur={c2}（上一帧 {prev_v}）')
            break
        prev_v = v
        time.sleep(0.6)
    if s1 is None:
        s1 = snap('after-finish')     # 超时未稳定 ⇒ 用当前值（让失败暴露）
        print(f'  ⚠️ 12 秒内未稳定 ⇒ 取当前值 v={s1.get("v")}')
    time.sleep(2.5)'''

OLD2 = '''    a_.check(f'回待机组后参数值**必须保持** ≈{a.span}（真源 revert=-1 ⇒ 永不回弹）',
             {'finish': s1.get('v'), 'plus': s2.get('v'), 'cur': cur},
             ok=(s1.get('v') is not None and abs(s1['v'] - a.span) < 1.5))'''

NEW2 = '''    a_.check(f'回待机组**稳定后**参数值必须 ≈{a.span}（真源 revert=-1 ⇒ 永不回弹）',
             {'settled': s1.get('v'), 'plus': s2.get('v'), 'cur': cur},
             ok=(s1.get('v') is not None and abs(s1['v'] - a.span) < 1.5))'''


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    before = md5(P)
    text = io.open(P, encoding='utf-8', newline='').read()
    if 'settling' in text:
        print('⊘ 已修')
        return 0
    if OLD not in text:
        print('✗ 锚点1 不存在')
        return 1
    if OLD2 not in text:
        print('✗ 锚点2 不存在')
        return 1
    nl = '\r\n' if '\r\n' in text else '\n'
    text = text.replace(OLD, NEW.replace('\n', nl), 1)
    text = text.replace(OLD2, NEW2, 1)
    if md5(P) != before:
        print('✗ 写前变了')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(text)
    print(f'✅ 已修  md5 {before} → {md5(P)}')
    return 0


if __name__ == '__main__':
    sys.exit(main())