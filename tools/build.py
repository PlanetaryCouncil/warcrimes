#!/usr/bin/env python3
"""Generate one static page per incident at /<id>/index.html, plus sitemap.xml and robots.txt.

Run after editing data.json:  python3 tools/build.py
"""
import json, html, re, shutil, subprocess, datetime
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent.parent
SITE = 'https://warcrimes.planetarycouncil.org'
data = json.loads((ROOT / 'data.json').read_text())
incidents = data['incidents']
e = lambda s: html.escape(str(s or ''), quote=True)
path = lambda d: d.get('slug') or d['id']
is_fa = lambda u: 'forensic-architecture.org' in u
favicon = lambda u: f'https://www.google.com/s2/favicons?domain={urlparse(u).hostname}&sz=64'
host = lambda u: (urlparse(u).hostname or '').removeprefix('www.')

def git(*args):
    return subprocess.run(['git', *args], cwd=ROOT, capture_output=True, text=True).stdout

def last_updated():
    """Date each incident's entry last changed: the oldest run of commits, counting back from HEAD, in which
    the entry equals what is in data.json now. Uncommitted edits count as today."""
    today = datetime.date.today().isoformat()
    sig = lambda d: json.dumps({k: v for k, v in d.items() if k != 'number'}, sort_keys=True)  # a stable number is bookkeeping, not an edit
    want = {d['id']: sig(d) for d in incidents}
    out, open_ids = {i: today for i in want}, set(want)
    for line in git('log', '--format=%H %cs', '--', 'data.json').split('\n'):
        if not line or not open_ids: break
        sha, date = line.split()
        try: then = {d['id']: sig(d) for d in json.loads(git('show', f'{sha}:data.json'))['incidents']}
        except ValueError: continue
        for i in list(open_ids):
            if then.get(i) == want[i]: out[i] = date
            else: open_ids.discard(i)
    return out
UPDATED = last_updated()
def first_published():
    """Date each incident first appeared in data.json (the day its page was first published), from git history."""
    ids = {d['id'] for d in incidents}
    out = {}
    for line in git('log', '--reverse', '--format=%H %cs', '--', 'data.json').split('\n'):
        if not line or len(out) == len(ids): break
        sha, date = line.split()
        try: then = {d['id'] for d in json.loads(git('show', f'{sha}:data.json'))['incidents']}
        except (ValueError, KeyError): continue
        for i in then & ids: out.setdefault(i, date)
    return out
PUBLISHED = first_published()
import hashlib
CSS = '/site.css?v=' + hashlib.sha256((ROOT / 'site.css').read_bytes()).hexdigest()[:8]  # cache-bust on every stylesheet change
file_updated = lambda f: (git('log', '-1', '--format=%cs', '--', f).strip() if not git('status', '--porcelain', '--', f).strip() else '') or datetime.date.today().isoformat()
nice_date = lambda iso: datetime.date.fromisoformat(iso).strftime('%-d %b %Y')

def labels():
    # main/closers numbers are stable: an explicit `number` is kept forever; an entry without one takes the next free number
    out = {}
    top = [d for sec in ('main', 'closers') for d in incidents if d['section'] == sec and not d.get('subsection_of')]
    used = [d['number'] for d in top if d.get('number')]
    if len(used) != len(set(used)):
        raise ValueError('Duplicate incident number in data.json')
    n = max(used, default=0)
    for d in top:
        if d.get('number'): out[d['id']] = f"{d['number']:02d}"
        else: n += 1; out[d['id']] = f'{n:02d}'
    for sec, p in (('developing', 'L'), ('beyond', 'BG'), ('docket', 'D'), ('hamas', 'H'), ('propaganda', 'P'), ('courageous', 'C'), ('politics', 'IP'), ('hamas-politics', 'HP'), ('outrage', 'O'), ('weaponized', 'W')):
        for i, d in enumerate([d for d in incidents if d['section'] == sec]): out[d['id']] = f'{p}{i + 1}'
    for d in incidents:  # standalone category entries carry their own short `label` (e.g. "Framing") instead of a number
        if d['id'] not in out and d.get('label'): out[d['id']] = d['label']
    for d in incidents:
        if d.get('subsection_of'):
            parent = next((p for p in incidents if p['id'] == d['subsection_of']), None)
            suffix = d.get('label_suffix', 'B')
            if not parent or parent.get('subsection_of') or parent['section'] != d['section'] or d['section'] not in ('main', 'closers'):
                raise ValueError(f"Invalid parent for subsection {d['id']}")
            if not re.fullmatch(r'[A-Z]', suffix):
                raise ValueError(f"Invalid label suffix for subsection {d['id']}")
            label = out[parent['id']] + suffix
            if label in out.values():
                raise ValueError(f"Duplicate subsection label {label}")
            out[d['id']] = label
    return out
