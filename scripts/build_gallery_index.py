#!/usr/bin/env python3
"""构建资产浏览器索引 index.json（v2 合并逻辑）。
所有资产按「归一化基ID → 完整皮肤stem」挂载，Spine/Live2D 绑定到对应 skin。
"""
import sys, os, re, json, glob, collections
sys.stdout.reconfigure(encoding='utf-8')
sys.path.insert(0, os.path.join(os.path.dirname(__file__)))
import skin_table  # 皮肤表唯一读取口（azdata 快照 + 设备侧权威表逐字段合并）
import extract_cv_voice as E   # 只要它那份后缀定义（HEI_SUF/ART_SUF）——同一套语义不许写两份
from ship_name_map import SHIP_NAME_MAP

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
OUT = os.path.join(ROOT, 'Output')
# 支持 GALLERY_OUT_DIR 环境变量把产物写到临时目录，供改造后小规模比对，默认写正式 gallery_v2
GAL = os.environ.get('GALLERY_OUT_DIR') or os.path.join(OUT, 'gallery_v2')

# ---------- 和谐资源白名单（2026-12-06 用户裁定：画廊不接入和谐资源）----------
# 权威 = inputs/gamecfg/l2dhx.json（26 键，源自 l2dhx.lua:9-34），判据函数只此一份。
# 皮肤 key 形如 <base>_hx；去后缀后若在白名单里即为和谐资源，接入层一律跳过。
_HX_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                        'inputs', 'gamecfg', 'l2dhx.json')
HX_KEYS = set(json.load(open(_HX_PATH, encoding='utf-8')).keys()) if os.path.isfile(_HX_PATH) else set()


def is_hx_skin(stem):
    """'wuqi_3_hx' → True（白名单含 wuqi_3）；正常皮肤/白名单基础名 → False。"""
    return stem.endswith('_hx') and stem[:-3] in HX_KEYS


# ---------- 语音/台词权威源：skin_voice.json（scripts/extract_cv_voice.py 从 cue/cv-*.b 导出）----------
# 旧口径是「社区 CV_MAP(719 条) → 中文名 → 拼音」归并 Output/Audio/CV/*.wav，
# 结果 740/1008 组船显示「语音 0」而其中 590 组其实有语音（docs/TROUBLESHOOTING.md §47）。
SKIN_VOICE = {}
_sv_path = os.path.join(OUT, 'gallery_v2', 'skin_voice.json')
if os.path.exists(_sv_path):
    SKIN_VOICE = json.load(open(_sv_path, encoding='utf-8'))

# 台词正文（scripts/build_skin_words.py）：给「有表行但主包没下发」的皮肤补 voiceText，
# 少这一步就是 44 张明明有台词却在语音页整页空白（§57 / §6 第 16 条）。缺文件不许静默当 0。
_sw_path = os.environ.get('GALLERY_WORDS_PATH') or os.path.join(OUT, 'gallery_v2', 'skin_words.json')
if not os.path.exists(_sw_path) and not os.environ.get('GALLERY_ALLOW_NO_WORDS'):
    raise SystemExit('缺 %s —— 先跑 py -3 scripts/build_skin_words.py 再建索引；'
                     '确实不需要台词字段时用 GALLERY_ALLOW_NO_WORDS=1 显式放行' % _sw_path)
SKIN_WORDS = json.load(open(_sw_path, encoding='utf-8')) if os.path.exists(_sw_path) else {'m': {}, 'w': {}}

# ---------- 元数据 ----------
meta_by_cn = {}
for s in json.load(open(os.path.join(OUT, 'WikiData', 'ship_data.json'), encoding='utf-8')):
    meta_by_cn[s['name']] = s

# ---------- 新权威元数据源：ship_meta.json（旧 SHIP_NAME_MAP + Wiki meta_by_cn 降级兜底）----------
# 键=完整 bundle stem，值含 cn(皮肤名)/faction/type/rarity/category(舰级，经 ship_group 归并)
# ⚠️ cn 可能含 {namecode:XX} 本地化占位符(§6#8)，故「舰名」优先用干净的 SHIP_NAME_MAP，
#    仅当 SHIP_NAME_MAP 缺失且 cn 为真实名时才用 cn；「阵营/舰种/稀有度」则以 ship_meta 为主(Wiki 覆盖仅 445 太低)。
SHIP_META = {}
# `SHIP_META_PATH` 让「新元数据 + 新索引」能在临时目录里成对跑一遍再比对
# （改取行规则类改动的零回退核对，见 docs/WORKFLOWS.md WF-26）；默认仍是正式区的 ship_meta.json。
_sm_path = os.environ.get('SHIP_META_PATH') or os.path.join(OUT, 'ship_meta.json')
if os.path.exists(_sm_path):
    try:
        SHIP_META = json.load(open(_sm_path, encoding='utf-8'))
    except Exception:
        SHIP_META = {}
PLACEH = re.compile(r'\{namecode:\d+\}')
# 配置表里有一类值**根本不是名字**：游戏自己用遮蔽块字符（▅▇■ 等 U+2580–U+259F）表示被和谐掉的
# 字，还有一整串问号、以及长的拼音/十六进制回显。一旦当组名用，卡片上就会出现
# `▅海▊▇洛▅■芬特▇▆`（实测组 hierophant）或 `？？？`（实测 dosair / unknown1）。
# 判据按「像不像一个真名」写，**不按组名开例外名单**。
# ⚠️ 纯 ASCII 那条**只挡十六进制回显**（2026-10-04 修，见 docs/TROUBLESHOOTING.md 对应条目）：
#    旧写法 `^[A-Za-z0-9_\-\.\s]{5,}$` 想挡 `544845544F574552` 这类回显，却把**正常的英文皮肤名**
#    一起杀了 —— 实测全表 55 行被误杀，含 `qiye_7`→Wind Catcher、`haman_6`→Blushing Fellow、
#    `shengluyisi_4`→Luxury Handle、`bominghan_5`→Briar Maid、`duli_6`→Relaxation.I。
#    收窄成「只含 0-9A-Fa-f 且长度 ≥ 8」后：`2B`/`A2` 放行（尼尔联动真名）、英文单词放行，
#    而 `544845544F574552`（13 位纯十六进制）仍被挡。
HEX_ECHO = re.compile(r'^[0-9A-Fa-f]{8,}$')
NOT_A_NAME = re.compile(r'^[\s？?！!。，,、\-—·]*$|[\u2580-\u259f]')
def _looks_like_echo(v):
    """十六进制回显单独判：NOT_A_NAME 的字符类写法会误杀英文真名（见上）。"""
    return bool(HEX_ECHO.match(v))
def _derived(cn, e):
    """这个名字能撑起的三项字段（配置优先、Wiki 按中文名兜底）。"""
    m = meta_by_cn.get(cn, {}) if cn else {}
    return (bool(e.get('faction') or m.get('faction', '')),
            bool(e.get('type') or m.get('ship_type', '') or m.get('type', '')),
            bool(e.get('rarity') or m.get('rarity', '')))


def _emptier(a, b):
    """a 是否比 b 少撑起至少一项、且一项都没多起来。"""
    return any((not x) and y for x, y in zip(a, b)) and not any(x and not y for x, y in zip(a, b))


def _clean_cn(v):
    """占位符/空/不像真名的 cn 视为无有效名；首尾空白先去掉再判
    （实测 `仲裁者·英普拉·IV ` 带一个尾空格 —— 那是真名，不该和占位符一起被挡）。"""
    v = (v or '').strip()
    if not v or PLACEH.search(v) or NOT_A_NAME.search(v) or _looks_like_echo(v):
        return ''
    return v

# ---------- 占位符展开（2026-10-04，§94）----------
# 表里一批皮肤名的 `name` 是 `{namecode:NNN}` 形态（`进击，{namecode:257}！`、`{namecode:27}、伴你在海边！`），
# `_clean_cn` 把它们判成"无有效名" ⇒ 标签回落成「皮肤N」。实测 35 条残留里 16 条是这种。
# `name_code` 表可读（456 行），`{namecode:17}` → 时雨、`{namecode:22}` → 雪风，展开即可用。
#
# ⚠️ **不能无条件展开**：配置表里存在**占位符指向另一个实体**的情况——
# `shiyu_2` 的 name 是 `进击，{namecode:257}！`，而 `namecode:257` = **伊490**，
# 但这行属于时雨组（ship_group=30115）。展开会得到「进击，伊490！」挂在时雨卡上 ⇒ 是错的。
# ⇒ 判据：**展开结果必须含这张卡自己的舰名**，否则判为不可用、保持现标签。
# 实测 8 条可安全展开、1 条（shiyu_2）指向别的实体被挡。
_NAME_CODE = None
def _name_code():
    global _NAME_CODE
    if _NAME_CODE is None:
        p = os.path.join(ROOT, 'inputs', 'gamecfg', 'name_code.json')
        try:
            _NAME_CODE = json.load(open(p, encoding='utf-8'))
        except Exception:
            _NAME_CODE = {}
    return _NAME_CODE

def expand_placeholder(v, ship_name=''):
    """展开 `{namecode:NNN}` → 中文名；**展开后必须含 `ship_name`** 才认。

    返回 '' 表示不可用（无占位符 / 码查不到 / 展开结果与所属舰不符），调用方据此回落。
    """
    if not v or not PLACEH.search(v):
        return ''
    out = v
    # ⚠️ `PLACEH` 是**无捕获组**正则（`\{namecode:\d+\}`），`findall()` 返回的是整个匹配串
    # `'{namecode:27}'` 而不是码 `'27'` —— 直接拿来查表必然 miss，整段静默失效。
    # ⇒ 这里自己提码，不要复用 `PLACEH.findall()`。
    for code in re.findall(r'\{namecode:(\d+)\}', v):
        rec = _name_code().get(code) or {}
        nm = (rec.get('name') or '').strip()
        if not nm:
            return ''                      # 码查不到 ⇒ 不猜
        out = out.replace('{namecode:%s}' % code, nm)
    if PLACEH.search(out):
        return ''                          # 还有没展开干净的
    if ship_name and ship_name not in out:
        return ''                          # ⚠️ 占位符指向别的实体（实测 shiyu_2→伊490）
    return out.strip()

# 社区快照/拼音表译名与游戏官方中文名差异修正（与 build_ship_meta 保持一致，兜底路径也生效）
NAME_FIX = {'贾斯科涅': '加斯科涅'}

PINS = set(SHIP_NAME_MAP.keys())
ROMAN = {'ii': '改', 'iii': '改三', 'iv': '改四'}
# 后缀真实语义（用户 2026-09-20 确认）：_hx 是和谐处理版立绘（非调色变体），_n 是不显示背景的立绘（非夜战场景）
VARMAP = {'hx': '和谐版', 'n': '无背景版', 'g': 'G', 'meta': 'META', 'asmr': 'ASMR', 'gv': '改造'}
JUNK = {'22', '33', 'unknown3'}  # 明显测试残留
# 「来源标记」类后缀：查基名时要剥，但**不进标签**（用户 2026-10-04 裁定，§92/§94）。
# `_doa` 是死或生联动的来源标记（**不是**"原皮"这种皮肤类型）；`_wjz` 是无舰装。
# ⚠️ 这个集合必须在 `normalize()` 之前定义 —— 组键合成与真名查找**共用**它，
#    两处各写一份就会造出 `gushouchuan_tolove` 这种"表里不存在的实体 id"，
#    后果是**一个角色被拆成多张同名卡片**（实测 55 组）。见 normalize() 里的注释。
ART_ONLY = {'n': '无背景版', 'hx': '和谐版'}   # 画法变体：要剥、且**进标签**（可对比）
SOURCE_SUF = {'wjz', 'doa', 'ex', 'tolove', 'ger'}   # 来源标记：要剥、不进标签

