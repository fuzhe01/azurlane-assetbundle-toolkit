# S430 stage-5: lazy-load the two big curve tables (~100.2MB) instead of eager
# preloading them on every page view.
# Measured facts:
#   motion_curve_sets.json 36.73 MB + curve_nature.json 63.51 MB = 100.24 MB
#   Both are consumed ONLY with a model key:
#     MOTION_CURVES  read at `window.__MOTION_CURVES[sk.key]`  (model open path)
#     CURVE_NATURE   read at L1346 `_curveNatureOf` (inside renderLive2D) and
#                    L9125/9126 (diagnostic exports) - both need sk.key
#   The home page never opens a model => 100.2MB is pure waste there.
# Safety: `_curveSetOf` already falls back to `paramSets` when the table is absent
# (L2967), and `_curveNatureOf` returns null (conservative yield) when missing.
# => adding a lazy trigger inside renderLive2D is behaviour-preserving for the model path.
# NOTE: no triple-quotes inside this file
import io
import sys as _sys

_sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\gallery_src\index.html'

OLD_EAGER = """    /* 动作曲线集（T3 修复依赖它：`_writeDefaults` 判定「目标变体是否有该参数曲线」） */
    loadMotionCurveSets();
    loadCurveNature();"""

NEW_EAGER = """    /* 🔴 2026-11-07（S430）**两个大曲线表改为「打开模型时才加载」**
       ## 实测（本轮量化）
       ```
       motion_curve_sets.json  **36.73 MB**
       curve_nature.json       **63.51 MB**
       ⇒ 合计 **100.24 MB**
       而这两张表**只在有模型 key 时被读**：
         MOTION_CURVES 读点 `window.__MOTION_CURVES[sk.key]`（renderLive2D 内）
         CURVE_NATURE  读点 `_curveNatureOf`（renderLive2D 内）+ 两处诊断出口
       ⇒ **纯首页（不打开模型）100% 用不到 ⇒ 原无条件预加载是纯浪费**
       ```
       ## 为什么安全（两处都有回退）
       ```
       `_curveSetOf` 缺失时退回 `paramSets`（L2967），不会崩
       `_curveNatureOf` 缺失时返回 null ⇒ 三分门保守让路
       ```
       ## 收益
       ```
       首页资源 从 ~101.6MB 降到 ~1.4MB（仅 moc3_params 1.31MB 等小表）
       ```
       ⚠️ 真正的加载触发在 `renderLive2D` 里（见下方 `__l2WarmCurves` 调用点）。 */
    window.__l2WarmCurves=function(){
      try{ if(window.__l2WarmCurvesDone) return; window.__l2WarmCurvesDone=1; }catch(e){}
      try{ loadMotionCurveSets(); }catch(e){}
      try{ loadCurveNature(); }catch(e){}
    };"""


def md5(p):
    import hashlib
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    before = md5(P)
    text = io.open(P, encoding='utf-8', newline='').read()
    if 'S430' in text:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'
    if OLD_EAGER not in text.replace('\r\n', '\n'):
        print('FAIL: eager anchor not found')
        return 1
    text = text.replace(OLD_EAGER.replace('\n', nl), NEW_EAGER.replace('\n', nl), 1)

    # 在 openShip 里挂懒加载触发（与 §382 的 __l2WarmVoice 同一模式）
    anchor = 'try{ window.__l2WarmVoice&&window.__l2WarmVoice(); }catch(e){}'
    if anchor in text:
        add = nl + '  /* S430 打开模型才加载两个大曲线表（合计 100.2MB，首页用不到） */' \
              + nl + '  try{ window.__l2WarmCurves&&window.__l2WarmCurves(); }catch(e){}'
        text = text.replace(anchor, anchor + add, 1)
        print('hooked __l2WarmCurves into openShip')
    else:
        print('WARN: openShip anchor not found, lazy trigger NOT hooked')

    if md5(P) != before:
        print('FAIL: file changed before write')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(text)
    print('OK md5 %s -> %s' % (before, md5(P)))
    return 0


if __name__ == '__main__':
    _sys.exit(main())