LABEL = labels()
def _order_key(d):
    sec = ['developing', 'main', 'closers', 'beyond', 'docket', 'hamas', 'propaganda', 'courageous', 'politics', 'hamas-politics', 'outrage', 'weaponized', 'before-oct7', 'framing', 'reports'].index(d['section'])  # standalone category pages come last in the pager chain
    if d['section'] in ('main', 'closers'):  # numbered entries: walk them by their stable number (07, 07B, 08 …), whichever list they sit in
        return (1, LABEL[d['id']], 0)
    return (sec, '', incidents.index(d))
ORDER = sorted(incidents, key=_order_key)
SECTION_NAME = {'weaponized': 'Weaponized antisemitism', 'beyond': 'Beyond Gaza', 'framing': 'Framing and coverage', 'developing': 'Developing situation', 'main': 'Incidents', 'closers': 'Closers', 'docket': 'The Docket', 'hamas': 'Hamas', 'propaganda': 'Propaganda desk', 'courageous': 'Courageous reporting', 'politics': 'Israeli Politics', 'hamas-politics': 'Hamas politics', 'outrage': 'Things that cause outrage (or make you think, one way or another)', 'before-oct7': 'History didn\'t start on October 7th', 'reports': 'The Reports'}
SECTION_ANCHOR = {'weaponized': '#sec-weaponized', 'beyond': '#sec-beyond', 'framing': '#sec-framing', 'developing': '#sec-developing', 'main': '#top', 'closers': '#sec-closers', 'docket': '#sec-docket', 'hamas': '#sec-hamas', 'propaganda': '#sec-propaganda', 'courageous': '#sec-courageous', 'politics': '#sec-israeli-politics', 'hamas-politics': '#sec-hamas-politics', 'outrage': '#sec-outrage', 'before-oct7': '#sec-before-oct7', 'reports': '#sec-reports'}

def plain(s): return re.sub(r'<[^>]+>', '', s)
def first_sentence(s):
    s = plain(s); m = re.match(r'(.{80,300}?[.!?])\s', s)
    return (m.group(1) if m else s[:297] + '…')


# X handles for outlets we're confident about; anything else falls back to the outlet name
HANDLES = {
    'aljazeera.com': '@AJEnglish', 'cnn.com': '@CNN', 'bbc.co.uk': '@BBCWorld', 'bbc.com': '@BBCWorld',
    'nytimes.com': '@nytimes', 'washingtonpost.com': '@washingtonpost', 'theguardian.com': '@guardian',
    'reuters.com': '@Reuters', 'apnews.com': '@AP', 'nbcnews.com': '@NBCNews', 'cbsnews.com': '@CBSNews',
    'abcnews.go.com': '@ABC', 'npr.org': '@NPR', 'latimes.com': '@latimes', 'wsj.com': '@WSJ', 'time.com': '@TIME',
    'axios.com': '@axios', 'politico.com': '@politico', 'ft.com': '@FT', 'economist.com': '@TheEconomist',
    'middleeasteye.net': '@MiddleEastEye', 'independent.co.uk': '@Independent', 'telegraph.co.uk': '@Telegraph',
    'news.sky.com': '@SkyNews', 'haaretz.com': '@haaretzcom', 'timesofisrael.com': '@TimesofIsrael',
    'ynetnews.com': '@ynetnews', 'jpost.com': '@Jerusalem_Post', 'thejc.com': '@JewishChron', '972mag.com': '@972mag',
    'france24.com': '@France24_en', 'dw.com': '@dwnews', 'cbc.ca': '@CBCNews', 'thedailybeast.com': '@thedailybeast',
    'foxnews.com': '@FoxNews', 'theintercept.com': '@theintercept', 'propublica.org': '@ProPublica',
    'electronicintifada.net': '@intifada', 'mondoweiss.net': '@Mondoweiss', 'dropsitenews.com': '@DropSiteNews',
    'trtworld.com': '@trtworld', 'newarab.com': '@The_NewArab', 'commondreams.org': '@commondreams',
    'forensic-architecture.org': '@ForensicArchi', 'volkskrant.nl': '@volkskrant', 'forward.com': '@jdforward',
    'jta.org': '@JTAnews', 'cjr.org': '@CJR', 'hrw.org': '@hrw', 'amnesty.org': '@amnesty', 'ohchr.org': '@UNHumanRights',
    'icrc.org': '@ICRC', 'msf.org': '@MSF', 'who.int': '@WHO', 'unrwa.org': '@UNRWA', 'cpj.org': '@pressfreedom',
    'rsf.org': '@RSF_inter', 'honestreporting.com': '@HonestReporting',
}
def handle(l):
    u = urlparse(l['url']); h = (u.hostname or '').removeprefix('www.').removeprefix('edition.').removeprefix('m.')
    if h in ('x.com', 'twitter.com'):
        seg = u.path.strip('/').split('/')[0]
        if seg: return '@' + seg
    for k, v in HANDLES.items():
        if h == k or h.endswith('.' + k): return v
    return l['source']