def _is_real_entity(key):
    """这个 key 是不是一个**真实存在的实体**，而不是"带后缀的磁盘键"。

    ⚠️ 2026-10-04 加：`SHIP_NAME_MAP`（手抄舰名表）里**混着若干不是舰名的条目** ——
    实测 `gushouchuan_tolove`（值 '古手川'）也有一行。看着是当初有人把磁盘键直接抄进去的。
    后果：`normalize('gushouchuan_tolove_wjz')` 的剥离循环**第一轮就命中它而 break**，
    返回 `gushouchuan_tolove` 当组键 ⇒ 「古手川唯」被拆成 3 张同名卡片。

    **判据**：带 `_tolove`/`_ger` 这类**来源标记**的 key 一律不是实体 ——
    游戏里没有叫「古手川唯 to love」的舰船。`SHIP_NAME_MAP` 本身不动（手抄表改名的风险
    大过收益），只在合成组键时把这类条目排除。
    """
    tk = key.split('_')
    return not (set(tk[1:]) & SOURCE_SUF)

def normalize(stem):
    """返回 (base, extra_label_tokens)。剥离尾部变体标记直到命中拼音表或无可剥。"""
    toks = stem.split('_')
    # 从尾部剥离变体标记（数字/hx/n/g/meta/asmr/罗马数字/**tolove/ger** 等）
    # ⚠️ 2026-10-04 修：`_tolove` / `_ger` 原先**不在这个白名单里**（它们只在下面
    # `SOURCE_SUF` 中），于是剥到 `_tolove` 就 `break`，`normalize('gushouchuan_tolove')`
    # 返回 `'gushouchuan_tolove'` —— 这个实体在表里根本不存在，却被当成独立组键，
    # 于是**一个角色被拆成 3 张卡**（gushouchuan / gushouchuan_tolove / gushouchuan_tolove_wjz
    # 三张卡片标题都是「古手川唯」）。同理 `_doa` 在 `na_doa` 上也不剥，
    # 造出 `na_doa` 这个假组（截图里「雫」被拆成 na / na_doa 两张卡）。
    # ⇒ 判据统一用 `SOURCE_SUF | VARMAP`，**两处后缀集合不许各写一份**。
    while len(toks) > 1:
        if '_'.join(toks) in PINS and _is_real_entity('_'.join(toks)):
            break
        t = toks[-1]
        if (re.fullmatch(r'\d+', t) or t in VARMAP or t in ROMAN
                or t in SOURCE_SUF or t in ('s1', 's2', 's3')):
            toks.pop()
        else:
            break
    base = '_'.join(toks)
    # 命中表 或 base 本身即在表 → base；否则若首段在表则用首段
    if base not in PINS and len(toks) > 1 and toks[0] in PINS:
        # META/灰烬舰(异格,_alter 形态)不并入本体船——独立成卡才能显示 faction=META。
        # 仅当该 _alter 基名在 ship_meta 里确为 META 阵营时才独立;非 META 的 alter 仍折叠。
        if base.endswith('_alter') and SHIP_META.get(base, {}).get('faction') == 'META':
            return base
        base = toks[0]
    return base

def variant_label(stem, base):
    tail = stem[len(base):].strip('_')
    if not tail:
        return '默认立绘'
    parts = []
    for t in tail.split('_'):
        if re.fullmatch(r'\d+', t):
            parts.append(f'皮肤{t}')
        elif t in ROMAN:
            parts.append(ROMAN[t])
        elif t in VARMAP:
            parts.append(VARMAP[t])
        elif t in ('s1','s2','s3'):
            parts.append('SP'+t[-1])
        else:
            parts.append(t)
    return '·'.join(parts)

# ---------- 真名解析（2026-10-04，§92 / WF-24）----------
# 原来 label 只有上面 `variant_label()` 一处赋值 ⇒ 2701/4487 条显示成「皮肤10」，
# 而游戏叫它「泳池里的默契训练」。真名唯一来源是权威表的 `skin_name`
# （ship_meta 里的字段），**不是**目录名反推。
#
# 三条踩过的坑（详见 docs/TROUBLESHOOTING.md §92）：
#  1. 表盘 painting 键**大小写不一致**（表 `haixiao_DOA` vs 盘 `haixiao_doa`）⇒ 查表必须
#     精确优先、再大小写归一（`SHIP_META` 的键是磁盘 stem，这里两个池子都要试）。
#  2. **只剥画法变体，绝不剥数字**。`_N` 是皮肤序号，剥了只剩船名 ⇒ 45 条 `qiye_7` 之类
#     会全变成「企业」，宁可留缺口也不给错名。
#  3. `_clean_cn` 必须已收窄十六进制判据（`_looks_like_echo`），否则英文真名
#     `Wind Catcher` 这类会被当回显杀掉。
#
# 画法变体里**只有 `_n`/`_hx` 会进标签**（用户 2026-10-04 裁定：这两个是"同一张画的
# 不同呈现"，要能对比）；`_wjz`/`_doa`/`_ex`/`_tolove`/`_ger` 是**来源标记不是呈现方式**，
# 配真名后直接消失——`_doa` 尤其重要，用户明确说它是"死或生联动的标记、不是原皮这种皮肤类型"。
# ⚠️ `ART_ONLY` / `SOURCE_SUF` 已挪到文件上方（`normalize()` 之前）—— 组键合成与真名查找共用。

def _real_name(stem, ship_name=''):
    """磁盘 stem -> 权威表里的皮肤真名（查不到或像垃圾串则回空串）。

    顺序：① 整名直接查 ② 逐层剥「画法变体 + 来源标记 + 数字」查。
    ⚠️ 数字**只在剥完之后命中失败时**才继续往下剥——优先整名/全名匹配，
    保证 `qiye_7` 拿到的是它自己那行（Wind Catcher）而不是基船名（企业）。

    占位符（`{namecode:NNN}`）在这一层**不算命中**——`_clean_cn` 会把它判成无效名，
    要等 `true_label` 拿到带占位符的原文后交给 `expand_placeholder` 展开（§94）。
    传 `ship_name` 是为了那道"展开结果必须含本卡舰名"的把关。
    """
    # ① 整名 + 画法变体/来源标记全剥（数字保留）
    toks = stem.split('_')
    tail = []
    while len(toks) > 1 and (toks[-1] in ART_ONLY or toks[-1] in SOURCE_SUF):
        tail.insert(0, toks.pop())
    for cand in ['_'.join(toks)] + ([stem] if tail else []):
        e = SHIP_META.get(cand) or {}
        n = _clean_cn(e.get('skin_name') or e.get('cn'))
        if n:
            return n, list(tail), False
        # ═══ 🔴 2026-12-08 补：`ship_meta.json` 只有 264 行（只覆盖有 L2D/Spine 的皮肤），
        #     而 `ship_skin_template.json` 有 2887 行（**全量**皮肤表）。
        #     只查前者 ⇒ 3883 个皮肤里 1926 个（49.6%）拿不到真名，退化成「皮肤N」。
        # ## 实例（用户指出）
        # ```
        # feiteliekaer_2  → 皮肤2   ← 但模板里有 name='沉溺于爱的游戏'
        # feiteliekaer_3  → 夏日防晒计划  ✅（它有 L2D，在 ship_meta 里）
        # ```
        # ## ⚠️ 字段名不同
        # `ship_meta.json` 用 `skin_name`；`ship_skin_template.json` 用 **`name`**。
        # 这就是为什么此前只查前者、后者从未被用上。
    # ② 还没拿到，才剥数字。⚠️ 这一层拿到的大概率是**裸船名**（`qiye_7`→企业），
    #    调用方靠 flag=True 把它挡掉。
    cur = stem.split('_')
    while len(cur) > 1 and re.fullmatch(r'\d+', cur[-1]):
        cur.pop()
        e = SHIP_META.get('_'.join(cur)) or {}
        n = _clean_cn(e.get('skin_name') or e.get('cn'))
        if n:
            return n, tail, True
    return '', tail, False

# ═══ 皮肤模板（desc / shop_id / illustrator）═══
# `inputs/azdata/ship_skin_template.json`：键是皮肤 id，值里有 `painting` ⇒ 用 painting 反查。
# ## 两个必须处理的坑（2026-12-08 审核发现，不处理会静默取到错数据）
# ① **同 painting 多行**：2715 个 painting 里 142 个重复，冲突 desc 73 组 / shop_id 19 组 /
#    illustrator 37 组。游戏里 `9xxxxx` 段是 NPC/复制行（desc 常是「无描述」、shop_id=0）
#    ⇒ **必须优先非 9 开头**，否则 `tashigan_4`/`geluosite_3` 等 5 个皮肤会拿到占位值。
# ② **大小写不一致**：模板里有 169 个 painting 含大写（`I404` vs 盘上 `i404`、
#    `paidi_2_DOA` vs `paidi_2_doa`）⇒ 精确键查不到就丢字段（实测 29 个皮肤）。
#    同文件 `_real_name()` 的注释早已写过这个坑，这里照同一口径做「精确优先、小写兜底」。
_SKIN_TPL_BY_PAINTING = {}
_SKIN_TPL_LOWER = {}
_tpl_dup = 0
_tpl_fixed = 0
try:
    _tpl_path = os.path.normpath(os.path.join(
        os.path.dirname(os.path.abspath(__file__)),
        '..', 'inputs', 'azdata', 'ship_skin_template.json'))
    if os.path.isfile(_tpl_path):
        _tpl = json.load(open(_tpl_path, encoding='utf-8'))
        _seen = set()
        for _k, _v in (_tpl.items() if isinstance(_tpl, dict) else []):
            if not isinstance(_v, dict):
                continue
            _p = _v.get('painting')
            if not _p:
                continue
            _pk = str(_p)
            if _pk in _seen:
                _tpl_dup += 1
            _seen.add(_pk)
            _prev = _SKIN_TPL_BY_PAINTING.get(_pk)
            _cid = str(_v.get('id') or '')
            _pid = str((_prev or {}).get('id') or '')
            # 首次写入，或「已存的是 9xxxxx 而新的不是」⇒ 用新的
            if _prev is None or (_pid.startswith('9') and not _cid.startswith('9')):
                if _prev is not None:
                    _tpl_fixed += 1
                _SKIN_TPL_BY_PAINTING[_pk] = _v
        for _pk, _v in _SKIN_TPL_BY_PAINTING.items():
            _SKIN_TPL_LOWER.setdefault(_pk.lower(), _v)
        print(f'[i] 皮肤模板：{len(_SKIN_TPL_BY_PAINTING)} 条 painting 索引'
              f'（重复 {_tpl_dup} 条，优先非 9xxxxx 修正 {_tpl_fixed} 条）')
except Exception as _e:
    print(f'[!] ship_skin_template 读不出（{_e}）⇒ 本索引不挂 desc/shopId')

