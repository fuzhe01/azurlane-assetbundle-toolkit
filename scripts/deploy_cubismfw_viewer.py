# -*- coding: utf-8 -*-
"""部署官方 framework 查看器到 gallery_v2（ougen_8 专用）。

做的事：
  1. gallery_v2/vendor/cubismfw/ 下建目录
  2. core：复用现有 vendor/live2d/live2dcubismcore.min.js（同 hash，不复制）
  3. 13 个 shader：从 PoC dist 拷贝
  4. bundle js：从 PoC dist 拷贝，把写死的 '/Resources/' 改成可配置（相对路径）
  5. 生成 viewer.html：加载 core + bundle，URL 参数 ?model=ougen_8&clip=idle8
  6. 模型资源：直接用相对路径 ../../Live2D/<model>/（gallery_v2 与 Live2D 同级在 Output/ 下）

路径关系：
  Output/gallery_v2/vendor/cubismfw/viewer.html
  Output/Live2D/ougen_8/...
  ⇒ 从 viewer.html 到模型是 ../../Live2D/ougen_8/

用法：py -3 scripts/deploy_cubismfw_viewer.py
"""
import os, re, shutil, sys, json
ROOT = r"D:\azurlane-assetbundle-toolkit"
sys.stdout.reconfigure(encoding="utf-8")

SRC = os.path.join(ROOT, ".diag", "cubism_fw", "poc", "dist")
DST = os.path.join(ROOT, "Output", "gallery_v2", "vendor", "cubismfw")


