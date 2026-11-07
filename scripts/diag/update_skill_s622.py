#!/usr/bin/env python3
"""S622 更新技能：version 末位 +1，追加本轮四条判据。"""
import io
import os
import re
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = r'D:\azurlane-assetbundle-toolkit'
P = os.path.join(ROOT, '.agents', 'skills', 'live2d-web-runtime-integration',
                 'SKILL.md')

ADD = '''
## §26. 探针/仪器自检补充判据（2026-11-08，全部来自真实事故）

### 26.1 同一个对象不要在多个位置整对象赋值

```
症状（本轮 4 次）：`out.headClick={...}` 出现在 4 个不同位置
  S615 写 geom  → 被 S610 的 drift 覆盖
  S616 写 click → 连带把 geom 覆盖
⇒ 每次整对象赋值都丢掉前面写入的字段
⇒ 探针读不到诊断 ⇒ 排查时无从下手

正确做法（两种，选一，**混用就错**）：
  ① 单一写入口：先 `const HC={}`，各诊断写 `HC.xxx=`，最后
     `out.headClick = Object.assign({}, HC, { ...业务字段 });` 只赋一次
  ② 逐字段赋值：`out.headClick.geom = ...; out.headClick.drift = ...;`
     **不要**再出现 `out.headClick = {...}`

判据：`grep -c 'out.headClick='` 应 ≤ 1（若 >1 就是重复整对象赋值）
```

### 26.2 改 Python 内嵌 JS 块后必须用 `node --check`

```
事故（本轮 2 次）：
  改了 `JS = r"""..."""` 里的代码 ⇒ 括号失衡
  `py_compile` 通过 ⇒ **它只查 Python 语法，查不出内嵌 JS**
  运行时才报 `EVALERR Uncaught | SyntaxError: Missing catch or finally after try`
  ⇒ 5 个模型全挂，输出被巨型 JSON 淹没，看不出错误行

正确验法（唯一可靠）：
  ① 用正则从 .py 里抽出 `JS = r"""..."""` 的内容
  ② 写到临时 .js
  ③ `node --check <临时文件>`
  ⇒ 它会给出**精确行号与列号**（本轮定位到 L346 / L465）
  ⇒ 见 `scripts/diag/check_iv_js.py`
```

### 26.3 修「疑似回归」前先做零差异核对

```
事故（本轮）：WF-16 第 4 步红，我连续改了 5 轮探针（S610→S617）全失败
真正该做的第一步：
  `git diff <上次全绿commit> HEAD -- gallery_src/index.html`
  ⇒ 输出 **0 行** ⇒ 产品代码零差异 ⇒ **不是回归** ⇒ 不用再猜机制

⇒ 判据：任何「某步由绿变红」的排查，第一步永远是
   「产品目录与上次全绿 commit 是否有差异」
   有差异 ⇒ 查差异
   无差异 ⇒ 查**探针/环境**（几何、时序、漂移、坐标）
```

### 26.4 屏幕外顶点导致的「几何不可测」

```
事故（本轮 aersasi_3）：
  headClick 判据 FAIL（paramChanged=false），但产品 `__costumeToggle` 实测正常（v -7.6369 → 30）
  根因：`TouchHead` 顶点中心 px=**-384.2**，落在 rect.left(292.4) **之外**
        ⇒ pointerdown 不被 canvas 接收 ⇒ 参数不动
  而外部复刻（页面刚加载即点击）能生效（0.722 → 30）
        ⇒ 差别是探针在点击前做了 wheel/drag/空点测试，模型已被缩放/平移

⇒ 判据：几何点击类探针必须**在点击前判定坐标是否在 canvas 内**
   `g.x ∈ [0, rect.width]` 且 `g.y ∈ [0, rect.height]`
   否则标 `GEOM_OFFSCREEN`（**独立结论**，既不 PASS 也不 FAIL，
   不许静默算 PASS 也不要误判成产品缺陷）
```

### 26.5 参数自漂移会让「值是否变化」判据失效

```
事故（本轮 ParamNeckZ）：
  无任何操作时，20 采样 × 0.5s 实测轨迹：
    0.1926 → 1.928(峰) → -2.6548     幅度 **4.5828**
  ⇒ 判据 `|v - v0| > 0.5` 无法区分「点击引起的变化」与「自漂移」
  ⇒ paramChanged 无论 false/true 都不可信

⇒ 判据：任何「判某参数是否变化」的断言，必须先测**漂移基线**
   静置采样得 driftMin / driftMax
   · 生效 = `v > driftMax + margin` 或 `v < driftMin - margin`
   · margin = `max(0.35, span*1.5)`（自适应）
   · span > 3.0 ⇒ 该参数用绝对值判据**不可测**，标 `DRIFT_UNMEASURABLE`
```

'''

NEW_PARA = '''
### 26.6 本节的自检清单（每次改探针前过一遍）

| 检查项 | 判据 | 命令/方法 |
|---|---|---|
| 有无重复整对象赋值 | `out.xxx=` 出现 ≤1 次 | `grep -c` |
| 内嵌 JS 语法 | `node --check` 通过 | `check_iv_js.py` |
| 产品目录零差异 | `git diff <上次全绿> HEAD -- gallery_src/` = 0 | `git diff` |
| 几何可测 | 点击坐标在 canvas 内 | 探针内断言 |
| 参数可测 | 漂移 span ≤ margin*3 | 静置采样 |

'''


def main():
    text = io.open(P, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in text else '\n'
    t = text.replace('\r\n', '\n')
    if '§26. 探针/仪器自检补充判据' in t:
        print('已存在')
        return 0
    m = re.search(r'version:\s*([\d.]+)', t)
    if not m:
        print('FAIL: version 未找到')
        return 1
    old_ver = m.group(1)
    parts = old_ver.split('.')
    parts[-1] = str(int(parts[-1]) + 1)
    new_ver = '.'.join(parts)
    t = t.replace('version: %s' % old_ver, 'version: %s' % new_ver, 1)
    t = t.rstrip('\n') + '\n' + ADD + NEW_PARA
    io.open(P, 'w', encoding='utf-8', newline='').write(t.replace('\n', nl))
    print('OK version %s -> %s；新增 §26（5 条判据 + 自检清单）' % (old_ver, new_ver))
    return 0


if __name__ == '__main__':
    sys.exit(main())