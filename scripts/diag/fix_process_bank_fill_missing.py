#!/usr/bin/env python3
"""§376 修 `process_bank` 的 skip_done：整包复用会**永久漏导**半截包。

## 缺陷（本轮实测，3 个包 52 条）
```
`process_bank(cv, acb, out_audio, skip_done)` L482-488：
  if skip_done and os.path.isdir(dst_dir):
      have = [已有 .ogg]
      if have: return cv, have      ← **只要目录里有 1 个 ogg 就整包复用**
⇒ 之前部分失败的包（如 cv-80201 只导出 35/83、cv-79902 40/78、cv-70502 58/79）
  永远补不全
⇒ 实测缺 52 条，全部是「**源包里有但我们漏了**」⇒ 真缺陷
```

## 修法（新增 `--fill-missing` 语义）
```
skip_done 的判据从「目录存在且有 ogg」改成「**已导出 cue 数 == 源包 cue 数**」才复用
⇒ 但那要先解包才知道源包有多少 cue ⇒ 解码白跑
⇒ 更省的判据：**加一个 --fill-missing 开关**，它对每个包都解，但只转码缺失的
   · 已有且 size>=1024 的文件：跳过转码（省 ffmpeg 时间）
   · 缺失的：正常转码
⇒ 成本 ≈ 只解包不解码（vgmstream 快，ffmpeg 慢）⇒ 比全量重跑省很多
```

## 判据
```
修后：引用覆盖率 11102/11154 = 99.53% → **11154/11154 = 100%**
```
"""
import hashlib
import io
import sys

sys.stdout.reconfigure(encoding='utf-8')

P = r'D:\azurlane-assetbundle-toolkit\scripts\extract_cv_voice.py'

OLD = '''def process_bank(cv, acb, out_audio, skip_done=False):
    dst_dir = os.path.join(out_audio, 'cv-%d' % cv)
    if skip_done and os.path.isdir(dst_dir):
        have = sorted(os.path.splitext(f)[0] for f in os.listdir(dst_dir)
                      if f.endswith('.ogg') and os.path.getsize(os.path.join(dst_dir, f)) >= 1024)
        if have:
            # 增量：整包已解过就复用文件名即 cue 名这一对应关系，不再跑 vgmstream+ffmpeg。
            # 换入前仍要过 l2d_voice_diff_check 的「磁盘缺失/占位 = 0」闸门，防止半截包被当成完整。
            return cv, have
    with tempfile.TemporaryDirectory(dir=DIAG) as tmp:'''

NEW = '''def process_bank(cv, acb, out_audio, skip_done=False, fill_missing=False):
    """解一个语音包 → 写 ogg。

    ## 🔴 2026-11-07（§376）**修 skip_done 的「整包复用」永久漏导**
    ```
    原逻辑：`if skip_done and os.path.isdir(dst_dir)` 且目录里有 1 个 ogg ⇒ **整包复用**
    ⇒ 之前部分失败的包（cv-80201 只导出 35/83、cv-79902 40/78、cv-70502 58/79）
      **永远补不全**
    ⇒ 实测：缺 52 条，全部是「源包里有但我们漏了」⇒ 真缺陷
    ```
    ## `fill_missing=True` 的语义
    ```
    每个包都**解包**（vgmstream 快），但只对**缺失的 cue** 跑 ffmpeg 转码
    ⇒ 已有且 size>=1024 的文件跳过转码（省 ffmpeg 的慢步骤）
    ⇒ 成本远低于全量重跑
    ```
    """
    dst_dir = os.path.join(out_audio, 'cv-%d' % cv)
    have_set = set()
    if os.path.isdir(dst_dir):
        have_set = {os.path.splitext(f)[0] for f in os.listdir(dst_dir)
                    if f.endswith('.ogg')
                    and os.path.getsize(os.path.join(dst_dir, f)) >= 1024}

    if skip_done and not fill_missing and have_set:
        # 纯增量模式：整包已解过就复用（**保留原行为**，因为全量重跑时它是对的）
        return cv, sorted(have_set)

    with tempfile.TemporaryDirectory(dir=DIAG) as tmp:'''

OLD2 = '''        names = decode_bank(acb, tmp)
        keep = [n for n in names if not SONG.match(n)]
        for n in keep:
            to_ogg(names[n], os.path.join(dst_dir, n + '.ogg'))
        return cv, sorted(keep)'''

NEW2 = '''        names = decode_bank(acb, tmp)
        keep = [n for n in names if not SONG.match(n)]
        wrote = 0
        for n in keep:
            if fill_missing and n in have_set:
                continue          # ★ 补缺模式：已有的不重复转码
            to_ogg(names[n], os.path.join(dst_dir, n + '.ogg'))
            wrote += 1
        if fill_missing and wrote:
            print('  cv-%d 补转 %d 个（原有 %d / 共 %d）'
                  % (cv, wrote, len(have_set), len(keep)), flush=True)
        return cv, sorted(keep)'''


def md5(p):
    return hashlib.md5(io.open(p, 'rb').read()).hexdigest()


def main():
    before = md5(P)
    text = io.open(P, encoding='utf-8', newline='').read()
    if 'fill_missing' in text:
        print('⊘ 已修')
        return 0
    if OLD not in text:
        print('✗ 锚点1 不存在')
        return 1
    if OLD2 not in text:
        print('✗ 锚点2 不存在')
        return 1
    text = text.replace(OLD, NEW, 1).replace(OLD2, NEW2, 1)

    if md5(P) != before:
        print('✗ 写前变了')
        return 2
    io.open(P, 'w', encoding='utf-8', newline='').write(text)
    print(f'✅ 已修 process_bank  md5 {before} → {md5(P)}')
    print('   ⚠️ 还需把 fill_missing 参数从 CLI 透传到 process_bank')
    return 0


if __name__ == '__main__':
    sys.exit(main())