# Source stance. Default is mainstream; a link may override with "stance" in data.json.
ISRAELI_GOV_HOSTS = ('idf.il', 'gov.il', 'mfa.gov.il', 'terrorism-info.org.il')
ISRAELI_GOV_X = {'idf', 'idfonline', 'netanyahu', 'orenmarmorstein', 'ltc_ariella', 'israelmfa', 'israel', 'israelipm', 'idfspokesperson', 'avichayadraee', 'israelingeneva', 'cogatonline', 'captainella1'}
PRO_ISRAEL_HOSTS = ('aipac.org', 'henryjacksonsociety.org', 'honestreporting.com', 'honestreporting.ca', 'washingtoninstitute.org', 'algemeiner.com', 'camera.org', 'ngo-monitor.org', 'jns.org', 'worldisraelnews.com', 'unwatch.org', 'israellycool.com', 'stopantisemitism.org')
PRO_ISRAEL_X = {'gazawood1', 'camera4truth', 'stopantisemites'}
PRO_PAL_HOSTS = ('mondoweiss.net', 'electronicintifada.net', 'palestinechronicle.com', 'middleeastmonitor.com', 'alhaq.org', 'euromedmonitor.org', 'palestine-studies.org', 'hindrajabfoundation.org', 'wafa.ps', 'qudsnen.co')
PRO_PAL_X = {'mondoweiss', 'qudsnen', 'euromedhr'}
GAZA_GOV_HOSTS = ('shehabnews.com', 'alresalah.news')
STANCES = {
    'mainstream': ('Mainstream, international, UN & NGO', ''),
    'pro-palestinian': ('Palestinian & pro-Palestinian', ' (pro-Palestinian)'),
    'gaza-gov': ('Gaza authorities (Hamas-run) & Hamas-aligned media', ' (Hamas-aligned)'),
    'israeli-gov': ('Israeli government & military', ' (Israeli gov)'),
    'pro-israel': ('Pro-Israel advocacy', ' (pro-Israel)'),
}
def stance(l):
    if l.get('stance'): return l['stance']
    u = urlparse(l['url']); h = (u.hostname or '').removeprefix('www.')
    acct = u.path.strip('/').split('/')[0].lower() if h in ('x.com', 'twitter.com', 'facebook.com') else ''
    on = lambda hosts: any(h == x or h.endswith('.' + x) for x in hosts)
    if on(ISRAELI_GOV_HOSTS) or acct in ISRAELI_GOV_X: return 'israeli-gov'
    if on(PRO_ISRAEL_HOSTS) or acct in PRO_ISRAEL_X: return 'pro-israel'
    if on(GAZA_GOV_HOSTS): return 'gaza-gov'
    if on(PRO_PAL_HOSTS) or acct in PRO_PAL_X: return 'pro-palestinian'
    if l.get('tag') == 'propaganda': return 'pro-israel'
    return 'mainstream'
META_CACHE = json.loads((ROOT / 'tools' / 'meta_cache.json').read_text()) if (ROOT / 'tools' / 'meta_cache.json').exists() else {}

def tweet_line(l):
    tag = STANCES[stance(l)][1] + (' (propaganda)' if l.get('tag') == 'propaganda' else '')
    head = l.get('headline')
    return f'{handle(l)}{tag}: {l["url"]}' + (f' — {head}' if head else '')

