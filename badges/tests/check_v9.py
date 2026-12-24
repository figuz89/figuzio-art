"""v9 checks: only five badges may differ from v8, and only in colour.

images: same rules, names, order and on/off as v7 and v8; the five new gold badges have the same shape as
        in v8; the other 53 images are byte-identical to v8; gold on exactly the eight chosen badges.
rules:  the full v7 suite (391 earlier + 33 newer cases, Java regex) run against the v9 file.
Usage: python check_v9.py images | rules <path-to-java>
"""
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / '.v3-cache/alternative-deps'))
load = lambda p: json.loads((ROOT / 'badges' / p).read_text(encoding='utf-8'))  # noqa: E731
V9 = load('Figuz_Smart_Badges_v9.json')
NEW = {'q-remux', 'a-truehd-atmos', 'a-truehd', 'a-dtsx', 'a-dtsma'}


def images():
    import numpy as np
    from PIL import Image
    errors = []
    strip = lambda pack: {**pack, 'filters': [{k: v for k, v in f.items() if k != 'imageURL'} for f in pack['filters']]}  # noqa: E731
    for old in ('v7', 'v8'):
        if strip(load(f'Figuz_Smart_Badges_{old}.json')) != strip(V9):
            errors.append(f'regler, navn eller rekkefølge er endret mot {old}')
    man = {b['id']: b for b in load('assets/v9/manifest.json')['badges']}
    if len({f['imageURL'].split('/badges/')[0] for f in V9['filters']}) != 1: errors.append('flere bildeadresser')
    for f in V9['filters']:
        i = f['id']; new, old = (ROOT / f'badges/assets/{v}/{i}.png' for v in ('v9', 'v8'))
        if not f['imageURL'].endswith(f'/badges/assets/v9/{i}.png'): errors.append(f'{i}: feil adresse')
        if i not in NEW:
            if new.read_bytes() != old.read_bytes(): errors.append(f'{i}: endret mot v8')
            continue
        a, b = (np.asarray(Image.open(p).convert('RGBA')).astype(int) for p in (new, old))
        if a.shape != b.shape or abs(a[..., 3] - b[..., 3]).max() > 2: errors.append(f'{i}: formen er endret mot v8'); continue
        face = a[..., 3] > 200; red, blue = a[face][:, 0].mean(), a[face][:, 2].mean()
        if red - blue < 60: errors.append(f'{i}: ikke gull (rød {red:.0f}, blå {blue:.0f})')
    gold = {i for i, b in man.items() if b['tier'] == 'gold'}
    if gold != NEW | {'r-2160', 'v-dolbyvision', 'v-hdr10plus'}: errors.append(f'gull: {gold}')
    print(f'{len(man)} bilder sjekket.', 'FEIL: ' + '; '.join(errors) if errors else 'Alt bestått.')
    sys.exit(bool(errors))


def rules(java):
    import check_v7
    check_v7.V7, check_v7.MANIFEST, check_v7.check_v4.JAVA = V9, load('assets/v9/manifest.json'), java
    check_v7.main()


if __name__ == '__main__':
    images() if sys.argv[1] == 'images' else rules(sys.argv[2])
