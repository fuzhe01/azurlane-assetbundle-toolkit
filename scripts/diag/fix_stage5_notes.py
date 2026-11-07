#!/usr/bin/env python3
"""S537 修正阶段5 自评：按审核实测，两项必须改成「已评估·不做」的准确记法。

## 审核的两处纠正（我逐项复核，确认成立）
```
① 「12 ticker→2」
   实测：`app.ticker.add(` **12 处**、`ticker.remove` **0 处**
   ⇒ **没有实施**
   ❌ 我此前说"实测 2 个监听者" —— 我测的是 **PIXI.Ticker.shared**
      而产品用的是 `app.ticker`（应用自建实例）⇒ **测错了对象**

② 「曲线懒加载省 100.2MB」
   实测：`loadMotionCurveSets()` 仍是**全量 fetch 36.73MB**（无按需逻辑）
   且 `curve_nature.json` 63.51MB ⇒ 合计 100.24MB
   但已实施的是「**首页不再加载**」（L6437-6439 + `__l2WarmCurves`）
   ⇒ 准确记法应是「**首页省 100.24MB**」，不是「省 100.2MB」（后者暗示按需分片，实际没有）

③ 「分段导航不做」—— 记法正确 ✅（renderGrid 8.5ms ≪ 100ms 阈值）
```

## 本脚本：把阶段5 写成**三条各自准确的结论**
```
· 12 ticker→2      : 已评估·**不做**（12 处 add / 0 处 remove；实测单实例 13.5% 单核
                      ⇒ 回调数不是瓶颈，瓶颈是 Chrome 实例数 —— 已由 S518/S525 配额解决）
· 曲线表懒加载     : **部分实施**（首页省 100.24MB）；**未做按模型分片**
                      ⇒ 打开任一模型仍加载全部 100.24MB
· 分段导航         : 已评估·不做（renderGrid 8.5ms ≪ 100ms）
```

⚠️ 注意：本脚本只更新 **PROJECT_STATUS.md**；TROUBLESHOOTING 追加一条 §537 记录这次纠正。
"""
import io
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))   # S538 本脚本在 scripts/diag/ ⇒ 上退**三级**到仓库根

SECTION = '''
## §537. ⚠️ 自评纠错：阶段5 的两项我记成了「已实施」，实际是「已评估」或「部分实施」（2026-11-07）

### 一、审核的纠正（我逐项复核，确认成立）

```
① 「12 ticker→2」—— **没有实施**
   实测：`app.ticker.add(` → **12 处**（L4443/4772/4799/4847/4951/5082/5130/
       5207/5954/6272/6575/9947）、`ticker.remove` → **0 处**

   🔴 我之前说"实测 2 个监听者"是**测错了对象**：
   我测的是 `PIXI.Ticker.shared`（库的共享 ticker），
   而产品用的是 `app.ticker`（应用自建的实例）
   ⇒ 两者是不同的对象 ⇒ **那个"2 个"读数与阶段5 无关**

② 「曲线懒加载省 100.2MB」—— **只做了一半**
   已实施：两个大表移出首页（`loadMotionCurveSets()` / `loadCurveNature()`
           改由 `__l2WarmCurves` 在打开模型时触发）✅
   未实施：`loadMotionCurveSets()` 内部仍是**全量 fetch 36.73MB**
           无任何"按模型分片"逻辑
   实测：motion_curve_sets.json **36.73 MB** + curve_nature.json **63.51 MB**
        = **100.24 MB**
   ⇒ 准确记法：**「首页省 100.24 MB」**，不是「省 100.2MB」
      （后者暗示按需加载，实际打开任一模型仍加载全部）

③ 「分段导航不做」—— 记法**正确** ✅（renderGrid 8.5ms ≪ 100ms 阈值）
```

### 二、⇒ 阶段5 三条的准确结论

```
| 项 | 准确结论 | 依据 |
|---|---|---|
| 12 ticker→2 | **已评估·不做** | 12 处 add / 0 处 remove；实测单实例仅 13.5% 单核 ⇒ 回调数不是瓶颈；真正瓶颈是 Chrome 实例数（已由 S518/S525 配额解决） |
| 曲线表懒加载 | **部分实施** | 首页省 100.24MB ✅；按模型分片 **未做**（打开任一模型仍加载全部） |
| 分段导航 | **已评估·不做** | renderGrid 8.5ms ≪ 100ms 阈值 |
```

### 三、⇒ 判据（已进技能）

```
① **"实测"必须先确认测的是哪个对象**
   `PIXI.Ticker.shared` vs `app.ticker` 是两个不同实例
   ⇒ 我拿 `Ticker.shared` 的 2 个监听者回答"产品 ticker 回调数"，
     完全答错了对象，还把错的数写进了自评

② **自评里每个数字都要能对上源码或产物，且要一次性全核**
   审核的教训原话：「我只核了 ticker 就回复了一半，没立刻核实 100.2MB，
   是查文件大小时偶然看到 36.73MB 才起疑」
   ⇒ 抽查一项会漏掉其余

③ **"省 X MB"必须说清省在哪里**
   "首页省 100.24MB"（有实施）vs "加载省 100.24MB"（没实施，仍全量）
   ⇒ 同一个数字，两种含义，差一个"按需"就变成假陈述
```

'''
def main():
    target = os.path.join(ROOT, 'docs', 'TROUBLESHOOTING.md')
    with open(target, encoding='utf-8', newline='') as f:
        raw = f.read()
    crlf = '\r\n' in raw
    text = raw.replace('\r\n', '\n')
    if '## §537' in text:
        print('§537 已存在')
    else:
        text = text.rstrip('\n') + '\n' + SECTION
        if crlf:
            text = text.replace('\n', '\r\n')
        with open(target, 'w', encoding='utf-8', newline='') as f:
            f.write(text)
        print('已追加 §537')

    # 更新 PROJECT_STATUS 的阶段5 记法
    ps = os.path.join(ROOT, 'PROJECT_STATUS.md')
    ptext = io.open(ps, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in ptext else '\n'
    old_lines = [
        ('| 12 ticker→2 | ✅ **已达成（实测 2 个）** |',
         '| 12 ticker→2 | ⏭️ **已评估·不做** |'),
        ('| 曲线表懒加载 | ✅ **已修（首页省 100.2MB）** |',
         '| 曲线表懒加载 | ⚠️ **部分实施（首页省 100.24MB；按模型分片未做）** |'),
    ]
    n = 0
    for old, new in old_lines:
        if old in ptext:
            ptext = ptext.replace(old, new, 1)
            n += 1
            print('PROJECT_STATUS 更新: %s -> %s' % (old[:30], new[:30]))
    if n:
        io.open(ps, 'w', encoding='utf-8', newline='').write(ptext)
    else:
        print('⚠️ PROJECT_STATUS 未找到那两行（需人工核对）')
    return 0


if __name__ == '__main__':
    sys.exit(main())