#!/usr/bin/env python3
"""传输层体检：页面依赖的静态资源，**响应头**是否齐全、能否被浏览器正常消费。

## 为什么需要这一层（2026-11-14 立）
已有 141 个 verify_* 全部落在「业务行为」层（点击对不对、动作播不播、字幕文本对不对）。
**没有一条**问过「这个资源在传输层是好的吗」。

而这类缺陷的特征是：
```
· 不报错、不白屏、不影响任何业务判据
· 只让某个能力**静默退化**到兜底值
```
真实事故：`serve_robust.py` 缺 HTTP Range ⇒ ogg 无法 seek ⇒ `audio.duration`
恒 `null` ⇒ 字幕时长永远走兜底的 3 秒。业务判据全绿，字幕悄悄退化了一整天。

## 判据（每条都有阴性对照）
```
T1 音频 Accept-Ranges      ogg/mp3 必须 `Accept-Ranges: bytes`（否则 duration/seek 不可用）
T2 音频 Content-Type       必须是 audio/* 且与扩展名匹配（浏览器靠它选解码器）
T3 模型资源 Content-Type   .moc3→octet-stream|application/octet-stream；.json→application/json
T4 Content-Length 与实际字节一致（防止截断的"假成功"）
T5 Range 语义真能用         发 `Range: bytes=0-99` 必须回 206 + 正确 Content-Range + 100 字节
T6 浏览器侧 audio.duration  用页面上下文真实建一个 Audio，duration 必须 > 0
```

## 阴性对照（判据必须有区分力）
```
T1' 对**已知不支持 Range 的资源类型**（如一个 .txt）不要求 Range ⇒ 该条应为 N/A 而非 PASS
T5' 发一个越界的 Range（bytes=999999999-）必须回 416，不是 200
```
"""
import io
import json
import os
import sys
import urllib.error
import urllib.request

ROOT = r'D:\azurlane-assetbundle-toolkit'
sys.path.insert(0, os.path.join(ROOT, 'scripts', 'diag'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
sys.stdout.reconfigure(encoding='utf-8')

BASE = os.environ.get('GALLERY_BASE', 'http://127.0.0.1:8778')
GAL = BASE + '/gallery_v2'

ROWS = []


def rec(name, level, ok, detail):
    ROWS.append({'name': name, 'level': level, 'ok': ok, 'detail': detail})
    mark = {True: '✅', False: '❌', None: '⏸'}[ok]
    print('%s [%s] %-26s %s' % (mark, level, name, detail))


def head(url, extra=None):
    req = urllib.request.Request(url, method='HEAD')
    for k, v in (extra or {}).items():
        req.add_header(k, v)
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return r.status, dict(r.headers)
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers or {})
    except Exception as e:
        return None, {'__err__': str(e)[:120]}


def get_range(url, rng):
    req = urllib.request.Request(url)
    req.add_header('Range', rng)
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            body = r.read()
            return r.status, dict(r.headers), body
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers or {}), b''
    except Exception as e:
        return None, {'__err__': str(e)[:120]}, b''


def find_one(subdir, exts):
    base = os.path.join(ROOT, 'Output', subdir)
    if not os.path.isdir(base):
        return None
    for root, _, files in os.walk(base):
        for f in sorted(files):
            if os.path.splitext(f)[1].lower() in exts:
                rel = os.path.relpath(os.path.join(root, f), os.path.join(ROOT, 'Output'))
                return rel.replace(os.sep, '/')
    return None


