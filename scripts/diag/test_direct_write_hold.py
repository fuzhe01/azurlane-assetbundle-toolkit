"""在 stateApply 里插一次性日志，打印 touch_drag25 循环时的状态。

## 做法
用 Object.defineProperty 拦截 STOGS 数组的索引访问，
或者在 STATE_TOGGLES[sk.key] 的 touch_drag25 条目上加 getter/setter 探针，
记录 stateApply 读取 _on/_tw/_costumeOwned 的顺序。

## 更简单：给条目加 _probe 属性，被读时记时间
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

# 给 touch_drag25 条目装 accessor，记录每次读 _tw / _on / _costumeOwned
INSTALL = r"""(function(){
  /* 通过 __stateTogglesInfo 拿不到对象本身（它 map 出新对象）。
     改用 __l2TwDbg 同源：STATE_TOGGLES[sk.key] ——但没有出口。
     折中：用 __l2ParamExecPut 的手动调用能否写进来，配合读 core。 */
  var m=window.__l2ModelRef&&window.__l2ModelRef();
  var cm=m.internalModel.coreModel;
  var ix=cm.getParameterIndex('touch_drag25');
  window.__pr={steps:[],ix:ix};
  /* ① 先手动直写 core，看下一帧是否被抹 */
  cm._parameterValues[ix]=1;
  if(cm._savedParameters) cm._savedParameters[ix]=1;
  window.__pr.steps.push({t:0, v:+cm.getParameterValueByIndex(ix).toFixed(3)});
  var n=0;
  function tick(){
    window.__pr.steps.push({t:Math.round(performance.now()),
                            v:+cm.getParameterValueByIndex(ix).toFixed(3)});
    if(++n<20) requestAnimationFrame(tick);
    else window.__pr.done=1;
  }
  requestAnimationFrame(tick);
  return 'OK';
})()"""

READ = r"""(function(){return JSON.stringify(window.__pr||{})})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='directwrite')
try:
    time.sleep(12)
    for _ in range(30):
        if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
            break
        time.sleep(0.5)
    time.sleep(10)
    pg.ev("(function(){try{window.__l2play('idle1')}catch(e){};return 1})()")
    time.sleep(2)
    print('直写 core:', pg.ev(INSTALL))
    for _ in range(15):
        time.sleep(0.3)
        r = pg.ev(READ)
        if isinstance(r, str):
            try:
                r = json.loads(r)
            except Exception:
                continue
        if r.get('done'):
            print('\n20 帧采样（直写后是否被抹回 0）:')
            for s in (r.get('steps') or []):
                print(f"  t={s.get('t')}  v={s.get('v')}")
            break
    else:
        print('超时')
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass