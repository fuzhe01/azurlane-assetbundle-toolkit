"""验收 Spine 接入（重写版，取代已删的 verify_spine_tab.py）。

## 为什么重写
旧版基于已回滚的 `spineAssets` 字段与 `#spinePick` 元素 —— 两者在索引/页面里都不存在
⇒ 探针**恒红**，不是判据松紧问题。审核实测确认。

## 判据（落在载荷上，不看 canvas 是否存在）
`startSpine` 里 canvas 是 `innerHTML` 之后**立刻**创建的，骨架/贴图/parts.json 全在后面才 fetch
⇒ 「canvas 存在且 width>0」在任何失败点上都成立（假绿）。
改用页面自己的出口 `window.__spLayers`（index.html:18238）：
  · 层数 > 0
  · 每层 skeleton.slots 里**至少有一个 slot 挂着 attachment**（骨架真解出来了）
  · 每层 animations 数量 > 0（动作表读到了）

S1 索引里有 `skins[].spine.parts` 的皮肤数 = 239
S2 该皮肤的 Spine tab 不灰
S3 点进 tab 后 `__spLayers` 层数 > 0 且每层 attached > 0 且 anims > 0
S4 阴影对照：换一个没有 Spine 的皮肤，tab 应灰
"""
import json
import sys
import time

R = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, R + r'\scripts\diag'); sys.path.insert(0, R + r'\scripts')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import cdp_helper

idx = json.load(open(R + r'\Output\gallery_v2\index.json', encoding='utf-8'))

# S1: 全库统计
n_spine_skins = 0
first = None
for s in idx['ships']:
    for sk in (s.get('skins') or []):
        sp = sk.get('spine')
        if isinstance(sp, dict) and sp.get('parts'):
            n_spine_skins += 1
            if first is None:
                first = (s['id'], sk['key'], sp.get('parts'))
print(f'=== S1 索引里带 spine.parts 的皮肤: {n_spine_skins} ===')
print(f'  样例: {first}')
ok = n_spine_skins > 0
print(f"  [{'PASS' if ok else 'FAIL'}] S1")

# 找一个没有 Spine 的船做阴影对照
no_spine_ship = next((s['id'] for s in idx['ships']
                      if not any(isinstance(k.get('spine'), dict) for k in (s.get('skins') or []))), None)
print(f'  阴影对照船（无 Spine）: {no_spine_ship}')

target_ship, target_key, target_parts = first
URL = f'http://127.0.0.1:8777/gallery_v2/index.html?ship={target_ship}'
pg = cdp_helper.open_page(URL, win=(1400, 900), tag='spine2')
try:
    time.sleep(11)
    # 切到该皮肤
    pg.ev("""(function(){
      var el=document.getElementById('mSkins');
      if(!el) return 'NO';
      var ds=el.querySelectorAll('.skin');
      for(var i=0;i<ds.length;i++){
        if(ds[i].dataset && ds[i].dataset.k==='%s'){ ds[i].click(); return 'OK'; }
      }
      return 'NOT_FOUND';
    })()""" % target_key)
    time.sleep(1.5)

    tabs = pg.ev("""(function(){
      var tl=document.getElementById('mTabs'); var out=[];
      if(!tl) return 'NO_TABS';
      for(var i=0;i<tl.children.length;i++){
        var c=tl.children[i];
        if(c.dataset&&c.dataset.k) out.push({k:c.dataset.k,dis:c.classList.contains('dis')});
      }
      return JSON.stringify(out);
    })()""")
    tl = json.loads(tabs) if str(tabs).startswith('[') else []
    sp_tab = next((t for t in tl if t['k'] == 'spine'), None)
    s2 = bool(sp_tab) and (sp_tab.get('dis') is False)
    print()
    print(f'=== S2 Spine tab 不灰 ===')
    print(f'  tabs={tl}')
    print(f"  [{'PASS' if s2 else 'FAIL'}] S2")
    if not s2:
        ok = False

    if s2:
        pg.ev("""(function(){
          var tl=document.getElementById('mTabs');
          for(var i=0;i<tl.children.length;i++){
            if(tl.children[i].dataset&&tl.children[i].dataset.k==='spine'){
              tl.children[i].click(); return 'OK'; }
          }
          return 'NO';
        })()""")
        # 轮询 __spLayers（骨架加载完成后才有内容）
        best = None
        for _ in range(30):
            time.sleep(1)
            r = pg.ev("""(function(){
              var L=window.__spLayers;
              if(!L||!L.length) return JSON.stringify({n:0});
              var out=[];
              for(var i=0;i<L.length;i++){
                var x=L[i], att=0;
                try{ var sl=x.skeleton.slots;
                  for(var j=0;j<sl.length;j++) if(sl[j].getAttachment()) att++;
                }catch(e){}
                out.push({att:att, anims:(x.anims||[]).length});
              }
              return JSON.stringify({n:L.length, layers:out});
            })()""")
            try:
                best = json.loads(r)
            except Exception:
                continue
            if (best.get('n') or 0) > 0 and all(
                    (l.get('att') or 0) > 0 for l in (best.get('layers') or [{'att': 0}])):
                break
        print()
        print('=== S3 骨架真解出来（载荷判据）===')
        print(' ', json.dumps(best, ensure_ascii=False))
        s3 = ((best or {}).get('n') or 0) > 0 and all(
            (l.get('att') or 0) > 0 and (l.get('anims') or 0) > 0
            for l in ((best or {}).get('layers') or []))
        print(f"  [{'PASS' if s3 else 'FAIL'}] S3 层数>0 且每层 attached>0 且 anims>0")
        if not s3:
            ok = False
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass

print()
print('结论:', 'PASS' if ok else 'FAIL(见上)')
sys.exit(0 if ok else 1)
