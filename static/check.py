#!/usr/bin/env python3
"""Sloppack publisher diagnostics. Python 3.10+ and curl. No installation or execution of publisher code."""
import unicodedata
import argparse, base64, configparser, ipaddress, json, os, re, socket, subprocess
from urllib.parse import urlsplit, quote
from xml.etree import ElementTree as ET

ROOT = 'https://sloppack.github.io'
NAME = r'[A-Za-z0-9-]+/[A-Za-z0-9_.-]+'

DEMOS = frozenset('sloppack/sloppack-example-'+lang for lang in
                  ('python','js','go','rust','typescript','react','vue','svelte'))

def public_host(url):
    if len(url)>2048 or not re.fullmatch(r'https://[a-zA-Z0-9.-]+/[!-~]*',url) or '\\' in url:
        raise ValueError('Expected a public HTTPS URL')
    host=urlsplit(url).hostname
    if (not host or '.' not in host or not host.split('.')[-1].isalpha()
            or any(not re.fullmatch('[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?',x) for x in host.split('.'))
            or host.endswith(('.local','.internal','.localhost','.test','.invalid'))):
        raise ValueError('Expected a public DNS name')
    return host

def safe_path(url):
    public_host(url)
    if not re.fullmatch(r'https://[a-zA-Z0-9.-]+/[a-zA-Z0-9._/-]*',url) or any(
            x in ('.','..') for x in urlsplit(url).path.split('/')):
        raise ValueError('Expected a plain HTTPS path without query or shell syntax')
    return url

def display_text(value, limit):
    """Bound publisher labels without requiring a Latin alphabet."""
    # Limit work before normalization as well as after it.
    out = []
    marks = 0
    for ch in value[:limit*8]:
        category = unicodedata.category(ch)
        if ch.isspace():
            ch = ' '
            if not out or out[-1]==' ':
                continue
        elif category in ('Cc','Cs','Co','Cn'):
            continue
        elif category=='Cf':
            # Preserve joiners used by Persian, Indic scripts and emoji.
            if ch not in ('\u200c','\u200d') or not out or out[-1] in ('\u200c','\u200d'):
                continue
        if category.startswith('M'):
            marks += 1
            if marks>6 or not out:
                continue
        elif category!='Cf':
            marks = 0
        out.append(ch)
    result=unicodedata.normalize('NFC',''.join(out)).strip()
    if len(result)>limit:
        result=result[:limit-1].rstrip()+'…'
    return result.rstrip('\u200c\u200d')


def parse_metadata(xml):
    if len(xml)>512000 or b'\0' in xml or not xml:
        raise ValueError('Expected small UTF-8 XML')
    source=xml.decode('utf-8-sig')
    if re.search(r'<!\s*(DOCTYPE|ENTITY)',source,re.I):
        raise ValueError('XML declarations for DTDs or entities are unsupported')
    root=ET.fromstring(source)
    pending=[(root,0)]
    count=0
    while pending:
        n,depth=pending.pop()
        count+=1
        if depth>24 or count>6000:
            raise ValueError('AppStream structure exceeds limits')
        pending.extend((child,depth+1) for child in n)
    if root.tag!='component':
        raise ValueError('Expected one bounded AppStream component')
    return root

def fetch(url, github=False, hops=4, origin=None):
    host=public_host(url)
    if origin and host!=origin:
        raise ValueError('Unexpected redirect host')
    ip = socket.gethostbyname(host)
    address=ipaddress.ip_address(ip)
    if not address.is_global or address.is_multicast or address.is_reserved:
        raise ValueError('Non-public address')
    args = ['curl','-q','-g','-4','-sS','--proto','=https','--noproxy','*','--resolve',f'{host}:443:{ip}',
            '--max-time','15','--max-filesize','4000000','-w','\n%{http_code} %{redirect_url}', url]
    headers=None
    if github and host == 'api.github.com' and os.getenv('GH_TOKEN'):
        args.extend(['-H','@-'])
        headers=('Authorization: Bearer '+os.environ['GH_TOKEN']+'\n').encode()
    p = subprocess.run(args, input=headers, capture_output=True, timeout=18, env={'PATH':os.defpath})
    if p.returncode:
        raise ValueError(p.stderr.decode().splitlines()[0])
    body, result = p.stdout.rsplit(b'\n',1)
    code, location = result.decode().split(' ',1)
    if code.startswith('3') and location and hops:
        return fetch(location, False, hops-1, origin)
    if code != '200':
        raise ValueError('HTTP '+code+' '+url)
    return body, url

