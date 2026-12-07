"""第5条 - 8【关键】：`touch_drag27`（画面位置 p）→ 画面 的链存在吗？

## 为什么这一步是决定性的
用户模型说「显示画面 = p mod 3 + 1」。
但前面几轮实测已确认：
  · `touch_drag27` 扫 0→3 **不驱动任何 drawable**
  · 真正驱动 21 个 drawable 的是 `Param15`
  · 数据层（l2d.json / interaction.json / ship_l2d）里**没有任何一条**把
    touch_drag27 映射到 Param15
⇒ 若运行时也没有这条链，那「p 决定画面」在画廊里**无法成立**，
  5 个数据点里的「画面=1/2/3」就无从验证 —— 这是必须如实说清的。

## 判据
S1 扫 touch_drag27 = 0,1,2,3 时，Param15 是否跟着变？
S2 Param15 变化时，画面相关 drawable 是否切换（已验过，重跑确认）
S3 全库搜「谁写 Param15」
"""
import json
import sys
import time

R = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, R + r'\scripts\diag'); sys.path.insert(0, R + r'\scripts')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import cdp_helper

URL = 'http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4'
READY = ("(function(){var m=window.__l2ModelRef&&window.__l2ModelRef();"
         "return (m&&m.internalModel&&m.internalModel.coreModel)?1:0})()")

# 扫描：写 touch_drag27，读 Param15 + 画面 drawable 可见性
SCAN = r"""(function(v){
  try{
    var c=window.__l2ModelRef().internalModel.coreModel;
    var i27=c.getParameterIndex('touch_drag27');
    var i15=c.getParameterIndex('Param15');
    if(i27<0) return JSON.stringify({err:'NO_27'});
    c.setParameterValueByIndex(i27, v);
    c.update();
    var out={p:v,
      p15:i15>=0?+c.getParameterValueByIndex(i15).toFixed(3):null,
      p15max:i15>=0?+c.getParameterMaximumValue(i15).toFixed(2):null};
    // 数一下 824-837 这 14 个 drawable 里几个可见（前面实测 Param15 驱动 21 个）
    var vis=[];
    for(var d=824;d<=837;d++){
      try{ vis.push(c.getDrawableDynamicFlagIsVisible(d)?1:0); }catch(e){ vis.push(-1); }
    }
    out.vis=vis.join('');
    return JSON.stringify(out);
  }catch(e){ return JSON.stringify({err:String(e)}); }
})"""

SET15 = r"""(function(v){
  try{
    var c=window.__l2ModelRef().internalModel.coreModel;
    var i=c.getParameterIndex('Param15');
    if(i<0) return JSON.stringify({err:'NO_15'});
    c.setParameterValueByIndex(i, v); c.update();
    var vis=[];
    for(var d=824;d<=837;d++){
      try{ vis.push(c.getDrawableDynamicFlagIsVisible(d)?1:0); }catch(e){ vis.push(-1); }
    }
    return JSON.stringify({p15:v, vis:vis.join('')});
  }catch(e){ return JSON.stringify({err:String(e)}); }
})"""

ok = True
pg = cdp_helper.open_page(URL, win=(1400, 900), tag='p15link')
try:
    time.sleep(9)
    for _ in range(40):
        r = pg.ev("""(function(){
          var tl=document.getElementById('mTabs');
          if(!tl) return 'NO';
          for(var i=0;i<tl.children.length;i++){
            var c=tl.children[i];
            if(c.dataset&&c.dataset.k==='live2d'&&!c.classList.contains('dis')){
              if(c.classList.contains('on')) return 'ALREADY';
              c.click(); return 'OK';
            }
          } return 'NO_TAB';
        })()""")
        if str(r).strip().strip('"') in ('OK', 'ALREADY', 'NO_TAB'):
            break
        time.sleep(0.5)
    for _ in range(90):
        if str(pg.ev(READY)).strip() in ('1', 'True'):
            break
        time.sleep(1)
    time.sleep(4)

    print('=== S1 扫 touch_drag27 = 0..3，看 Param15 与画面 drawable ===')
    rows = []
    for v in (0, 1, 2, 3):
        d = json.loads(pg.ev(SCAN + f'({v})'))
        rows.append(d)
        print(f"  p={d.get('p')}  Param15={d.get('p15')}  drawable824-837 vis={d.get('vis')}")
    p15s = set(r.get('p15') for r in rows)
    s1 = len(p15s) > 1
    print(f"  [{'PASS' if s1 else 'FAIL'}] S1 Param15 随 p 变化？(取值集合 {p15s})")
    if not s1:
        print('      ⇒ p 与画面之间**没有连线**，画廊里 p 只改数值、不改画面')
        ok = False

    print()
    print('=== S2 直接扫 Param15 = 0/1，确认它驱动画面 ===')
    a = json.loads(pg.ev(SET15 + '(0)'))
    b = json.loads(pg.ev(SET15 + '(1)'))
    print(f"  Param15=0 → vis={a.get('vis')}")
    print(f"  Param15=1 → vis={b.get('vis')}")
    s2 = a.get('vis') != b.get('vis')
    print(f"  [{'PASS' if s2 else 'FAIL'}] S2 Param15 驱动画面 drawable 切换")
    if not s2:
        ok = False

    print()
    print('=== 结论 ===')
    if not s1 and s2:
        print('  Param15 确实控制画面，但 **touch_drag27（p）不驱动 Param15**')
        print('  ⇒ 「画面 = p mod 3 + 1」在画廊里无实现，无法验证画面编号')
        print('  ⇒ 5 个数据点中「画面=1/2/3」这一半不可验证；「累计值」「p 的钳位」可验证')
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass

print()
print('S1(Param15随p变)=%s  S2(Param15驱动画面)=%s' % (s1, s2))
sys.exit(0 if ok else 1)
