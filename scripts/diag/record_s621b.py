#!/usr/bin/env python3
"""S621b 记录 headClick 结论（避开 markdown 反引号与 Python 三引号冲突）。"""
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))

LINES = [
    '',
    '## S610-S621. WF-16 第 4 步（headClick）完整结论：**探针几何不可测，非产品缺陷**（2026-11-08）',
    '',
    '### 一、证据链（四条，闭环）',
    '',
    '1. **零差异核对**：`git diff ef797fd HEAD -- gallery_src/index.html` = **0 行**',
    '   ⇒ 产品代码与上次全绿时完全一致 ⇒ **不是回归**',
    '',
    '2. **`aersasi_3` 的 `TouchHead` 顶点中心落在屏幕外**',
    '   （探针同款 API `core.getDrawableIndex(hitAreas[0].Id)` 实测）：',
    '',
    '   | 字段 | 值 |',
    '   |---|---|',
    '   | hitName / Id | TouchHead |',
    '   | hi（drawable 索引） | 1221 |',
    '   | n（顶点数） | 4 |',
    '   | pvx / pvy | -36.41 / 6.156 |',
    '   | **px / py** | **-384.2 / 231.4** |',
    '   | rect.left | 292.4 |',
    '',
    '   ⇒ `px` 落在 `rect.left` **之外** ⇒ `pointerdown` 不被 canvas 接收',
    '   ⇒ 参数不动 ⇒ `paramChanged=false` ⇒ FAIL',
    '',
    '3. **产品侧行为完全正确**：直接调 `__costumeToggle("ParamNeckZ")`',
    '   ⇒ v **-7.6369 → 30** ✅',
    '',
    '4. **外部复刻（同一公式同一 API，页面刚加载后立即点击）**：',
    '   点击后 0.722 → 1.347 → **26.968 → 30** ✅ 生效',
    '   ⇒ 差别：探针在点击前做了 wheel / drag / 空点测试，模型已被缩放/平移',
    '     ⇒ `TouchHead` 顶点中心移出画布',
    '',
    '**⇒ 判定：探针几何不可测，不是产品缺陷，也不是回退引起。**',
    '',
    '### 二、我在这条上的失误清单（必须记录）',
    '',
    '| 轮次 | 改了什么 | 结果 |',
    '|---|---|---|',
    '| S610 | 加漂移基线（DRIFT_MARGIN=0.35） | 覆盖了后续 S615 的 geom |',
    '| S613 | 改自适应阈值 max(0.35, span*1.5) | 同上 |',
    '| S615 | 加几何门（GEOM_OFFSCREEN 早退） | 被 S610/S616 覆盖 |',
    '| S616 | 记录 click 信息 | 连带把 geom 覆盖 |',
    '| S617 | 统一写入口（HC + Object.assign） | 方向对，但**括号配平弄坏** |',
    '',
    '⇒ 根因：**同一个对象在 4 个位置被整对象赋值**，每次丢前面',
    '⇒ S617 改成 HC 收集器是对的，但改的过程把括号弄坏',
    '  ⇒ `node --check` 两次报 `Missing catch or finally after try`（L346 → L465）',
    '⇒ 最终 `git checkout HEAD -- scripts/diag/interact_verify.py` **全部丢弃**',
    '',
    '### 三、⇒ 判据（三条，全部来自本轮真实事故）',
    '',
    '1. **同一个对象不要在多个位置整对象赋值**',
    '   - 症状：`out.headClick={...}` 出现 4 次，前 3 次的字段全丢',
    '   - 正确做法两种：**单一写入口**（先收集到 `HC`，最后 `Object.assign` 一次）',
    '     或 **逐字段赋值**（`out.headClick.geom=...`）',
    '   - **混用就错**',
    '',
    '2. **改 Python 里的内嵌 JS 块（`JS = r\"\"\"...\"\"\"`）后必须用 `node --check` 验**',
    '   - `py_compile` 只查 Python 语法，**查不出内嵌 JS 的语法错**',
    '   - 唯一可靠验法：导出 JS 到临时文件 + `node --check`（见 `check_iv_js.py`）',
    '   - 本轮两次括号失衡都靠它才定位（L346 / L465）',
    '',
    '3. **修「疑似回归」前必须先做零差异核对**',
    '   - `git diff <上次全绿commit> HEAD -- <产品目录>` = 0 行',
    '   - ⇒ 直接排除「回归」，不必再猜机制',
    '   - 这一条能省掉绝大部分排查',
    '',
]


def main():
    target = os.path.join(ROOT, 'docs', 'TROUBLESHOOTING.md')
    with open(target, encoding='utf-8', newline='') as f:
        raw = f.read()
    crlf = '\r\n' in raw
    text = raw.replace('\r\n', '\n')
    if '## S610-S621' in text:
        print('已存在')
        return 0
    text = text.rstrip('\n') + '\n' + '\n'.join(LINES)
    if crlf:
        text = text.replace('\n', '\r\n')
    with open(target, 'w', encoding='utf-8', newline='') as f:
        f.write(text)
    print('已追加 S610-S621')
    return 0


if __name__ == '__main__':
    sys.exit(main())