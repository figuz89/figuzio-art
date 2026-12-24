"""Figuz Smart Badges v8: the v5/v7 metal, tidied (proposal A, chosen 24.12.2026).

Rules, names, order and on/off are identical to v7. Only the artwork is new:
- Gold only for top picture quality (4K, Dolby Vision, HDR10+). No bronze: it read as
  gold from a distance. Everything else is silver, CAM is a calmer red.
- No thin icons (globe, disc, DTS rings) and no Dolby symbol in front of "DD": it read
  as "DDD+". The symbol stays on Vision and Atmos.
- Every badge has the same letter height and upper case text. Words that are too wide are
  condensed, never lowered; the five longest use a face that is narrow by design.
- The thin streaming logos are slightly thicker.
- More air to the right of each badge, darker lower half and a soft dark edge, so the
  row does not run together and silver holds up on bright video.

Usage: build_v8.py             render images (in parallel) + JSON (URLs pinned to v8_config.json)
       build_v8.py --json-only rewrite JSON only
"""
from concurrent.futures import ProcessPoolExecutor
import copy
import hashlib
import json
from pathlib import Path
import sys

import build_v4 as v4  # adds the local dependencies to sys.path

np = v4.alt.np
from PIL import Image, ImageDraw, ImageFilter, ImageFont  # noqa: E402
from scipy.ndimage import distance_transform_edt, gaussian_filter  # noqa: E402

ROOT = v4.ROOT
SRC = ROOT / 'badges/Figuz_Smart_Badges_v7.json'
DEST = ROOT / 'badges/Figuz_Smart_Badges_v8.json'
ASSETS = ROOT / 'badges/assets/v8'
PREVIEWS = ROOT / 'badges/previews/v8'
CONFIG = ROOT / 'badges/tools/v8_config.json'

H, SS, LZ = 128, 4, Image.Resampling.LANCZOS
MAX_W = 736                 # 5.75 * 128: widest PNG Nuvio shows at full height
CAP, DEPTH = 104, 6         # letter height and side depth, px of 128
PAD_L, PAD_R, MIN_PAD_R = 7, 32, 18
GAP = 13

GOLD = {'r-2160', 'v-dolbyvision', 'v-hdr10plus'}
PALETTES = {
    'silver': [(0, (244, 248, 255)), (.35, (212, 222, 239)), (.7, (156, 172, 200)), (1, (100, 116, 148))],
    'gold':   [(0, (255, 238, 176)), (.35, (241, 199, 92)), (.7, (208, 148, 40)), (1, (140, 86, 16))],
    'red':    [(0, (250, 176, 160)), (.35, (222, 98, 80)), (.7, (176, 46, 38)), (1, (112, 20, 18))],
}
SIDE = {'silver': (50, 64, 90), 'gold': (98, 56, 6), 'red': (74, 14, 10)}


def res(n):
    return [n, 3, ('P', .75)]