def true_label(stem, base, ship_name=''):
    """权威真名 + 该有的画法变体标注；查不到真名就回落原来的 variant_label。

    ⚠️ 防错只对**剥数字那一层**生效：`qiye_7` 剥掉 `_7` 拿到的是基船名「企业」，
    那是船名不是皮肤名，必须丢掉。但**整名/剥来源标记命中的一律照用**——
    `haixiao_doa` 剥掉 `doa` 拿到的「海咲」就是它自己的正确皮肤名
    （这张卡恰好也叫海咲，**不能**因为"名字等于舰名"就误杀，那会把 58 条 `_doa` 打回原形）。
    """
    name, tail, from_strip_num = _real_name(stem, ship_name)
    if name and not (from_strip_num and name == ship_name):
        marks = [ART_ONLY[t] for t in tail if t in ART_ONLY]
        return '·'.join([name] + marks)
    # 占位符兜底（§94）：`_clean_cn` 把 `{namecode:NNN}` 判成无效名 ⇒ 上一路必然拿不到。
    # 这里直接读该行的**原文**再展开，并过那道"展开结果必须含本卡舰名"的把关。
    # ⚠️ `npc` 前缀的一律不处理（用户 2026-10-04：「有 npc 前缀的可以不用管」）——
    #    那些是剧情 NPC 键，表里的 name 多半是 `？？？` 或别的实体，展开出来也是错的。
    if not stem.lower().startswith('npc'):
        toks = stem.split('_')
        t2 = []
        while len(toks) > 1 and (toks[-1] in ART_ONLY or toks[-1] in SOURCE_SUF):
            t2.insert(0, toks.pop())
        for cand in ['_'.join(toks), stem]:
            raw = (SHIP_META.get(cand) or {}).get('skin_name') or ''
            if PLACEH.search(raw or ''):
                ex = expand_placeholder(raw, ship_name)
                # ⚠️ 展开结果**等于本卡舰名**时不能当皮肤名用：那说明这一行就是本体
                # （如 `luoen_3` 的 name 是 `{namecode:439}` → 罗恩，而它是罗恩的第 3 套皮肤）。
                # 换上去会让标签变成与卡片标题重复的「罗恩」，而正确答案是保留「皮肤3」
                # —— 因为表里确实没有第 3 套的皮肤名。宁可留占位式标签也不给错信息。
                if ex and ex != ship_name:
                    # 画法变体标注要跟着一起带上，否则 `liangyue_2_n` 会显示成
                    # 「凉月、伴你在海边！」而丢掉「·无背景版」，与同卡其它皮肤标法不一致。
                    marks = [ART_ONLY[t] for t in t2 if t in ART_ONLY]
                    return '·'.join([ex] + marks)
    # ═══ 🔴🔴 2026-12-08 第五修：`ship_skin_template.json` 兜底（全量皮肤表）═══
    # ## 缺陷（用户指出）
    # > 「皮肤名字仍然没有全部正确显示，有的只有静态立绘的皮肤仍然显示皮肤二，
    # >   每个皮肤都应该有专属名字」
    # ## 根因
    # `_real_name()` 只查 `SHIP_META`（= `Output/ship_meta.json`，**264 行**，
    # 仅覆盖有 Live2D/Spine 的皮肤）。
    # 而 `inputs/azdata/ship_skin_template.json` 有 **2887 行全量皮肤表**。
    # ⇒ 实测 3883 个皮肤里 **1926 个（49.6%）** 拿不到真名，退化成「皮肤N」。
    # ## 实例
    # ```
    # feiteliekaer_2  → 皮肤2   ← 模板里有 name='沉溺于爱的游戏'（id=403141）
    # feiteliekaer_3  → 夏日防晒计划  ✅（它有 Live2D，在 ship_meta 里）
    # ```
    # ## ⚠️ 两份数据的字段名不同（这是此前一直没接上的原因）
    # ```
    # ship_meta.json           → 字段 `skin_name`
    # ship_skin_template.json  → 字段 `name`
    # ```
    # ## 判据
    # 精确键优先 → 小写兜底（模板里有 169 个 painting 含大写，见 `_SKIN_TPL_LOWER` 注释）。
    # `{namecode:NNN}` 占位符不用（那是本体行，不是皮肤名）。
    _tpb = globals().get('_SKIN_TPL_BY_PAINTING') or {}
    _tpl_lo = globals().get('_SKIN_TPL_LOWER') or {}
    if _tpb:
        # ═══ 候选 key 要按「从长到短」多档试，不能只试剥完的 ═══
        # 实测三种形态，剥法各不相同：
        # ```
        # gushouchuan_2_tolove_n  → 模板里是 gushouchuan_2_tolove（只剥 _n，留来源标记）
        # paidi_2_doa_n           → 模板里是 paidi_2_DOA（大小写不同 + 只剥 _n）
        # liangyue_2              → 模板里就是 liangyue_2
        # ```
        # 旧写法把 `_n` 与来源标记**一起剥光** ⇒ 得 `gushouchuan_2` ⇒ 模板里没有。
        _cands = []
        _seen_c = set()

        def _add(x):
            if x and x not in _seen_c:
                _seen_c.add(x)
                _cands.append(x)

        _add(stem)                                # ① 原值
        _t4 = stem.split('_')
        # ② 只剥 ART_ONLY（`_n`/`_hx`）
        while len(_t4) > 1 and _t4[-1] in ART_ONLY:
            _t4.pop()
        _add('_'.join(_t4))
        # ③ 再剥 SOURCE_SUF（`doa`/`tolove`/`ger`…）
        _t5 = list(_t4)
        while len(_t5) > 1 and _t5[-1] in SOURCE_SUF:
            _t5.pop()
        _add('_'.join(_t5))
        # ④ 剥数字（`liangyue_2` → `liangyue`）
        _t6 = list(_t5)
        while len(_t6) > 1 and re.fullmatch(r'\d+', _t6[-1]):
            _t6.pop()
        _add('_'.join(_t6))

        # 画法标记（用于拼接返回的 label）
        _tail3 = []
        _t7 = stem.split('_')
        while len(_t7) > 1 and (_t7[-1] in ART_ONLY or _t7[-1] in SOURCE_SUF):
            _tail3.insert(0, _t7.pop())

        for _cand in _cands:
            _t = _tpb.get(_cand) or _tpl_lo.get(_cand.lower()) or {}
            if not _t:
                continue
            # ═══ 🔴 顺序很重要：先取**原文**，再决定要不要展开 ═══
            # `_clean_cn()` 把 `{namecode:NNN}` 判成**无效名并返回空串**
            # ⇒ 若先 `_clean_cn` 再判 `PLACEH.search`，永远看不到占位符，
            #   展开分支永远不触发（本轮实测踩到：`liangyue_2` 的 name 是
            #   `{namecode:27}、伴你在海边！`，`_clean_cn` 直接给 ''）。
            _raw_n = _t.get('name') or ''
            if isinstance(_raw_n, str) and PLACEH.search(_raw_n):
                # ⚠️ 展开时的舰名校验要**宽松一档**：`expand_placeholder` 要求
                # 「展开结果必须含 ship_name」，但索引里的舰名可能是**社区别名**：
                # ```
                # gufeng_g 的模板名 {namecode:127}.改 → 谷风.改（游戏官方名）
                # 而索引里这艘船叫「古风」（社区别名）⇒ 严格校验会判不符 ⇒ 退回「G」
                # ```
                # ⇒ 先按 ship_name 严格展开；失败则**用模板自己的 name 反推官方舰名**再试：
                #    递归不行，这里改用 `_name_code()` 直接查码得官方名，再用它校验。
                _raw_n = expand_placeholder(_raw_n, ship_name) or ''
                if not _raw_n:
                    # 宽松档：只查码展开，不校验舰名，但要求结果里含**任一**已知别名
                    _loose = _raw_n_orig = _t.get('name') or ''
                    for _code in re.findall(r'\{namecode:(\d+)\}', _loose):
                        _rec = _name_code().get(_code) or {}
                        _nm = (_rec.get('name') or '').strip()
                        if _nm:
                            _loose = _loose.replace('{namecode:%s}' % _code, _nm)
                    _loose = _loose.strip()
                    # 只在「模板 painting 精确命中」时才用宽松结果
                    # （精确命中说明这行就是这个 skin 的，不是猜来的）
                    if (_loose and not PLACEH.search(_loose)
                            and (_t.get('painting') == _cand
                                 or str(_t.get('painting') or '').lower() == _cand.lower())):
                        _raw_n = _loose
            _n = _clean_cn(_raw_n)
            # ═══ 2026-12-08 审核发现的口径矛盾（本轮修）═══
            # `_n != ship_name` 这条原意是「展开结果等于舰名 ⇒ 那是本体的名字，不是皮肤名」。
            # **但对「默认立绘形态」的 skin 它会把正确的名字吞掉**：
            # ```
            # xinzexi  模板 {namecode:199} → 新泽西  = 船名 ⇒ 被吞 ⇒ 回落「默认立绘」
            # yunxian  模板 {namecode:294} → 云仙    = 船名 ⇒ 被吞 ⇒ 回落「默认立绘」
            # 而同轮的 yixian   模板 '逸仙'  ≠ 船名「一线」⇒ 写成「逸仙」 ✅
            #        zhongjian 模板 '重剑'  ≠ 船名「中间」⇒ 写成「重剑」 ✅
            # ```
            # 同类数据两种结果，只看「是否恰好撞上船名」⇒ 口径不一致。
            # ## 现在明确口径
            # **默认立绘形态（`stem == base`，即没有 `_2`/`_3` 这类编号）一律写模板名**；
            # 有编号的皮肤若展开结果等于舰名，仍退回「皮肤N」（那是真没皮肤名）。
            _is_default_form = (stem == base)
            _ok_n = _n and not PLACEH.search(_n) and (_is_default_form
                                                      or _n != ship_name)
            if _ok_n:
                _marks = [ART_ONLY[t] for t in _tail3 if t in ART_ONLY]
                return '·'.join([_n] + _marks)
    return variant_label(stem, base)

# ---------- ship_meta 反查：base → 代表性条目（同 base 多 stem 中挑 cn 干净/ship/有阵营 的最优）----------
_base2stems = {}
for _stem in SHIP_META:
    _base2stems.setdefault(normalize(_stem), []).append(_stem)

def ship_meta_entry(base):
    """舰级字段(faction/type/rarity/category/en)来源：优先基皮肤自身条目，其次同 base 兄弟。"""
    if base in SHIP_META:
        return SHIP_META[base]
    best = None
    for s in sorted(_base2stems.get(base, [])):
        if s in SHIP_META:
            e = SHIP_META[s]
            score = (1 if e.get('category') == 'ship' else 0,
                     1 if e.get('faction') else 0,
                     1 if e.get('type') else 0,
                     1 if e.get('rarity') else 0)
            if best is None or score > best[0]:
                best = (score, e)
    return best[1] if best else {}

# 能当组名用的来源档：走通配置桥（含大小写不敏感回退）、或从 NPC 立绘表/同族前缀查到，
# 以及人工核验过的 manual。不含 fallback（手抄表，另有更高优先级通道）与 unresolved。
AUTHORITATIVE_CN = {'painting', 'suffix', 'painting_ci', 'suffix_ci',
                    'npc_table', 'npc_suffix', 'npc_family', 'family', 'manual',
                    'bridge', 'bridge_suffix'}

