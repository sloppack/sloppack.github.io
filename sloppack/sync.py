from sloppack.catalogue_api import generate_catalogue
from sloppack.media import prepare_media
from sloppack.metadata import enrich
from sloppack.quarantine import buildable, unique_ids
import os, yaml, re, shutil, time
from pathlib import Path
from static.check import NAME, InvalidMetadata, api, inspect, with_guidance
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
def search(page):
    for delay in (5,20,0):
        result=api(f'search/repositories?q=topic:sloppack+archived:false+fork:true&per_page=100&page={page}')
        if not result['incomplete_results']:
            return result
        time.sleep(delay)
    raise RuntimeError('Incomplete search')

def reject(repo,reason,code,status='excluded'):
    print(repo,reason)
    return with_guidance(dict(repository=repo.lower(),status=status,reason=reason),code)

apps=[]
rejected=[]
candidates=0
created={}
for page in range(1,11):
    result=search(page)
    if result['total_count']>1000:
        raise RuntimeError('Too many search results')
    for project in result['items']:
        repo=project['full_name']
        created[repo.lower()]=project['created_at']
        candidates+=repo.lower() not in blocks
        try:
            app=inspect(repo,blocks,enrich,validator)
            if app['status'] in ('available','pending','demo'):
                prepare_media(app)
                app.pop('checks',None)
                apps.append(app)
            else:
                print(repo,app['reason'])
                rejected.append(app)
        except InvalidMetadata as error:
            rejected.append(reject(repo,str(error),'metadata'))
        except Exception as error:
            rejected.append(reject(repo,'Could not be checked this time: '+type(error).__name__,'diagnostic','error'))
            print(repo,type(error).__name__,ascii(str(error))[:200])
    if page*100>=result['total_count']:
        break
# Never replace the live catalogue with an empty one because of an outage.
if not apps and candidates:
    raise RuntimeError('No successful listings')
apps,rivals=unique_ids(sorted(apps,key=lambda app:(created[app['repository']],app['repository'])))
rejected+=[reject(app['repository'],'An older repository already lists this app ID','metadata') for app in rivals]
listed,reasons=buildable(apps,blocks)
rejected+=[reject(repo,reason,'build','error') for repo,reason in reasons.items()]
rejected=list({item['repository']:item for item in rejected}.values())
if apps and not listed:
    raise RuntimeError('No app builds')
run='https://github.com/{GITHUB_REPOSITORY}/actions/runs/{GITHUB_RUN_ID}'.format(**os.environ) if os.getenv('GITHUB_RUN_ID') else ''
generate_catalogue(listed,blocks,rejected=rejected,run=run)
