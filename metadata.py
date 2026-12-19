"""Normalize the AppStream subset used for the catalogue and public API."""
import re

LANG='{http://www.w3.org/XML/1998/namespace}lang'
LANGS=('en','de','es','fr')

def text(node):
    return ' '.join(''.join(node.itertext()).split())[:3000]

def translated(nodes, lang):
    return [text(n) for n in nodes if n.get(LANG,'en').split('-')[0] == lang and text(n)]

def one(parent, field, lang):
    labels=parent.findall(field)
    return next(iter(translated(labels,lang) or translated(labels,'en')), '')

def paragraphs(parent, lang):
    sections=parent.findall('description')
    localized=[n for n in sections if n.get(LANG,'en') == lang]
    if lang!='en' and localized:
        return [text(n) for d in localized for n in d.findall('p')+d.findall('ul/li')]
    lines=[]
    for d in sections:
        if d.get(LANG,'en')=='en':
            lines.extend(translated(d.findall('p')+d.findall('ul/li'),lang))
    return lines

def https(url):
    return bool(re.fullmatch(r'https://[A-Za-z0-9.-]+/[^\s\\]*',url))

def enrich(app,doc):
    app['developer']=doc.findtext('developer/name') or doc.findtext('developer_name') or app['repository'].split('/')[0]
    app['categories']=[text(n) for n in doc.findall('categories/category')]
    app['links']={n.get('type'):text(n) for n in doc.findall('url')
                  if n.get('type') in ('help','homepage','bugtracker') and https(text(n))}
    app['screenshots']=[]
    for shot in doc.findall('screenshots/screenshot')[:12]:
        src=next((text(n) for n in shot.findall('image') if n.get('type','source')=='source'), '')
        if https(src):
            app['screenshots'].append(dict(url=src,captions={l:one(shot,'caption',l) for l in LANGS}))
    app['releases']=[dict(version=r.get('version'),date=r.get('date',''),
                          notes={l:paragraphs(r,l) or paragraphs(r,'en') for l in LANGS})
                     for r in doc.findall('releases/release')[:100] if r.get('version')]
    app['path']='/apps/'+app['repository']+'/'
    app['translations']={}
    for l in LANGS:
        lines=paragraphs(doc,l)
        app['translations'][l]=dict(name=one(doc,'name',l),summary=one(doc,'summary',l),
            description=lines or paragraphs(doc,'en'),fallback=not lines and l!='en')
    return app
