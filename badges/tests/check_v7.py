"""v7 checks with the same Java regex engine as Nuvio TV (BadgeRegexHarness).

1. All 391 earlier cases: v7 gives the same hits as v6 (new display order),
   except changes that are listed in EXPECTED_DIFF.
2. New cases for the v7 fixes and badges, positive and negative.
3. Image widths stay within Nuvio's 92 dp cap.
Usage: python check_v7.py <path-to-java>
"""
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_v4  # noqa: E402

ROOT = check_v4.ROOT
V6 = json.loads((ROOT / 'badges/Figuz_Smart_Badges_v6.json').read_text(encoding='utf-8'))
V7 = json.loads((ROOT / 'badges/Figuz_Smart_Badges_v7.json').read_text(encoding='utf-8'))
MANIFEST = json.loads((ROOT / 'badges/assets/v7/manifest.json').read_text(encoding='utf-8'))

# case -> (added, removed) compared with v6. Filled from the first run and reviewed:
# His.Dark.Materials...2160p.MAX.WEB-DL is an HBO series, so HBO Max is now correct.
EXPECTED_DIFF = {f'screenshot-{n}-fields-{p}': (['s-hbomax'], [])
                 for n in (2, 3) for p in ('012', '021', '102', '120', '201', '210')}

NEW_CASES = [
    # channels vs size / bitrate
    ('size-1', 'Movie 2024 1080p WEB-DL DDP5.1 H.264-GRP\n📦 7.1 GB', {'ch-51'}, {'ch-71'}),
    ('size-2', 'Movie 2024 1080p BluRay x264 AAC-GRP 📦 2.0 GB', set(), {'ch-20'}),
    ('size-3', 'Movie 2024 1080p WEB-DL\n5.1 Mbps · 6.1GB', set(), {'ch-51', 'ch-61'}),
    ('size-4', 'Movie 2024 1080p WEB-DL 7.1GiB', set(), {'ch-71'}),
    ('size-5', 'Movie.2024.1080p.BluRay.DTS-HD.MA.7.1-GRP 📦 5.1 GB', {'ch-71'}, {'ch-51'}),
    ('size-6', 'Movie 2024 1080p WEB-DL AAC 2.0 · 2.0 GB', {'ch-20'}, set()),
    ('ch-keep', 'Movie.2024.2160p.UHD.BluRay.TrueHD.7.1.Atmos-GRP', {'ch-71'}, set()),
    ('ch-keep-2', 'Movie 2024 1080p DDP 5.1 Atmos', {'ch-51'}, set()),
    # HBO Max MAX tag
    ('max-1', 'The.Last.of.Us.S02E01.2160p.MAX.WEB-DL.DDP5.1.Atmos.DV.H.265-FLUX', {'s-hbomax'}, set()),
    ('max-2', 'Show.S01E01.1080p.HMAX.WEB-DL.DD5.1.H.264', {'s-hbomax'}, set()),
    ('max-neg-1', 'Mad.Max.Fury.Road.2015.1080p.WEB-DL.DDP5.1', set(), {'s-hbomax'}),
    ('max-neg-2', 'Movie.2019.2160p.IMAX.WEB-DL.DDP5.1', set(), {'s-hbomax'}),
    # Remux
    ('remux-1', 'Movie.2010.1080p.BDRemux.DTS-HD.MA.5.1', {'q-remux'}, set()),
    ('remux-2', 'Movie.2010.2160p.UHD-Remux.HDR.TrueHD.7.1', {'q-remux'}, set()),
    ('remux-3', 'Movie.2010.2160p.BD-REMUX.HDR', {'q-remux'}, set()),
    ('remux-web', 'Movie.2010.1080p.BDRemux.WEB-DL', {'q-remux'}, {'q-webdl'}),
    # Atmos lists
    ('atmos-1', 'Dolby Vision | HDR10 | Atmos | TrueHD 7.1', {'a-truehd-atmos'}, {'a-atmos-unknown'}),
    ('atmos-2', '🎧 DD+ / Atmos · 5.1', {'a-ddp-atmos'}, {'a-atmos-unknown'}),
    ('atmos-3', 'Movie 2024 2160p WEB-DL Atmos', {'a-atmos-unknown'}, set()),
    # CAM
    ('cam-1', 'Movie.2025.1080p.HDCAM.x264-GRP', {'w-cam'}, set()),
    ('cam-2', 'Movie.2025.CAMRip.x264-GRP', {'w-cam'}, set()),
    ('cam-3', 'Movie 2025 1080p TELESYNC x264', {'w-cam'}, set()),
    ('cam-4', 'Movie.2025.HDTS.720p.x264', {'w-cam'}, set()),
    ('cam-5', 'Movie.2025.720p.TS.x264-GRP', {'w-cam'}, set()),
    ('cam-6', 'Movie.2025.1080p.HQ.CAM.x264', {'w-cam'}, set()),
    ('cam-7', 'Movie.2025.720p.TeleCine.x264', {'w-cam'}, set()),
    ('cam-neg-1', 'Cam.2018.1080p.NF.WEB-DL.DDP5.1.x264', set(), {'w-cam'}),
    ('cam-neg-2', 'Movie.2023.1080p.BluRay.DTS-HD.MA.5.1.x264', set(), {'w-cam'}),
    ('cam-neg-3', 'Movie.2023.1080p.BluRay.x264-TS', set(), {'w-cam'}),
    ('cam-neg-4', 'Movie.2023.1080p.Remux.m2ts', set(), {'w-cam'}),
    ('cam-neg-5', 'Webcam.2023.1080p.WEB-DL', set(), {'w-cam'}),
    # HLG
    ('hlg-1', 'Show.S01E01.2160p.NRK.WEB-DL.AAC2.0.HLG.H.265', {'v-hlg', 's-nrk'}, {'v-hdr'}),
    ('hlg-neg', 'Highlights.2020.1080p.WEB-DL', set(), {'v-hlg'}),
]