TEXT = {
    'w-cam': ['CAM'], 'r-2160': ['4K'], 'r-1440': res('1440'), 'r-1080': res('1080'), 'r-720': res('720'), 'r-480': res('480'),
    'l-norsk': ['NORSK'], 'v-dolbyvision': ['dolby', GAP, 'VISION'], 'v-hdr10plus': ['HDR10+'], 'v-hdr10': ['HDR10'],
    'v-hdr': ['HDR'], 'v-hlg': ['HLG'], 'v-sdr': ['SDR'],
    'q-remux': ['REMUX'], 'q-bluray': ['BLU-RAY'], 'q-webdl': ['WEB-DL'], 'q-webrip': ['WEBRIP'],
    'a-atmos-multi': ['ATMOS', 36, 'MIX'], 'a-truehd-atmos': ['dolby', GAP, 'ATMOS'], 'a-ddp-atmos': ['DD+', 26, 'ATMOS'],
    'a-atmos-unknown': ['ATMOS', 30, '?'], 'a-truehd': ['TRUEHD'], 'a-ddplus': ['DD+'], 'a-dd': ['DD'],
    'a-dtsx': ['DTS:X'], 'a-dtsma': ['DTS-HD', 32, 'MA'], 'a-dtshd': ['DTS-HD'], 'a-dts': ['DTS'],
    'ch-71': ['7.1'], 'ch-61': ['6.1'], 'ch-51': ['5.1'], 'ch-20': ['2.0'], 'ch-10': ['1.0'],
    'v-imax-enh': ['IMAX', 30, 'ENHANCED'], 'v-imax': ['IMAX'], 'v-seadex': ['SEADEX'],
    'e-unrated': ['UNRATED'], 'e-extended': ['EXTENDED'], 'e-directors-cut': ["DIRECTOR'S", 30, 'CUT'],
    'e-theatrical': ['THEATRICAL'], 'e-proper': ['PROPER'], 'e-repack': ['REPACK'], 'e-hybrid': ['HYBRID'],
    's-disney': ['DISNEY+'], 's-skyshowtime': ['SKYSHOWTIME'], 's-paramount': ['PARAMOUNT+'], 's-peacock': ['PEACOCK'],
    's-viaplay': ['VIAPLAY'], 's-tv2': ['TV', 36, '2'], 's-nrk': ['NRK'],
    'c-av1': ['AV1'], 'c-hevc': ['HEVC'], 'c-avc': ['AVC'],
}
# Arial Black would be condensed below 70 % here, which ruins the strokes.
NARROW = {'v-imax-enh', 'e-directors-cut', 'e-theatrical', 's-skyshowtime', 's-paramount'}
# Original letterforms, thickened by this many px at 4x so they hold up at TV size.
LOGOS = {'s-netflix': 4, 's-appletv': 7, 's-prime': 4, 's-hbomax': 4, 's-hulu': 0}


def tier(ident):
    return 'red' if ident == 'w-cam' else 'gold' if ident in GOLD else 'silver'


def cap_font(cap, name='ariblk.ttf'):
    path = str(v4.base_art.FONT_DIR / name)
    box = ImageFont.truetype(path, 1000).getbbox('H', anchor='ls')
    return ImageFont.truetype(path, round(1000 * cap * SS / -box[1]))


def text_mask(parts, narrow=False):
    """All parts on one baseline. Returns the mask and the overshoot above the cap line."""
    face, over, h = cap_font(CAP, 'impact.ttf' if narrow else 'ariblk.ttf'), 6 * SS, CAP * SS
    track = 14 if narrow else 0
    im = Image.new('L', (8000, h + 2 * over)); d = ImageDraw.Draw(im); x, base = 20, over + h
    for p in parts:
        if p == 'dolby':
            s = v4.alt.symbol('dolby', h); im.paste(s, (x, over)); x += s.width
        elif isinstance(p, (int, float)):
            x += round(p * SS)
        else:
            text, scale = p if isinstance(p, tuple) else (p, 1)
            f = face if scale == 1 else cap_font(CAP * scale)
            for c in text:
                g = cap_font(CAP * .86) if narrow and c == '+' else f      # Impact's plus is hairline thin
                d.text((x, base), c, font=g, fill=255, anchor='ls'); x += g.getlength(c) + track
    return im, over


def mask_for(badge):
    ident = badge['id']
    if ident in LOGOS:
        src = v4.face_mask(badge)[0]; src = src.crop(src.getbbox())
        h, grow = CAP * SS, LOGOS[ident]
        src = src.resize((round(src.width * h / src.height), h), LZ)
        if grow:
            wide = Image.new('L', (src.width + 4 * grow, h + 4 * grow)); wide.paste(src, (2 * grow, 2 * grow))
            wide = wide.filter(ImageFilter.MaxFilter(2 * grow + 1)); src = wide.crop(wide.getbbox())
            src = src.resize((round(src.width * h / src.height), h), LZ)
        return src, 0
    m, over = text_mask(TEXT[ident], ident in NARROW)
    if ident == 'r-2160':
        m = m.transform(m.size, Image.Transform.AFFINE, (1, .18, -.18 * m.height, 0, 1, 0), Image.Resampling.BICUBIC)
    b = m.getbbox()
    return m.crop((b[0], 0, b[2], m.height)), over


