from media import prepare_media
from metadata import enrich, LANGS
import json, yaml, re
from pathlib import Path
from static.check import NAME, api, inspect
blocks = yaml.safe_load(Path('blocked.yml').read_text())['blocked-repositories']
assert all(re.fullmatch(NAME,k) and isinstance(v,str) and v.strip() for k,v in blocks.items())
blocks = {k.lower():v for k,v in blocks.items()}
media=Path('static/media')
media.mkdir(exist_ok=True)
for old in media.iterdir():
    if re.fullmatch('[a-f0-9]{64}[.](png|webp)',old.name):
        old.unlink()
apps=[]
for page in range(1,11):
    result=api(f'search/repositories?q=topic:slophub+archived:false+fork:true&per_page=100&page={page}')
    if result['incomplete_results'] or result['total_count']>1000:
        raise RuntimeError('Incomplete search')
    for project in result['items']:
        repo=project['full_name']
        try:
            app=inspect(repo,blocks,enrich)
            if app['status'] in ('available','pending','demo'):
                if app['repository']=='niccokunzmann/filament-calibration-wizard':
                    for lang,local in yaml.safe_load(Path('data/filament.yaml').read_text()).items():
                        entry=app['translations'][lang]
                        if entry['fallback']:
                            entry.update(local,fallback=False)
                prepare_media(app)
                app.pop('checks',None)
                apps.append(app)
            else:
                print(repo,app['reason'])
        except Exception as error:
            print(repo,type(error).__name__)
    if page*100>=result['total_count']:
        break
if not apps and result['total_count'] and not blocks:
    raise RuntimeError('No successful listings')
payload=json.dumps({'version':1,'apps':sorted(apps,key=lambda a:(a['status']=='demo',a['name'])),'blocked-repositories':blocks},indent=2)
for path in ('data/catalog.json','static/api/v1/apps.json'):
    Path(path).parent.mkdir(parents=True,exist_ok=True)
    Path(path).write_text(payload+'\n')
# All generated pages use publisher-independent paths, even for duplicate app IDs.
target=Path("content/apps")
target.mkdir(parents=True,exist_ok=True)
for old in target.glob("entry-*.md"):
    old.unlink()
for number, app in enumerate(sorted(apps,key=lambda a:(a['status']=='demo',a['name']))):
    for lang in LANGS:
        front=dict(title=app['translations'][lang]['name'],position=number,slug=app['repository'].split('/')[1],
                   url=('' if lang=='en' else '/'+lang)+app['path'])
        (target/f'entry-{number}.{lang}.md').write_text(json.dumps(front)+'\n')
