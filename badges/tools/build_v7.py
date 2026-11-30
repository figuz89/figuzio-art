"""Figuz Smart Badges v7: v6 with rule fixes, two new badges and even text height.

Rules (everything else is byte-identical to v6)
- Channels: a file size or bitrate such as "7.1 GB" or "5.1 Mbps" is no longer read
  as audio channels.
- HBO Max: the plain MAX source tag (2023-2025 releases) is recognised.
- Remux: BDRemux / UHD-Remux count as Remux.
- Atmos: "Atmos | TrueHD 7.1" style lists (| / , as separators) are recognised,
  so they no longer fall back to "Atmos ?".

New badges
- CAM (red): cinema recordings (CAM, HDCAM, TS, HDTS, TELESYNC, TELECINE). Shown first.
- HLG: the HDR format NRK and BBC use.

Display order: warning, resolution, language, Dolby Vision, HDR, source (Remux /
BluRay / WEB), audio, channels, the rest. Source moved ahead of audio because the
mobile row is cut after about five badges.

Even height: labels with descenders (p, g, y) were scaled down and looked lifted.
They now avoid descenders: 1080ᴘ (small capital P), DD+ / DD, REMUX / BLU-RAY /
WEB-DL / WEBRIP and DISNEY+ / VIAPLAY. Metal finish is the v5 one, unchanged.

Usage: build_v7.py            render images + JSON (URLs pinned to v7_config.json)
       build_v7.py --json-only rewrite JSON only
"""
import copy
import json
from pathlib import Path
import re
import sys

import build_v5 as v5  # noqa: E402  (patches alt.metal with the v5 finish)

v4 = v5.v4
alt = v4.alt
np = alt.np
from PIL import Image, ImageDraw  # noqa: E402

ROOT = v4.ROOT
SRC = ROOT / 'badges/Figuz_Smart_Badges_v6.json'
DEST = ROOT / 'badges/Figuz_Smart_Badges_v7.json'
ASSETS = ROOT / 'badges/assets/v7'
PREVIEWS = ROOT / 'badges/previews/v7'
CONFIG = ROOT / 'badges/tools/v7_config.json'
v4.DEST, v4.ASSETS, v4.PREVIEWS, v4.CONFIG = DEST, ASSETS, PREVIEWS, CONFIG
SS = alt.SS

B = r'(?<![a-z0-9])'
A = r'(?![a-z0-9])'

# --- rules -------------------------------------------------------------------

# A channel token must not be a size, bitrate or frame rate ("7.1 GB", "5.1 Mbps").
UNIT = r'(?![ ]?(?:[kmgt]i?b(?![a-z])|[kmg]bps|[kmg]b/s|fps|%))'


def ch(token):
    a, b = token
    return rf'(?:^|[^0-9]){a}[. _]{b}(?![0-9]){UNIT}'


CHANNELS = [('ch-71', '71'), ('ch-61', '61'), ('ch-51', '51'), ('ch-20', '20'), ('ch-10', '10')]


def channel_pattern(index):
    own = ch(CHANNELS[index][1])
    higher = ''.join(rf'(?![\s\S]*{ch(t)})' for _, t in CHANNELS[:index])
    return rf'(?i)^(?=[\s\S]*{own}){higher}[\s\S]*$'


REMUX_OLD = r'(?<![a-z0-9])(?:remux)'
REMUX_NEW = r'(?<![a-z0-9])(?:(?:uhd|bd)[ ._-]?)?(?:remux)'
ATMOS_SEP_OLD = r'[ ._:+-]+'
ATMOS_SEP_NEW = r'[ ._:+|/,-]+'

CAM_TOKENS = r'(?:hd[ ._-]?)?cam(?:[ ._-]?rip)?|hq[ ._-]?cam|(?<![a-z0-9-])(?:hd[ ._-]?)?ts|hd[ ._-]?ts|telesync|tele[ ._-]?cine|hd[ ._-]?tc'
# Same anchor as the edition badges: the token must come after the year, episode or
# resolution, so a film called "Cam" is not flagged.
ANCHOR = r'(?<![a-z0-9])(?:(?:19|20)\d{2}|s\d{1,3}e\d{1,3}|(?:2160|1440|1080|720|480)p)(?![a-z0-9])'
NEW_GROUPS = [
    {'id': 'gwarn', 'name': 'Warning', 'color': '#FFD0503C', 'borderColor': '#FFD0503C', 'isExpanded': True},
]
STYLE = {'tagColor': '#00000000', 'borderColor': '#00000000', 'textColor': '#FFFFFFFF',
         'tagStyle': 'bordered', 'type': 'filter', 'isEnabled': True}
