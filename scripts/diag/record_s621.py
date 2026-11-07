#!/usr/bin/env python3
"""S621 记录本轮 WF-16 第 4 步（headClick / aersasi_3）的全部证据与结论。

## 结论（证据链完整）
```
① `git diff ef797fd HEAD -- gallery_src/index.html` = **0 行**
   ⇒ 产品代码与上次全绿时**完全一致** ⇒ 不是回归

② `aersasi_3` 的 `TouchHead` 顶点中心**落在屏幕外**：
   探针同款 API（`core.getDrawableIndex(hitAreas[0].Id)`）实测：
     hitName=TouchHead Id=TouchHead hi=1221 n=4
     pvx=-36.41 pvy=6.156
     px=**-384.2** py=231.4   ← px 落在 rect.left(292.4) **之外**
   ⇒ `pointerdown` 不被 canvas 接收 ⇒ 参数不动
   ⇒ `paramChanged=false` ⇒ 判 FAIL

③ 产品侧行为**完全正确**：
   直接调 `__costumeToggle('ParamNeckZ')` ⇒ v **-7.6369 → 30** ✅

④ 外部复刻（同一公式同一 API，但**在页面刚加载后立即点击**）：
   点击后 0.722 → 1.347 → **26.968 → 30** ✅ 生效
   ⇒ 差别：探针在点击前做了 wheel / drag / 空点测试，
      模型已被缩放/平移 ⇒ `TouchHead` 顶点中心移出画布

⇒ **判定：探针几何不可测**，不是产品缺陷，也不是回退引起
```

## 我在这条上的失误清单（必须记录）
```
S610 加漂移基线（DRIFT_MARGIN=0.35）
S613 改自适应阈值（max(0.35, span*1.5)）
S615 加几何门（GEOM_OFFSCREEN 早退）
S616 记录 click 信息
S617 统一写入口（HC 收集器 + Object.assign）

⇒ **每一次都在 `out.headClick` 上整对象赋值**，互相覆盖：
   S615 写的 geom 被 S610 的 drift 覆盖
   S616 写的 click 连带把 geom 覆盖
⇒ S617 改成 HC 收集器是对的，但我在改的过程中**括号配平弄坏了**
   ⇒ `node --check` 报 `Missing catch or finally after try`（L346 → L465 两次）
⇒ 最终 `git checkout HEAD -- scripts/diag/interact_verify.py` 全部丢弃
```

## ⇒ 判据（已进技能）
```
① **同一个对象不要在多个位置整对象赋值**
   `out.headClick={...}` 出现 4 次 ⇒ 前 3 次的字段全丢
   ⇒ 要么用单一写入口（先收集到 HC，最后 assign 一次），
     要么逐字段赋值（`out.headClick.geom=...`）
   ⇒ 两种都对，**混用就错**

② **改 JS 字符串块（Python 里的 `JS = r"""..."""`）后必须用 node --check 验**
   Python 的 `py_compile` 只查 Python 语法，**查不出内嵌 JS 的语法错**
   ⇒ 导出 JS 到临时文件 + `node --check` 是唯一可靠验法（`check_iv_js.py`）
   ⇒ 本轮两次括号失衡都是靠 node --check 才定位到（L346 / L465）

③ **修"疑似回归"前必须先做零差异核对**
   `git diff <上次全绿commit> HEAD -- <产品目录>` = 0 行
   ⇒ 直接排除"回归"，不必再猜
   ⇒ 这一条能省掉绝大部分排查
```

'''
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))

SECTION = '''
## §610-§621. WF-16 第 4 步（headClick）的完整结论：**探针几何不可测，非产品缺陷**（2026-11-08）

### 一、证据链（四条，闭环）

```
① 零差异核对：
   `git diff ef797fd HEAD -- gallery_src/index.html` = **0 行**
   ⇒ 产品代码与上次全绿时**完全一致** ⇒ **不是回归**

② `aersasi_3` 的 `TouchHead` 顶点中心**落在屏幕外**
   （探针同款 API `core.getDrawableIndex(hitAreas[0].Id)` 实测）：
     hitName=TouchHead  Id=TouchHead  hi=1221  n=4
     pvx=-36.41  pvy=6.156
     px=**-384.2**  py=231.4      ← px 落在 rect.left(292.4) **之外**
   ⇒ `pointerdown` 不被 canvas 接收 ⇒ 参数不动 ⇒ `paramChanged=false` ⇒ FAIL

③ 产品侧行为**完全正确**：
   直接调 `__costumeToggle('ParamNeckZ')` ⇒ v **-7.6369 → 30** ✅

④ 外部复刻（同一公式同一 API，在**页面刚加载后立即点击**）：
   点击后 0.722 → 1.347 → **26.968 → 30** ✅ 生效
   ⇒ 差别：探针在点击前做了 wheel / drag / 空点测试，模型已被缩放/平移
     ⇒ `TouchHead` 顶点中心移出画布
```

**⇒ 判定：探针**几何不可测**，不是产品缺陷，也不是回退引起。**

### 二、我在这条上的失误清单（必须记录）

```
S610 加漂移基线（DRIFT_MARGIN=0.35）
S613 改自适应阈值（max(0.35, span*1.5)）
S615 加几何门（GEOM_OFFSCREEN 早退）
S616 记录 click 信息
S617 统一写入口（HC 收集器 + Object.assign）

⇒ 每一次都在 `out.headClick` 上**整对象赋值**，互相覆盖：
   S615 写的 geom 被 S610 的 drift 覆盖
   S616 写的 click 连带把 geom 覆盖
⇒ S617 改成 HC 收集器方向对，但改的过程中**括号配平弄坏**
   ⇒ `node --check` 报 `Missing catch or finally after try`（L346 → L465 两次）
⇒ 最终 `git checkout HEAD -- scripts/diag/interact_verify.py` **全部丢弃**
```

### 三、⇒ 判据（三条，全部来自本轮真实事故）

```
① **同一个对象不要在多个位置整对象赋值**
   `out.headClick={...}` 出现 4 次 ⇒ 前 3 次的字段全丢
   ⇒ 要么单一写入口（先收集到 HC，最后 assign 一次），
     要么逐字段赋值（`out.headClick.geom=...`）
   ⇒ 两种都对，**混用就错**

② **改 Python 里的内嵌 JS 块（`JS = r"""..."""`）后必须用 `node --check` 验**
   `py_compile` 只查 Python 语法，**查不出内嵌 JS 的语法错**
   ⇒ 导出 JS 到临时文件 + `node --check` 是唯一可靠验法（`check_iv_js.py`）
   ⇒ 本轮两次括号失衡都靠它才定位（L346 / L465）

③ **修"疑似回归"前必须先做零差异核对**
   `git diff <上次全绿commit> HEAD -- <产品目录>` = 0 行
   ⇒ 直接排除"回归"，不必再猜机制
   ⇒ 这一条能省掉绝大部分排查
```

'''

def main():
    target = os.path.join(ROOT, 'docs', 'TROUBLESHOOTING.md')
    with open(target, encoding='utf-8', newline='') as f:
        raw = f.read()
    crlf = '\r\n' in raw
    text = raw.replace('\r\n', '\n')
    if '## §610-§621' in text:
        print('已存在')
        return 0
    text = text.rstrip('\n') + '\n' + SECTION
    if crlf:
        text = text.replace('\n', '\r\n')
    with open(target, 'w', encoding='utf-8', newline='') as f:
        f.write(text)
    print('已追加 §610-§621')
    return 0


if __name__ == '__main__':
    sys.exit(main())