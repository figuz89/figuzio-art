"""Figuz Smart Badges v9: v8 with gold also on the best source and lossless sound (24.12.2026).

Gold means "the best of its kind": 4K, Dolby Vision, HDR10+ (as v8), plus REMUX and the lossless
sound formats (TrueHD Atmos, TrueHD, DTS:X, DTS-HD MA). Everything else is copied unchanged from v8,
and rules, names, order and on/off are identical to v7/v8.

Usage: build_v9.py             render the five new images, copy the rest, write JSON (URLs pinned to v9_config.json)
       build_v9.py --json-only rewrite JSON only
"""
import hashlib
import json
import shutil
import sys

import build_v8 as v8
from PIL import Image

ROOT = v8.ROOT
SRC = ROOT / 'badges/Figuz_Smart_Badges_v8.json'
DEST = ROOT / 'badges/Figuz_Smart_Badges_v9.json'
OLD, ASSETS = ROOT / 'badges/assets/v8', ROOT / 'badges/assets/v9'
PREVIEWS = ROOT / 'badges/previews/v9'
CONFIG = ROOT / 'badges/tools/v9_config.json'

NEW_GOLD = {'q-remux', 'a-truehd-atmos', 'a-truehd', 'a-dtsx', 'a-dtsma'}
ROWS = [
    ['r-2160', 'v-dolbyvision', 'v-hdr10', 'q-remux', 'q-bluray', 'a-truehd-atmos', 'ch-71'],
    ['r-2160', 'v-dolbyvision', 'v-hdr10plus', 'q-webdl', 'a-ddp-atmos', 'ch-51', 's-disney'],
    ['r-2160', 'v-hdr10', 'q-remux', 'q-bluray', 'a-dtsx', 'ch-71'],
    ['r-1080', 'q-remux', 'q-bluray', 'a-dtsma', 'ch-51'],
    ['r-1080', 'l-norsk', 'q-webdl', 'a-ddplus', 'ch-51', 's-nrk'],
    ['w-cam', 'r-1080'],
]


def render_assets(pack):
    ASSETS.mkdir(parents=True, exist_ok=True)
    v8.GOLD |= NEW_GOLD
    old = json.loads((OLD / 'manifest.json').read_text(encoding='utf-8'))
    before = {b['id']: b for b in old['badges']}
    manifest = {'style': 'v8 tidied metal, gold for the best of each kind', 'heightPx': v8.H,
                'renderer': 'badges/tools/build_v9.py', 'tierCounts': {}, 'badges': []}
    for b in pack['filters']:
        ident = b['id']; path = ASSETS / (ident + '.png'); entry = dict(before[ident])
        if ident in NEW_GOLD:
            im, tier, squeeze = v8.render(b); im.save(path, optimize=True)
            entry.update(tier=tier, squeeze=squeeze, width=im.width, height=im.height, ratio=round(im.width / im.height, 2))
        else:
            shutil.copyfile(OLD / path.name, path)
        entry.update(file=path.relative_to(ROOT).as_posix(), bytes=path.stat().st_size,
                     sha256=hashlib.sha256(path.read_bytes()).hexdigest())
        manifest['tierCounts'][entry['tier']] = manifest['tierCounts'].get(entry['tier'], 0) + 1
        manifest['badges'].append(entry)
    (ASSETS / 'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\n')
    return manifest


def preview():
    PREVIEWS.mkdir(parents=True, exist_ok=True)
    im = Image.new('RGB', (3000, 20 + len(ROWS) * 66), 'black')
    for col, folder in enumerate(('v8', 'v9')):
        for i, row in enumerate(ROWS):
            x = 20 + col * 1500
            for ident in row:
                p = Image.open(ROOT / f'badges/assets/{folder}/{ident}.png').convert('RGBA')
                p = p.resize((round(p.width * 44 / p.height), 44), v8.LZ); im.paste(p, (x, 16 + i * 66), p); x += p.width + 8
    im.save(PREVIEWS / 'v8_vs_v9_rows.png', optimize=True)


if __name__ == '__main__':
    cfg = json.loads(CONFIG.read_text(encoding='utf-8')) if CONFIG.exists() else {'assetCommit': 'main'}
    pack = json.loads(SRC.read_text(encoding='utf-8'))
    if '--json-only' not in sys.argv:
        print('Farger:', render_assets(pack)['tierCounts']); preview()
    for b in pack['filters']:
        b['imageURL'] = f'https://raw.githubusercontent.com/figuz89/figuzio-art/{cfg["assetCommit"]}/badges/assets/v9/{b["id"]}.png'
    DEST.write_text(json.dumps(pack, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='\n')
    print('Skrev', DEST.relative_to(ROOT))