def row(i, l):
    head = l.get('headline') or ''
    gd = '<span class="host" title="Headline as indexed by the GDELT Project; the publisher blocked direct retrieval, so punctuation may differ from the original.">(GDELT)</span>' if l.get('headline_via') == 'gdelt' else ('<span class="host" title="Title as recorded in the Wikipedia citation; the publisher blocked direct retrieval.">(via Wikipedia)</span>' if l.get('headline_via') == 'wikipedia' else '')
    h = (f'<a href="{e(l["url"])}" target="_blank" rel="noopener">{e(head)}</a>{gd}' if head
         else (f'<a href="{e(l["url"])}" target="_blank" rel="noopener">{e(l["label"])}</a><span class="host">(link description)</span>' if l.get('label')
               else f'<a href="{e(l["url"])}" target="_blank" rel="noopener"><span class="nohead">headline not retrieved</span></a><span class="host">{e(host(l["url"]))}</span>'))
    date = l.get('published') or '—'
    if l.get('tag') == 'propaganda':
        h += '<span class="tag-prop" title="Cited as an example of denial, not as evidence">propaganda</span>'
    return (f'<tr class="{"fa" if is_fa(l["url"]) else ""}{" prop" if l.get("tag") == "propaganda" else ""}"><td class="d">{e(date)}</td>'
            f'<td class="p"><img src="{favicon(l["url"])}" alt="" loading="lazy">{e(l["source"])}</td><td class="h">{h}</td>'
            f'<td class="x"><button class="cp" type="button" data-tweet="{e(tweet_line(l))}" title="Copy as tweet" aria-label="Copy as tweet">𝕏</button></td></tr>')

