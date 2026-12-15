#!/usr/bin/env python3
"""SIREN 硬链接皮肤运行时实播验证（真实 UI 点选 + currentGroup 载荷判据）。

验证目标：third_party/siren/models 下由 siren_reuse_gallery_l2d.py 硬链替换的皮肤，
在 SIREN 前端能被真实加载并播放动作——证明硬链没破坏运行时消费链。

判据（技能 live2d-web-runtime-integration §28，读载荷不读状态标签）：
  ① 加载：按真实 UI 展开皮肤侧栏 → 搜索 id → 点唯一卡；
     随后 motionManager.definitions 组名非空、状态栏不含"加载失败"、canvas 存在；
  ② 动作：按真实 UI 展开状态侧栏 → 点一个非 idle/effect 动作卡（走产品 playTrigger），
     轮询 motionManager.state.currentGroup 是否真的切到该组；
  ③ 阴性：喂不存在的皮肤 id，搜索框无卡 ⇒ 判据必须红（证明点选链有区分力）。

不变量：不直接写 activeId.value、不直接调 mm.startMotion（那会绕过被测的产品入口）。

用法：
  py -3 scripts/diag/siren_hardlink_runtime_verify.py                # 三皮肤全跑
  py -3 scripts/diag/siren_hardlink_runtime_verify.py ougen_8        # 单皮肤
  py -3 scripts/diag/siren_hardlink_runtime_verify.py --negative     # 只跑阴性对照

依赖：SIREN dev server 在 127.0.0.1:5199、画廊静态页在 127.0.0.1:8777（供 CDP 预热）。
"""
import json
import os
import sys
import time

ROOT = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
sys.stdout.reconfigure(encoding='utf-8')
import cdp_helper

BASE = 'http://127.0.0.1:5199/'
PREWARM = 'http://127.0.0.1:8777/gallery_v2/index.html'
SKINS = ['ougen_8', 'abeikelongbi_3', 'z23']

# 展开皮肤侧栏 → 搜索 id（走 Vue v-model 的 input 事件）→ 点 title 含 id 的唯一卡
UI_SELECT = r"""
(async function(skin){
  try{
    var side=document.querySelector('aside.side-tabs');
    if(!side) return JSON.stringify({err:'NO_SKIN_TAB'});
    var toggle=side.querySelector(':scope > button.toggle');
    if(side.classList.contains('collapsed') && toggle) toggle.click();
    await new Promise(r=>setTimeout(r,350));
    var inp=side.querySelector('input');
    if(!inp) return JSON.stringify({err:'NO_INPUT'});
    var setter=Object.getOwnPropertyDescriptor(HTMLInputElement.prototype,'value').set;
    setter.call(inp, skin);
    inp.dispatchEvent(new Event('input',{bubbles:true}));
    await new Promise(r=>setTimeout(r,350));
    var cards=[].slice.call(side.querySelectorAll('button.card'));
    var hit=cards.find(function(b){return (b.title||'').indexOf(skin)>=0;});
    if(!hit) return JSON.stringify({err:'CARD_NOT_FOUND', n:cards.length,
      sample:cards.map(function(c){return (c.title||'').slice(0,40);}).slice(0,4)});
    hit.click();
    return JSON.stringify({ok:true, clicked:(hit.title||'').slice(0,60)});
  }catch(e){return JSON.stringify({err:String(e)});}
})(%s)
"""

# 等加载：轮询直到 ctx.model 的 motionManager.definitions 非空且无"加载失败"
LOAD_PROBE = r"""
(async function(){
  try{
    var deadline=Date.now()+30000, last='', ctx=null;
    while(Date.now()<deadline){
      await new Promise(r=>setTimeout(r,400));
      var all=document.querySelectorAll('*'), c, d; ctx=null;
      for(var i=0;i<all.length && !ctx;i++){
        c=all[i].__vueParentComponent; d=0;
        while(c && d<20){
          var s=c.setupState||{}, cc=s.ctx;
          if(cc && cc.model && cc.model.internalModel && cc.model.internalModel.coreModel){ctx=cc;break;}
          c=c.parent; d++;
        }
      }
      if(!ctx){last='NO_CTX'; continue;}
      var im=ctx.model.internalModel, mm=im.motionManager;
      var groups=Object.keys((mm&&mm.definitions)||{});
      var st=(ctx.status&&ctx.status.value)||'';
      window.__verifyCtx=ctx;
      if(!/加载失败/.test(st) && groups.length){
        return JSON.stringify({ok:true, groupCount:groups.length, groups:groups,
          status:st, canvas:!!document.querySelector('canvas'),
          tex:(im.settings&&im.settings.textures||[]).length});
      }
      last='status='+st+' groups='+groups.length;
    }
    return JSON.stringify({ok:false, last:last});
  }catch(e){return JSON.stringify({err:String(e)});}
})()
"""

