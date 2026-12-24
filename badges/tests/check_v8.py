"""v8 checks: only the artwork may differ from v7.

images: same rules, names, order and on/off as v7; every PNG exists, is 128 px high, is within
        Nuvio's 92 dp cap and has the same letter height; gold only on the three picture badges.
rules:  the full v7 suite (391 earlier + 33 newer cases, Java regex) run against the v8 file.
Usage: python check_v8.py images | rules <path-to-java>
"""
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / '.v3-cache/alternative-deps'))
load = lambda p: json.loads((ROOT / 'badges' / p).read_text(encoding='utf-8'))  # noqa: E731
V8 = load('Figuz_Smart_Badges_v8.json')


def images():
    import numpy as np
    from PIL import Image
    v7, errors = load('Figuz_Smart_Badges_v7.json'), []
    strip = lambda pack: {**pack, 'filters': [{k: v for k, v in f.items() if k != 'imageURL'} for f in pack['filters']]}  # noqa: E731
    if strip(v7) != strip(V8):
        errors.append('regler, navn eller rekkefølge er endret mot v7')
    man = {b['id']: b for b in load('assets/v8/manifest.json')['badges']}
    commit = {f['imageURL'].split('/badges/')[0] for f in V8['filters']}
    if len(commit) != 1:
        errors.append(f'flere bildeadresser: {commit}')
    for f in V8['filters']:
        i = f['id']; im = Image.open(ROOT / f'badges/assets/v8/{i}.png')
        if not f['imageURL'].endswith(f'/badges/assets/v8/{i}.png'): errors.append(f'{i}: feil adresse')
        if im.mode != 'RGBA' or im.height != 128 or im.width > 736: errors.append(f'{i}: {im.mode} {im.size}')
        a = np.asarray(im).astype(int); bright = (a[..., 3] > 200) & (a[..., :3].max(-1) > 120)
        rows = np.where(bright.any(1))[0]; cols = np.where((a[..., 3] > 128).any(0))[0]
        if not 100 <= rows.max() - rows.min() + 1 <= 118: errors.append(f'{i}: bokstavhøyde {rows.max() - rows.min() + 1}')
        if im.width - 1 - cols.max() < 10: errors.append(f'{i}: for lite luft til høyre')
    gold = {i for i, b in man.items() if b['tier'] == 'gold'}
    if gold != {'r-2160', 'v-dolbyvision', 'v-hdr10plus'}: errors.append(f'gull: {gold}')
    print(f'{len(man)} bilder sjekket.', 'FEIL: ' + '; '.join(errors) if errors else 'Alt bestått.')
    sys.exit(bool(errors))


def rules(java):
    import check_v7
    check_v7.V7, check_v7.MANIFEST, check_v7.check_v4.JAVA = V8, load('assets/v8/manifest.json'), java
    check_v7.main()


if __name__ == '__main__':
    images() if sys.argv[1] == 'images' else rules(sys.argv[2])