def page(d, prev, nxt):
    links = d['links']
    fa = [l for l in links if is_fa(l['url'])]
    rest = sorted([l for l in links if not is_fa(l['url'])], key=lambda l: (not l.get('published'), l.get('published') or ''))
    ordered = fa + rest
    off = d.get('official')
    machine_links = [l for l in ordered if stance(l) in ('israeli-gov', 'pro-israel')]
    if off and off['url'] not in {l['url'] for l in links}:
        m = META_CACHE.get(off['url'], {})
        machine_links.insert(0, {'url': off['url'], 'source': 'Official response', 'headline': m.get('headline') or off['label'],
                                 'published': m.get('published', ''), 'stance': 'israeli-gov'})
    record_links = [l for l in ordered if stance(l) not in ('israeli-gov', 'pro-israel')]
    def group_rows(ls, keys):
        out = ''
        for k in keys:
            g = [l for l in ls if stance(l) == k]
            if g:
                out += f'<tr class="grp"><td colspan="4">{STANCES[k][0]} · {len(g)}</td></tr>' + ''.join(row(0, l) for l in g)
        return out
    record_rows = group_rows(record_links, ('mainstream', 'pro-palestinian', 'gaza-gov'))
    machine_rows = group_rows(machine_links, ('israeli-gov', 'pro-israel'))
    machine = f'''<section class="record machine">
    <h2>Official government sources — {len(machine_links)} {"source" if len(machine_links) == 1 else "sources"}</h2>
    <p class="sub"><a href="/official-government-sources-exercise-extra-caution/"><b>Exercise extra caution.</b></a> The Israeli government's own statements and the pro-Israel advocacy that amplifies them, kept apart from the record above. Israel is a party to the war, its public-diplomacy budget roughly quintupled to $730 million in 2026, and its first accounts of several incidents here were later contradicted — so read them as one side's case, and check them. Labels describe each source's stance; <b>propaganda</b> marks what we cite as an example of denial, not as evidence.</p>
    <table class="sources">
      <thead><tr><th>Date</th><th>Publication</th><th>Headline</th><th></th></tr></thead>
      <tbody>{machine_rows}</tbody>
    </table>
  </section>''' if machine_links else ''
    dated = sum(1 for l in record_links if l.get('published'))
    url = f'{SITE}/{path(d)}/'
    desc = first_sentence(d['summary'])
    title = f'{plain(d["title"])} — War Crimes Safari'
    published = min(PUBLISHED.get(d['id'], UPDATED[d['id']]), UPDATED[d['id']])
    ld = {'@context': 'https://schema.org', '@type': 'Article', 'headline': plain(d['title'])[:110], 'description': desc,
          'url': url, 'mainEntityOfPage': {'@type': 'WebPage', '@id': url},
          'isPartOf': {'@type': 'WebSite', 'name': 'The War Crimes Safari', 'url': SITE + '/'},
          'inLanguage': 'en', 'datePublished': published, 'dateModified': UPDATED[d['id']],
          'citation': [l['url'] for l in ordered] + ([d['wikipedia']] if d.get('wikipedia') else [])}
    fig = d.get('figure')
    if d['id'] == 'marwan-barghouti':
        ld.update({'author': {'@type': 'Organization', 'name': 'Planetary Council', 'url': 'https://planetarycouncil.org/'},
                   'publisher': {'@type': 'Organization', 'name': 'Planetary Council', 'url': 'https://planetarycouncil.org/'},
                   'articleSection': SECTION_NAME[d['section']],
                   'about': {'@type': 'Person', 'name': 'Marwan Barghouti', 'sameAs': 'https://en.wikipedia.org/wiki/Marwan_Barghouti'},
                   'keywords': ['Marwan Barghouti', 'Fatah', 'Second Intifada', 'Palestinian prisoners', 'Israel Prison Service']})
    # share (optional) is a social-preview image only; otherwise the poster doubles as the preview
    # img/share/<id>.jpg (tools/share_cards.py) exists only where the page has no landscape picture of its own
    auto = f'/img/share/{d["id"]}.jpg'
    og_src = auto if (ROOT / auto[1:]).exists() else d.get('share') or (fig and fig['src'])
    if not og_src: print(f'warning: no preview image for {d["id"]}: run /usr/bin/python3 tools/share_cards.py')
    if og_src: ld['image'] = SITE + og_src
    og_image = (f'<meta property="og:image" content="{SITE}{og_src}">\n<meta name="twitter:card" content="summary_large_image">'
                if og_src else '<meta name="twitter:card" content="summary">')
    # figure is the poster and social preview; figures (optional) adds more posters below it
    figure = ''.join(f'<figure class="poster"><h2>{e(f["title"])}</h2><a href="{f["src"]}"><img src="{f["src"]}" alt="{e(f["alt"])}" loading="lazy"></a>'
              f'<figcaption>{e(f["caption"])}' + (f' <a href="{e(f["credit"]["url"])}" target="_blank" rel="noopener">{e(f["credit"]["label"])}</a>' if f.get('credit') else '')
              + '</figcaption></figure>' for f in ([fig] if fig else []) + d.get('figures', []))
    vid = d.get('video')
    video = (f'<figure class="poster"' + (f' id="{e(vid["id"])}"' if vid.get('id') else '') + f'><h2>{e(vid["title"])}</h2><video controls preload="none" playsinline poster="{vid["poster"]}" src="{vid["src"]}"></video>'
             f'<figcaption>{e(vid["caption"])}' + (f' <a href="{e(vid["credit"]["url"])}" target="_blank" rel="noopener">{e(vid["credit"]["label"])}</a>' if vid.get('credit') else '')
             + '.</figcaption></figure>') if vid else ''
    # optional hero: raw HTML block shown right under the title (a headline stat)
    # optional dossier: [{heading, html?, table?{cols, rows}, placement?}] — profile sections for organisation pages
    # placement "after_record" hangs a section after the sources table, before the pager
    def dossier_section(s):
        return (
            f'<section class="dossier"' + (f' id="{e(s["id"])}"' if s.get("id") else '') + f'><h2>{s["heading"]}</h2>' + (s.get('html') or '')
            + ((f'<div class="tw"><table class="facts"><thead><tr>' + ''.join(f'<th>{c}</th>' for c in s['table']['cols']) + '</tr></thead><tbody>'
                + ''.join('<tr>' + ''.join(f'<td>{c}</td>' for c in r) + '</tr>' for r in s['table']['rows']) + '</tbody></table></div>'
                + (f'<p class="sub">{s["table"]["note"]}</p>' if s['table'].get('note') else '')) if s.get('table') else '')
            + '</section>'
        )
    sections = d.get('dossier', [])
    dossier = ''.join(dossier_section(s) for s in sections if s.get('placement') != 'after_record')
    dossier_after = ''.join(dossier_section(s) for s in sections if s.get('placement') == 'after_record')
    # monitor (optional): {status, last_checked, note} — a live banner for entries in the developing section
    mon = d.get('monitor')
    monitor = ('\n  ' + f'<div class="monitor"><span class="live">● {e(mon["status"])}</span> Last checked {e(mon["last_checked"])}.'
               + (f' {e(mon["note"])}' if mon.get('note') else '') + '</div>') if mon else ''
    score = ''
    if d['section'] in ('main', 'closers') and d.get('scoreboard', True):  # "scoreboard": false hides the satirical scoreboard on entries it does not fit
        score = f'''<div class="score" title="The scoreboard is satire. The facts in it are not.">
      <span>⚑ Excuse: {"on file" if d.get("official") else "none offered"}</span>
      <span>🕊 Response: condemnation &amp; concern</span><span>⚖ Sanctions: none</span><span>✈ Arms exports: uninterrupted</span></div>'''
    off = d.get('official')
    official = (f'<div class="official"><b>{off.get("flag", "🇮🇱")} Official response</b>'
                f'<a href="{e(off["url"])}" target="_blank" rel="noopener">{e(off["label"])}</a></div>') if off else ''
    wiki = (f'<div class="wiki"><b>Wikipedia</b><a href="{e(d["wikipedia"])}" target="_blank" rel="noopener">'
            f'{e(host(d["wikipedia"]))}{e(urlparse(d["wikipedia"]).path)}</a></div>') if d.get('wikipedia') else ''
    record_section = '' if not (record_links or machine_links) else f'''<section class="record">
    <h2>The record — {len(record_links)} sources</h2>
    <p class="sub">Date, publication and headline for each source, as the source itself published them, grouped by stance. {"Forensic Architecture is pinned first; the rest" if fa else "Sorted"} by publication date. {dated} of {len(record_links)} dated; a blank means the publisher's page didn't expose it, and we don't guess.</p>
    <div class="tweetbar"><button class="cpall" type="button" data-head="{e(plain(d['title']))}&#10;{url}">𝕏 Copy all as tweet</button><span class="cpmsg" aria-live="polite"></span></div>
    <table class="sources">
      <thead><tr><th>Date</th><th>Publication</th><th>Headline</th><th></th></tr></thead>
      <tbody>
      {record_rows}
      </tbody>
    </table>
  </section>'''

    pager = '<nav class="pager">' + (f'<a href="/{path(prev)}/">← {LABEL[prev["id"]]} {e(plain(prev["title"]))}</a>' if prev else '<span></span>') + \
            (f'<a href="/{path(nxt)}/" style="text-align:right">{LABEL[nxt["id"]]} {e(plain(nxt["title"]))} →</a>' if nxt else '<span></span>') + '</nav>'
    return f'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)}</title>
