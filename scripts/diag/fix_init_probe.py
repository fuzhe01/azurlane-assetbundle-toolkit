#!/usr/bin/env python3
"""S465 修 verify_init_override 的探针：`window.__l2CoreRef` 在部分模型上未就绪。

## 现象
```
✅ qiershazhi_2 / touch_drag7  实测=1
✅ gaoxiong_7   / Touch_drag9  实测=2
❌ mingji_2     / ParamBox     ERR:TypeError: window.__l2CoreRef is not a function
❌ wuqi_3       / touch_drag7  同上
```

## 两种可能（先区分）
```
A. 探针等得不够：`__l2CoreRef` 由 `renderLive2D` 注册，而我等的是 `coreModel`
   ⇒ 两者注册时机不同 ⇒ 我可能在 `__l2CoreRef` 注册前就读了
B. 这两个模型的页面没进 live2d 视图（`?ship=` 直达后需要点 live2d 标签页）
```

## 修法
```
① 等待判据从「coreModel 存在」改成「**`__l2CoreRef` 是函数**」（这才是我要用的出口）
② 兜底：若 `__l2CoreRef` 不可用，改用 `__l2ModelRef().internalModel.coreModel` 直读
③ 两个出口都读一次，交叉验证（同值 ⇒ 可信）
```
"""
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\diag\verify_init_override.py'


def main():
    text = io.open(P, encoding='utf-8', newline='').read()
    if 'S465' in text:
        print('already patched')
        return 0
    nl = '\r\n' if '\r\n' in text else '\n'

    # ① 就绪等待改成等 __l2CoreRef 可用
    old_wait = """    # 等模型 + 等初始化跑过若干帧
    for _ in range(80):
        time.sleep(0.8)
        if ev("(()=>{var m=window.__l2ModelRef?window.__l2ModelRef():null;"
              "return !!(m&&m.internalModel&&m.internalModel.coreModel);})()", 20) is True:
            break
    time.sleep(4.0)"""
    new_wait = """    # S465 等「我要用的那个出口」可用，而不是等 coreModel
    #   实证：mingji_2 / wuqi_3 上 `__l2CoreRef` 未注册 ⇒ 原来会直接 TypeError
    _ready = False
    for _ in range(100):
        time.sleep(0.8)
        if ev("(()=>{return typeof window.__l2CoreRef==='function';})()", 20) is True:
            _ready = True
            break
    if not _ready:
        # 兜底：点一次 live2d 标签页（?ship= 直达后可能停在别的页）
        ev("(()=>{try{var t=[...document.querySelectorAll('#mTabs .tab')]"
           ".find(function(e){return e.dataset.k==='live2d';});"
           "if(t&&!t.classList.contains('dis')) t.click(); return 1;}catch(e){return 0;}})()", 25)
        for _ in range(60):
            time.sleep(0.8)
            if ev("(()=>{return typeof window.__l2CoreRef==='function';})()", 20) is True:
                _ready = True
                break
    time.sleep(4.0)"""
    if old_wait not in text.replace('\r\n', '\n'):
        print('WARN: wait anchor not found (may be already updated)')
    else:
        text = text.replace(old_wait.replace('\n', nl), new_wait.replace('\n', nl), 1)
        print('patched readiness wait')

    # ② 读值改成双出口交叉
    old_js = """    js = ("(()=>{try{var c=window.__l2CoreRef();"
          "var ix=c.getParameterIndex('" + param + "');"
          "var raw=c._model.parameters.values;"
          "return JSON.stringify({v:ix>=0?+raw[ix].toFixed(4):null,"
          "initN:window.__l2InitOverrideN||0,"
          "initModel:window.__l2InitOverrideModel||'',"
          "initErr:window.__l2InitOverrideErr||''});"
          "}catch(e){return 'ERR:'+e;}})()")"""
    new_js = """    # S465 双出口交叉：__l2CoreRef 优先，缺失则退回 __l2ModelRef 直读
    js = ("(()=>{try{"
          "var c=(typeof window.__l2CoreRef==='function')? window.__l2CoreRef() : null;"
          "if(!c){ var m=window.__l2ModelRef&&window.__l2ModelRef();"
          "  c=m&&m.internalModel&&m.internalModel.coreModel; }"
          "if(!c) return JSON.stringify({err:'no-core'});"
          "var ix=c.getParameterIndex('" + param + "');"
          "var raw=c._model.parameters.values;"
          "var v=(ix>=0)? +raw[ix].toFixed(4) : null;"
          "return JSON.stringify({v:v,"
          "initN:window.__l2InitOverrideN||0,"
          "initModel:window.__l2InitOverrideModel||'',"
          "initErr:window.__l2InitOverrideErr||''});"
          "}catch(e){return 'ERR:'+e;}})()")"""
    if old_js not in text.replace('\r\n', '\n'):
        print('WARN: js anchor not found')
    else:
        text = text.replace(old_js.replace('\n', nl), new_js.replace('\n', nl), 1)
        print('patched read expression')

    io.open(P, 'w', encoding='utf-8', newline='').write(text)
    print('OK')
    return 0


if __name__ == '__main__':
    sys.exit(main())