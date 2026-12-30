"""Publish a discovery index and independent app records."""
from datetime import datetime, timezone
import json
from pathlib import Path

from sloppack.metadata import LANGS
from static.check import NAME, PRIMARY, ROOT
import re


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, separators=(',', ':'))+'\n',encoding='utf-8')


def localized(app, lang):
    copy = app['translations'][lang]
    return dict(app, path=('' if lang=='en' else '/'+lang)+app['path'], language=lang, name=copy['name'],
                summary=copy['summary'], description=copy['description'])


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
            write_json(file, localized(app, lang))
            if lang == 'en':
                index.append({'repository':app['repository'], 'url':ROOT+url})
        for old in target.glob('*/*.json'):
            if old not in expected:
                old.unlink()
    write_json(root/'api/v1/apps.json', {'version':1, 'apps':index})
    write_json(root/'api/v1/blocked.json', {'blocked-repositories':blocks})


def publish_log(apps, rejected, root, run=''):
    """Report every discovered repository. Rejected ones get a page where the app would have been."""
    listed = {app['repository'] for app in apps}
    entries = [dict(repository=app['repository'], result='pending' if app['status']=='pending' else 'listed',
                    reason=app.get('reason') or '') for app in apps]
    target = root/'content/rejected'
    target.mkdir(parents=True, exist_ok=True)
    for old in target.glob('entry-*.md'):
        old.unlink()
    checked = datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    rejected = [r for r in rejected if r['repository'] not in listed]
    for number, item in enumerate(rejected):
        repo = item['repository']
        if not re.fullmatch(NAME, repo) or repo.split('/')[1] in ('.','..'):
            raise ValueError('Invalid catalogue path')
        entries.append(dict(repository=repo, result=item['status'], reason=item['reason']))
        write_json(root/f'static/apps/{repo}.json', dict(item, checked=checked, log=ROOT+'/build/'))
        front = dict(title=repo, layout='rejected', url=f'/apps/{repo}/', rejected=number, sitemap={'disable':True})
        (target/f'entry-{number}.md').write_text(json.dumps(front)+'\n')
    entries = [dict(e, page=f"{ROOT}/apps/{e['repository']}/", json=f"{ROOT}/apps/{e['repository']}.json")
               for e in sorted(entries, key=lambda e:e['repository'])]
    log = dict(version=1, checked=checked, run=run, repositories=entries)
    write_json(root/'static/build.json', log)
    write_json(root/'data/build.json', dict(log, rejected=rejected))
    front = dict(title='Build log', layout='buildlog', url='/build/', sitemap={'disable':True})
    (root/'content/build.md').write_text(json.dumps(front)+'\n')


def generate_catalogue(apps,blocks,root=Path("."),rejected=(),run=''):
    sections=list(PRIMARY)+sorted({key for app in apps for key in app['categories']} - set(PRIMARY))
    apps.sort(key=lambda a:('demo' in a,a['name']))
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
    publish_log(apps,rejected,root,run)
