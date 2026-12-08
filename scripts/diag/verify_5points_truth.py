"""验证目标规格的 5 个数据点（用真源 _relFix 纯函数 + 累加通道）。

## 目标规格
a) 累计值 touch_drag26：左点 +1、右点 +1，到 5 后大判定区覆盖
b) 画面位置 p touch_drag27：右切 +1、左切 -1，p 下限 0 被 clamp；
   显示画面 = p mod 3 + 1

## 5 个数据点
① 初始：p=0 画面=1 累计=0
② 左切一次：p=0（clamp）画面=1 累计=1
③ 再左切：p=0 画面=1 累计=2
④ 右切 3 次：p=3 画面=1 累计=3（序列 1→2→3→1）
⑤ 此时左切：p=2 画面=3 累计=4

## 关键
「p 有下限 0 被 clamp」= 真源 `fixParameterTargetValue` 的
`if v<0 and dragDirect==1 then v=0`（d27 的 drag_direct=1）
"""
import json
import sys
import time

R = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, R + r'\scripts\diag')
sys.path.insert(0, R + r'\scripts')
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
import cdp_helper

CUT = r"""(function(){var tl=document.getElementById('mTabs');if(!tl)return 'NO';
for(var i=0;i<tl.children.length;i++){var c=tl.children[i];
if(c.dataset&&c.dataset.k==='live2d'&&!c.classList.contains('dis')){
if(c.classList.contains('on'))return 'A';c.click();return 'OK';}}return 'NO_TAB';})()"""

# 纯函数验证 _relFix（真源等价）
PURE = r"""(function(){
  var f=window.__l2RelFix;
  if(typeof f!=='function') return JSON.stringify({err:'NO_RELFIX'});
  var rows=(window.__l2Rows&&window.__l2Rows())||[];
  var row27=null;
  for(var i=0;i<rows.length;i++){
    if(String(rows[i].parameter||rows[i].param||'')==='touch_drag27'){ row27=rows[i]; break; }
  }
  if(!row27) return JSON.stringify({err:'NO_ROW27'});
  var out={};
  out.row={dd:row27.drag_direct, ra:row27.range_abs, rg:row27.range, sv:row27.start_value};
  out.fix=[];
  for(var v=-3;v<=6;v++){ out.fix.push({v:v, out:f(v,row27)}); }
  return JSON.stringify(out);})()"""

# 真实累加序列（走 listener 通道，两个量都读）
SEQ = r"""(function(){
  var t=window.__l2DragTarget||{};
  var cm=window.__l2ModelRef&&window.__l2ModelRef();
  var core=cm&&cm.internalModel&&cm.internalModel.coreModel;
  var i27=core?core.getParameterIndex('touch_drag27'):-1;
  var i26=core?core.getParameterIndex('touch_drag26'):-1;
  return JSON.stringify({
    p: t.touch_drag27===undefined? null: t.touch_drag27,
    acc: t.touch_drag26===undefined? null: t.touch_drag26,
    d27core: i27>=0? +core.getParameterValueByIndex(i27).toFixed(2):null,
    d26core: i26>=0? +core.getParameterValueByIndex(i26).toFixed(2):null
  });})()"""

def click(pg, zone):
    return pg.ev('(function(){try{window.__l2ListenerApply(2,{draw:' +
                 json.dumps(zone) + '});return "OK";}catch(e){return "ERR:"+e}})()')

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='five')
try:
    time.sleep(12)
    for _ in range(30):
        if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
            break
        time.sleep(0.5)
    time.sleep(9)
    pg.ev("(function(){window.__l2RangePatchRefresh&&window.__l2RangePatchRefresh();return 1})()")
    time.sleep(1)

    print('=== 纯函数 _relFix（真源 fixParameterTargetValue 等价）===')
    r = pg.ev(PURE)
    if isinstance(r, str):
        try:
            r = json.loads(r)
        except Exception:
            pass
    print('  d27 row:', r.get('row'))
    print('  v → fix(v):', [(x['v'], x['out']) for x in (r.get('fix') or [])])

    print()
    print('=== 5 个数据点（真实累加通道）===')
    def st():
        x = pg.ev(SEQ)
        if isinstance(x, str):
            try:
                return json.loads(x)
            except Exception:
                return {}
        return x

    s = st()
    print(f"① 初始        p={s.get('p')} 画面(core)={s.get('d27core')} 累计={s.get('acc')}")

    click(pg, 'TouchDrag24')   # 左切（24 = -1）
    time.sleep(1.2)
    s = st()
    print(f"② 左切1次     p={s.get('p')} 画面(core)={s.get('d27core')} 累计={s.get('acc')}")

    click(pg, 'TouchDrag24')
    time.sleep(1.2)
    s = st()
    print(f"③ 再左切      p={s.get('p')} 画面(core)={s.get('d27core')} 累计={s.get('acc')}")

    print('\n--- 重新加载页面后右切 3 次（避免手工重置破坏累加通道内部状态）---')
    pg2 = cdp_helper.open_page(
        'http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
        win=(1400, 900), tag='five2')
    try:
        time.sleep(12)
        for _ in range(30):
            if str(pg2.ev(CUT)).strip().strip('"') in ('OK', 'A'):
                break
            time.sleep(0.5)
        time.sleep(9)
        pg2.ev("(function(){window.__l2RangePatchRefresh&&window.__l2RangePatchRefresh();return 1})()")
        time.sleep(1)

        def st2():
            x = pg2.ev(SEQ)
            if isinstance(x, str):
                try:
                    return json.loads(x)
                except Exception:
                    return {}
            return x

        s = st2()
        print(f"  初始(新页)   p={s.get('p')} 画面(core)={s.get('d27core')} 累计={s.get('acc')}")
        seq = []
        for i in range(3):
            click(pg2, 'TouchDrag23')
            time.sleep(1.2)
            s = st2()
            seq.append((s.get('p'), s.get('d27core'), s.get('acc')))
            print(f"  右切{i+1}次   p={s.get('p')} 画面(core)={s.get('d27core')} 累计={s.get('acc')}")
        print(f'④ 序列(画面): {[x[1] for x in seq]}')

        click(pg2, 'TouchDrag24')
        time.sleep(1.2)
        s = st2()
        print(f"⑤ 此时左切    p={s.get('p')} 画面(core)={s.get('d27core')} 累计={s.get('acc')}")
    finally:
        try:
            cdp_helper.release_page(pg2)
        except Exception:
            pass
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass