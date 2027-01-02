#!/usr/bin/env python3
"""Render storefront/deals.json into the deal sections of the storefront pages.

How to add or remove a deal:
  1. Edit storefront/deals.json (add, update 'checked', or delete an entry).
  2. Run: python3 scripts/render_deals.py
  3. Commit and push to main (Cloudflare Pages deploys it; Vercel too if used).
Publer reads https://www.dealvault.us/deals.json and posts only deals whose
'checked' date is today (Chicago time).

Short links: every deal gets a 'short' name (for example 'ryobi'), so
dealvault.us/ryobi goes straight to that deal's store page. If a deal has no
'short', this script picks one from the first words of its name and saves it
into deals.json. The links are written into storefront/_redirects (used by
Cloudflare Pages) and storefront/vercel.json (used by Vercel). A short
link for a removed deal shows the 404 page, which points to today's deals.
"""
import html, json, pathlib, re, datetime
ROOT = pathlib.Path(__file__).resolve().parent.parent / 'storefront'
CATS = {'tools': ('tools.html', 'Tools'), 'electronics': ('electronics.html', 'Electronics'),
        'home-improvement': ('home-improvement.html', 'Home Improvement'), 'kitchen': ('kitchen.html', 'Kitchen'),
        'outdoor': ('outdoor.html', 'Outdoor &amp; Camping'), 'clothing': ('clothing.html', 'Clothing'), 'other': ('other.html', 'Other')}
START, END = '<!-- DEALS:START -->', '<!-- DEALS:END -->'
NOTE = '<p class="dnote">These are plain links to the store. DealVault earns nothing from them. Store prices change often, so confirm the price on the store&rsquo;s page before you buy.</p>'
NOTE_AFF = '<p class="dnote">Most of these are plain links to the store. Deals marked &ldquo;Affiliate link&rdquo; may earn DealVault a small commission if you buy, at no extra cost to you. Store prices change often, so confirm the price on the store&rsquo;s page before you buy.</p>'
AWIN = 'https://www.awin1.com/cread.php?'
link = lambda d: d.get('aff_url') or d['url']
note_for = lambda items: NOTE_AFF if any(d.get('aff_url') for d in items) else NOTE
e = lambda s: html.escape(str(s), quote=True)
VERCEL = ROOT / 'vercel.json'
CF_REDIRECTS = ROOT / '_redirects'
FIXED_REDIRECTS = [
    {'source': '/README.md', 'destination': '/', 'permanent': False},
    {'source': '/DEPLOYMENT.md', 'destination': '/', 'permanent': False},
]

def reserved_names():
    names = {'img', 'blog', 'deals', 'index', 'api', 'd', 'go', '404'}
    for f in ROOT.iterdir():
        names.add(f.stem.lower()); names.add(f.name.lower())
    return names

def clean(w):
    return re.sub(r'[^a-z0-9]', '', w.lower())

def assign_short(deals):
    taken = reserved_names()
    used = set()
    for d in deals:
        s = clean(d.get('short', ''))
        if s:
            assert s not in taken and s not in used, f"short name '{s}' clashes ({d['id']})"
            d['short'] = s; used.add(s)
    for d in deals:
        if d.get('short'):
            continue
        store_words = {clean(w) for w in d.get('store', '').split()}
        words = [clean(w) for w in d['name'].split()]
        words = [w for w in words if len(w) >= 3 and not w.isdigit() and w not in store_words]
        cand = None
        for n in range(1, min(3, len(words)) + 1):
            c = ''.join(words[:n])[:20]
            if c and c not in taken and c not in used:
                cand = c; break
        if not cand:
            base = (words[0] if words else 'deal')[:16]; i = 2
            while f'{base}{i}' in taken or f'{base}{i}' in used:
                i += 1
            cand = f'{base}{i}'
        d['short'] = cand; used.add(cand)

def write_redirects(deals):
    reds = list(FIXED_REDIRECTS)
    for d in deals:
        reds.append({'source': '/' + d['short'], 'destination': link(d), 'permanent': False})
    conf = json.loads(VERCEL.read_text()) if VERCEL.exists() else {}
    conf['redirects'] = reds
    VERCEL.write_text(json.dumps(conf, indent=2) + '\n')
    # Cloudflare Pages: one "source destination code" line per redirect (302 = not permanent)
    lines = ['# Made by scripts/render_deals.py. Do not edit by hand.']
    for r in reds:
        assert ' ' not in r['source'] + r['destination'], r
        lines.append(f"{r['source']} {r['destination']} {301 if r['permanent'] else 302}")
    CF_REDIRECTS.write_text('\n'.join(lines) + '\n')

def fmt_date(d):
    dt = datetime.date.fromisoformat(d)
    return f"{dt.strftime('%b')} {dt.day}, {dt.year}"

def card(d):
    tag = CATS[d['category']][1]
    photo = (f'<img src="{e(d["img"])}" alt="{e(d["name"])}" loading="lazy">' if d.get('img')
             else f'<span class="nophoto">Photo on {e(d["store"])}&rsquo;s page</span>')
    return (f'  <div class="deal"><div class="photo">{photo}<span class="tag">{tag}</span></div>\n'
            f'  <div class="body"><span class="dial">-{int(d["pct"])}%</span><h3>{e(d["name"])}</h3>'
            f'<div class="price"><span class="was">${e(d["was"])}</span><span class="now">${e(d["now"])}</span></div>'
            f'<div class="meta">{e(d["note"])} Price checked on the store&rsquo;s own page {fmt_date(d["checked"])}.</div>'
            f'<a class="get" href="{e(link(d))}" target="_blank" rel="{"sponsored " if d.get("aff_url") else ""}nofollow noopener">See it at {e(d["store"])} &rarr;</a>'
            + ('<div class="meta">Affiliate link: DealVault may earn a commission.</div>' if d.get('aff_url') else '')
            + '</div></div>')

def empty(name):
    return (f'  <div class="empty-card"><p>No deals meet our 40% threshold in {name} yet.</p>'
            '<p class="sub2">Check back soon &mdash; we add a deal only after checking that it meets our standards.</p></div>')

def replace(path, block):
    h = path.read_text()
    assert h.count(START) == 1 and h.count(END) == 1, path
    h = re.sub(re.escape(START) + r'.*?' + re.escape(END), START + '\n' + block + END, h, flags=re.S)
    path.write_text(h)

def main():
    data = json.loads((ROOT / 'deals.json').read_text())
    deals = data['deals']
    for d in deals:
        assert d['category'] in CATS and int(d['pct']) >= 40 and round(100*(1-float(d['now'])/float(d['was']))) >= 40 and 'ebay' not in d['url'].lower(), d['id']
        assert d['url'].startswith('https://'), d['id']
        if d.get('aff_url'):  # Awin deep link must point at the same store page the daily check reads
            from urllib.parse import urlparse, parse_qs
            q = parse_qs(urlparse(d['aff_url']).query)
            assert d['aff_url'].startswith(AWIN) and q.get('awinaffid') == ['3031289'] and q.get('ued') == [d['url']], d['id']
    for d in deals:
        d.setdefault('added', d['checked'])  # first day the deal went live; Publer posts new deals that day
    assign_short(deals)
    (ROOT / 'deals.json').write_text(json.dumps(data, indent=2, ensure_ascii=False) + '\n')
    write_redirects(deals)
    if deals:
        inner = '\n'.join(card(d) for d in deals)
        replace(ROOT / 'index.html', f'''<section class="deals" id="deals"><div class="wrap">
  <h2>Today&rsquo;s verified deals</h2>
  <p class="sub">Each one is at least 40% off, in stock, and sold by the store itself. We also checked that the &ldquo;was&rdquo; price is not inflated.</p>
  <div class="dgrid">
{inner}
  </div>
  {note_for(deals)}
</div></section>
''')
    else:
        replace(ROOT / 'index.html', '')
    for key, (fname, name) in CATS.items():
        items = [d for d in deals if d['category'] == key]
        inner = '\n'.join(card(d) for d in items) if items else empty(name)
        replace(ROOT / fname, f'''<section class="deals" id="deals">
  <h2>Live {name} deals</h2>
  <p class="sub">Only deals at least 40% below what the item really sells for.</p>
  <div class="dgrid">
{inner}
  </div>
  {note_for(items) if items else ''}
</section>
''')
    print(f'rendered {len(deals)} deals')

if __name__ == '__main__':
    main()
