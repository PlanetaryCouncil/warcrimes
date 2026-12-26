#!/usr/bin/env python3
"""Social-preview images (1200x630) for pages that lack a usable one, at img/share/<id>.jpg.

Needs Pillow and macOS fonts:  /usr/bin/python3 tools/share_cards.py   (then run tools/build.py)
A page gets a card when it has no image of its own, or when its image is square/portrait and link previews would crop it;
in that case the picture is shown whole beside the title. Pages with a landscape `share` or figure are left alone.
No third-party photos are used, so no card needs a photo credit. Existing cards are kept; pass --all to redraw them."""
import json, re, sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / 'img/share'
F = '/System/Library/Fonts/Supplemental/'
font = lambda name, size: ImageFont.truetype(F + name + '.ttf', size)
W, H, M = 1200, 630, 64
BG, INK, MUTED, RED = (20, 20, 22), (250, 248, 243), (176, 172, 164), (226, 48, 66)
SECTION = {'beyond': 'Beyond Gaza', 'main': 'The record', 'closers': 'The record', 'developing': 'Developing situation', 'docket': 'The docket', 'hamas': 'Hamas', 'hamas-politics': 'Hamas politics',
           'propaganda': 'Propaganda desk', 'framing': 'Framing and coverage'}

def wrap(d, text, f, width):
    lines, cur = [], ''
    for w in text.split():
        t = (cur + ' ' + w).strip()
        if d.textlength(t, font=f) <= width or not cur: cur = t
        else: lines.append(cur); cur = w
    return lines + [cur]

def fit(d, text, name, width, height, sizes, lead):
    for s in sizes:
        f = font(name, s); ls = wrap(d, text, f, width)
        if len(ls) * s * lead <= height and all(d.textlength(l, font=f) <= width for l in ls): return f, ls, s * lead
    raise ValueError('Text does not fit: ' + text)

def card(title, line, section, picture=None):
    c = Image.new('RGB', (W, H), BG); d = ImageDraw.Draw(c)
    right = W - M
    if picture:
        im = Image.open(picture).convert('RGB'); im.thumbnail((500, H - 2 * 36), Image.LANCZOS)
        x = W - 36 - im.width; c.paste(im, (x, (H - im.height) // 2)); right = x - 44
    width = right - M
    d.rectangle((0, 0, 14, H), fill=RED)
    d.text((M, 48), section.upper(), font=font('Arial Bold', 22), fill=RED)
    f, ls, step = fit(d, title, 'Georgia Bold', width, 230 if line else 400, range(76, 33, -2), 1.16)
    y = 98
    for l in ls: d.text((M, y), l, font=f, fill=INK); y += step
    if line:
        y += 22
        f, ls, step = fit(d, line, 'Georgia', width, H - 88 - y, range(38, 17, -1), 1.36)
        for l in ls: d.text((M, y), l, font=f, fill=MUTED); y += step
    d.text((M, H - 60), 'The War Crimes Safari', font=font('Arial Bold', 22), fill=INK)
    if not picture:
        t = 'warcrimes.planetarycouncil.org'; g = font('Arial', 22); d.text((W - M - d.textlength(t, font=g), H - 60), t, font=g, fill=MUTED)
    return c

def main():
    OUT.mkdir(exist_ok=True)
    home = json.loads((ROOT / 'tools/home.json').read_text()); cards = home['cards']
    basis = {p['id']: p.get('basis') or p.get('death') for p in home['israel']['people'] if p.get('id')}
    jobs = [('official-government-sources-exercise-extra-caution', 'Official government sources: exercise extra caution',
             'A party to the war, a $730 million public-diplomacy budget, and first accounts that changed. Hear the official case, then check it.', 'Read this first', None)]
    for x in json.loads((ROOT / 'data.json').read_text())['incidents']:
        src = x.get('share') or (x.get('figure') or {}).get('src')
        pic = ROOT / src.lstrip('/') if src else None
        if pic:
            w, h = Image.open(pic).size
            if w / h >= 1.45: continue  # already landscape
        c = cards.get(x['id'], {})
        title = re.sub(r'<[^>]+>', '', c.get('short') or x['title'])
        line = c.get('line') or basis.get(x['id']) or ''
        if x['section'] == 'docket': title = title.split(' — ')[0]  # name only: offices change, the image would not
        jobs.append((x['id'], title, None if pic else line, SECTION.get(x['section'], x['section'].capitalize()), pic))
    n = 0
    for id_, *a in jobs:
        out = OUT / f'{id_}.jpg'
        if out.exists() and '--all' not in sys.argv: continue
        card(*a).save(out, quality=88, optimize=True); n += 1
    print(f'{n} cards drawn, {len(jobs)} pages use one')

if __name__ == '__main__': main()