def api(path):
    return json.loads(fetch('https://api.github.com/'+path, True)[0])

# Flathub sections and the freedesktop.org menu category registry.
PRIMARY = ('AudioVideo','Development','Education','Game','Graphics','Network',
           'Office','Science','System','Utility')
ADDITIONAL = frozenset("""
Building Debugger IDE GUIDesigner Profiling RevisionControl Translation Calendar
ContactManagement Database Dictionary Chart Email Finance FlowChart PDA ProjectManagement
Presentation Spreadsheet WordProcessor 2DGraphics VectorGraphics RasterGraphics 3DGraphics
Scanning OCR Photography Publishing Viewer TextTools DesktopSettings HardwareSettings
Printing PackageManager Dialup InstantMessaging Chat IRCClient Feed FileTransfer HamRadio
News P2P RemoteAccess Telephony TelephonyTools VideoConference WebBrowser WebDevelopment
Midi Mixer Sequencer Tuner TV AudioVideoEditing Player Recorder DiscBurning ActionGame
AdventureGame ArcadeGame BoardGame BlocksGame CardGame KidsGame LogicGame RolePlaying
Shooter Simulation SportsGame StrategyGame LauncherStore GameTool Exercise Medication
Mindfulness Nutrition CareProvider Sleep Art Construction Music Languages
ArtificialIntelligence Astronomy Biology Chemistry ComputerScience DataVisualization
Economy Electricity Geography Geology Geoscience History Humanities ImageProcessing
Literature Maps Math NumericalAnalysis MedicalSoftware Physics Robotics Spirituality
Sports ParallelComputing Amusement Archiving Compression Electronics Emulator Engineering
FileTools FileManager TerminalEmulator Filesystem Monitor Security Accessibility
Calculator Clock TextEditor Documentation Adult Core KDE COSMIC GNOME LXQt XFCE DDE GTK Qt
Motif Java ConsoleOnly Audio Video Settings
""".split())


def categories(values):
    result = []
    for value in values:
        key = (value or '').strip()
        if (key in PRIMARY or key in ADDITIONAL) and key not in result:
            result.append(key)
    return result


def catalogue_files(item, doc, tree, raw, branch):
    files = {entry['path'] for entry in tree if entry['type']=='blob'}
    app = item['id']
    repo = item['repository']
    blob = f'https://github.com/{repo}/blob/{branch}/'
    selected = categories(n.text for n in doc.findall('categories/category'))
    if not selected:
        desktop = next((path for path in sorted(files) if path.split('/')[-1]==app+'.desktop'), None)
        if desktop:
            try:
                ini = configparser.ConfigParser(interpolation=None, strict=False)
                ini.read_string(fetch(raw+quote(desktop))[0].decode())
                selected = categories(ini.get('Desktop Entry','Categories',fallback='').split(';'))
            except (ValueError,OSError,configparser.Error,subprocess.SubprocessError):
                pass
    item['categories'] = selected[:2]
    if len(selected)>2:
        item['category_warning'] = 'Only the first two categories are used. Ignored: '+', '.join(selected[2:6])
    if 'links' not in item:
        return
    for file in ('CHANGELOG.md','CHANGES.md','NEWS.md','CHANGELOG','NEWS','HISTORY.md','CHANGELOG.rst','CHANGES.rst'):
        if file in files:
            item['links']['changelog'] = blob+file
            break
    if 'changelog' not in item['links'] and item.get('releases'):
        item['links']['changelog'] = '#versions'
    license_id = item['license']
    if license_id.lower().startswith(('licenseref-proprietary','proprietary')):
        item['proprietary'] = True
    else:
        candidates = ['LICENSE','LICENSE.md','LICENSE.txt','COPYING','COPYING.md']
        if re.fullmatch(r'[A-Za-z0-9.-]+',license_id):
            candidates.insert(0,f'LICENSES/{license_id}.txt')
        for file in candidates:
            if file in files:
                item['license_url'] = blob+file
                break
        else:
            if re.fullmatch(r'[A-Za-z0-9.-]+',license_id) and not license_id.startswith('LicenseRef-'):
                item['license_url'] = 'https://spdx.org/licenses/'+license_id+'.html'
    # Prefer a screenshot committed in the publisher's own Hugo source tree.
    for shot in item['screenshots']:
        path = 'website/static/'+urlsplit(shot['url']).path.lstrip('/')
        if path in files:
            shot['url'] = raw+quote(path)


def repository_file(ref, fields):
    name = fields.get('SuggestRemoteName','')
    if not re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9_-]{0,62}',name):
        return {}
    url = safe_path(ref.rsplit('/',1)[0]+'/'+name+'.flatpakrepo')
    try:
        data, final = fetch(url,origin=public_host(ref))
        config = configparser.ConfigParser(interpolation=None)
        config.read_string(data.decode())
        settings = config['Flatpak Repo']
        if (final==url and settings['Url'].rstrip('/')==fields['Url'].rstrip('/')
                and settings['GPGKey']==fields['GPGKey']):
            return dict(flatpakrepo=url,remote_name=name)
    except (ValueError,OSError,KeyError,configparser.Error,subprocess.SubprocessError):
        pass
    return {}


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
    doc = parse_metadata(xml)
    app, name, summary = [(doc.findtext(k) or '').strip() for k in ('id','name','summary')]
    name,summary = display_text(name,72),display_text(summary,180)
    if len(app)>255 or not re.fullmatch(r'[A-Za-z_][\w-]*(?:\.[A-Za-z_][\w-]*){2,}', app, re.ASCII) or not name or not summary:
        raise ValueError('Provide a reverse DNS id, name and summary in AppStream')
    icon = paths[0].rsplit('/',1)[0]+'/' + app+'.svg' if '/' in paths[0] else app+'.svg'
    item = dict(repository=repo,id=app,name=name[:100],summary=summary[:250],
                icon=raw+quote(icon) if any(f['path']==icon for f in tree['tree']) else '',
                license=display_text(doc.findtext('project_license',''),80),status='pending',flatpakref=None)
    if enrich:
        enrich(item,doc)
    catalogue_files(item,doc,tree["tree"],raw,branch)
    owner, slug = repo.split('/')
    if repo in DEMOS and 'sloppack-demo' in meta['topics']:
        return dict(item,status='demo',categories=['sloppack-demo'],
                    demo=f'https://sloppack.github.io/{slug}/')
    base = (meta.get('homepage') or f'https://{owner}.github.io/{slug}').rstrip('/')+'/'
    errors = []
    for prefix in ('','flatpak/'):
        try:
            body, ref = fetch(safe_path(base+prefix+app+'.flatpakref'))
            safe_path(ref)
            if not urlsplit(ref).path.endswith('/'+app+'.flatpakref'):
                raise ValueError('Unexpected reference filename')
            config = configparser.ConfigParser(interpolation=None)
            config.read_string(body.decode())
            fields = config['Flatpak Ref']
            if fields['Name']!=app or fields['Branch']!='stable' or not base64.b64decode(fields['GPGKey'],validate=True):
                raise ValueError('Check Name, Branch=stable and GPGKey')
            remote = safe_path(fields['Url'].rstrip('/')+'/')
            if urlsplit(remote).netloc != urlsplit(ref).netloc:
                raise ValueError('Host repository and reference together')
            for part in ('summary','summary.sig'):
                data, _ = fetch(remote+part,origin=public_host(remote))
                if not data or data.lstrip().startswith(b'<'):
                    raise ValueError('Missing '+part)
            return dict(item,status='available',flatpakref=ref,remote=remote,**repository_file(ref,fields))
        except (ValueError,KeyError,configparser.Error,OSError) as e:
            errors.append(str(e))
    item['reason'] = 'HTTPS certificate error' if any('curl: (60)' in e for e in errors) else 'Check the signed .flatpakref and remote'
    item['checks'] = errors
    if enrich:
        try:
            latest = api(f'repos/{repo}/releases/latest')
            if any(a['name'].endswith('.flatpak') for a in latest['assets']):
                item['release_url'] = f'https://github.com/{repo}/releases/latest'
        except (ValueError,OSError,KeyError,subprocess.SubprocessError):
            pass
    return item

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('repository', help='owner/repository')
    args=p.parse_args()
    try:
        index=json.loads(fetch(ROOT+'/api/v1/apps.json')[0])
        blocks=json.loads(fetch(ROOT+'/api/v1/blocked.json')[0])
        result=inspect(args.repository,blocks['blocked-repositories'])
        result['listed']=any(x['repository']==args.repository.lower() for x in index['apps'])
        result['json']=next((x['url'] for x in index['apps'] if x['repository']==args.repository.lower()),None)
        result['instructions']=ROOT+'/AGENTS.md'
        print(json.dumps(result,indent=2))
        raise SystemExit(0 if result['status'] in ('available','demo') and result['listed'] else 1)
    except Exception as error:
        print(json.dumps({'error':str(error),'instructions':ROOT+'/AGENTS.md'}))
        raise SystemExit(2)
