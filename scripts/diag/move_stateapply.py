#!/usr/bin/env python3
"""按行号把 `stateApply` 的注册点从 `beforeModelUpdate` 挪到 `afterMotionUpdate`（§311）。

## 为什么用脚本而不是编辑器
```
`gallery_src/index.html` 有并发会话在写 ⇒ edit 工具反复报 "file changed since it was read"
⇒ 改成「读一次 → 立刻写」的单次原子操作，且**带 md5 校验**防并发覆盖
```
"""
import hashlib
import io
import os
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'
NEEDLE = "mdl.internalModel.on('beforeModelUpdate', stateApply);"

NOTE = """    /* ═══════ 🔴 2026-11-06（§311）主裁决点从 beforeModelUpdate 挪到 afterMotionUpdate ═══════
       依据：vendor `update()` 逐行源码（pixi-live2d-display-cubism4-patched.js）
       ```js
       this.emit("beforeMotionUpdate");
       motionManager.update(coreModel, now);      // 动作曲线写参数
       this.emit("afterMotionUpdate");            // ★ 新落点
       model.saveParameters();                    // ★★ 快照在这里
       expression/eyeBlink/focus/natural/physics/pose   // 都不写玩家参数（已核，零命中）
       this.emit("beforeModelUpdate");            // ← 原落点
       model.update();                            // 渲染读值
       model.loadParameters();                    // ★★ 帧末恢复成快照
       ```
       原落点错在哪（= 「92.3% 多余写」的真正原因）：
         beforeModelUpdate 写 ⇒ saveParameters 已跑完 ⇒ 不进快照
                            ⇒ 帧末 loadParameters 恢复成上次快照 ⇒ 下一帧被抹
                            ⇒ 只能每帧无条件重写兜底
       新落点为什么对：
         afterMotionUpdate 写 ⇒ 紧接着 saveParameters ⇒ 进快照
                            ⇒ 帧末恢复成我们写的值 ⇒ 保得住
       ⇒ 「玩家值赢过动作曲线」结构上成立，不再靠每帧补丁
       ⇒ 一次消掉：多余写 92.3% / 一只鞋 / T1 丝袜（三者同源）
       ⚠️ 中间 4 环节不覆盖玩家参数：搜 setParameterValue*/addParameterValue* 零命中；
          updateFocus 只写 ParamAngleX/Y/Z + ParamEyeBallX/Y（引擎级，与开关参数不冲突）。
       ⚠️ 必须与 1.2（_wdvSkipIdx 快照摘除）同批做：进快照 = 不想写的帧会留旧快照值。 */
"""

REPL = NOTE + "    mdl.internalModel.on('afterMotionUpdate', stateApply);"


def md5(b):
    return hashlib.md5(b).hexdigest()


def main():
    raw = io.open(P, 'rb').read()
    before = md5(raw)
    text = raw.decode('utf-8')

    if NEEDLE not in text:
        print('✗ 找不到锚点（可能已被并发会话改过）')
        return 1
    if text.count(NEEDLE) != 1:
        print(f'✗ 锚点出现 {text.count(NEEDLE)} 次，需人工确认')
        return 1

    new = text.replace(NEEDLE, REPL, 1)
    # 写前重校验（防并发覆盖）
    raw2 = io.open(P, 'rb').read()
    if md5(raw2) != before:
        print('✗ 写前发现文件又被改过 ⇒ 放弃，请稍后重试')
        return 2

    io.open(P, 'w', encoding='utf-8', newline='').write(new)
    after = md5(io.open(P, 'rb').read())
    print(f'✅ 已替换')
    print(f'   md5 {before} → {after}')
    print(f'   beforeModelUpdate 剩余: {new.count(NEEDLE.replace("afterMotionUpdate", "beforeModelUpdate"))}')
    print(f'   afterMotionUpdate 注册: {new.count("on(\'afterMotionUpdate\'")}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
