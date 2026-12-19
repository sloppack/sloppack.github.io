"""Publish a discovery index and independent app records."""
import json
from pathlib import Path

from metadata import LANGS
from static.check import NAME, ROOT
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
