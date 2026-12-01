"""Draw the invented sign images of the Sample Rally into sample/signs/ (or into the directory given as the first argument).

Flat generic shapes with invented wording only: nothing here is traced from a real rally, road, place, or organisation.
Text uses Pillow's built-in default font so the output does not depend on a system font. The build never runs this script; it
zips the committed PNGs. test/run_all.py reruns it into a temporary directory and compares the decoded images (size, mode,
pixels) with the committed ones, because PNG compression output can differ between Pillow builds.
"""
import math, pathlib, sys
from PIL import Image, ImageDraw, ImageFont

BG = (244, 244, 240)
YELLOW = (255, 205, 0)
BLACK = (20, 20, 20)
WHITE = (255, 255, 255)
RED = (200, 30, 30)
GREEN = (0, 110, 60)
S = 240            # a diamond is S x S px


def font(size):
    return ImageFont.load_default(size=size)


def centered(d, xy, text, size, fill=BLACK, spacing=4):
    d.multiline_text(xy, text, font=font(size), fill=fill, anchor='mm', align='center', spacing=spacing)


def diamond():
    im = Image.new('RGB', (S, S), BG); d = ImageDraw.Draw(im)
    c = S // 2
    d.polygon([(c, 6), (S - 6, c), (c, S - 6), (6, c)], fill=BLACK)
    d.polygon([(c, 16), (S - 16, c), (c, S - 16), (16, c)], fill=YELLOW)
    return im, d


def checkmark():
    im, d = diamond()
    d.line([(78, 124), (108, 158), (166, 86)], fill=BLACK, width=18, joint='curve')
    return im


def cattle_guard():
    im, d = diamond()
    for k in range(5):                       # a grate: five bars across two rails
        x = 82 + k * 19
        d.rectangle([x, 88, x + 9, 152], fill=BLACK)
    d.rectangle([70, 80, 170, 88], fill=BLACK); d.rectangle([70, 152, 170, 160], fill=BLACK)
    return im


def curve_left():
    im, d = diamond()
    # an arrow that rises, then bends left
    path = [(138, 172), (138, 130)] + [(138 - 34 * (1 - math.cos(t / 10 * math.pi / 2)), 130 - 34 * math.sin(t / 10 * math.pi / 2)) for t in range(1, 11)]
    d.line(path, fill=BLACK, width=14, joint='curve')
    ex, ey = path[-1]
    d.polygon([(ex - 4, ey - 22), (ex - 4, ey + 22), (ex - 36, ey)], fill=BLACK)
    return im


def stop_ahead():
    im, d = diamond()
    c = S // 2; r = 52
    pts = [(c + r * math.cos(math.radians(22.5 + 45 * i)), c + r * math.sin(math.radians(22.5 + 45 * i))) for i in range(8)]
    d.polygon(pts, fill=RED)
    centered(d, (c, c), 'STOP', 26, WHITE)
    return im


def plaque_30():
    im = Image.new('RGB', (200, 150), BG); d = ImageDraw.Draw(im)
    d.rounded_rectangle([6, 6, 193, 143], radius=14, fill=BLACK)
    d.rounded_rectangle([14, 14, 185, 135], radius=9, fill=YELLOW)
    centered(d, (100, 62), '30', 64); centered(d, (100, 112), 'MPH', 30)
    return im


def regulatory(top, number, w=200, h=270):
    im = Image.new('RGB', (w, h), BG); d = ImageDraw.Draw(im)
    d.rounded_rectangle([6, 6, w - 7, h - 7], radius=14, fill=BLACK)
    d.rounded_rectangle([14, 14, w - 15, h - 15], radius=9, fill=WHITE)
    centered(d, (w // 2, 70), top, 36, spacing=6)
    centered(d, (w // 2, 190), number, 88)
    return im


def route_marker():
    im = Image.new('RGB', (280, 180), BG); d = ImageDraw.Draw(im)
    d.rounded_rectangle([6, 6, 273, 173], radius=16, fill=WHITE)
    d.rounded_rectangle([12, 12, 267, 167], radius=11, fill=GREEN)
    centered(d, (140, 60), 'COUNTY', 36, WHITE); centered(d, (140, 118), 'ROUTE 0000', 40, WHITE)
    return im


SIGNS = {
    'speed-limit-40.png': lambda: regulatory('SPEED\nLIMIT', '40'),
    'route-marker.png': route_marker,
    'checkmark.png': checkmark,
    'cattle-guard.png': cattle_guard,
    'curve-left.png': curve_left,
    'advisory-30.png': plaque_30,
    'stop-ahead.png': stop_ahead,
}


def main(out):
    out = pathlib.Path(out); out.mkdir(parents=True, exist_ok=True)
    for name, make in SIGNS.items():
        make().save(out / name, format='PNG')
        print('wrote', out / name)


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else pathlib.Path(__file__).resolve().parent / 'signs')
