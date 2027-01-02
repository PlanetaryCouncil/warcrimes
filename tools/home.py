"""Render the home page from tools/home.json + data.json into index.html (static HTML, no JS).
Every card: number + title, one image, one short paragraph. Each entry appears exactly once.
Blocks: <!-- HOME:MAIN --> (hero, developing, top 20 + 07B, 21-24, ten names), <!-- HOME:HAMAS -->, <!-- HOME:PROPAGANDA -->."""
import json, re
from html import escape as e
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
incidents = json.loads((ROOT / 'data.json').read_text())['incidents']
data = {d['id']: d for d in incidents}
home = json.loads((ROOT / 'tools/home.json').read_text())
CARDS = home['cards']
path = lambda d: d.get('slug') or d['id']
sec = lambda s: [d for d in incidents if d['section'] == s]
ESSENTIAL = home['essential'] + home['films']  # the essentials at the very top, in this order; they leave their own section's grid
rest_of = lambda s: [d for d in sec(s) if d['id'] not in ESSENTIAL]

# labels exactly as the incident pages show them (tools/build.py): stable numbers, 07B-style focus entries, L/D/H/P
LABEL = {}
top = [d for s in ('main', 'closers') for d in sec(s) if not d.get('subsection_of')]
n = max([d.get('number') or 0 for d in top], default=0)
for d in top:
    if d.get('number'): LABEL[d['id']] = f"{d['number']:02d}"
    else: n += 1; LABEL[d['id']] = f'{n:02d}'
for s, p in (('developing', 'L'), ('beyond', 'BG'), ('docket', 'D'), ('hamas', 'H'), ('propaganda', 'P'), ('courageous', 'C'), ('politics', 'IP'), ('hamas-politics', 'HP'), ('outrage', 'O'), ('weaponized', 'W')):
    for i, d in enumerate(sec(s)): LABEL[d['id']] = f'{p}{i + 1}'
for d in incidents:
    if d.get('subsection_of'): LABEL[d['id']] = LABEL[d['subsection_of']] + d.get('label_suffix', 'B')
for d in incidents:  # standalone category entries carry their own short `label`
    if d['id'] not in LABEL and d.get('label'): LABEL[d['id']] = d['label']
numbered = sorted([d for d in incidents if d['section'] in ('main', 'closers')], key=lambda d: LABEL[d['id']])  # 01 … 07, 07B, 08 … 24

def picture(d):
    if CARDS[d['id']].get('image') == 'none': return None  # deliberate: this entry's own picture would repeat another card's
    if CARDS[d['id']].get('image'): return CARDS[d['id']]['image']
    if d.get('share'): return d['share']
    if d.get('image'): return d['image']['src']
    if d.get('figure'): return d['figure']['src']
    return None

def card(d, eager=False, rank=None):
    c = CARDS[d['id']]
    src = picture(d)
    url = f'/{path(d)}/'
    media = f'<img src="{e(src)}" alt="" loading="{"eager" if eager else "lazy"}" decoding="async">' if src else ''
    if c.get('clip'):  # optional short silent loop; the still (image) shows until it plays, and instead of it for reduced motion
        media = (f'<video src="{e(c["clip"])}" poster="{e(src)}" autoplay muted loop playsinline disablepictureinpicture preload="none" loading="lazy" aria-hidden="true" tabindex="-1"></video>'
                 f'<img class="still" src="{e(src)}" alt="" loading="lazy" decoding="async">')
    return (f'<article class="hc{"" if src else " noimg"}" id="{e(d["id"])}">'
            f'<div class="hc-media{" hc-share" if (src or "").startswith("/img/share-") else ""}" data-n="{rank or LABEL[d["id"]]}">{media}</div>'
            f'<h3><span class="num">{rank or LABEL[d["id"]]}</span><a href="{url}">{e(c["short"])}</a></h3>'
            f'<p>{e(c["line"])}{f"""<span class="hc-file">On file as {LABEL[d["id"]]}</span>""" if rank else ""}</p></article>')

ranked = lambda ids, start: '<div class="hc-grid">\n' + '\n'.join(card(data[i], start == 1 and n < 3, start + n) for n, i in enumerate(ids)) + '\n</div>'
grid = lambda ds, eager=0: '<div class="hc-grid">\n' + '\n'.join(card(d, i < eager) for i, d in enumerate(ds)) + '\n</div>'

def person(i, p):
    docket = data.get(p.get('id', ''))
    name = f'<a href="/{path(docket)}/">{e(p["name"])}</a>' if docket else e(p['name'])
    return (f'<li><span class="tn-i">{i:02d}</span><div><div class="tn-name">{name}</div><div class="tn-role">{e(p["role"])}</div>'
            f'<p>{e(p.get("basis") or p.get("death"))} <a class="tn-src" href="{e(p["source"]["url"])}" target="_blank" rel="noopener">{e(p["source"]["label"])} ↗</a></p></div></li>')

def panel(key, cls):
    s = home[key]
    return (f'<section class="tn {cls}" aria-labelledby="tn-{key}"><h3 id="tn-{key}">{e(s["title"])}</h3><p class="tn-lede">{e(s["lede"])}</p>'
            f'<ol>{"".join(person(i + 1, p) for i, p in enumerate(s["people"]))}</ol></section>')

in_panel = {p.get('id') for p in home['israel']['people']}
docket_rest = [d for d in sec('docket') if d['id'] not in in_panel]
first20 = [d for d in numbered if int(LABEL[d['id']][:2]) <= 20 and d['id'] not in ESSENTIAL]
rest = [d for d in numbered if int(LABEL[d['id']][:2]) > 20 and d['id'] not in ESSENTIAL]
urls = {l['url'] for d in incidents for l in d['links']} | {d['wikipedia'] for d in incidents if d.get('wikipedia')} | {d['official']['url'] for d in incidents if d.get('official')}