NEW_FILTERS = [
    {'id': 'w-cam', 'groupId': 'gwarn', 'name': 'CAM (kinoopptak)',
     'pattern': rf'(?i){ANCHOR}[\s\S]*?{B}(?:{CAM_TOKENS}){A}'},
    {'id': 'v-hlg', 'groupId': 'ghdr', 'name': 'HLG',
     'pattern': rf'(?i){B}(?:hlg){A}'},
]
AFTER = {'v-hlg': 'v-hdr'}          # HLG sits after plain HDR, before SDR
DISPLAY_GROUP_ORDER = ['gwarn', 'gr', 'glang', 'gvision', 'ghdr', 'gq', 'gdolby', 'gdts', 'gc',
                       'gimax', 'gseadex', 'gstreaming', 'gcodec']


def build_pack():
    pack = json.loads(SRC.read_text(encoding='utf-8'))
    by_id = {f['id']: f for f in pack['filters']}
    for i, (ident, _) in enumerate(CHANNELS):
        by_id[ident]['pattern'] = channel_pattern(i)
    for ident in ('q-remux', 'q-webdl', 'q-webrip'):
        assert REMUX_OLD in by_id[ident]['pattern'], ident
        by_id[ident]['pattern'] = by_id[ident]['pattern'].replace(REMUX_OLD, REMUX_NEW)
    for ident in ('a-truehd-atmos', 'a-ddp-atmos', 'a-atmos-unknown'):
        assert ATMOS_SEP_OLD in by_id[ident]['pattern'], ident
        by_id[ident]['pattern'] = by_id[ident]['pattern'].replace(ATMOS_SEP_OLD, ATMOS_SEP_NEW)
    assert by_id['s-hbomax']['pattern'].count('(?:HMAX|HBOMAX)') == 2
    by_id['s-hbomax']['pattern'] = by_id['s-hbomax']['pattern'].replace('(?:HMAX|HBOMAX)', '(?:HMAX|HBOMAX|MAX)')

    pack['groups'] = NEW_GROUPS + pack['groups']
    for f in NEW_FILTERS:
        new = {**f, 'imageURL': '', **STYLE}
        if f['id'] in AFTER:
            pos = next(i for i, x in enumerate(pack['filters']) if x['id'] == AFTER[f['id']]) + 1
            pack['filters'].insert(pos, new)
        else:
            pack['filters'].append(new)
    for f in pack['filters']:
        re.compile(f['pattern'].replace('(?i)', ''), re.I)   # Python check; Java check in tests
    assert set(DISPLAY_GROUP_ORDER) == {g['id'] for g in pack['groups']}
    rank = {g: i for i, g in enumerate(DISPLAY_GROUP_ORDER)}
    pack['filters'].sort(key=lambda b: rank[b['groupId']])   # stable: in-group order kept
    pack['groups'].sort(key=lambda g: rank[g['id']])
    return pack


# --- artwork -----------------------------------------------------------------

v5.PALETTES['red'] = [(0, (255, 196, 180)), (.30, (246, 120, 98)), (.65, (214, 62, 46)), (1, (150, 30, 24))]
alt.SIDE['red'] = (92, 18, 12)
_tier = alt.tier
alt.tier = lambda ident: 'red' if ident == 'w-cam' else _tier(ident)


def join_bottom(left, right, gap):
    """Like alt.join, but aligned on the baseline (bottom) instead of centred."""
    out = Image.new('L', (left.width + gap + right.width, max(left.height, right.height)))
    out.paste(left, (0, out.height - left.height)); out.paste(right, (left.width + gap, out.height - right.height))
    return out


def resolution(number):
    # Small capital P on the baseline: no descender, so digits keep full height.
    return join_bottom(alt.label(number), alt.label('P', 225), 14)


def dolby(text):
    return alt.join(alt.symbol('dolby', 300), alt.label(text))


CUSTOM = {
    'w-cam': lambda: alt.label('CAM'),
    'v-hlg': lambda: alt.label('HLG'),
    'r-1440': lambda: resolution('1440'),
    'r-1080': lambda: resolution('1080'),
    'r-720': lambda: resolution('720'),
    'r-480': lambda: resolution('480'),
    'a-ddplus': lambda: dolby('DD+'),
    'a-dd': lambda: dolby('DD'),
    'q-remux': lambda: alt.label('REMUX'),
    'q-bluray': lambda: alt.join(alt.disc(), alt.label('BLU-RAY')),
    'q-webdl': lambda: alt.join(alt.globe(), alt.label('WEB-DL')),
    'q-webrip': lambda: alt.join(alt.globe(), alt.label('WEBRIP')),
    's-disney': lambda: alt.label('DISNEY+'),
    's-viaplay': lambda: alt.label('VIAPLAY'),
}
_face_mask = v4.face_mask