# ---------- 收集 skins（key=完整stem）----------
skins = {}   # stem -> {key,label,base,image,spine_dir,live2d}
ships = {}   # base -> ship dict

def ship_of(base):
    if base in ships:
        return ships[base]
    e = ship_meta_entry(base)
    # 舰名：ship_meta 为权威（解密配置+en 交叉印证，如 beianpudun=北安普敦而非旧表错的"贝尔法斯特"），
    # SHIP_NAME_MAP 是含已知错误的手写猜测表，降为兜底。
    # 但仅当 meta 条目「已解析出阵营」(resolved) 时才信它的 cn——未解析条目(如 kelei→柯蕾/空阵营)
    # 的 cn 可能是皮肤名或错值，此时回落 SHIP_NAME_MAP(可畏)+Wiki。
    # ⚠️ 只认「基皮肤自身」的 cn 作舰名（变体皮肤 cn 是皮肤标题，不能当舰名）；{namecode}占位符视为无名(§6#8)。
    resolved = bool(e.get('faction'))
    name_meta = _clean_cn(SHIP_META[base].get('cn')) if (resolved and base in SHIP_META) else ''
    # 同 base 兄弟上的配置权威名：base 是**合成前缀**（`linghangyuan1`/`nabulesi` 这类不是任何
    # stem 的组键）、或组键自己那条没解析出阵营时，兄弟里可能恰恰带着干净的真名。
    # 要求该条目的 source 属于「从表里查到」的档，否则 cn 可能只是未被解析的拼音回显。
    sib_name = ''
    if e.get('source') in AUTHORITATIVE_CN:
        s = _clean_cn(e.get('cn') or '')
        sib_name = '' if s == base else s
    # ⚠️ 2026-09-29 用户拍板：兜底顺序改成**配置优先**，含已知错名的手抄表 SHIP_NAME_MAP 退到最后
    # （旧顺序下 80 个组显示的是手抄表名而配置里另有真名，如 missr R小姐→好人理查德、
    #   aijiang 海酱→绊爱、strength 力量→仲裁者·司特莲库斯·VIII）。
    # 配置名要先过 `_clean_cn` 那道"像不像真名"的闸——挡掉 `？？？`/遮蔽块/纯 ASCII 之后，
    # 这些组**保留手抄表名**，因为换了就是把占位符摆到卡片上。
    cn = name_meta or sib_name or SHIP_NAME_MAP.get(base) or ''
    cn = NAME_FIX.get(cn, cn)   # 官方译名修正（兜底路径也生效）
    # ⚠️ 零回退不变式：**改名不得让阵营/舰种/稀有度变得比原来更空**。
    #    这三项是「配置优先，Wiki 按中文名兜底」，所以换一个名字会连带换掉 Wiki 那一跳的命中——
    #    实测 kelei 从手抄表的「可畏」换成配置的「柯蕾」后，皇家/航母/超稀有 全掉、
    #    category 从 ship 翻成 story。这类"名字更权威但字段塌了"的配置名一律不用。
    hand = NAME_FIX.get(SHIP_NAME_MAP.get(base) or '', SHIP_NAME_MAP.get(base) or '')
    if cn and hand and cn != hand and _emptier(_derived(cn, e), _derived(hand, e)):
        cn = hand
    meta = meta_by_cn.get(cn, {}) if cn else {}
    npc = bool(re.match(r'(npc|linghangyuan|lingyangzhe)', base))
    # 阵营/舰种/稀有度：ship_meta 主，Wiki meta_by_cn 兜底（Wiki 覆盖仅 445，且须舰名先正确才可信）
    faction = e.get('faction') or meta.get('faction', '')
    stype = e.get('type') or meta.get('ship_type', '') or ('NPC' if npc else '')
    rarity = e.get('rarity') or meta.get('rarity', '')
    category = e.get('category') or ('story' if (npc or not cn) else 'ship')
    ships[base] = {
        'id': base, 'name': cn or base, 'hasCn': bool(cn), 'npc': npc,
        'type': stype, 'rarity': rarity, 'faction': faction, 'category': category,
        'skins': [], 'spineSkins': [], 'live2dSkins': [],
    }
    # ═══ 2026-12-08 补：船级附属字段（原脚本遗漏，闸门判为回退）═══
    # ## 缺什么
    # `voiceActor` / `nationality_code` / `rarity_code` / `type_code` 此前**从不写入**，
    # 但它们一直在索引里（由当时另一个脚本临时补过），
    # ⇒ 重跑索引器就会「字段消失」，`gallery_index_diff_check.py` 判红。
    # ## 数据源确实有
    # `Output/ship_meta.json` 的条目带 `voice_actor_name` / `nationality_code` /
    # `rarity_code` / `type_code`。⚠️ 它的键是**完整皮肤 stem**（`lingbo_10`），
    # 不是归一化 base（`lingbo`）⇒ 要用「同 base 的任一兄弟」去取，不能只查 base。
    _mf = None
    if base in SHIP_META:
        _mf = SHIP_META[base]
    else:
        for _k2 in SHIP_META:
            if normalize(_k2) == base:
                _mf = SHIP_META[_k2]
                break
    if _mf:
        _va = _mf.get('voice_actor_name')
        if _va:
            ships[base]['voiceActor'] = _va
        for _fld in ('nationality_code', 'rarity_code', 'type_code'):
            _v = _mf.get(_fld)
            if _v is not None:
                ships[base][_fld] = _v
    return ships[base]

def add_skin(stem, rel_image):
    if stem in JUNK:
        return
    base = normalize(stem)
    sh = ship_of(base)
    sk = skins.get(stem)
    if sk is None:
        sh_name = ships.get(base, {}).get('name', '') if base in ships else ''
        sk = {'key': stem, 'label': true_label(stem, base, sh_name), 'image': rel_image,
              'spine': False, 'live2d': ''}
        skins[stem] = sk
        sh['skins'].append(sk)
    elif rel_image and not sk['image']:
        sk['image'] = rel_image

# 立绘
# ═══ 🔴🔴🔴 2026-12-08 第三修：立绘**本身也是可看资源**，必须建条目 ═══
# ## 前两版都错了（用户第三次指出）
# 版本 1（原始）：`for p in glob(Paintings_v2/*.png): add_skin(stem, ...)`
#   ⇒ 无条件全收 4088 张 ⇒ 2412 船 / **18225 皮肤**。问题是把**所有** PNG 都当皮肤，
#     包括大量无 meta、无配音、无模型的碎图。
# 版本 2（我上一版）：立绘只为**已有 Live2D/Spine 的皮肤**补 image
#   ⇒ 477 皮肤，但**落掉 3623 个纯静态立绘皮肤**。
#   实测：盘上主立绘 4085，进索引 477，未进 3623，且这 3623 个**全部**是
#   「无 L2D 也无 Spine」⇒ 用户的判断是对的：
#   > 「一个皮肤肯定有静态立绘，但不一定有 spine 或者 live2d」
#   ⇒ 纯静态立绘皮肤必须进索引，否则「只有立绘的皮肤」永远看不到。
# ## 第三版口径（正确）
# **可看资源 = 静态立绘 ∪ Live2D ∪ Spine**，任一存在即建条目。
# 但仍要挡住「不是皮肤的东西」：
#   · `_faceN` 表情贴片（不是独立皮肤）
#   · `JUNK`（22 / 33 / unknown3 等测试残留）
#   · `_hei` 剧情剪影（按既有规则外迁到 silhouettes，不占主网格）
#   · 无 meta 且名字像占位符的碎图（交由既有 `reclassify()` 判档）
# ## 为什么不再担心「变成图片墙」
# 版本 1 的 18225 皮肤里绝大多数来自 **Live2D/Spine 目录下的散碎 stem 被立绘段反建**，
# 以及 `variants`/`silhouettes` 重复计数。真正的主立绘只有 4085，
# 其中 4085 - 3623 = 462 有模型，3623 纯静态 ⇒ 收全后约 **4085 皮肤**，
# 这才是「盘上真实存在的皮肤数」，不是图片墙。
_PAINT = {}
for _p in glob.glob(os.path.join(OUT, 'Paintings_v2', '*.png')):
    _stem = os.path.splitext(os.path.basename(_p))[0]
    if re.search(r'_face\d+$', _stem):      # 表情贴片不是独立皮肤
        continue
    _PAINT[_stem] = 'Paintings_v2/' + os.path.basename(_p)

# ═══ 2026-12-08 审核发现：这里原来是 `_tpl_paint` / `_tpl_paint_lo` 两个集合，
#     注释声称「npc 判重必须按模板查」，但**两行都从未被引用**（死代码），
#     npc 判重实际只查 `skins` 与 `_PAINT`。
# ⇒ 已删除。判断依据改为「盘上真有对应资源」更保守也更正确：
#   模板里有正式行但盘上没文件的（如某些 META 角色），删除 npc 副本就是真丢图。

# Spine（目录名即某 skin 的 stem；内含 1..N 个部件 .skel 需合成）
def layer_order(name):
    # B(身体)<M(脸)<T(头发/装饰) 参考原 viewer 图层序，bg 最底
    if '_bg' in name or name.endswith('bg'): return 0
    if name.endswith('B') or 'B_' in name: return 1
    if name.endswith('M') or 'M_' in name: return 2
    if name.endswith('T') or 'T_' in name: return 3
    return 2
SPINE_NO_PARTS = []      # 有 .skel 却没有 parts.json 的目录 —— 攒起来末尾非零退出
SPINE_ORDER_FALLBACK = []  # parts.json 里没有权威绘制序（老文件）→ 只能按层名启发式排的目录
for d in glob.glob(os.path.join(OUT, 'Spine_v2', '*')):
    if not os.path.isdir(d): continue
    stem = os.path.basename(d)
    if not glob.glob(os.path.join(d, '*.skel')):
        continue          # 空壳目录（如 fulangxisike_2 只有一个散 PNG），本来就没有可合成的层
    # 分层只认 prefab 权威清单，**不再按目录 glob 猜**：同目录里除了真分层还躺着
    # `_hx`（和谐版）等变体的 skel，它们不是层、是另一张画 —— 实测 30 个目录被多画、
    # 15 对本体/_hx 的 CG 因此逐像素完全相同（docs/TROUBLESHOOTING.md §58）。
    pj = os.path.join(d, 'parts.json')
    if not os.path.isfile(pj):
        # 刻意不回落到 glob：回落等于把这个 bug 换个地方留着，只是没人再看得见。
        # 由 `extract_spine_v2.py --parts-only` 补齐后再来。
        SPINE_NO_PARTS.append(stem)
        continue
    layers = json.load(open(pj, encoding='utf-8'))['layers']
    act = [l for l in layers if l.get('active') is not False]
    # 绘制序**优先照 prefab 的真实层级序**（parts.json 的 `order`，DFS 先序 = 先画的在下面）。
    # 为什么不再只信 `layer_order`：它按层名后缀分桶，而 `tianjinfeng_2` 的房间层叫 `2B2`
    # （结尾是数字不是 `B`）⇒ 与本体同桶、桶内按 parts.json 的任意顺序排 ⇒ 本体先画、
    # 被不透明房间整块盖住（用户报"空中那份天津风没显示"，2026-10-05）。
    # 老 parts.json 没有 order 字段时仍回落到启发式，但**必须点名**，不许静默。
    if act and all(isinstance(l.get('order'), int) for l in act):
        parts = [l['layer'] for l in sorted(act, key=lambda l: l['order'])]
    else:
        SPINE_ORDER_FALLBACK.append(stem)
        parts = sorted((l['layer'] for l in act), key=layer_order)
    base = normalize(stem)
    sk = skins.get(stem)
    if sk is None:
        add_skin(stem, '')
        sk = skins[stem]
    sk['spine'] = {'folder': stem, 'parts': parts}
    ship_of(base)['spineSkins'].append(stem)