<meta name="description" content="{e(desc)}">
<link rel="canonical" href="{url}">
<meta property="og:type" content="article">
<meta property="article:published_time" content="{published}">
<meta property="article:modified_time" content="{UPDATED[d['id']]}">
<meta property="og:site_name" content="The War Crimes Safari">
<meta property="og:title" content="{e(plain(d['title']))}">
<meta property="og:description" content="{e(desc)}">
<meta property="og:url" content="{url}">
{og_image}
<link rel="stylesheet" href="{CSS}">
<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>
</head>
<body>
<nav id="topnav">
  <a class="brand" href="/" style="opacity:1">War Crimes Safari</a>
  <a href="/#essential">Essentials</a>
  <a href="/#top20">Top 20</a>
  <a href="/#sec-developing">Developing</a>
  <a href="/#sec-beyond">Beyond Gaza</a>
  <a href="/#sec-closers">Closers</a>
  <a href="/#sec-docket">Docket</a>
  <a href="/#sec-hamas">Hamas</a>
  <a href="/#sec-propaganda">Propaganda</a>
  <a href="/#sec-courageous">Courageous</a>
  <a href="/#sec-reports">The Reports</a>
  <a href="/#sec-israeli-politics">Israeli Politics</a>
  <a href="/#sec-hamas-politics">Hamas politics</a>
  <a href="/#sec-outrage">Outrage</a>
  <a href="/#sec-weaponized">Weaponized</a>
  <a href="/#sec-before-oct7">Before Oct 7</a>
  <a href="/talking-about-war-crimes-is-not-antisemitic/">Not antisemitic</a>
  <a href="/al-ahli.html">Contested</a>
  <a href="https://planetarycouncil.org/publications/psychology-of-war-crimes-and-genocide.pdf" target="_blank" rel="noopener">Psychology ↗</a>