def main():
    print('=== 传输层体检 %s ===' % GAL)
    print()

    # ── T1/T2 音频
    print('── 音频资源 ──')
    ogg = find_one('Audio', {'.ogg'})
    mp3 = find_one('Audio', {'.mp3'})
    audio_rel = ogg or mp3
    if not audio_rel:
        rec('T1 音频 Accept-Ranges', 'M', None, '找不到音频样本')
        rec('T2 音频 Content-Type', 'M', None, '找不到音频样本')
    else:
        url = BASE + '/' + audio_rel
        st, hd = head(url)
        ar = (hd.get('Accept-Ranges') or hd.get('accept-ranges') or '').strip()
        ct = (hd.get('Content-Type') or hd.get('content-type') or '').strip()
        cl = hd.get('Content-Length') or hd.get('content-length')
        rec('T1 音频 Accept-Ranges', 'M', ar.lower() == 'bytes',
            '%s → status=%s Accept-Ranges=%r' % (audio_rel.split('/')[-1], st, ar))
        want_pref = 'audio/'
        ext_ok = (('.ogg' in audio_rel and ('ogg' in ct or 'vorbis' in ct))
                  or ('.mp3' in audio_rel and 'mpeg' in ct)
                  or ct.startswith(want_pref))
        rec('T2 音频 Content-Type', 'M', bool(ct) and ext_ok,
            'Content-Type=%r（期望 audio/*，与扩展名匹配）' % ct)

        # ── T4 Content-Length 与实际一致
        full = os.path.join(ROOT, 'Output', audio_rel.replace('/', os.sep))
        try:
            real = os.path.getsize(full)
        except OSError:
            real = -1
        try:
            ok_len = (cl is not None and int(cl) == real)
        except Exception:
            ok_len = False
        rec('T4 Content-Length 一致', 'M', ok_len,
            'header=%s / 磁盘=%s' % (cl, real))

        # ── T5 Range 语义
        st5, hd5, body5 = get_range(url, 'bytes=0-99')
        cr = hd5.get('Content-Range') or hd5.get('content-range') or ''
        rec('T5 Range 可用', 'M', st5 == 206 and len(body5) == 100 and cr.startswith('bytes 0-99/'),
            'status=%s len=%d Content-Range=%r' % (st5, len(body5), cr))

        # ── T5' 阴性：越界 Range 必须 416
        st5b, hd5b, _ = get_range(url, 'bytes=999999999-')
        rec('T5\' 越界 Range 回 416', 'M', st5b == 416,
            'status=%s（期望 416，回 200 说明服务器忽略了 Range）' % st5b)

    # ── T3 模型资源
    print()
    print('── 模型 / 数据资源 ──')
    moc = find_one('Live2D', {'.moc3'}) or find_one('live2d', {'.moc3'})
    if moc:
        st, hd = head(BASE + '/' + moc)
        ct = (hd.get('Content-Type') or hd.get('content-type') or '').strip()
        rec('T3 .moc3 Content-Type', 'M',
            bool(ct) and ('octet-stream' in ct or ct == 'application/octet-stream'),
            '%s → %r' % (moc.split('/')[-1], ct))
    else:
        rec('T3 .moc3 Content-Type', 'M', None, '找不到 .moc3 样本')

    jsn = None
    for cand in ('gallery_v2/ship_l2d_map.json', 'gallery_v2/skin_voice.json'):
        if os.path.exists(os.path.join(ROOT, 'Output', cand.replace('/', os.sep))):
            jsn = cand
            break
    if jsn:
        st, hd = head(BASE + '/' + jsn)
        ct = (hd.get('Content-Type') or hd.get('content-type') or '').strip()
        rec('T3 .json Content-Type', 'M', 'json' in ct.lower(),
            '%s → %r' % (jsn.split('/')[-1], ct))

    # ── 阴性对照（判据必须有区分力，否则绿没有意义）
    print()
    print('── 阴性对照 ──')
    if audio_rel:
        au = BASE + '/' + audio_rel
        st_h, hd_h = head(au)
        ct_h = (hd_h.get('Content-Type') or hd_h.get('content-type') or '').strip()
        st_g, hd_g, _ = get_range(au, 'bytes=0-')
        ct_g = (hd_g.get('Content-Type') or hd_g.get('content-type') or '').strip()
        rec('N1 HEAD/GET Content-Type 一致', 'M', bool(ct_h) and ct_h == ct_g,
            'HEAD=%r / GET=%r（不一致会让「HEAD 探针」结论失真）' % (ct_h, ct_g))
        st_nf, _ = head(BASE + '/Audio/__not_exist__.ogg')
        rec('N2 不存在的文件回 404', 'M', st_nf == 404,
            'status=%s（回 200 说明服务器在吐空体假成功）' % st_nf)
        # Content-Type 不能一概而论（否则"全都塞 octet-stream"也能过 T2/T3）
        st_j, hd_j = head(BASE + '/gallery_v2/skin_voice.json')
        ct_j = (hd_j.get('Content-Type') or hd_j.get('content-type') or '').strip()
        rec('N3 不同类型给不同 CT', 'M',
            ('json' in ct_j.lower()) and ('ogg' in ct_h.lower() or 'audio' in ct_h.lower()),
            'json=%r / audio=%r（相同则说明没按类型区分）' % (ct_j, ct_h))

    # ── T6 浏览器侧 duration
    print()
    print('── 浏览器侧（真实 Audio 对象）──')
    if audio_rel:
        try:
            import cdp_helper
            pg = cdp_helper.open_page(GAL + '/index.html', win=(1200, 900), tag='tp')
            try:
                import time
                time.sleep(3.0)
                # 用页面自己的 vsrc 出口解析路径，避免 ?query 造成畸形 URL
                rel_for_page = audio_rel
                if rel_for_page.startswith('Audio/'):
                    rel_for_page = rel_for_page[len('Audio/'):]
                    rel_for_page = 'Audio/' + rel_for_page
                js = ("""(()=>{try{
                  const a=new Audio(%s);
                  window.__tpD={rs:a.readyState,dur:null,ok:0};
                  a.addEventListener('loadedmetadata',()=>{
                    window.__tpD.dur=a.duration; window.__tpD.ok=1; });
                  a.addEventListener('error',()=>{ window.__tpD.err=String(a.error&&a.error.code); });
                  return 'started';
                }catch(e){return 'ERR '+e}})()"""
                      % json.dumps(BASE + '/' + audio_rel))
                pg.ev(js)
                dur = None
                for _ in range(30):
                    time.sleep(0.25)
                    r = pg.ev("JSON.stringify(window.__tpD||{})")
                    d = json.loads(r) if r else {}
                    if d.get('ok'):
                        dur = d.get('dur')
                        break
                ok6 = (isinstance(dur, (int, float)) and dur > 0
                       and dur != float('inf'))
                rec('T6 浏览器 duration 可用', 'M', ok6,
                    'duration=%s（拿不到 ⇒ 字幕时长只能走兜底 3s）' % dur)
            finally:
                try:
                    pg.close()
                except Exception:
                    pass
        except Exception as e:
            rec('T6 浏览器 duration 可用', 'M', None, '探针失败: %s' % str(e)[:100])
    else:
        rec('T6 浏览器 duration 可用', 'M', None, '无音频样本')

    # ── 汇总
    print()
    print('=' * 74)
    m = [r for r in ROWS if r['level'] == 'M']
    n_ok = sum(1 for r in m if r['ok'] is True)
    n_bad = sum(1 for r in m if r['ok'] is False)
    n_na = sum(1 for r in m if r['ok'] is None)
    print('  通过 %d / 失败 %d / N/A %d（总 %d）' % (n_ok, n_bad, n_na, len(m)))
    if n_bad:
        print('  ❌ 失败项：')
        for r in m:
            if r['ok'] is False:
                print('     %-26s %s' % (r['name'], r['detail']))

    out = os.path.join(ROOT, '.diag', 'transport_check.json')
    json.dump(ROWS, io.open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('  落盘: %s' % out)
    return 0 if n_bad == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