def shift(mask, dx, dy):
    out = Image.new('L', mask.size); out.paste(mask, (round(dx), round(dy))); return out


def tint(size, color, alpha):
    layer = Image.new('RGBA', size, (*color, 255)); layer.putalpha(alpha); return layer


def lit(face, palette, y0, y1):
    """Smooth top-light / bottom-dark metal with a rounded edge. No streaks, no hard steps."""
    a = np.asarray(face, np.float32) / 255
    u = np.clip(distance_transform_edt(a > .5) / SS / 3, 0, 1)
    z = gaussian_filter((u * (2 - u)) * 2.2, .32 * SS)
    dy, dx = np.gradient(z, 1 / SS, 1 / SS)
    n = np.stack((-dx, -dy, np.ones_like(dx)), -1); n /= np.linalg.norm(n, axis=-1, keepdims=True)
    light = np.array([-.43, -.63, .65]); light /= np.linalg.norm(light)
    diffuse = np.clip((n * light).sum(-1), 0, 1)
    v = np.clip((np.indices(a.shape)[0] - y0) / (y1 - y0), 0, 1)
    stops = [p[0] for p in palette]; colors = np.array([p[1] for p in palette], float)
    rgb = np.stack([np.interp(v, stops, colors[:, c]) for c in range(3)], -1) * (.66 + .52 * diffuse)[..., None]
    return Image.fromarray(np.dstack((np.clip(rgb, 0, 255), a * 255)).astype(np.uint8))


def render(badge):
    mask, over = mask_for(badge); t = tier(badge['id'])
    limit = (MAX_W - PAD_L - MIN_PAD_R) * SS
    squeeze = min(1, limit / mask.width)
    if squeeze < 1:
        mask = mask.resize((limit, mask.height), LZ)
    W = min(round(mask.width / SS + PAD_L + PAD_R), MAX_W)
    top = round((H - CAP - DEPTH) / 2 * SS)
    face = Image.new('L', (W * SS, H * SS)); face.paste(mask, (PAD_L * SS, top - over))
    out = Image.new('RGBA', face.size)
    edge = face.filter(ImageFilter.MaxFilter(2 * SS + 1)).filter(ImageFilter.GaussianBlur(1.6 * SS))
    out.alpha_composite(tint(face.size, (0, 0, 0), edge))
    drop = shift(face, 2 * SS, (DEPTH + 1) * SS).filter(ImageFilter.GaussianBlur(1.3 * SS)).point(lambda x: round(x * .5))
    out.alpha_composite(tint(face.size, (0, 0, 0), drop))
    for s in range(DEPTH * 3, 0, -1):
        k = .65 + .35 * (1 - s / (DEPTH * 3))
        out.alpha_composite(tint(face.size, tuple(round(c * k) for c in SIDE[t]), shift(face, s / 3 * .38 * SS, s / 3 * SS)))
    out.alpha_composite(lit(face, PALETTES[t], top, top + CAP * SS))
    out = out.resize((W, H), LZ)
    out.putalpha(out.getchannel('A').point(lambda x: 0 if x < 3 else x))
    return out, t, round(squeeze, 2)


def save_badge(b):
    im, t, squeeze = render(b); im.save(ASSETS / (b['id'] + '.png'), optimize=True)
    return im.size, t, squeeze