def fit(src):
    """v4 sizing: 110 px high, condense up to 25 % if wider than Nuvio's 92 dp cap."""
    src = src.crop(src.getbbox())
    h = 110 * SS
    w = src.width * h / src.height
    max_w = (v4.MAX_W - 22) * SS
    if w > max_w:
        w *= max(v4.MAX_SQUEEZE, max_w / w)
        if w > max_w:
            h *= max_w / w; w = max_w
    return src.resize((max(1, round(w)), max(1, round(h))), Image.Resampling.LANCZOS)


def face_mask(badge):
    ident = badge['id']
    if ident not in CUSTOM:
        return _face_mask(badge)
    me = Path(__file__).resolve()
    import hashlib
    return fit(CUSTOM[ident]()), {'source': me.relative_to(ROOT).as_posix(),
                                  'sourceSha256': hashlib.sha256(me.read_bytes()).hexdigest(),
                                  'method': 'v7 label without descenders'}


v4.face_mask = face_mask


def write_json(pack, asset_ref):
    out = copy.deepcopy(pack)
    for b in out['filters']:
        b['imageURL'] = f'https://raw.githubusercontent.com/figuz89/figuzio-art/{asset_ref}/badges/assets/v7/{b["id"]}.png'
    DEST.write_text(json.dumps(out, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\n')


def previews(pack):
    PREVIEWS.mkdir(parents=True, exist_ok=True)
    font = v4.base_art.font

    def pic(folder, ident, h):
        p = Image.open(ROOT / 'badges/assets' / folder / (ident + '.png')).convert('RGBA')
        return p.resize((max(1, round(p.width * h / p.height)), h), Image.Resampling.LANCZOS)

    # 1. Changed artwork, v6 (left) vs v7 (right), at 3x Nuvio size.
    ids = [i for i in CUSTOM]
    im = Image.new('RGBA', (1500, 120 + len(ids) * 70), '#2a2e33'); d = ImageDraw.Draw(im)
    d.text((40, 30), 'v6 (venstre) vs v7 (høyre) · 3× Nuvio-størrelse', font=font(26, True), fill='white')
    for i, ident in enumerate(ids):
        y = 100 + i * 70
        if (ROOT / 'badges/assets/v5' / (ident + '.png')).exists():
            im.alpha_composite(pic('v5', ident, 48), (40, y))
        else:
            d.text((40, y + 10), 'ny', font=font(22), fill='#7fd18b')
        im.alpha_composite(pic('v7', ident, 48), (760, y))
    im.convert('RGB').save(PREVIEWS / 'v6_vs_v7.png', optimize=True)

    # 2. Rows as Nuvio shows them (16 dp at 3x), with a baseline guide.
    rows = [
        ('Film, 4K WEB', ['r-2160', 'v-dolbyvision', 'v-hdr10plus', 'q-webdl', 'a-ddp-atmos', 'ch-51', 's-prime']),
        ('Film, 4K Remux', ['r-2160', 'v-dolbyvision', 'v-hdr', 'q-remux', 'a-truehd-atmos', 'ch-71']),
        ('Norsk serie', ['r-1080', 'l-norsk', 'q-webdl', 'a-ddplus', 'ch-51', 's-nrk']),
        ('NRK HLG', ['r-2160', 'v-hlg', 'q-webdl', 'ch-20', 's-nrk']),
        ('Kinoopptak', ['w-cam', 'r-1080']),
        ('BluRay', ['r-720', 'q-bluray', 'a-dd', 'ch-20', 's-viaplay', 's-disney']),
    ]
    im = Image.new('RGBA', (1600, 80 + len(rows) * 100), '#11151b'); d = ImageDraw.Draw(im)
    for i, (title, ids) in enumerate(rows):
        y = 40 + i * 100
        d.text((30, y + 14), title, font=font(20), fill='#9caecb')
        x = 220
        for ident in ids:
            p = pic('v7', ident, 48); im.alpha_composite(p, (x, y)); x += p.width + 18
    im.convert('RGB').save(PREVIEWS / 'v7_rows.png', optimize=True)


if __name__ == '__main__':
    cfg = json.loads(CONFIG.read_text(encoding='utf-8')) if CONFIG.exists() else {'assetCommit': 'main'}
    pack = build_pack()
    if '--json-only' not in sys.argv:
        m = v4.render_assets(pack, cfg['assetCommit'])
        previews(pack)
        print('Merker:', len(m['badges']), 'farger:', m['tierCounts'],
              'for brede:', [b['id'] for b in m['badges'] if b['ratio'] > 5.75] or 'ingen')
    write_json(pack, cfg['assetCommit'])
    print('Skrev', DEST.relative_to(ROOT), '- på:', sum(f['isEnabled'] for f in pack['filters']), 'av', len(pack['filters']))