def main():
    if not os.path.isdir(SRC):
        print("[FAIL] PoC dist 不存在:", SRC)
        return 2
    os.makedirs(DST, exist_ok=True)

    # 1) shader
    sh_src = os.path.join(SRC, "Framework", "Shaders", "WebGL")
    sh_dst = os.path.join(DST, "Shaders")
    os.makedirs(sh_dst, exist_ok=True)
    n = 0
    for f in os.listdir(sh_src):
        if f.endswith((".vert", ".frag")):
            shutil.copy2(os.path.join(sh_src, f), os.path.join(sh_dst, f))
            n += 1
    print("shader:", n)

    # 2) bundle js：把 /Resources/ 改为运行时可配置
    bsrc = next((os.path.join(SRC, "assets", f) for f in os.listdir(os.path.join(SRC, "assets"))
                 if f.startswith("index-") and f.endswith(".js")), None)
    if not bsrc:
        print("[FAIL] bundle 不存在")
        return 2
    code = open(bsrc, encoding="utf-8").read()
    # PoC 里 ResourcesPath='/Resources/'；改成从 window 读，默认相对路径
    # bundle 里是反引号普通字符串 ` /Resources/ `（无插值），不是双引号。
    # 必须整体替换成表达式；不能塞 ${}，那会被当字面量文本。
    expr = '(window.__L2D_RES_ROOT||"../../../Live2D/")'
    n_anchor = code.count('`/Resources/`')
    assert n_anchor == 1, ("找不到唯一的 /Resources/ 锚点", n_anchor)
    code = code.replace('`/Resources/`', expr, 1)
    bdst = os.path.join(DST, "framework.js")
    with open(bdst, "w", encoding="utf-8") as f:
        f.write(code)
    print("bundle: %.0f KB" % (os.path.getsize(bdst) / 1024.0))

    # 3) viewer.html
    html = """<!DOCTYPE html>
<html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Cubism Framework Viewer</title>
<style>html,body{margin:0;overflow:hidden;background:transparent}
canvas{width:100%;height:100%;display:block}</style>
<script>
  // 允许父页通过 URL 指定资源根与模型
  var _q=new URLSearchParams(location.search);
  window.__L2D_RES_ROOT=_q.get('res')||'../../../Live2D/';
  window.__L2D_MODEL=_q.get('model')||'ougen_8';
  window.__L2D_CLIP=_q.get('clip')||'idle8';
</script>
<!-- core 与画廊共用同一份（sha 相同），走相对路径 -->
<script src="../live2d/live2dcubismcore.min.js"></script>
<script type="module" src="./framework.js"></script>
<script>
/* boot 内联：单一轮询，每轮尝试完整初始化；任何异常都写 __L2D_BOOTERR 便于诊断 */
(function(){
  window.__L2D_BOOT_TICKS=0;
  window.__L2D_BOOTERR='';
  var model=window.__L2D_MODEL||'ougen_8', clip=window.__L2D_CLIP||'idle8';
  var done=false;
  function tick(){
    if(done) return;
    window.__L2D_BOOT_TICKS++;
    try{
      if(typeof window.__pocGoto!=='function' || typeof window.__pocDiag!=='function')
        throw new Error('exports-not-ready');
      var d=window.__pocDiag();
      // ★ state==='loaded' 不可靠（freeze 等会写它）；真正就绪看 modelDbg.step
      var dbg=d&&d.modelDbg;
      var complete=dbg && dbg.step && dbg.step.indexOf('CompleteSetup')===0;
      if(!(d && d.model===model && complete)){
        // ★ 只在 model 不匹配时才 goto；匹配了就耐心等加载，反复 goto 会重置加载链
        if(!d || d.model!==model) window.__pocGoto(model);
        throw new Error('waiting:'+(dbg?dbg.step+'/'+(dbg.textureCount||0):(d?d.state:'null')));
      }
      // 模型就绪：播动作 → 冻结（lappmodel 层 pin 仍每帧写，但停掉动作曲线覆盖）
      if(clip) window.__pocPlay(clip);
      setTimeout(function(){
        if(typeof window.__pocFreeze==='function') window.__pocFreeze(true);
        window.__L2D_FROZEN=true;
        if(typeof window.__pocStepDraw==='function') window.__pocStepDraw('MoveCamera', 0);
        done=true;
        window.__L2D_READY=true;
        window.dispatchEvent(new Event('l2d-ready'));
      }, 700);
      return;
    }catch(e){
      window.__L2D_BOOTERR=String(e&&e.message||e);
      if(window.__L2D_BOOT_TICKS<2000) setTimeout(tick,25);
      else { done=true; window.__L2D_READY=false; }
    }
  }
  setTimeout(tick,50);
})();
window.__L2D_SET_SPLIT=function(v){
  if(typeof window.__pocStepDraw!=='function') return 'NO_STEP';
  return window.__pocStepDraw('MoveCamera',v);
};
window.__L2D_STATE=function(){ try{return JSON.stringify(window.__pocDiag());}catch(e){return 'ERR';} };
</script>
</head><body></body></html>
"""
    with open(os.path.join(DST, "viewer.html"), "w", encoding="utf-8") as f:
        f.write(html)
    print("viewer.html")

    # 3b) boot.js：等 bundle 就绪 → 切到目标模型 → 播 clip → 冻结 + 钉住分屏参数
    # 说明：官方 bundle 启动先加载 ModelDir[0]，必须显式 __pocGoto 到目标。
    # 分屏参数 MoveCamera 在自然播放下会被动作曲线覆盖，须 freeze + stepDraw。
    boot = r"""
// 等 framework bundle 注入出口（bundle 是 module，加载有先后）
(function () {
  var tries = 0;
  function ready() {
    if (typeof window.__pocGoto === 'function' &&
        typeof window.__pocStepDraw === 'function') return true;
    if (tries++ < 600) { setTimeout(ready, 25); return false; }
    window.__L2D_READY = false;
    return false;
  }
  function start() {
    var model = window.__L2D_MODEL || 'ougen_8';
    var clip = window.__L2D_CLIP || 'idle8';
    window.__pocGoto(model);
    // 等模型加载（diag.model 对上）
    var t = 0;
    (function waitModel() {
      var d = null;
      try { d = JSON.parse(JSON.stringify(window.__pocDiag())); } catch (e) {}
      if (d && d.model === model && d.state === 'loaded') {
        if (clip) window.__pocPlay(clip);
        setTimeout(function () {
          if (typeof window.__pocFreeze === 'function') window.__pocFreeze(true);
          window.__L2D_READY = true;
          window.dispatchEvent(new Event('l2d-ready'));
        }, 800);
        return;
      }
      if (t++ < 400) setTimeout(waitModel, 25);
      else { window.__L2D_READY = false; }
    })();
  }
  if (ready()) start();
})();

// 父页/自动测试用 API：设分屏值（freeze 态下 stepDraw）
window.__L2D_SET_SPLIT = function (v) {
  if (typeof window.__pocStepDraw !== 'function') return 'NO_STEP';
  return window.__pocStepDraw('MoveCamera', v);
};
window.__L2D_STATE = function () {
  try { return JSON.stringify(window.__pocDiag()); } catch (e) { return 'ERR'; }
};
"""
    with open(os.path.join(DST, "boot.js"), "w", encoding="utf-8") as f:
        f.write(boot)
    print("boot.js")

    # 4) manifest（记录来源/版本/校验）
    import hashlib
    def sha(p):
        return hashlib.sha256(open(p, "rb").read()).hexdigest()
    man = {
        "purpose": "ougen_8 双视角分屏专用：官方 Cubism Web Framework 5-r.3 渲染分支",
        "core": "复用 ../live2d/live2dcubismcore.min.js（与官方同 sha256）",
        "framework": "Live2D/CubismWebFramework 5-r.3，来源 .diag/cubism_fw/poc/dist",
        "framework_sha256": sha(bdst),
        "shader_count": n,
        "resource_root": "../../Live2D/",
        "note": "bundle 里 /Resources/ 被替换为 window.__L2D_RES_ROOT，默认相对 Output/Live2D/",
    }
    with open(os.path.join(DST, "MANIFEST.json"), "w", encoding="utf-8") as f:
        json.dump(man, f, ensure_ascii=False, indent=2)
    print("written:", DST)
    return 0


if __name__ == "__main__":
    sys.exit(main())