if SPINE_NO_PARTS:
    print(f"! {len(SPINE_NO_PARTS)} 个 Spine 目录有 .skel 但没有 parts.json —— "
          f"分层的权威清单缺失，拒绝猜。先跑 "
          f"`py -3 scripts/extract_spine_v2.py --parts-only --bak Output/_OLD_bak/spine_parts_<日期>/ <目录...>`"
          f"（写正式区必须带 --bak：这批是纯新增时备份会是 0 份，但覆写范围必须当场声明）。"
          f"\n  清单: {SPINE_NO_PARTS[:20]}")
    sys.exit(1)
if SPINE_ORDER_FALLBACK:
    print(f"! {len(SPINE_ORDER_FALLBACK)} 个 Spine 目录的 parts.json 没有 order 字段（老文件）—— "
          f"绘制序只能按层名后缀启发式排，重跑 "
          f"`py -3 scripts/extract_spine_v2.py --parts-only --bak Output/_OLD_bak/spine_parts_<日期>/ <目录...>` 补齐"
          f"（这些是**覆写**，前身字节会落到 --bak 里）。"
          f"\n  清单: {SPINE_ORDER_FALLBACK[:20]}")

# Spine setup-pose 全屏 CG（cg_export.html 导出到 CG_v2/，目录名=皮肤 stem）
# ⚠️ 只接受**已有同名立绘**的 stem。取证时写进 CG_v2 的中间图（`tianjinfeng_2_CHK.png`、
#    `_DARKFIX`、`_ALL_anim`、`_L_tianjinfeng_2`、`*_CMP_*` 这些）不是皮肤，
#    过去会被 `add_skin` 就地造出一张假船卡（实测 11 张）。跳过必须**点名打印**，不许静默。
cg_orphans = []
for p in glob.glob(os.path.join(OUT, 'CG_v2', '*.png')):
    stem = os.path.splitext(os.path.basename(p))[0]
    sk = skins.get(stem)
    if sk is None:
        cg_orphans.append(os.path.basename(p))
        continue
    sk['cg'] = 'CG_v2/' + os.path.basename(p)
if cg_orphans:
    print('[i] CG_v2 里 %d 张图没有同名立绘，按中间产物跳过、不进索引：%s'
          % (len(cg_orphans), ', '.join(sorted(cg_orphans))))

# Live2D
for d in glob.glob(os.path.join(OUT, 'Live2D', '*')):
    if not os.path.isdir(d): continue
    if not glob.glob(os.path.join(d, '*.model3.json')): continue
    stem = os.path.basename(d)
    if is_hx_skin(stem): continue          # 和谐资源不入画廊（l2dhx 白名单）
    base = normalize(stem)
    sk = skins.get(stem)
    if sk is None:
        add_skin(stem, '')
        sk = skins[stem]
    sk['live2d'] = 'Live2D/' + stem
    sk['live2dBase'] = stem
    ship_of(base)['live2dSkins'].append(stem)

# ═══ 立绘挂载（2026-12-08 第三修）═══
# ## 前两版
# 版本 2（我上一版）只给**已有 Live2D/Spine 的 skin** 补 image ⇒ 落掉 3623 个纯静态立绘皮肤。
# ## 现口径（用户第三次指出后）
# 「一个皮肤肯定有静态立绘，但不一定有 spine 或者 live2d」
# ⇒ 立绘**自身即可建条目**。仍排除：
#   · `_faceN`（贴片，不是皮肤，上面已过滤）
#   · `JUNK`（22/33/unknown3 测试残留）
#   · `_hei` 剪影（由既有剪影外迁逻辑处理，不占主网格）
# ## 为什么不再产生 18225 皮肤
# 版本 1 的 18225 里，绝大多数是「Live2D/Spine 段先建了 skin、立绘段又给同 stem 建了一次」
# 之外的**碎片**：`variants`/`silhouettes` 被重复计数，以及 `_hei`/`_alter` 各成一卡。
# 现在 `variants`/`silhouettes` 有独立通道，主立绘只有 4085 ⇒ 收全后约 4085 皮肤，
# 这才是「盘上真实皮肤数」。
for _stem2, _img2 in sorted(_PAINT.items()):
    if _stem2 in JUNK:                      # 测试残留
        continue
    # ═══ 🔴🔴🔴 2026-12-08 第四修：npc* 前缀的立绘**不得建角色卡** ═══
    # ## 用户指出的实例
    # > 「画廊中 npcfeiteliekaer 是只有一个静态立绘皮肤的角色，
    # >   实际上是腓特烈·卡尔的子集，应该去除」
    # ## 实测证据（58 个 npc 角色 / 60 个 skin）
    # 去掉 `npc` 前缀后与本体重合的：
    #   51 个（npcadaerbote_3_n → adaerbote_3_n、npcfeiteliekaer_3 →
    #   feiteliekaer_3、npcbisimai_4_n → bisimai_4_n ……）
    # 只有 9 个是独立的（全是 `_alter` 变体，本体确实没有）：
    #   npcandelieyaduoliya_alter / npcgelunweier_alter / npcguangrong_alter
    #   npcheianjie_alter / npckenisibao_alter / npclieren_alter /
    #   npclingmin_alter / npcsalatuojia_alter / npcyibei_alter
    # ## 本文件既有的规则（L288-290，2026-10-04 用户定）
    # ```python
    # # ⚠️ `npc` 前缀的一律不处理（用户：「有 npc 前缀的可以不用管」）
    # if not stem.lower().startswith('npc'):
    # ```
    # 那条规则只挡在 **meta 展开**路径上；立绘段（本轮第三修加的「纯静态立绘也建条目」）
    # 绕过了它 ⇒ 58 个 npc 角色被当成独立角色卡塞进画廊。
    # ## 例外处理
    # `npc*_alter` 且**本体没有对应 skin** 的，属于真独立资源，保留（9 个）。
    _lower2 = _stem2.lower()
    if _lower2.startswith('npc'):
        _stripped = re.sub(r'^npc', '', _stem2, flags=re.I)
        # 去前缀后**盘上真有**（skin / 主立绘）⇒ 纯重复，丢弃
        # ⚠️ 模板不算「真有」：`npcgelunweier_alter` 去前缀得 `gelunweier_alter`，
        #    模板里有正式行 9701070，但**盘上没有这个立绘/模型**
        #    ⇒ 删了这 9 个就真丢了（它们是 META 角色的唯一可用资源）。
        #    实测 9 个：npcgelunweier_alter_n / npcguangrong_alter_n /
        #    npcheianjie_alter_n / npckenisibao_alter / npclieren_alter_n /
        #    npclingmin_alter / npcsalatuojia_alter / npcyibei_alter /
        #    npcandelieyaduoliya_alter_n
        _cands = {_stripped, re.sub(r'_n$', '', _stripped)}
        if any((_c in skins or _c in _PAINT) for _c in _cands):
            continue
        # 其余 npc（去前缀后盘上无对应）**保留**：它们是唯一的资源副本
        add_skin(_stem2, _img2)
        continue
    if _stem2 in skins:
        if not skins[_stem2].get('image'):
            skins[_stem2]['image'] = _img2
        continue
    # 纯静态立绘：立绘自身就是可看资源 ⇒ 建条目
    add_skin(_stem2, _img2)

# 皮肤级语音计数：skin_voice.json 的键就是画廊 bundleID，逐皮肤挂条数与「可点击出声」标记
VOICE_ORPHAN = 0
for stem, e in SKIN_VOICE.items():
    sk = skins.get(stem)
    if sk is None:
        VOICE_ORPHAN += 1          # 测试残留(22/33/unknown3)等 JUNK 皮肤不进索引
        continue
    files = {l.get('f') for l in (e.get('lines') or []) if l.get('f')}
    sk['voiceCount'] = len(files)
    sk['voiceTap'] = bool(e.get('tap'))

