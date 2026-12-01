"""Reproducibility check: sample/draw_signs.py gives the committed sample/signs/*.png.

Run by test/run_all.py (CI has no Pillow, so this is a local check). It redraws into a temporary directory and compares the
decoded images (size, mode, pixels), not the file bytes: PNG compression output can differ between Pillow builds.
"""
import pathlib, sys, tempfile
from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'sample'))
import draw_signs

committed = ROOT / 'sample' / 'signs'
bad = []
with tempfile.TemporaryDirectory() as tmp:
    out = pathlib.Path(tmp)
    draw_signs.main(out)
    names = sorted(p.name for p in out.glob('*.png'))
    if names != sorted(p.name for p in committed.glob('*.png')):
        bad.append(f'file lists differ: drawn {names}, committed {sorted(p.name for p in committed.glob("*.png"))}')
    for n in names:
        if not (committed / n).exists(): continue
        with Image.open(out / n) as a, Image.open(committed / n) as b:
            a.load(); b.load()
            if (a.size, a.mode) != (b.size, b.mode): bad.append(f'{n}: size or mode differs ({a.size} {a.mode} vs {b.size} {b.mode})')
            elif a.tobytes() != b.tobytes(): bad.append(f'{n}: pixels differ')
if bad:
    print('sample signs are not reproducible from sample/draw_signs.py (rerun it and commit the PNGs):\n  ' + '\n  '.join(bad))
    sys.exit(1)
print(f'sample signs: {len(names)} images match draw_signs.py (size, mode, pixels)')
