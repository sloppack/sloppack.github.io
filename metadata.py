"""Normalize publisher data as bounded, plain, multilingual text."""
from datetime import date
from static.check import display_text, safe_path

LANG = '{http://www.w3.org/XML/1998/namespace}lang'
LANGS = ('en', 'de', 'es', 'fr')


def language(node):
    return node.get(LANG, 'en').lower().split('-')[0]


def one(parent, field, lang, limit):
    labels = parent.findall(field)
    for preferred in (lang, 'en'):
        for node in labels:
            if language(node) == preferred:
                value = display_text(''.join(node.itertext()), limit)
                if value:
                    return value
    return ''


def paragraphs(parent, lang, limit=2400):
    lines = []
    for section in parent.findall('description'):
        for node in section.findall('p') + section.findall('ul/li'):
            if (language(node) if LANG in node.attrib else language(section)) != lang:
                continue
            value = display_text(''.join(node.itertext()), min(800, limit))
            if value:
                lines.append(value)
                limit -= len(value)
            if len(lines) >= 12 or limit <= 1:
                return lines
    return lines


def https(node):
    try:
        return safe_path((node.text or '').strip())
    except ValueError:
        return ''


def release_info(node):
    try:
        stamp = date.fromisoformat(node.get('date', '')).isoformat()
    except ValueError:
        stamp = ''
    notes = {lang: paragraphs(node, lang, 500) for lang in LANGS}
    return dict(version=display_text(node.get('version',''), 40), date=stamp,
                notes={lang: lines or notes['en'] for lang, lines in notes.items()})


def enrich(app, doc):
    app['developer'] = (one(doc, 'developer/name', 'en', 80) or
                        one(doc, 'developer_name', 'en', 80) or app['repository'].split('/')[0])
    app['categories'] = [display_text(n.text or '', 36) for n in doc.findall('categories/category')[:6]]
    app['links'] = {n.get('type'): https(n) for n in doc.findall('url')[:24]
                    if n.get('type') in ('help', 'homepage', 'bugtracker') and https(n)}
    app['screenshots'] = []
    for shot in doc.findall('screenshots/screenshot')[:6]:
        src = next((https(n) for n in shot.findall('image') if n.get('type','source')=='source'), '')
        if src:
            app['screenshots'].append(dict(url=src, captions={l: one(shot,'caption',l,140) for l in LANGS}))
    app['releases'] = [release_info(r) for r in doc.findall('releases/release')[:50] if r.get('version')]
    app['path'] = '/apps/'+app['repository']+'/'
    app['translations'] = {}
    for lang in LANGS:
        lines = paragraphs(doc, lang)
        app['translations'][lang] = dict(name=one(doc,'name',lang,72), summary=one(doc,'summary',lang,180),
                                       description=lines or paragraphs(doc,'en'), fallback=not lines and lang!='en')
    return app