# ---------- 变体包语音（主包本地缺失时盘上仅剩的 -gift / -battle 导出）----------
# 包号来自游戏自己的皮肤表（painting → 皮肤行 id // 10），不再走社区 CV_MAP 那条归并链。
# 一个 painting 若同时属于两个发声实体（如 lafei 既是舰船 10117 也是剧情角色 90024），
# 就把这一档**整体放弃**——按 §47 的教训，派错声比留空更糟。
SKIN_ROWS = {}
for _r in skin_table.load().values():
    if isinstance(_r, dict):
        _p = str(_r.get('painting') or '').strip().lower()
        if _p:
            SKIN_ROWS.setdefault(_p, set()).add(int(_r.get('id') or 0) // 10)
VARIANT_PACK = {}
for _f in glob.glob(os.path.join(OUT, 'Audio', 'CV', 'cv-*.wav')):
    _m = re.match(r'cv-(\d+)-(\w+)\.wav$', os.path.basename(_f))
    if _m:
        VARIANT_PACK.setdefault(int(_m.group(1)), []).append('Audio/CV/' + _m.group(0))
VAR_TAIL = re.compile(r'(_hx|_n|_rw|_bj|_jz|_alter|_heihei|_hei)+$')
VOICE_EXTRA = 0
for stem, sk in skins.items():
    if sk.get('voiceCount'):
        continue
    cands = {stem.lower(), VAR_TAIL.sub('', stem.lower())}
    packs = set()
    for c in cands:
        packs |= SKIN_ROWS.get(c, set())
    hits = sorted({f for p in packs for f in VARIANT_PACK.get(p, [])})
    # 「歧义」的判据是**命中的包号**而不是候选包号：lafei 同名有舰船(10117)与剧情角色(90024)两行，
    # 但盘上只有 cv-10117-gift.wav ⇒ 唯一命中，归属没有二义；两个号都有变体包时才放弃。
    if len({p for p in packs if p in VARIANT_PACK}) == 1:
        sk['voiceExtra'] = hits
        VOICE_EXTRA += 1

# ---------- 「只有台词、没有音频」的那批皮肤 ----------
# 判据与 build_skin_words.py 的第二趟同源：语音表里没这条皮肤、词表 m 里有 ⇒ 台词能显示、不能播。
# voiceCount 语义不变（仍= 可播音频条数），只加一个新字段，前端据此放行语音标签。
_W_M = SKIN_WORDS.get('m') or {}
_W_W = SKIN_WORDS.get('w') or {}
VOICE_TEXT_ONLY = 0
for stem, sk in skins.items():
    if sk.get('voiceCount'):
        continue
    sid = _W_M.get(stem)
    n = len(_W_W.get(sid) or {}) if sid else 0
    if n:
        sk['voiceText'] = n
        VOICE_TEXT_ONLY += 1


def ship_voice_text(sh):
    """船级「台词条数（无可播音频的那些皮肤）」——语音标签能不能放行要看这个 + voiceCount。"""
    return sum(sk.get('voiceText') or 0 for sk in sh['skins'] if not sk.get('voiceCount'))


def ship_voice_count(sh):
    """船级「语音 N 条」= 该船全部皮肤去重后的音频文件数（同一包同一条台词只算一次）。"""
    files = set()
    for sk in sh['skins']:
        e = SKIN_VOICE.get(sk['key'])
        if e:
            files |= {l.get('f') for l in (e.get('lines') or []) if l.get('f')}
        files |= set(sk.get('voiceExtra') or [])
    return len(files)

# ---------- 舰船/剧情角色 分层重分类（收集完成后，按皮肤标记+阵营+维基+塞壬覆盖综合判定）----------
# 单一字段不可靠：塞壬 unknown* 带 900000+ 假 stats（误判 ship）；联动可玩船(hdn/DOA/海王星/NieR)缺 stats（误判 story）。
SIREN_PREFIX = re.compile(r'^(unknown|sairen|error|npc|linghangyuan|lingyangzhe|tansuozhe|aijiang|tbniang|congmang|missd|missr|magician)')
COLLAB_SKIN = re.compile(r'(_doa|_tolove|_idol|_idolns)')   # 联动/偶像皮肤只出现在可玩船上 → 判舰船
# 用户确认的可玩船(Bon Homme Richard，仅 _alter 皮肤) + story_review.md 勾选的 31 条自机（2026-09-20）
EXTRA_SHIP = {'haorenlichade',
    'lafeiii','i404','tansuozhe','2b','a2','suweiaitongmengnew','linghangyuan3','lingyangzhe3',
    'i13','i168','i19','i25','i26','i56','i58','hdn101','hdn102','lanliii','congmang',
    'aijiang','aijiangbb','aijiangcl','aijiangcv','aijiangdd',
    'vtuber_aqua_wjz','vtuber_ayame_wjz','vtuber_fubuki_wjz','vtuber_matsuri_wjz',
    'vtuber_mio_wjz','vtuber_shion_wjz','vtuber_sora_wjz'}
WIKI_NAMES = set(meta_by_cn.keys())

# 「其他」档判据的唯一正本在 `scripts/gallery_buckets.py`（索引器与闸门共用一份，见那份的 §85 说明）
# 用户 2026-10-05 定档：类别只留 舰船 / 剧情角色 / 其他；`_alter`（META）不在此档，
# 例外只有 `npc*_alter` 与 `left/mid/right*_alter`。
from gallery_buckets import is_other     # noqa: E402


def reclassify():
    for s in ships.values():
        k = s['id']; name = s['name']
        if is_other(k):                                        # 组件立绘 / 剪影 / 剧情分身
            s['category'] = 'other'; s['faction'] = ''; s['type'] = ''; s['rarity'] = ''
        elif k in EXTRA_SHIP:                                  # 用户勾选确认的自机：舰船 + 保留 ship_meta 属性
            s['category'] = 'ship'
        elif ('？' in name) or SIREN_PREFIX.match(k):           # 塞壬/BOSS/NPC：剧情角色 + 清空战斗属性
            s['category'] = 'story'; s['faction'] = ''; s['type'] = ''; s['rarity'] = ''
        elif s['faction'] or name in WIKI_NAMES or any(COLLAB_SKIN.search(sk['key']) for sk in s['skins']):
            s['category'] = 'ship'
        else:
            s['category'] = 'story'
reclassify()

# 每船 skins 排序（默认在前 → 数字皮肤号按整数升序 → 改造 → 誓约 → 其余；同款皮肤紧挨 原版 → _n → _hx → _n_hx → 其他变体）
def _skin_nat(txt):
    return tuple((0, int(p)) if p.isdigit() else (1, p) for p in re.split(r'(\d+)', txt))


def skin_sort_key(ship_id, s):
    key = s['key'].lower()
    sid = ship_id.lower()
    toks = key.split('_')
    peeled = []
    while len(toks) > 1 and toks[-1] in ('n', 'hx', 'asmr', 'ex', 'wjz'):
        if '_'.join(toks) == sid:
            break
        peeled.append(toks.pop())
    peeled_set = set(peeled)
    has_hx = 'hx' in peeled_set
    has_n = 'n' in peeled_set
    extras = [t for t in peeled if t not in ('n', 'hx')]
    var_rank = (1 if extras else 0, 1 if has_hx else 0, 1 if has_n else 0, '_'.join(extras))
    core = '_'.join(toks)
    if core == sid:
        core_rank = (0, 0, ())
    elif core.startswith(sid + '_'):
        tail = core[len(sid) + 1:]
        m = re.fullmatch(r'(\d+)(?:_(.*))?', tail)
        if tail in ('doa', 'tolove', 'ger'):
            core_rank = (0, 1, _skin_nat(tail))
        elif m:
            core_rank = (1, int(m.group(1)), _skin_nat(m.group(2) or ''))
        elif tail == 'g':
            core_rank = (2, 0, ())
        elif tail == 'h':
            core_rank = (3, 0, ())
        else:
            core_rank = (4, 0, _skin_nat(tail))
    else:
        core_rank = (4, 0, _skin_nat(core))
    return (core_rank, var_rank, key)


for sh in ships.values():
    sh['skins'].sort(key=lambda sk, sid=sh['id']: skin_sort_key(sid, sk))
    sh['voiceCount'] = ship_voice_count(sh)
    vt = ship_voice_text(sh)
    if vt:
        sh['voiceText'] = vt          # 只在有值时写，避免给 964 组船凭空加一个 0

ship_list = sorted(ships.values(),
                   key=lambda s: (s['npc'], not s['hasCn'], s['faction'], s['type'], s['name']))

# ---------- 剧情剪影外迁（§88：`_hei` 是剧情里的黑脸剪影，不是皮肤、也没有配音）----------
# 它们不进各船的「皮肤/变体」列表、也不进主网格，只从顶部第 4 档「剧情剪影」进（用户 2026-10-03 拍板）。
# ⚠️ 判据复用语音层那一份后缀定义（`extract_cv_voice.HEI_SUF`），**不许在这里再写一遍正则**——
#    同一套语义在两个脚本各写一份，就是 §85 那批错派的成因。
silhouettes = []
skin_owner = {sk['key']: sh['id'] for sh in ship_list for sk in sh['skins']}   # 剥完 _hei 后那张皮肤属于哪艘船
for sh in ship_list:
    keep = []
    for sk in sh['skins']:
        if not E.HEI_SUF.search(sk['key'].lower()):
            keep.append(sk)
            continue
        src_skin = E.HEI_SUF.sub('', sk['key'])        # aerjiliya_hei→aerjiliya、congmang_2_hei→congmang_2
        owner = skin_owner.get(src_skin)               # congmang_2 不是船，它是 congmang 的皮肤2
        silhouettes.append({
            'key': sk['key'], 'label': sk['label'], 'image': sk['image'],
            'ship': owner or sh['id'], 'srcSkin': src_skin if owner else '',
            'shipName': (ships.get(owner) or sh)['name']})
    sh['skins'] = keep
# 只剩剪影的船（1 艘）从主网格摘掉——它的全部"皮肤"都是剪影，留着就是一张假卡
ship_list = [sh for sh in ship_list if sh['skins']]

# （2026-10-04 那轮的「三族 45 条外迁进剪影档」已撤销 —— 见文件末尾的秘书舰 NPC 分卡块：
#  它们是彩色皮肤、各有配音包，不是剪影。用户 2026-10-05 改判为三档制。）

# 来源船必须真能在主网格点开，否则前端那条链接是死的（`shipCn` 就是这个意思）
alive = {sh['id'] for sh in ship_list}
for s in silhouettes:
    s['shipCn'] = s['ship'] in alive
silhouettes.sort(key=lambda x: (x['ship'], x['key']))

# ---------- 形态族外迁（`_alter`/`_memory`/`_dark`）----------
# 判据是**归属**而不是"有没有这个后缀"：`E.form_root(key)` 剥掉画法层之后若仍带形态后缀，
# 再看它等不等于这张卡的 id —— 等于就是这张卡自己的条目（META 卡的无背景版 `X_alter_n`，不动），
# 不等于才是挂错了宿主（本体卡下的 `hermit_alter`，搬走）。全库 147 条里 45 条属后者。
# `_hx` 按用户要求留在皮肤页做"和谐前后"对比，只有形态族自带的 `_hx` 才跟着本尊走。
FAMILY_CN = {'alter': '改造', 'memory': '记忆', 'dark': '暗黑'}
variants = []
for sh in ship_list:
    keep = []
    for sk in sh['skins']:
        root = E.form_root(sk['key'])
        fm = E.FORM_SUF.search(root)
        if not fm or root == sh['id'].lower():
            keep.append(sk)
            continue
        name = _clean_cn((SHIP_META.get(root) or {}).get('cn')) or root
        v = {'key': sk['key'], 'label': sk['label'], 'image': sk['image'],
             'root': root, 'family': fm.group(1), 'familyCn': FAMILY_CN[fm.group(1)],
             'name': name, 'host': sh['id'], 'hostName': sh['name']}
        for f in ('voiceCount', 'voiceText'):
            if sk.get(f):
                v[f] = sk[f]
        variants.append(v)
    sh['skins'] = keep
ship_list = [sh for sh in ship_list if sh['skins']]
alive = {sh['id'] for sh in ship_list}
for v in variants:
    v['hostOk'] = v['host'] in alive          # 宿主卡点不开的话，前端那条链接就是死的
variants.sort(key=lambda x: (x['family'], x['root'], x['key']))

# ---------- 秘书舰 NPC 三族：做成 3 张实体卡（2026-10-05 用户定三档制，它们属「剧情角色」）----------
# 2026-10-04 那轮把这三族 45 条整体搬进 `silhouettes`（当时只为了解决"显示成皮肤1/皮肤2"），
# 代价是它们**不再是卡**、还顶着「剧情剪影」的名——而它们是彩色皮肤、各有配音包。
# 权威源 `inputs/gamecfg/npc_painting_name.json`（由 secretary_special_ship 发布）每行带
# `character_id` + `cn` + `group` + `row_id`：character_id 就是"哪个角色"（1000 领航员-TB /
# 2000 领洋者-娜比娅 / 3000 探索者-艾普洛），group 是"哪套皮肤"，row_id 最小的那行是游戏自己的
# 默认形态（1000 → `tbniang`），拿它当卡 id。
NPC_TAB = json.load(open(os.path.join(ROOT, 'inputs', 'gamecfg', 'npc_painting_name.json'),
                         encoding='utf-8')) if os.path.exists(
    os.path.join(ROOT, 'inputs', 'gamecfg', 'npc_painting_name.json')) else {}
EXPLORER_BASE = re.compile(r'^(?:npc)?(?:tansuozhe|lingyangzhe|linghangyuan)\d*(?:_\d+)*(?:_n)?$')
by_char = collections.defaultdict(list)
for _k, _r in NPC_TAB.items():
    by_char[_r['character_id']].append((_r['row_id'], _k, _r))
sec_cards = {}          # character_id -> 船卡
for _cid, rows in by_char.items():
    rows.sort()
    base = rows[0][1]
    sec_cards[_cid] = {'id': base, 'name': rows[0][2]['cn'], 'hasCn': True, 'npc': True,
                       'type': '', 'rarity': '', 'faction': '', 'category': 'story',
                       'voiceCount': 0, 'skins': [], 'spineSkins': [], 'live2dSkins': [],
                       'charId': _cid}
_key2char = {}
for _cid, rows in by_char.items():
    for _rid, _k, _r in rows:
        _key2char[_k.lower()] = _cid
# 画法变体（`linghangyuan3_2_n` / `..._hx`）在权威表里没有自己的行，剥掉画法后缀再认角色，
# 否则它们会被当成"认不出"退回剪影档（实测 4 条）。
_SUF_RE = re.compile(r'(_n|_hx)+$')
for _k, _cid in list(_key2char.items()):
    _b = _SUF_RE.sub('', _k)
    if _b != _k:
        _key2char.setdefault(_b + '_n', _cid)
        _key2char.setdefault(_b + '_hx', _cid)

explorer_moved = 0
sec_orphans = []
for sh in ship_list:
    keep = []
    for sk in sh['skins']:
        kk = sk['key'].lower()
        cid = _key2char.get(kk)
        if cid is None and not EXPLORER_BASE.match(kk):
            keep.append(sk)
            continue
        if cid is None:                       # 表里没这一行：族内认不出角色，退回剪影档
            sec_orphans.append(sk['key'])
            silhouettes.append({'key': sk['key'], 'label': sk['label'], 'image': sk['image'],
                                'ship': sh['id'], 'srcSkin': '', 'shipName': sh['name']})
            continue
        card = sec_cards[cid]
        # 默认形态那一行**也是它自己的皮肤**（与普通船一致：卡 id == 默认皮肤 key）。
        # 曾经把它跳过 ⇒ `tbniang` 这张立绘从索引里整个消失（闸门报「皮肤掉出索引」），
        # 而且卡片的缩略图会掉到 `linghangyuan1_1` 上。
        card['skins'].append(sk)
        explorer_moved += 1
    sh['skins'] = keep
ship_list = [sh for sh in ship_list if sh['skins']]
for card in sec_cards.values():
    card['skins'].sort(key=lambda s, sid=card['id']: (NPC_TAB.get(s['key'], {}).get('group', 0), skin_sort_key(sid, s)))
    # 船级语音数必须在**并完皮肤之后**重算：建卡那一刻 skins 还是空的，
    # 沿用创建时的 0 会让这三张卡在页面上继续显示"无语音"（实测 with_voice 一次都没动）。
    card['voiceCount'] = ship_voice_count(card)
    ships[card['id']] = card
    ship_list.append(card)
print('[i] 秘书舰 NPC：%d 条皮肤已并回 %d 张角色卡（%s），%d 条认不出角色退回剪影档 %s'
      % (explorer_moved, len(sec_cards),
         ' / '.join('%s×%d皮肤' % (c['name'], len(c['skins'])) for c in
                    sorted(sec_cards.values(), key=lambda x: x['charId'])),
         len(sec_orphans), ('：' + ', '.join(sorted(sec_orphans))) if sec_orphans else ''))

# ---------- 三档制的 category 落位（前端只认 ship / story / other 三个值）----------
# `silhouettes` 里现在只剩两类：真 `_hei` 剧情剪影、以及族内认不出角色的条目 ⇒ 都进「其他」。
# `variants` 是挂在别人卡下的 `_alter`/`_memory`/`_dark` 立绘 ⇒ 按**它自己那个 root** 判档：
# 组件立绘/剧情分身 → 其他，表里能查到自机舰级信息的 → 舰船，其余 → 剧情角色。
for s in silhouettes:
    s['category'] = 'other'
for v in variants:
    v['category'] = ('other' if is_other(v['root']) else
                     'ship' if (SHIP_META.get(v['root']) or {}).get('category') == 'ship'
                     else 'story')
alive = {sh['id'] for sh in ship_list}      # 秘书舰那 3 张卡是刚补进来的，宿主可达性要重算
for v in variants:
    v['hostOk'] = v['host'] in alive

cnt = {
    'ships': len(ship_list), 'with_cn': sum(1 for s in ship_list if s['hasCn']),
    'silhouettes': len(silhouettes),
    'variants': len(variants),
    'skins': sum(len(s['skins']) for s in ship_list),
    'spine': len(skins and [k for k,v in skins.items() if v['spine']]),
    'live2d': sum(1 for v in skins.values() if v['live2d']),
    'with_voice': sum(1 for s in ship_list if s['voiceCount']),
    'voice_skins': sum(1 for v in skins.values() if v.get('voiceCount')),
    'voice_text_skins': VOICE_TEXT_ONLY,        # 只有台词、没有可播音频的皮肤（§6 第 16 条）
    'npc': sum(1 for s in ship_list if s['npc']),
    'with_faction': sum(1 for s in ship_list if s['faction']),
    'ship': sum(1 for s in ship_list if s['category'] == 'ship'),
    'story': sum(1 for s in ship_list if s['category'] == 'story'),
    'other': sum(1 for s in ship_list if s['category'] == 'other')
               + len(silhouettes)
               + sum(1 for v in variants if v['category'] == 'other'),
}
# ═══ 表情差分（`faces`）—— 2026-12-08 补进索引器本身 ═══
# ## 为什么在这里而不是另写一个脚本
# `compose_paintings_v2.py --faces all` 早已产出 `<key>_faceN.png`（贴片）与
# `face_slots.json`（贴片在主图上的百分比位置）。缺的只是「把可用贴片列表挂进索引」
# 这一步 —— 它属于「建索引」的职责，不该由外部脚本事后回填
# （用户 2026-12-08 指出：项目本来就有接入脚本，该修它而不是另造）。
# ## 判据
# · 只挂**盘上真实存在**的 `<key>_faceN.png`（枚举实际文件，不假设编号从 1 连续：
#   实测 `feiteliekaer_4` 是 [1..6]、`aerbeituo` 是 [0..7]）
# · `face_slots.json` 里有 slot_pct 才算可用（没有位置数据就没法摆，挂了也白搭）
_FACE_RE = re.compile(r'^(.+?)_face(\d+)\.png$')


_FACES = {}


def _meta_of_base(base, meta):
    """按归一化 base 取 ship_meta 条目。

    ⚠️ `ship_meta.json` 的键是**完整皮肤 stem**（`lingbo_10`），不是归一化 base
    （`lingbo`）⇒ 允许「同 base 的兄弟」命中。
    剥后缀用与 `normalize()` 同一套：先变体后缀、再皮肤序号。
    """
    if not meta:
        return {}
    if base in meta:
        return meta[base]
    b = str(base).lower()
    for k in meta:
        kk = re.sub(r'_(hx|n|rw|bj|jz|alter|heihei|hei)+$', '', k.lower())
        kk = re.sub(r'_\d+$', '', kk)
        if kk == b:
            return meta[k]
    return {}
for _p in glob.glob(os.path.join(OUT, 'Paintings_v2', '*.png')):
    _m = _FACE_RE.match(os.path.basename(_p))
    if _m:
        _FACES.setdefault(_m.group(1), []).append(int(_m.group(2)))
for _k in _FACES:
    _FACES[_k].sort()

_SLOTS = {}
_slot_p = os.path.join(OUT, 'Paintings_v2', 'face_slots.json')
if os.path.isfile(_slot_p):
    try:
        _SLOTS = json.load(open(_slot_p, encoding='utf-8'))
    except Exception as _e:
        print(f'[!] face_slots.json 读不出（{_e}）⇒ 本索引不挂 faces')

# ═══ 🔴 2026-12-08 撤回：尺寸/alpha 判据都是**错的**，不要再用 ═══
# ## 曾经想修什么
# 用户报「脸贴图位置未完全贴合，有的根本没覆盖正确位置」。
# 我先用「槽位尺寸占比 > 55%」和「alpha 覆盖率」判「哪些是整张立绘」——
# **两个判据都错了**，实测证据（`scripts/diag/verify_face_ncc_slot.py`，全量 2215 个）：
# ```
# 贴片 vs 主图槽位区域 NCC：中位 0.936、p10 0.806
#   NCC < 0.5 的只有 1 个（zaoshen_2 = 0.449）
#   NCC < 0.3 的 0 个
# 之前被「尺寸判据」判成异常的 13 个，NCC 全部 0.836~1.000 ⇒ **全部贴合良好**
#                                    （dewenjun_2/miaofeng_2/longxiang_3 都是 0.99+）
# alpha 覆盖率：2093/2215（94%）的贴片 alpha 都是 100%
#   ⇒ 贴片是**矩形裁切的脸部区域**，不是带透明轮廓的脸形 ⇒ alpha 无区分力
# 槽位尺寸 vs 贴片原始尺寸：2215/2215 宽高比差 0.0
# ```
# ## 结论
# `face_slots.json` 的 `slot_pct` **数据正确**，贴片位置**没有错位**。
# 「有的没覆盖正确位置」若仍存在，根因不在槽位数据，需另找（页面渲染 / CG 模式 / 贴片内容）。
# ## 保留的判据（如果将来真要找「贴片与槽位不符」的皮肤）
# 用 **NCC < 0.5** 而不是尺寸 —— 它是「贴合与否」的直接判据。
# 目前全库只有 `zaoshen_2`（0.449）一个，改一个不值当，且需先确认是否真错。

_FACE_SLOT_NCC_MIN = 0.5   # 仅作记录：NCC 低于此值算「贴片与槽位不符」

# ═══ 🔴 2026-12-08：贴片亚像素偏移表（scripts/build_face_slot_subpixel.py 产出）═══
# 结构：[{key, dx, dy, ncc, w, h}, ...]  dx/dy 单位=原图像素
# 只挂「NCC>0.85 且 偏移>2px」的（见下方挂载点注释）。
_FACE_OFFSETS = {}
_fo_p = os.path.join(OUT, 'Paintings_v2', 'face_slot_subpixel.json')
if os.path.isfile(_fo_p):
    try:
        _fo_rows = json.load(open(_fo_p, encoding='utf-8'))
        for _r in (_fo_rows if isinstance(_fo_rows, list) else []):
            if isinstance(_r, dict) and _r.get('key'):
                _FACE_OFFSETS[str(_r['key'])] = _r
        _n_big = sum(1 for _r in _FACE_OFFSETS.values()
                     if _r.get('ncc', 0) > 0.85
                     and ((_r.get('dx', 0) ** 2 + _r.get('dy', 0) ** 2) ** 0.5) > 0.5)
        print(f'[i] 贴片亚像素偏移：{len(_FACE_OFFSETS)} 条，其中可补偿（NCC>0.85 且 >0.5px）的 {_n_big} 条')
    except Exception as _e:
        print(f'[!] face_slot_subpixel.json 读不出（{_e}）⇒ 不做亚像素补偿')
else:
    print('[i] face_slot_subpixel.json 不存在 ⇒ 不做亚像素补偿'
          '（可选：py -3 scripts/build_face_slot_subpixel.py）')

# ═══ 2026-12-08：表情差分的中文名（`scripts/build_face_names.py` 产出）═══
# 数据链：`ship_skin_expression.json`（编号←场景key）+ `character_voice.json`（场景key←中文名）
# ⇒ `face_names.json`（painting → {编号: 中文名}）
# ⚠️ 这个文件是可选的：缺了就只显示「表情N」（退回旧行为），不判错。
_FACE_NAMES = {}
# ⚠️ 临时区构建时 `GAL` 指向 `.diag/idx_xxx/`，那里没有 face_names.json
# ⇒ 必须回退到**正式区**找（它是派生产物，不随每次构建输出）
_for_p = [os.path.join(GAL, 'face_names.json'),
          os.path.join(OUT, 'gallery_v2', 'face_names.json')]
_fn_p = next((p for p in _for_p if os.path.isfile(p)), None)
if _fn_p:
    try:
        _FACE_NAMES = json.load(open(_fn_p, encoding='utf-8'))
        print(f'[i] 表情中文名：{len(_FACE_NAMES)} 条 painting 映射')
    except Exception as _e:
        print(f'[!] face_names.json 读不出（{_e}）⇒ 表情只显示编号')
else:
    print('[!] face_names.json 不存在 ⇒ 表情只显示编号'
          '（先跑 py -3 scripts/build_face_names.py）')

_n_faces = 0
for _sh in ship_list:
    for _sk in _sh['skins']:
        # ═══ 2026-12-08 补：皮肤级附属字段（desc / shopId / voiceActor）═══
        # ## 为什么在这里
        # 这三个字段此前由外部脚本事后回填，重跑索引器就丢（闸门判「皮肤字段消失」）。
        # 数据源是 `inputs/azdata/ship_skin_template.json`（`desc` / `shop_id` / `illustrator`）。
        # ⚠️ 模板的键是皮肤 id，值里有 `painting` ⇒ 用 painting 反查。
        # 精确键优先，小写兜底（模板里 `I404`/`paidi_2_DOA` 这类大写与盘上不一致）
        _tpl = (_SKIN_TPL_BY_PAINTING.get(_sk['key'])
                or _SKIN_TPL_LOWER.get(str(_sk['key']).lower()))
        if _tpl:
            _d = _tpl.get('desc')
            if _d and not _sk.get('desc'):
                _sk['desc'] = _d
            _sid = _tpl.get('shop_id')
            # ⚠️ 模板里 `shop_id == 0` 占 1619/2887 行（56%），语义是「不上架」不是「售价 0」。
            # 写成 0 会被闸门判回退（`empty(0)` 为真 ⇒ 走不进「补全」分支）——
            # 2026-12-08 实测反造了 66 处红。与下面 `illustrator` 的 `>0` 判据同口径。
            if isinstance(_sid, int) and _sid > 0 and _sk.get('shopId') is None:
                _sk['shopId'] = _sid
            # `illustrator` 在模板里是**整数 ID**（实测多为 -1 = 未设置）⇒ 只写正整数
            _il = _tpl.get('illustrator')
            if isinstance(_il, int) and _il > 0 and _sk.get('illustrator') is None:
                _sk['illustrator'] = _il
        # 皮肤级 voiceActor：**优先该皮肤自己的 meta 键**（`maliluosi_3_doa` 这类
        # 联动/特殊皮肤的 meta 只挂在它自己名下，按船的 base 查不到 —— 2026-12-08 实测）。
        _mm = SHIP_META.get(_sk['key']) or _meta_of_base(_sh['id'], SHIP_META)
        if _mm.get('voice_actor_name') and not _sk.get('voiceActor'):
            _sk['voiceActor'] = _mm['voice_actor_name']

        _nums = _FACES.get(_sk['key'])
        if not _nums:
            continue
        if not (_SLOTS.get(_sk['key']) or {}).get('slot_pct'):
            continue            # 无贴片位置数据 ⇒ 跳过（免得前端画错位置）
        _sk['faces'] = ['Paintings_v2/%s_face%d.png' % (_sk['key'], _n) for _n in _nums]
        _n_faces += len(_nums)
        # ═══ 🔴 2026-12-08 用户第 2 条②：贴片**亚像素偏移**补偿 ═══
        # ## 用户报告
        # 「连原图的表情差分也有细微不贴合（像素级，如图2）」
        # ## 全量实测（scripts/build_face_slot_subpixel.py，2215 个皮肤）
        # ```
        # cv2.matchTemplate(TM_CCOEFF_NORMED) 在 slot_pct 附近 ±6px 搜索，
        # 峰值邻域抛物线拟合得**亚像素**偏移：
        #   可信样本 1939 个（NCC>0.85）
        #   偏移分档：0-0.5px 786 / 0.5-1px 917 / 1-2px 226 / 2-3px 6 / >3px 4
        # ```
        # ## 补偿范围（用户 2026-12-08 确认「这 10 个该补偿」，并问是否都该修）
        # ```
        # 补 >0.5px 的（1153 个），跳过 <0.5px 的（786 个）：
        #   ① 补偿 = 把贴片移到「实测 NCC 最大化位置」⇒ 只会更准，不可能更差
        #      （dx 的定义就是 argmax NCC，补偿后达到 nccBest ≥ ncc0）
        #   ② 0.5px 已超过亚像素拟合精度（±0.1px）
        #   ③ <0.5px 的补偿收益不可见，反而引入 ±0.1px 抖动 ⇒ 跳过
        # ```
        # ## ⚠️ 判据必须带 NCC 且**槽位不能越界**
        # 低 NCC（<0.85）的偏移不可信 —— 表情差分与主图默认脸本来就不同，
        # 模板匹配会跑到「别处更像」的位置（实测有 19~41px 的假偏移）。
        # **槽位越界（l<0 / t<0 / l+w>100 / t+h>100）的也不能补** ——
        # 用户 2026-12-08 实测反馈：「beiqi 不该修，修完反而不对了」。
        # 根因：槽位 top=-0.7% 超出画布顶部，贴片有一部分在原图上不存在，
        # 模板匹配只能滑到「最像的地方」⇒ 得到假偏移 dy=+7。
        # 实测越界的有 4 个：beiqi(-0.7) / botelan_2(-0.7) / xukufu_2(-0.3) / silverfox(-0.0)
        _foff = (globals().get('_FACE_OFFSETS') or {}).get(_sk['key'])
        _slot = _SLOTS.get(_sk['key']) or {}
        _sp = _slot.get('slot_pct')
        _oob = False
        if isinstance(_sp, list) and len(_sp) == 4:
            _l, _t, _w, _h = (float(_sp[0]), float(_sp[1]), float(_sp[2]), float(_sp[3]))
            _oob = (_l < 0 or _t < 0 or _l + _w > 100.5 or _t + _h > 100.5)
        if _foff and not _oob:
            _mag = (_foff['dx'] ** 2 + _foff['dy'] ** 2) ** 0.5
            if _foff.get('ncc', 0) > 0.85 and _mag > 0.5:
                # 单位是**原图像素**；页面按主图 naturalWidth 换算成显示像素
                _sk['faceOffset'] = {'dx': round(_foff['dx'], 2),
                                     'dy': round(_foff['dy'], 2),
                                     '_mag': round(_mag, 2),
                                     'ncc': _foff['ncc']}
        # ═══ 2026-12-08 新增：表情差分的**中文名**（用户要求「每一个表情应该有对应的中文命名」）═══
        # ## 数据来源（权威，不是猜的）
        # ```
        # inputs/gamecfg/ship_skin_expression.json
        #   { "<painting>": { "<voice_key>": "<脸贴片编号>" } }
        #   ougen_8 → {"feeling1":"10", "touch":"2", "home":"4", ...}
        # inputs/gamecfg/character_voice.json
        #   { "<voice_key>": {"voice_name": "<中文名>"} }
        #   feeling1 → 失望、touch → 普通触摸、home → 回港
        # ```
        # ⇒ 编号 N 的中文名 = 「该 painting 下把 N 作为值的 key」里优先级最高的那个的中文名。
        # ## 同一编号多 key 时取谁
        # `ougen_8` 的编号 2 同时是 `touch`(普通触摸)/`login`(登录)/`upgrade`(强化成功)/`main_1`(无中文名)
        # ⇒ 玩家打开表情栏想看的是「这是什么表情」，不是「这会触发哪个系统事件」
        # ⇒ 优先级：feeling1-5 > touch/touch2/headtouch > propose/detail > 系统事件。
        # ## ⚠️ 大小写
        # 表里既有 `I13` 也有 `i13` 风格，而 skin key 一律小写 ⇒ 必须查小写兜底
        # （实测不加会漏 9.6%：204/2117）。
        _fn = (globals().get('_FACE_NAMES') or {})
        _fmap = (_fn.get(_sk['key']) or _fn.get(_sk['key'].lower())
                 or _fn.get(re.sub(r'_n$', '', _sk['key']))
                 or _fn.get(re.sub(r'_n$', '', _sk['key']).lower()))
        if _fmap:
            _named = {}
            for _n in _nums:
                _cn = _fmap.get(str(_n))
                if _cn:
                    _named[str(_n)] = _cn
            if _named:
                _sk['faceNames'] = _named

index = {'generated': 'v2', 'counts': cnt, 'ships': ship_list,
         'silhouettes': silhouettes, 'variants': variants}
if _n_faces:
    cnt['faces'] = sum(1 for _sh in ship_list for _sk in _sh['skins'] if _sk.get('faces'))
    cnt['face_images'] = _n_faces
    print(f'[i] 表情差分：{cnt["faces"]} 个皮肤 / {_n_faces} 张贴片')
os.makedirs(GAL, exist_ok=True)
# ---------- 动作回落表必须跟当前 Live2D 动作一起更新（2026-10-19）----------
# 前端只读 gallery_v2/motion_chain.json；如果只更新 Live2D 不重建它，新动作会沿用旧 best/旧组清单。
# 放在写 index 前：任何一次正常索引重建（含 update_pipeline 的 derive）都会顺带刷新。
if os.path.abspath(GAL) == os.path.abspath(os.path.join(OUT, 'gallery_v2')):
    import subprocess
    _chain_script = os.path.join(ROOT, 'scripts', 'build_motion_chain_map.py')
    _rc = subprocess.call([sys.executable, _chain_script, '--write'], creationflags=0x08000000)
    if _rc != 0:
        raise SystemExit('build_motion_chain_map.py 失败（rc=%d）—— 动作回落表未更新，拒绝写 index' % _rc)

json.dump(index, open(os.path.join(GAL, 'index.json'), 'w', encoding='utf-8'),
          ensure_ascii=False)
# 同时输出 index.js，令 index.html 可直接以 file:// 双击打开时也能读到数据
js = json.dumps(index, ensure_ascii=False, separators=(',', ':'))
open(os.path.join(GAL, 'index.js'), 'w', encoding='utf-8').write('window.GALLERY=' + js + ';')

unmapped = [s['id'] for s in ship_list if not s['hasCn'] and not s['npc']]
lines = [f"统计 {cnt}",
         f"语音源未命中索引的皮肤 {VOICE_ORPHAN}（JUNK/未导出目录），"
         f"skin_voice 共 {len(SKIN_VOICE)} 皮肤",
         f"非NPC未映射 ({len(unmapped)}): {unmapped[:60]}", "样例:"]
for s in ship_list[:6]:
    lines.append(f"  {s['id']}->{s['name']} 皮肤{len(s['skins'])} spine{len(s['spineSkins'])} l2d{len(s['live2dSkins'])} 语音{s['voiceCount']}")
open(os.path.join(GAL, '_build_report.txt'), 'w', encoding='utf-8').write('\n'.join(lines))
print('DONE', cnt)
