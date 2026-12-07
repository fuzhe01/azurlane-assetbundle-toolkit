"""验证 A1/A2/A3 回填在页面上真的显示出来了。"""
import json
import sys
import time

R = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, R + r'\scripts\diag'); sys.path.insert(0, R + r'\scripts')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import cdp_helper

URL = 'http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4'
ok = True

pg = cdp_helper.open_page(URL, win=(1400, 900), tag='meta_verify')
try:
    time.sleep(5)
    r = pg.ev("""(function(){
      try{
        var G=window.GALLERY||{};
        var ships=G.ships||[];
        var out={nShips:ships.length};
        for(var i=0;i<ships.length;i++){
          var s=ships[i];
          var ss=s.skins||[];
          for(var j=0;j<ss.length;j++){
            if(ss[j].key==='feiteliekaer_4'){
              out.shipName=s.name; out.faction=s.faction;
              out.rarity=s.rarity; out.type=s.type;
              out.skinLabel=ss[j].label;
              out.hasDesc=!!ss[j].desc;
              out.hasFaces=!!ss[j].faces;
              out.va=ss[j].voiceActor||s.voiceActor;
              break;
            }
          }
          if(out.shipName) break;
        }
        // 全库统计：还有多少「皮肤N」
        var placeholder=0, real=0;
        ships.forEach(function(s){
          (s.skins||[]).forEach(function(sk){
            if(/^皮肤\\d+$/.test(String(sk.label||''))) placeholder++;
            else if(sk.label) real++;
          });
        });
        out.placeholder=placeholder; out.real=real;
        return JSON.stringify(out);
      }catch(e){ return 'ERR:'+e; }
    })()""")
    d = json.loads(r)
    print('数据层 GALLERY.ships:', d.get('nShips'))
    print('  shipName :', d.get('shipName'))
    print('  faction/type/rarity:', d.get('faction'), d.get('type'), d.get('rarity'))
    print('  skinLabel:', d.get('skinLabel'))
    print('  hasDesc  :', d.get('hasDesc'), ' hasFaces:', d.get('hasFaces'))
    print('  voiceActor:', d.get('va'))
    print('  全库 label 统计: 真名', d.get('real'), ' 仍占位「皮肤N」', d.get('placeholder'))
    for n, good in [
        ('A1 皮肤真名=午夜频道', d.get('skinLabel') == '午夜频道'),
        ('A1 全库无遗留「皮肤N」占位', (d.get('placeholder') or 0) == 0),
        ('A2 舰名=腓特烈·卡尔', d.get('shipName') == '腓特烈·卡尔'),
        ('A2 阵营=铁血', d.get('faction') == '铁血'),
        ('A2 稀有度=超稀有', d.get('rarity') == '超稀有'),
        ('A3 皮肤介绍已接入', d.get('hasDesc') is True),
    ]:
        print(f"  [{'PASS' if good else 'FAIL'}] {n}")
        if not good:
            ok = False
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass

print()
print('结论:', 'PASS' if ok else 'FAIL(见上)')
sys.exit(0 if ok else 1)