def render_assets(pack):
    ASSETS.mkdir(parents=True, exist_ok=True)
    with ProcessPoolExecutor(5) as pool:
        done = list(pool.map(save_badge, pack['filters']))
    manifest = {'style': 'v8 tidied metal', 'heightPx': H, 'renderer': 'badges/tools/build_v8.py', 'tierCounts': {}, 'badges': []}
    for b, ((width, height), t, squeeze) in zip(pack['filters'], done):
        path = ASSETS / (b['id'] + '.png')
        manifest['tierCounts'][t] = manifest['tierCounts'].get(t, 0) + 1
        manifest['badges'].append({'id': b['id'], 'name': b['name'], 'tier': t, 'enabled': b['isEnabled'],
                                   'file': path.relative_to(ROOT).as_posix(), 'width': width, 'height': height,
                                   'ratio': round(width / height, 2), 'squeeze': squeeze, 'bytes': path.stat().st_size,
                                   'sha256': hashlib.sha256(path.read_bytes()).hexdigest()})
    (ASSETS / 'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\n')
    return manifest


def previews(pack):
    PREVIEWS.mkdir(parents=True, exist_ok=True)
    font = v4.base_art.font

    def pic(folder, ident, h):
        p = Image.open(ROOT / 'badges/assets' / folder / (ident + '.png')).convert('RGBA')
        return p.resize((round(p.width * h / p.height), h), LZ)

    # Every badge, v7 (left) and v8 (right, on black and on a bright background).
    ids = [b['id'] for b in pack['filters']]; rows = -(-len(ids) // 2)
    im = Image.new('RGB', (1840, rows * 62), 'black'); d = ImageDraw.Draw(im)
    for n, ident in enumerate(ids):
        x, y = (n // rows) * 920, (n % rows) * 62
        d.rectangle((x + 620, y, x + 912, y + 60), fill=(228, 232, 238))
        for dx, folder in ((10, 'v7'), (320, 'v8'), (628, 'v8')):
            p = pic(folder, ident, 48); im.paste(p, (x + dx, y + 7), p)
    im.save(PREVIEWS / 'v7_vs_v8.png', optimize=True)

    rows = [
        ['r-2160', 'v-dolbyvision', 'v-hdr', 'q-remux', 'a-truehd-atmos', 'ch-71'],
        ['r-2160', 'v-hdr10plus', 'q-webdl', 'a-ddp-atmos', 'ch-51', 'v-imax'],
        ['r-1080', 'q-webdl', 'a-ddplus', 'ch-51', 's-disney'],
        ['r-1080', 'l-norsk', 'q-webrip', 'a-dd', 'ch-20', 's-nrk'],
        ['r-1080', 'q-bluray', 'a-dtsma', 'ch-51', 'e-directors-cut'],
        ['r-2160', 'v-dolbyvision', 'q-webdl', 'ch-51', 's-hbomax'],
        ['w-cam', 'r-1080'],
    ]
    im = Image.new('RGB', (1420, 20 + len(rows) * 66), 'black')
    for i, r in enumerate(rows):
        x = 20
        for ident in r:
            p = pic('v8', ident, 48); im.paste(p, (x, 16 + i * 66), p); x += p.width + 19   # 6 dp at this scale
    im.save(PREVIEWS / 'v8_rows.png', optimize=True)


def write_json(pack, asset_ref):
    out = copy.deepcopy(pack)
    for b in out['filters']:
        b['imageURL'] = f'https://raw.githubusercontent.com/figuz89/figuzio-art/{asset_ref}/badges/assets/v8/{b["id"]}.png'
    DEST.write_text(json.dumps(out, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\n')


if __name__ == '__main__':
    cfg = json.loads(CONFIG.read_text(encoding='utf-8')) if CONFIG.exists() else {'assetCommit': 'main'}
    pack = json.loads(SRC.read_text(encoding='utf-8'))
    assert set(TEXT) | LOGOS.keys() == {b['id'] for b in pack['filters']}
    if '--json-only' not in sys.argv:
        m = render_assets(pack); previews(pack)
        print('Merker:', len(m['badges']), 'farger:', m['tierCounts'])
        print('Smalnet:', {b['id']: b['squeeze'] for b in m['badges'] if b['squeeze'] < 1})
    write_json(pack, cfg['assetCommit'])
    print('Skrev', DEST.relative_to(ROOT))
