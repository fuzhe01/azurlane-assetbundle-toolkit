"""复现「点击 idle21 中的判定区错误地播放了默认 idle」。

## 用户报告
> 「点击 idle21 动作中的判定区错误地播放了默认 idle」
> 「idle12 动作中的 touchidle13 也是类似的问题」

## 已定位的数据（TouchIdle23）
```
action: "idle"           ← 播的是 "idle" 组
target: 0
fallback_idle: 23        ← 真正的目标 idle23
ignore_action: 1
```
⇒ `action="idle"` 就是"默认 idle"！
⇒ 页面按 action 字段播 ⇒ 播了 idle（第0帧起的默认待机）⇒ 用户看到的「错误地播默认 idle」

## 真源语义
`action_trigger={action:"idle", target:0, type:2}` +
`action_trigger_active={idle:23, idle_focus:1}`
⇒ 应该播 **idle23**（第 23 号待机变体），不是 idle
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

DIAG = r"""(function(){
  var o={};
  var f=window.__l2ActionFor;
  ['TouchIdle23','TouchIdle13','TouchDrag6'].forEach(function(n){
    try{ o[n]=f?f(n):null; }catch(e){ o[n]='ERR'; }
  });
  /* 真源行 */
  try{
    var rows=(window.__l2Rows&&window.__l2Rows())||[];
    ['TouchIdle23','TouchIdle13'].forEach(function(n){
      for(var i=0;i<rows.length;i++){
        if(String(rows[i].draw||'')===n){
          o['row_'+n]={action:rows[i].action, param:rows[i].param,
                       at:rows[i].at, type:rows[i].type};
          break;
        }
      }
    });
  }catch(e){}
  /* chainModel / anim_state 里有没有 fallback_idle 的消费 */
  try{
    var cm=window.__l2ChainModel&&window.__l2ChainModel();
    if(cm){
      o.hasAnimState=!!cm.anim_state;
      o.animDispatch=cm.anim_dispatch?Object.keys(cm.anim_dispatch).length:0;
    }
  }catch(e){}
  return JSON.stringify(o, null, 1);})()"""

pg = cdp_helper.open_page('http://127.0.0.1:8777/gallery_v2/index.html?ship=feiteliekaer_4',
                          win=(1400, 900), tag='idle23why2')
try:
    time.sleep(12)
    for _ in range(30):
        if str(pg.ev(CUT)).strip().strip('"') in ('OK', 'A'):
            break
        time.sleep(0.5)
    time.sleep(10)
    r = pg.ev(DIAG)
    print(r[:2200] if isinstance(r, str) else json.dumps(r, ensure_ascii=False)[:2200])
finally:
    try:
        cdp_helper.release_page(pg)
    except Exception:
        pass