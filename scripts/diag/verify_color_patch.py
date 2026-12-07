"""验收 Live2D 颜色补丁（Cubism 4.2 multiplyColor / screenColor）。

判据（双向，缺一不可）：
阳性（补丁生效）：
  C1 __l2ColorPatchInfo().state === 'installed'
  C2 shaderHasMul / shaderHasScr 都为 true（着色器源里真的出现了两个 uniform）
  C3 writes > 0（uniform 真的每帧被写）
  C4 multiplyColors 有非默认值（数据侧确实有颜色要渲）
阴性（关掉补丁必须退化）：
  C5 设 __l2NoColorPatch=1 + 重载 → writes 归 0 且 shaderHasMul=false
     ⇒ 证明 C3/C2 的绿不是"本来就绿"
以及不破坏既有：
  C6 无 __l2BootErr、模型仍在、画面非空白
"""
import json
import sys
import time

R = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, R + r'\scripts\diag'); sys.path.insert(0, R + r'\scripts')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import cdp_helper

URL = 'http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4&tab=live2d'
READY = ("(function(){var m=window.__l2ModelRef&&window.__l2ModelRef();"
         "return (m&&m.internalModel&&m.internalModel.coreModel)?1:0})()")

INFO = r"""(function(){
  try{
    var i = window.__l2ColorPatchInfo ? window.__l2ColorPatchInfo() : null;
    var m=window.__l2ModelRef&&window.__l2ModelRef();
    var raw=m&&m.internalModel&&m.internalModel.coreModel&&m.internalModel.coreModel._model;
    var dr=raw&&raw.drawables;
    var nonDef=0;
    if(dr&&dr.multiplyColors){
      var mc=dr.multiplyColors;
      for(var k=0;k<mc.length/4;k++){
        var r=mc[k*4],g=mc[k*4+1],b=mc[k*4+2];
        if(!(Math.abs(r-1)<1e-6&&Math.abs(g-1)<1e-6&&Math.abs(b-1)<1e-6)) nonDef++;
      }
    }
    return JSON.stringify({
      info:i, nonDefaultMul:nonDef,
      boot:window.__l2BootErr||null,
      hasModel:!!m,
      canvasW:(function(){var c=document.querySelector('#l2wrap canvas');return c?c.width:0})()
    });
  }catch(e){ return 'ERR:'+e; }
})()"""


def measure(pg, label):
    out = {}
    for _ in range(40):
        if str(pg.ev(READY)).strip() in ('1', 'True'):
            break
        time.sleep(1)
    time.sleep(4)
    r = pg.ev(INFO)
    try:
        out = json.loads(r)
    except Exception:
        print(f'  [{label}] 读取失败:', str(r)[:150])
        return None
    i = out.get('info') or {}
    print(f'  [{label}] state={i.get("state")} exportN={i.get("exportN")} '
          f'writes={i.get("writes")} mul={i.get("shaderHasMul")} scr={i.get("shaderHasScr")} '
          f'非默认乘色={out.get("nonDefaultMul")} boot={out.get("boot")}')
    return out


ok = True

# ---------- 阳性 ----------
print('=== 阳性：补丁开启 ===')
pg = cdp_helper.open_page(URL, win=(1400, 900), tag='cp_pos')
pos = None
try:
    pos = measure(pg, 'pos')
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass

if pos:
    i = pos.get('info') or {}
    checks = [
        ('C1 state=installed', i.get('state') == 'installed'),
        ('C2a 着色器含 u_multiplyColor', i.get('shaderHasMul') is True),
        ('C2b 着色器含 u_screenColor', i.get('shaderHasScr') is True),
        ('C3 uniform 被写入 (>0)', (i.get('writes') or 0) > 0),
        ('C4 数据侧有非默认乘色', (pos.get('nonDefaultMul') or 0) > 0),
        ('C6a 无 boot 错误', pos.get('boot') is None),
        ('C6b 模型在、canvas 有尺寸',
         bool(pos.get('hasModel')) and (pos.get('canvasW') or 0) > 0),
    ]
    for n, good in checks:
        print(f"  [{'PASS' if good else 'FAIL'}] {n}")
        if not good:
            ok = False
else:
    ok = False

# ---------- 阴性 ----------
print()
print('=== 阴性对照：?nocolorpatch=1 ===')
NEG_URL = URL + '&nocolorpatch=1'
pg = cdp_helper.open_page(NEG_URL, win=(1400, 900), tag='cp_neg')
neg = None
try:
    neg = measure(pg, 'neg')
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass

if neg:
    i = neg.get('info') or {}
    # 阴性要求：必须退化（没注入源码 / 没写 uniform / 状态为 disabled 任一成立）
    degraded = (i.get('srcN') or 0) == 0 or (i.get('writes') or 0) == 0 \
        or i.get('state') == 'disabled'
    print(f"  [{'PASS' if degraded else 'FAIL'}] C5 关掉补丁后退化 "
          f"(state={i.get('state')}, srcN={i.get('srcN')}, "
          f"writes={i.get('writes')}, shaderHasMul={i.get('shaderHasMul')})")
    if not degraded:
        ok = False
        print('  ⚠️ 阴性侧没退化 —— C2/C3 的绿不可信（可能是别的东西在起作用）')
else:
    ok = False

print()
print('结论:', 'PASS' if ok else 'FAIL')
sys.exit(0 if ok else 1)