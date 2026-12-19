from catalogue_api import generate_catalogue
from media import prepare_media
from metadata import enrich
import yaml, re, shutil
from pathlib import Path
from static.check import NAME, api, inspect
validator=shutil.which("appstreamcli")
if not validator:
    raise RuntimeError("Install appstreamcli before synchronizing")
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
            app=inspect(repo,blocks,enrich,validator)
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
generate_catalogue(apps,blocks)