MAIN = f'''<header id="top" class="home-head">
  <div class="overline">Planetary Council · Gaza, the West Bank &amp; beyond · 2023–2026</div>
  <h1>The War Crimes Safari</h1>
  <p class="sub">The most-documented record of war crimes we can build: one paragraph each on this page, and behind every card the full record — every source dated and named, every official excuse on file. Currently {len(incidents)} entries and {len(urls)} unique source URLs.</p>
  <p class="curation-note">No one can take in thousands of bloody, mutilated bodies and massacres. That is why we highlight the most researched, best-documented and most unambiguous war crimes here; for the full raw record, see <a href="https://archivegenocide.com/" target="_blank" rel="noopener">Archive Genocide ↗</a>.</p>
</header>
<div class="section" id="essential">
  <h2>Start here: 15 essential pieces of evidence</h2>
  <p class="sub">Short on time? See these first. Eleven stories, then four films.</p>
</div>
{ranked(home['essential'], 1)}
<div class="section" id="three-films">
  <h2>Films documenting the situation</h2>
  <p class="sub">Doctors who were there. Israeli insiders. Israeli soldiers. Former Palestinian detainees. In their own words.</p>
</div>
{ranked(home['films'], len(home['essential']) + 1)}
<div class="section" id="top20">
  <h2>Already researched: the rest of the Top 20</h2>
  <p class="sub">Each with its original number, which never changes. Missing a number? It’s in the essentials above.</p>
</div>
<span id="sec-incidents"></span>
{grid(first20)}
<div class="section developing" id="sec-developing">
  <h2>Candidates: still being researched</h2>
  <p class="sub">Events still unfolding, monitored as the record comes in. Claims here are dated and attributed and may change; each entry says when it was last checked, and every change is a public commit.</p>
</div>
{grid(sec('developing'))}
<div class="section" id="sec-beyond">
  <h2>Beyond Gaza</h2>
  <p class="sub">An apology first: we started with Gaza and stayed there. While Israel was striking Lebanon, we were not documenting it. There is always a new war crime around the corner, so this section covers alleged war crimes elsewhere, and we may go back for ones we missed. Already on file: <a href="#nepali-peacekeepers">BG1, four Nepali peacekeepers</a> (in the essentials above), and <a href="/doha-strike/">18, the strike on Doha, Qatar</a>.</p>
</div>
{grid(rest_of('beyond')) if rest_of('beyond') else ''}
<div class="section" id="sec-closers">
  <h2>The closers — stories you may not have heard, and the newest entries</h2>
  <p class="sub">Because everything became completely normalized. Looking for 22, the Rafah medics? It is now part of <a href="/doctors-under-fire/#rafah-paramedics">13, Doctors under fire</a>.</p>
</div>
{grid(rest)}
<div class="section" id="sec-framing">
  <h2>Framing and coverage</h2>
  <p class="sub">A separate category, outside the numbered record: how suffering is framed and reported, starting with Israeli trauma and suffering in the Gaza war, set against the suffering in Gaza itself.</p>
</div>
{grid(sec('framing'))}
<div class="section" id="sec-before-oct7">
  <h2>History didn't start on October 7th</h2>
  <p class="sub">What happened in Gaza and the West Bank before 7 October 2023. It starts with the front page of The Times on 3 January 2009, the day written into Bitcoin’s first block, and a reel posted on the 18th anniversary of Operation Cast Lead. Another entry covers Fatah leader Marwan Barghouti, held by Israel since 2002.</p>
</div>
{grid(sec('before-oct7'))}
<div class="section" id="ten-names">
  <h2>Ten names, two sides</h2>
  <p class="sub">The same question asked of both: who could be brought before a court of law? Each Israeli name opens its page on The Docket.</p>
</div>
<span id="sec-docket"></span>
<div class="tn-wrap">{panel('israel', 'il')}{panel('hamas', 'hm')}</div>
{('<p class="sub tn-more">Also on The Docket: ' + ', '.join(f'<a href="/{path(d)}/">{LABEL[d["id"]]} {e(CARDS[d["id"]]["short"])}</a> — {e(CARDS[d["id"]]["line"])}' for d in docket_rest) + '</p>') if docket_rest else ''}'''

def put(t, name, html):
    pat = re.compile(rf'<!-- HOME:{name} -->.*?<!-- /HOME:{name} -->', re.S)
    if not pat.search(t): raise SystemExit(f'index.html has no HOME:{name} block')
    return pat.sub(lambda m: f'<!-- HOME:{name} -->\n{html}\n<!-- /HOME:{name} -->', t)

idx = ROOT / 'index.html'
t = idx.read_text()
t = put(t, 'MAIN', MAIN)
t = put(t, 'HAMAS', grid(sec('hamas')))
t = put(t, 'PROPAGANDA', grid(sec('propaganda')))
t = put(t, 'COURAGEOUS', grid(rest_of('courageous')))
t = put(t, 'REPORTS', grid(sec('reports')))
t = put(t, 'POLITICS', grid(sec('politics')))
t = put(t, 'HAMASPOLITICS', grid(sec('hamas-politics')))
t = put(t, 'OUTRAGE', grid(sec('outrage')))
t = put(t, 'WEAPONIZED', grid(sec('weaponized')))
idx.write_text(t)
shown = re.findall(r'<article class="hc[^"]*" id="([^"]+)"', t)
assert len(shown) == len(set(shown)), 'an entry appears twice on the home page'
print('home: rendered', len(shown), 'cards, each once')
