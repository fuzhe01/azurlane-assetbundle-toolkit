"""确认 room3d.html 里角色真的加载了（不是按钮亮着但 glb 404）。"""
import json
import sys
import time

R = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, R + r'\scripts\diag'); sys.path.insert(0, R + r'\scripts')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import cdp_helper

URL = 'http://127.0.0.1:8777/gallery_v2/room3d.html'
pg = cdp_helper.open_page(URL, win=(1600, 1000), tag='roomchar')
try:
    time.sleep(14)
    print(pg.ev("""(function(){
      var out={};
      try{
        var S=window.__ROOM3D||{};
        out.onChar=S.on?!!S.on.char:null;
        out.charErr=S.charError?String(S.charError).slice(0,120):null;
        out.hasCharObj=!!S.char;
        if(S.char){
          var meshes=0, tex=0, nodes=0;
          S.char.traverse(function(o){
            nodes++;
            if(o.isMesh){ meshes++; if(o.material){
              var m=o.material;
              if(m.map) tex++;
            } }
          });
          out.charNodes=nodes; out.charMeshes=meshes; out.meshesWithTex=tex;
        }
      }catch(e){ out.err=String(e).slice(0,120); }
      // 直接 fetch 探一眼 glb 可达性
      return JSON.stringify(out);
    })()"""))

    # 独立确认 glb HTTP 可达
    r = pg.ev("""fetch('../gallery_v2/dorm3d/tianlangxing.glb',{method:'HEAD'})
      .then(function(x){return JSON.stringify({status:x.status,
        len:x.headers.get('content-length')});})
      .catch(function(e){return JSON.stringify({err:String(e).slice(0,80)});})""")
    print('glb HTTP:', r)
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass
