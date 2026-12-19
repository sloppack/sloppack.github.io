#!/usr/bin/env python3
"""Sloppack publisher diagnostics. Python 3.10+ and curl. No installation or execution of publisher code."""
import argparse, base64, configparser, ipaddress, json, os, re, socket, subprocess
from urllib.parse import urlsplit, urljoin, quote
from xml.etree import ElementTree as ET

ROOT = 'https://sloppack.github.io'
NAME = r'[A-Za-z0-9-]+/[A-Za-z0-9_.-]+'

def fetch(url, github=False, hops=4):
    u = urlsplit(url)
    if (not re.fullmatch(r'https://[a-zA-Z0-9.-]+/[^\s\\]*', url)
            or not u.hostname or '..' in u.hostname):
        raise ValueError('Expected a public HTTPS URL')
    ip = socket.gethostbyname(u.hostname)
    if not ipaddress.ip_address(ip).is_global:
        raise ValueError('Non-public address')
    args = ['curl','-q','-sS','--noproxy','*','--resolve',f'{u.hostname}:443:{ip}',
            '--max-time','15','--max-filesize','4000000','-w','\n%{http_code} %{redirect_url}', url]
    if github and u.hostname == 'api.github.com' and os.getenv('GH_TOKEN'):
        args.extend(['-H', 'Authorization: Bearer '+os.environ['GH_TOKEN']])
    p = subprocess.run(args, capture_output=True)
    if p.returncode:
        raise ValueError(p.stderr.decode().splitlines()[0])
    body, result = p.stdout.rsplit(b'\n',1)
    code, location = result.decode().split(' ',1)
    if code.startswith('3') and location and hops:
        return fetch(location, False, hops-1)
    if code != '200':
        raise ValueError('HTTP '+code+' '+url)
    return body, url

def api(path):
    return json.loads(fetch('https://api.github.com/'+path, True)[0])

def inspect(repo, blocked, enrich=None):
    if not re.fullmatch(NAME,repo) or repo.endswith(('/.', '/..')):
        raise ValueError('Use owner/repository')
    repo = repo.lower()
    if repo in blocked:
        return dict(repository=repo,status='blocked',reason=blocked[repo])
    meta = api('repos/'+repo)
    if meta['archived'] or meta['private'] or 'slophub' not in meta['topics']:
        return dict(repository=repo,status='excluded',reason='Use a public unarchived repository and add topic slophub.')
    branch = quote(meta['default_branch'],safe='')
    tree = api(f'repos/{repo}/git/trees/{branch}?recursive=1')
    paths = [f['path'] for f in tree['tree'] if f['path'].endswith('.metainfo.xml') and f['type']=='blob']
    if len(paths)!=1:
        return dict(repository=repo,status='excluded',reason='Provide exactly one *.metainfo.xml on the default branch.')
    raw = f'https://raw.githubusercontent.com/{repo}/{tree["sha"]}/'
    xml = fetch(raw+quote(paths[0]))[0]
    if b'<!ENTITY' in xml.upper():
        raise ValueError('XML entities unsupported')
    doc = ET.fromstring(xml)
    app, name, summary = [(doc.findtext(k) or '').strip() for k in ('id','name','summary')]
    if not re.fullmatch(r'[A-Za-z_][\w-]*(?:\.[A-Za-z_][\w-]*){2,}', app, re.ASCII) or not name or not summary:
        raise ValueError('Provide a reverse DNS id, name and summary in AppStream')
    icon = paths[0].rsplit('/',1)[0]+'/' + app+'.svg' if '/' in paths[0] else app+'.svg'
    item = dict(repository=repo,id=app,name=name[:100],summary=summary[:250],
                icon=raw+quote(icon) if any(f['path']==icon for f in tree['tree']) else '',
                license=doc.findtext('project_license',''),status='pending',flatpakref=None)
    if enrich:
        enrich(item,doc)
    owner, slug = repo.split('/')
    base = (meta.get('homepage') or f'https://{owner}.github.io/{slug}').rstrip('/')+'/'
    errors = []
    for prefix in ('','flatpak/'):
        try:
            body, ref = fetch(base+prefix+app+'.flatpakref')
            config = configparser.ConfigParser(interpolation=None)
            config.read_string(body.decode())
            fields = config['Flatpak Ref']
            if fields['Name']!=app or fields['Branch']!='stable' or not base64.b64decode(fields['GPGKey'],validate=True):
                raise ValueError('Check Name, Branch=stable and GPGKey')
            remote = fields['Url'].rstrip('/')+'/'
            if urlsplit(remote).netloc != urlsplit(ref).netloc:
                raise ValueError('Host repository and reference together')
            for part in ('summary','summary.sig'):
                data, _ = fetch(remote+part)
                if not data or data.lstrip().startswith(b'<'):
                    raise ValueError('Missing '+part)
            return dict(item,status='available',flatpakref=ref,remote=remote)
        except (ValueError,KeyError,configparser.Error,OSError) as e:
            errors.append(str(e))
    item['reason'] = 'HTTPS certificate error' if any('curl: (60)' in e for e in errors) else 'Check the signed .flatpakref and remote'
    item['checks'] = errors
    return item

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('repository', help='owner/repository')
    args=p.parse_args()
    try:
        index=json.loads(fetch(ROOT+'/api/v1/apps.json')[0])
        result=inspect(args.repository,index['blocked-repositories'])
        result['listed']=any(x['repository']==args.repository.lower() for x in index['apps'])
        result['instructions']=ROOT+'/AGENTS.md'
        print(json.dumps(result,indent=2))
        raise SystemExit(0 if result['status']=='available' and result['listed'] else 1)
    except Exception as error:
        print(json.dumps({'error':str(error),'instructions':ROOT+'/AGENTS.md'}))
        raise SystemExit(2)