def main():
    errors = []
    for b in MANIFEST['badges']:
        if b['ratio'] > 5.75:
            errors.append(f"for bred: {b['id']} {b['ratio']}")
    rank = {f['id']: i for i, f in enumerate(V7['filters'])}
    old_results = json.loads((ROOT / 'badges/reports/alternative-filename-results.json').read_text(encoding='utf-8'))['results']
    cases = [(r['case'], r['candidates']) for r in old_results]
    got6, got7 = check_v4.run(V6, cases), check_v4.run(V7, cases)
    diffs = 0
    for name, cands in cases:
        a, b = got6[name], got7[name]
        if b != sorted(b, key=rank.get):
            errors.append(f'{name}: feil rekkefølge {b}')
        added, removed = sorted(set(b) - set(a)), sorted(set(a) - set(b))
        if added or removed:
            diffs += 1
            print(f'  endret {name}: +{added} -{removed}  <- {cands[0][:90]!r}')
            if EXPECTED_DIFF.get(name) != (added, removed):
                errors.append(f'{name}: uventet endring +{added} -{removed}')

    got_new = check_v4.run(V7, [(n, [s]) for n, s, _, _ in NEW_CASES])
    for name, text, must, must_not in NEW_CASES:
        hits = set(got_new[name])
        if not must <= hits or hits & must_not:
            errors.append(f'{name}: {text!r} -> {got_new[name]}')
        else:
            print(f'  OK {name:10s} {", ".join(got_new[name]) or "(ingen)"}')

    print(f'\nGamle tilfeller: {len(cases)} (endret mot v6: {diffs}), nye tilfeller: {len(NEW_CASES)}')
    if errors:
        print('\nFEIL:'); [print('  ' + e) for e in errors]; sys.exit(1)
    print('Alt bestått.')


if __name__ == '__main__':
    check_v4.JAVA = sys.argv[1] if len(sys.argv) > 1 else 'java'
    main()