# 展开状态侧栏 → 点第一个非 idle/effect 动作卡（产品 playTrigger）→ 轮询 currentGroup
TRIGGER_PLAY = r"""
(async function(){
  try{
    var side=document.querySelector('aside.trigger-tabs');
    if(!side) return JSON.stringify({err:'NO_STATE_TAB'});
    var toggle=side.querySelector(':scope > button.toggle');
    if(side.classList.contains('collapsed') && toggle) toggle.click();
    await new Promise(r=>setTimeout(r,350));
    var cards=[].slice.call(side.querySelectorAll('button.card'));
    if(!cards.length) return JSON.stringify({err:'NO_TRIGGER_CARDS'});
    var allGroups=cards.map(function(c){var e=c.querySelector('.id');return e?e.textContent.replace(/\s+/g,''):'';});
    var target=null, group=null;
    for(var i=0;i<cards.length;i++){
      var g=allGroups[i];
      if(g && !/^(idle|effect)/.test(g)){target=cards[i]; group=g; break;}
    }
    if(!target) return JSON.stringify({err:'NO_NONIDLE_GROUP', cards:allGroups.slice(0,12)});
    var ctx=window.__verifyCtx;
    if(!ctx||!ctx.model) return JSON.stringify({err:'NO_CTX_AT_PLAY'});
    var mm=ctx.model.internalModel.motionManager;
    var orch=ctx.orch;
    var gate={
      machineAble: orch?!!orch.machineAble:null,
      enableLen: (orch&&orch.enablePlayActions)?orch.enablePlayActions.length:null,
      enableHasTarget: (orch&&orch.enablePlayActions)?orch.enablePlayActions.indexOf(group)>=0:null,
      ignoreHasTarget: (orch&&orch.ignorePlayActions)?orch.ignorePlayActions.indexOf(group)>=0:null,
      checkTarget: orch?orch.checkEnablePlay(group):null
    };
    target.click();
    var seen=[], motions=[];
    for(var k=0;k<10;k++){
      await new Promise(r=>setTimeout(r,250));
      seen.push((mm.state&&mm.state.currentGroup)||null);
      motions.push((ctx.currentMotion&&ctx.currentMotion.value)||null);
      if(seen[k]===group) return JSON.stringify({ok:true, group:group, seen:seen, gate:gate});
    }
    return JSON.stringify({ok:false, group:group, seen:seen, motions:motions, gate:gate});
  }catch(e){return JSON.stringify({err:String(e)});}
})()
"""


def ev(pg, expr):
    raw = pg.ev(expr)
    if not isinstance(raw, str):
        return {'raw': raw}
    try:
        return json.loads(raw)
    except Exception:
        return {'raw': raw[:300]}


def verify_skin(pg, skin):
    print('\n== 皮肤', skin, '==')
    r = ev(pg, UI_SELECT % json.dumps(skin))
    print('  点选:', json.dumps(r, ensure_ascii=False)[:200])
    if not r.get('ok'):
        return False, '点选失败'

    r = ev(pg, LOAD_PROBE)
    print('  加载:', json.dumps(r, ensure_ascii=False)[:300])
    if not r.get('ok'):
        return False, '加载失败'
    if not r.get('canvas'):
        return False, 'canvas 缺失'

    r = ev(pg, TRIGGER_PLAY)
    print('  动作:', json.dumps(r, ensure_ascii=False)[:300])
    if not r.get('ok'):
        return False, '动作未跟随切换'
    return True, 'OK group=%s' % r['group']


def negative_control(pg):
    print('\n== 阴性对照（不存在的皮肤 id）==')
    r = ev(pg, UI_SELECT % json.dumps('__no_such_skin__'))
    print('  点选:', json.dumps(r, ensure_ascii=False)[:200])
    ok = (not r.get('ok')) and r.get('err') == 'CARD_NOT_FOUND'
    print('  判据', '红（符合预期，有区分力）' if ok else '绿（异常：阴性没被拒）')
    return ok


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    neg_only = '--negative' in sys.argv
    targets = args or SKINS

    pg = cdp_helper.open_page(PREWARM, win=(1400, 900), tag='sirenvr')
    results = {}
    try:
        pg.cmd('Page.enable')
        pg.cmd('Page.navigate', {'url': BASE})
        time.sleep(9)  # vite 首页 + loadModels/loadCatalog
        title = pg.ev('document.title')
        print('页面:', title)

        if not neg_only:
            for s in targets:
                try:
                    results[s] = verify_skin(pg, s)
                except Exception as e:  # noqa: BLE001
                    results[s] = (False, 'EXC ' + str(e)[:120])
                    print('  异常:', str(e)[:160])
        neg = negative_control(pg)
    finally:
        try:
            pg.close()
        except Exception:
            pass

    print('\n===== 汇总 =====')
    if not neg_only:
        for s, (ok, why) in results.items():
            print('  %-20s %s  %s' % (s, 'PASS' if ok else 'FAIL', why))
    print('  阴性对照           %s' % ('PASS(红)' if neg else 'FAIL(未区分)'))
    all_ok = neg and all(ok for ok, _ in results.values())
    print('总判定:', 'ALL PASS' if all_ok else 'FAIL')
    sys.exit(0 if all_ok else 1)


if __name__ == '__main__':
    main()
