"""T17 验证：页面上不再出现那段泄漏的注释文本（判据落在 DOM 与像素两侧）。

## 判据（DoD 6.5：读载荷）
① DOM：`header` 之前不得有包含「分段导航」「那比没有导航更坏」的**可见文本节点**
② 布局：`header.getBoundingClientRect().top` 应从修复前的 **360** 降到接近顶部的值
   （那段文字占了约 360px 的纵向空间）
③ 阴性对照：这个判据必须能抓到问题 —— 用备份文件另开一页做同样的检查，必须报「有泄漏」
"""
import json
import os
import sys
import time
import urllib.request

ROOT = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import cdp_helper  # noqa: E402

BASE = os.environ.get('GALLERY_BASE', 'http://127.0.0.1:8778/gallery_v2')

JS = r"""(()=>{
  const bad=['分段导航','那比没有导航更坏','本块修改长度时必须同步改上表'];
  // 收集 header 之前（或整页）所有"可见文本"里是否含这些串
  const hits=[];
  const walk=(n)=>{
    if(n.nodeType===3){
      const t=n.nodeValue||'';
      for(const b of bad){ if(t.includes(b)){ hits.push({b:b, txt:t.trim().slice(0,80)}); break; } }
      return;
    }
    if(n.nodeType!==1) return;
    const cs=getComputedStyle(n);
    if(cs.display==='none'||cs.visibility==='hidden') return;
    for(const c of n.childNodes) walk(c);
  };
  walk(document.body);
  const h=document.querySelector('header');
  const hr=h?h.getBoundingClientRect():null;
  // 页面最顶部第一个可见块的文本（用于看是否还有那行等号）
  let firstTxt='';
  for(const el of document.body.querySelectorAll('*')){
    const r=el.getBoundingClientRect();
    if(r.width<20||r.height<6) continue;
    if(r.top>200) continue;
    const t=(el.textContent||'').trim();
    if(t){ firstTxt=t.replace(/\s+/g,' ').slice(0,100); break; }
  }
  return JSON.stringify({
    leakHits:hits.length, samples:hits.slice(0,3),
    headerTop: hr?Math.round(hr.top):null,
    headerH: hr?Math.round(hr.height):null,
    firstTxt:firstTxt
  });
})()"""


def probe(url, tag):
    pg = cdp_helper.open_page(url, win=(1400, 1000), tag=tag)
    try:
        for _ in range(30):
            time.sleep(1.2)
            if pg.ev("(typeof document.querySelector==='function')?'y':'n'") == 'y':
                break
        time.sleep(2.0)
        return json.loads(pg.ev(JS))
    finally:
        try:
            pg.close()
        except Exception:
            pass


def main():
    print('=' * 72)
    print('① 修复后页面（8778 当前版本）')
    print('=' * 72)
    fx = probe(BASE + '/index.html', 't17v')
    print(json.dumps(fx, ensure_ascii=False, indent=1))

    ok1 = fx['leakHits'] == 0
    ok2 = fx['headerTop'] is not None and fx['headerTop'] < 120
    print()
    print('  判据① 无泄漏文本      :', 'PASS' if ok1 else 'FAIL', '(leakHits=%d)' % fx['leakHits'])
    print('  判据② header 贴近顶部 :', 'PASS' if ok2 else 'FAIL', '(top=%s，修复前为 360)' % fx['headerTop'])

    print()
    print('=' * 72)
    print('③ 阴性对照：用备份（未修复版）另起一页，同一判据必须报「有泄漏」')
    print('=' * 72)
    bak = os.path.join(ROOT, '.diag', 'index.html.bak-t17')
    if not os.path.exists(bak):
        print('  [SKIP] 备份不存在，无法做阴性对照')
        return 0 if (ok1 and ok2) else 1

    # 备份文件需要放在服务能访问的位置
    tmp_name = '_t17_neg.html'
    dst = os.path.join(ROOT, 'Output', 'gallery_v2', tmp_name)
    import shutil
    shutil.copy2(bak, dst)
    try:
        ng = probe(BASE + '/' + tmp_name, 't17neg')
        print(json.dumps(ng, ensure_ascii=False, indent=1))
        neg_ok = ng['leakHits'] > 0
        print()
        print('  阴性对照必须 FAIL  :', 'PASS（抓到泄漏）' if neg_ok else 'FAIL（判据无区分力）')
        print('  headerTop 对照     : 修复前=%s / 修复后=%s' % (ng['headerTop'], fx['headerTop']))
    finally:
        try:
            os.remove(dst)
        except Exception:
            pass

    allok = ok1 and ok2 and neg_ok
    print()
    print('=' * 72)
    print('总判定:', 'ALL PASS' if allok else 'HAS FAIL')
    print('=' * 72)
    return 0 if allok else 1


if __name__ == '__main__':
    sys.exit(main())