</nav>
<main class="page">
  <nav class="crumbs" aria-label="Breadcrumb"><a href="/">War Crimes Safari</a> › <a href="/{SECTION_ANCHOR[d['section']]}">{SECTION_NAME[d['section']]}</a> › {LABEL[d['id']]}</nav>
  <article>
  <h1><span class="num">{LABEL[d['id']]}</span>{d['title']}</h1>
  <div class="meta">{d['date']} · <span class="updated">Last updated <time datetime="{UPDATED[d['id']]}">{nice_date(UPDATED[d['id']])}</time></span></div>
  {d.get('hero') or ''}
  {'<ul class="why">' + ''.join(f'<li>{b}</li>' for b in d['bullets']) + '</ul>' if d.get('bullets') else ''}{(chr(10)+'  '+f'<div class="notice" style="margin-top:1.1rem">{d["notice"]}</div>') if d.get('notice') else ''}
  <p class="lede">{d['summary']}</p>
  {f'<div class="comment">{d["comment"]}</div>' if d.get('comment') else ''}
  {f'<div class="verify">⚠ {d["verify"]}</div>' if d.get('verify') else ''}{monitor}
{('  ' + official) if official else ''}
  {wiki}
  {score}
  {video}
  {figure}
  {dossier}
  {record_section}
{('  ' + machine) if machine else ''}{('\n  ' + dossier_after) if dossier_after else ''}
  </article>
  {pager}
  <footer>Permalink: <a href="{url}">{url}</a> · Data: <a href="/data.json">data.json</a> · Corrections: <a href="https://github.com/PlanetaryCouncil/warcrimes/issues" target="_blank" rel="noopener">open an issue</a> · <a href="https://projectumbrellaa.com/" target="_blank" rel="noopener">Project Umbrella ↗</a> · <a href="https://archivegenocide.com/" target="_blank" rel="noopener">Archive Genocide ↗</a> · <a href="https://www.gazaindex.org/" target="_blank" rel="noopener">GazaIndex ↗</a> · <a href="https://www.gazagenocide.org/" target="_blank" rel="noopener">Gaza Genocide Center ↗</a></footer>
