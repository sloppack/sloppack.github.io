import json, yaml, re
from pathlib import Path
from static.check import NAME, api, inspect
blocks = yaml.safe_load(Path('blocked.yml').read_text())['blocked-repositories']
assert all(re.fullmatch(NAME,k) and isinstance(v,str) and v.strip() for k,v in blocks.items())
blocks = {k.lower():v for k,v in blocks.items()}
apps=[]
for page in range(1,11):
    result=api(f'search/repositories?q=topic:slophub+archived:false+fork:true&per_page=100&page={page}')
    if result['incomplete_results'] or result['total_count']>1000:
        raise RuntimeError('Incomplete search')
    for project in result['items']:
        repo=project['full_name']
        try:
            app=inspect(repo,blocks)
            if app['status'] in ('available','pending'):
                apps.append(app)
            else:
                print(repo,app['reason'])
        except Exception as error:
            print(repo,error)
    if page*100>=result['total_count']:
        break
if not apps and result['total_count'] and not blocks:
    raise RuntimeError('No successful listings')
payload=json.dumps({'version':1,'apps':sorted(apps,key=lambda a:a['name']),'blocked-repositories':blocks},indent=2)
for path in ('data/catalog.json','static/api/v1/apps.json'):
    Path(path).parent.mkdir(parents=True,exist_ok=True)
    Path(path).write_text(payload+'\n')
