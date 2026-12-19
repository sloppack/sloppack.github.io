"""Publish a discovery index and independent app records."""
import json
from pathlib import Path

from sloppack.metadata import LANGS
from static.check import NAME, PRIMARY, ROOT
import re


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, separators=(',', ':'))+'\n',encoding='utf-8')


def publish_api(apps, blocks, root=Path('static')):
    index = []
    for lang in LANGS:
        prefix = '' if lang == 'en' else '/'+lang
        target = root / prefix.lstrip('/') / 'apps'
        expected = set()
        for app in apps:
            path = prefix+app['path']
            if not re.fullmatch(NAME, app["repository"]) or path != prefix+'/apps/'+app['repository']+'/' or '..' in app['repository'].split('/'):
                raise ValueError('Invalid catalogue path')
            url = path.rstrip('/')+'.json'
            file = root / url.lstrip('/')
            expected.add(file)
            translation = app['translations'][lang]
            write_json(file, dict(app, path=path, language=lang, name=translation['name'],
                                  summary=translation['summary'], description=translation['description']))
            if lang == 'en':
                index.append({'repository':app['repository'], 'url':ROOT+url})
        for old in target.glob('*/*.json'):
            if old not in expected:
                old.unlink()
    write_json(root/'api/v1/apps.json', {'version':1, 'apps':index})
    write_json(root/'api/v1/blocked.json', {'blocked-repositories':blocks})


def generate_catalogue(apps,blocks,root=Path(".")):
    sections=list(PRIMARY)+sorted({key for app in apps for key in app['categories']} - set(PRIMARY))
    apps.sort(key=lambda a:(a['status']=='demo',a['name']))
    write_json(root/'data/catalog.json',dict(categories=sections,apps=apps))
    publish_api(apps,blocks,root/"static")
    # All generated pages use publisher-independent paths, even for duplicate app IDs.
    target=root/"content/apps"
    target.mkdir(parents=True,exist_ok=True)
    for old in target.glob("entry-*.md"):
        old.unlink()
    for number, app in enumerate(apps):
        for lang in LANGS:
            front=dict(title=app['translations'][lang]['name'],position=number,slug=app['repository'].split('/')[1],
                       url=('' if lang=='en' else '/'+lang)+app['path'])
            (target/f'entry-{number}.{lang}.md').write_text(json.dumps(front)+'\n')