</main>
<script src="/copy.js"></script>
</body>
</html>
'''

STATIC_PAGES = ('talking-about-war-crimes-is-not-antisemitic', 'antisemitism-weaponized', 'official-government-sources-exercise-extra-caution')  # hand-written pages listed in the sitemap
def reader_markup(t, published):
    """Idempotent: wrap a hand-written article page's content in <article>, make the breadcrumb a <nav>,
    and complete its Article metadata (datePublished, mainEntityOfPage, article:published_time)."""
    if '<main class="page">' not in t or '<article>' in t: return t
    t = t.replace('<div class="crumbs">', '<nav class="crumbs" aria-label="Breadcrumb">', 1)
    t = re.sub(r'(<nav class="crumbs".*?</)div>', r'\1nav>\n  <article>', t, count=1, flags=re.S)
    t = re.sub(r'\n(\s*)<nav class="pager">', r'\n  </article>\n\1<nav class="pager">', t, count=1)
    m = re.search(r'<time datetime="(\d{4}-\d{2}-\d{2})"', t)
    modified = m.group(1) if m else published
    published = min(published, modified)
    if 'article:published_time' not in t and '<meta property="og:type" content="article">' in t:
        t = t.replace('<meta property="og:type" content="article">',
                      f'<meta property="og:type" content="article">\n<meta property="article:published_time" content="{published}">\n<meta property="article:modified_time" content="{modified}">', 1)
    def fix_ld(mm):
        try: ld = json.loads(mm.group(2))
        except ValueError: return mm.group(0)
        if ld.get('@type') not in ('Article', 'NewsArticle'): return mm.group(0)
        new = {}
        for k, v in ld.items():
            new[k] = v
            if k == 'url':
                new.setdefault('mainEntityOfPage', {'@type': 'WebPage', '@id': v})
        if ld.get('url'): new.setdefault('mainEntityOfPage', {'@type': 'WebPage', '@id': ld['url']})
        new.setdefault('inLanguage', 'en')
        new.setdefault('datePublished', published)
        new.setdefault('dateModified', modified)
        return mm.group(1) + json.dumps(new, ensure_ascii=False, separators=(',', ':')) + mm.group(3)
    return re.sub(r'(<script type="application/ld\+json">)(.*?)(<\/script>)', fix_ld, t, count=1, flags=re.S)

STATIC_DIRS = ('talking-about-war-crimes-is-not-antisemitic', 'antisemitism-weaponized', 'official-government-sources-exercise-extra-caution', 'img', 'video', 'archive', 'sde-teiman-riots')  # short link /sde-teiman-riots/ redirects to 09  # hand-written pages and assets, never cleaned up

# entries merged into another page: old address -> (entry id, section on that page). The old address redirects; its number is retired, not reused
MERGED = {'rafah-paramedics': ('doctors-under-fire', 'rafah-paramedics')}

def main():
    ids = {d['id'] for d in incidents} | {path(d) for d in incidents} | set(MERGED)
    # remove pages for incidents that no longer exist (only dirs we generated: they contain a marker-free index.html next to nothing else)
    for p in ROOT.iterdir():
        if p.is_dir() and (p / 'index.html').exists() and p.name not in ids and p.name not in ('tools', '.git', '.claude') + STATIC_DIRS:
            if 'War Crimes Safari' in (p / 'index.html').read_text(): shutil.rmtree(p)
    for i, d in enumerate(ORDER):
        out = ROOT / path(d); out.mkdir(exist_ok=True)
        (out / 'index.html').write_text(page(d, ORDER[i - 1] if i else None, ORDER[i + 1] if i + 1 < len(ORDER) else None))
        if path(d) != d['id']:  # keep the short URL working: redirect to the keyword URL
            old = ROOT / d['id']; old.mkdir(exist_ok=True)
            target = f'/{path(d)}/'
            # link previews are read from the short URL itself, so copy the page's og:/twitter: tags onto the redirect
            og = ''.join(re.findall(r'<meta (?:property="og:|name="twitter:)[^>]*>', (out / 'index.html').read_text()))
            (old / 'index.html').write_text(f'<!doctype html><meta charset="utf-8"><title>War Crimes Safari — moved</title>{og}'
                f'<link rel="canonical" href="{SITE}{target}"><meta name="robots" content="noindex">'
                f'<meta http-equiv="refresh" content="0; url={target}"><script>location.replace("{target}"+location.hash)</script>'
                f'<a href="{target}">{e(plain(d["title"]))}</a>\n')
    for gone, (into, anchor) in MERGED.items():
        d = next(x for x in incidents if x['id'] == into); page_url = f'/{path(d)}/'; target = f'{page_url}#{anchor}'
        og = ''.join(re.findall(r'<meta (?:property="og:|name="twitter:)[^>]*>', (ROOT / path(d) / 'index.html').read_text()))
        old = ROOT / gone; old.mkdir(exist_ok=True)
        (old / 'index.html').write_text(f'<!doctype html><meta charset="utf-8"><title>War Crimes Safari — moved</title>{og}'
            f'<link rel="canonical" href="{SITE}{page_url}"><meta name="robots" content="noindex">'
            f'<meta http-equiv="refresh" content="0; url={target}"><script>location.replace("{target}")</script>'
            f'<a href="{target}">{e(plain(d["title"]))}</a>\n')
    # short link for 09 (Sde Teiman riots): /sde-teiman-riots/ redirects to the 09 page
    d = next(x for x in incidents if x['id'] == 'right-to-rape'); out = ROOT / path(d)
    old = ROOT / 'sde-teiman-riots'; old.mkdir(exist_ok=True)
    target = f'/{path(d)}/'
    # link previews are read from the short URL itself, so copy the page's og:/twitter: tags onto the redirect
    og = ''.join(re.findall(r'<meta (?:property="og:|name="twitter:)[^>]*>', (out / 'index.html').read_text()))
    (old / 'index.html').write_text(f'<!doctype html><meta charset="utf-8"><title>War Crimes Safari — moved</title>{og}'
        f'<link rel="canonical" href="{SITE}{target}"><meta name="robots" content="noindex">'
        f'<meta http-equiv="refresh" content="0; url={target}"><script>location.replace("{target}"+location.hash)</script>'
        f'<a href="{target}">{e(plain(d["title"]))}</a>\n')
    for f in ['index.html'] + [f'{x}/index.html' for x in STATIC_PAGES]:  # hand-written pages share the stylesheet
        fp = ROOT / f; t = fp.read_text(); n = re.sub(r'href="/?site\.css(\?v=\w+)?"', f'href="{CSS}"', t)
        if f != 'index.html':
            added = git('log', '--diff-filter=A', '--format=%cs', '--', f).strip().split('\n')[-1]
            n = reader_markup(n, added or datetime.date.today().isoformat())
        if n != t: fp.write_text(n)
    urls = ([(SITE + '/', max(UPDATED.values())), (SITE + '/al-ahli.html', file_updated('al-ahli.html'))]
            + [(f'{SITE}/{x}/', file_updated(f'{x}/index.html')) for x in STATIC_PAGES] + [(f'{SITE}/{path(d)}/', UPDATED[d['id']]) for d in ORDER])
    (ROOT / 'sitemap.xml').write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                                      + ''.join(f'  <url><loc>{u}</loc><lastmod>{m}</lastmod></url>\n' for u, m in urls) + '</urlset>\n')
    (ROOT / 'robots.txt').write_text(f'User-agent: *\nAllow: /\nSitemap: {SITE}/sitemap.xml\n')
    print(f'built {len(ORDER)} pages')

if __name__ == '__main__':
    main()
