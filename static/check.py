#!/usr/bin/env python3
"""Sloppack publisher diagnostics. Python 3.10+ and curl. No installation or execution of publisher code."""
import unicodedata
import tempfile
import shutil
from pathlib import Path
import argparse, base64, configparser, ipaddress, json, os, re, socket, subprocess, sys, time
from urllib.parse import urlsplit, quote
from xml.etree import ElementTree as ET

ROOT = 'https://sloppack.github.io'
NAME = r'[A-Za-z0-9-]+/[A-Za-z0-9_.-]+'

DEMOS = frozenset('sloppack/sloppack-example-'+lang for lang in
                  ('python','js','go','rust','typescript','react','vue','svelte'))

# Fixed hosts whose DNS no publisher controls. curl still verifies their certificates.
GITHUB_HOSTS = frozenset(('api.github.com','raw.githubusercontent.com'))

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
    """Download once from publishers, but ride out short outages of GitHub itself."""
    if public_host(url) not in GITHUB_HOSTS:
        return fetch_once(url,github,hops,origin)
    for delay in (2,5,15,0):
        try:
            return fetch_once(url,github,hops,origin)
        except (ValueError,OSError,subprocess.SubprocessError) as error:
            permanent = re.match('HTTP (?!429|5)',str(error)) or str(error)=='Unexpected redirect host'
            if permanent or not delay:
                raise
            print(f'Retrying {public_host(url)}: {type(error).__name__}',file=sys.stderr)
            time.sleep(delay)


def fetch_once(url, github=False, hops=4, origin=None):
    host=public_host(url)
    if origin and host!=origin:
        raise ValueError('Unexpected redirect host')
    ip = socket.gethostbyname(host)
    address=ipaddress.ip_address(ip)
    if not address.is_global or address.is_multicast or address.is_reserved:
        # Some GitHub runners resolve GitHub's own hosts to an internal address.
        if host not in GITHUB_HOSTS:
            raise ValueError(f'Non-public address {ip} for {host}')
        print(f'Note: {host} resolves to {ip}',file=sys.stderr)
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


class InvalidMetadata(ValueError):
    """A package problem that the publisher can fix before retrying."""


def guidance(code, repository):
    """Only return trusted instructions. Never turn publisher strings into commands."""
    steps = {
        'repository': ('Check the public owner/repository and the default branch. Do not publish private code.',
                       'Confirm the intended public repository and its visibility.'),
        'topic': ('After packaging, add the sloppack topic in GitHub repository settings or with gh repo edit OWNER/REPO --add-topic sloppack.',
                  'Grant repository topic access if the agent cannot edit topics.'),
        'metadata': ('Provide exactly one *.metainfo.xml on the default branch. Check component, id, name and summary. The id must be io.github.OWNER.ANYTHING for the GitHub owner of the repository, with hyphens in OWNER written as underscores and an underscore before a leading digit. No other repository of the owner may list the same id. Run appstreamcli validate --no-net on that file and fix errors.', ''),
        'tls': ('Check the repository Website URL and Pages base URL. Verify the certificate covers that hostname. After HTTPS works, regenerate the reference and remote with HTTPS URLs and redeploy.',
                'In GitHub Settings → Pages check the custom domain, DNS and certificate. Enable Enforce HTTPS when available. Never disable TLS checks.'),
        'signing': ('Confirm the publisher fingerprint, sign the application and all extensions, and regenerate the signed summary. Export the matching public key as base64 GPGKey in both files, then deploy them together.',
                    'Configure a protected signing secret if needed. Never paste private keys into chat or disable verification.'),
        'reference': ('Check the deployed APP_ID.flatpakref at the website root or flatpak/ path. Match Name, Branch=stable and exported GPGKey. Verify Url serves summary and summary.sig on the same HTTPS host. Publish one combined Pages artifact.',
                      'If signing is missing, configure the publisher key in protected Actions secrets. Never provide private keys in chat.'),
        'blocked': ('Read the public moderation reason. Do not attempt resubmission under another name.',
                    'Contact the catalogue maintainers if the exclusion is incorrect.'),
        'refresh': ('Confirm the topic is visible in GitHub search. Wait for the next scheduled catalogue refresh and compare the published app JSON to the current repository.', ''),
        'build': ('Simplify unusual values in the .metainfo.xml file. Compare them with '+ROOT+'/api/v1/app.schema.json and the fields named in the reason.',
                  'If the metadata looks correct, report it at https://github.com/sloppack/sloppack.github.io/issues'),
        'diagnostic': ('Check connectivity and GitHub API rate limits. Retry before changing publisher files.', ''),
    }
    agent, owner = steps[code]
    return dict(code=code,agent_action=agent,owner_action=owner,
                verify='python3 check.py '+repository, checker=ROOT+'/check.py', instructions=ROOT+'/AGENTS.md')


def with_guidance(result, code):
    result['guidance']=guidance(code,result['repository'])
    return result


def id_prefix(repository):
    """Each GitHub account owns one namespace. Flatpak IDs replace hyphens and escape leading digits."""
    owner = repository.split('/')[0].lower().replace('-','_')
    return 'io.github.'+('_' if owner[0].isdigit() else '')+owner+'.'


def validate_appstream(xml, app, executable):
    """Run the standard validator offline, only after the bounded XML parser."""
    with tempfile.TemporaryDirectory() as tmp:
        file=Path(tmp)/(app+'.metainfo.xml')
        file.write_bytes(xml)
        check=subprocess.run([executable,'validate','--no-net',str(file)],
                             cwd=tmp,env={'PATH':os.defpath,'HOME':tmp,'LC_ALL':'C.UTF-8'},
                             capture_output=True,timeout=8)
        if check.returncode:
            raise InvalidMetadata('AppStream validation failed. Run appstreamcli validate --no-net on your .metainfo.xml file.')


def inspect(repo, blocked, enrich=None, validator=None):
    if not re.fullmatch(NAME,repo) or repo.endswith(('/.', '/..')):
        raise ValueError('Use owner/repository')
    repo = repo.lower()
    if repo in blocked:
        return with_guidance(dict(repository=repo,status='blocked',reason=blocked[repo]),'blocked')
    meta = api('repos/'+repo)
    if meta['archived'] or meta['private']:
        return with_guidance(dict(repository=repo,status='excluded',reason='Not public or archived'),'repository')
    if 'sloppack' not in meta['topics']:
        return with_guidance(dict(repository=repo,status='excluded',reason='Missing sloppack topic'),'topic')
    branch = quote(meta['default_branch'],safe='')
    tree = api(f'repos/{repo}/git/trees/{branch}?recursive=1')
    paths = [f['path'] for f in tree['tree'] if f['path'].endswith('.metainfo.xml') and f['type']=='blob']
    if len(paths)!=1:
        return with_guidance(dict(repository=repo,status='excluded',reason='Expected one *.metainfo.xml file'),'metadata')
    raw = f'https://raw.githubusercontent.com/{repo}/{tree["sha"]}/'
    xml = fetch(raw+quote(paths[0]))[0]
    try:
        doc = parse_metadata(xml)
    except (ET.ParseError,ValueError) as exc:
        raise InvalidMetadata('Invalid AppStream XML') from exc
    app, name, summary = [(doc.findtext(k) or '').strip() for k in ('id','name','summary')]
    name,summary = display_text(name,72),display_text(summary,180)
    if len(app)>255 or not re.fullmatch(r'[A-Za-z_][\w-]*(?:\.[A-Za-z_][\w-]*){2,}', app, re.ASCII) or not name or not summary:
        raise InvalidMetadata('Provide a reverse DNS id, name and summary in AppStream')
    if not app.lower().startswith(id_prefix(repo)):
        raise InvalidMetadata('The app ID must start with '+id_prefix(repo))
    if validator:
        validate_appstream(xml,app,validator)
    icon = paths[0].rsplit('/',1)[0]+'/' + app+'.svg' if '/' in paths[0] else app+'.svg'
    item = dict(repository=repo,id=app,name=name[:100],summary=summary[:250],
                icon=raw+quote(icon) if any(f['path']==icon for f in tree['tree']) else '',
                license=display_text(doc.findtext('project_license',''),80),status='pending',flatpakref=None)
    if enrich:
        enrich(item,doc)
    catalogue_files(item,doc,tree["tree"],raw,branch)
    owner, slug = repo.split('/')
    # The first-party demos open in the browser; once one publishes a signed remote it is installable too.
    demo = dict(categories=['sloppack-demo'],demo=f'https://sloppack.github.io/{slug}/') \
        if repo in DEMOS and 'sloppack-demo' in meta['topics'] else {}
    # GitHub Pages paths are case-sensitive, so keep the capitals of the repository name.
    base = (meta.get('homepage') or f'https://{owner}.github.io/{meta.get("name") or slug}').rstrip('/')+'/'
    errors = []
    signing_issue = False
    for prefix in ('','flatpak/'):
        try:
            body, ref = fetch(safe_path(base+prefix+app+'.flatpakref'))
            safe_path(ref)
            if not urlsplit(ref).path.endswith('/'+app+'.flatpakref'):
                raise ValueError('Unexpected reference filename')
            config = configparser.ConfigParser(interpolation=None)
            config.read_string(body.decode())
            fields = config['Flatpak Ref']
            if fields['Name']!=app or fields['Branch']!='stable':
                raise ValueError('Check Name and Branch=stable')
            try:
                if not base64.b64decode(fields.get('GPGKey',''),validate=True):
                    raise ValueError('Missing GPGKey')
            except ValueError as error:
                signing_issue=True
                raise ValueError('Missing or invalid publisher GPGKey') from error
            remote = safe_path(fields['Url'].rstrip('/')+'/')
            if urlsplit(remote).netloc != urlsplit(ref).netloc:
                raise ValueError('Host repository and reference together')
            for part in ('summary','summary.sig'):
                try:
                    data, _ = fetch(remote+part,origin=public_host(remote))
                except ValueError as error:
                    if part=='summary.sig' and str(error).startswith('HTTP 404 '):
                        signing_issue=True
                    raise
                if not data or data.lstrip().startswith(b'<'):
                    signing_issue |= part=='summary.sig'
                    raise ValueError('Missing '+part)
            return dict(item,status='available',flatpakref=ref,remote=remote,**repository_file(ref,fields),**demo)
        except (ValueError,KeyError,configparser.Error,OSError) as e:
            errors.append(str(e))
    if demo:
        return dict(item,status='demo',**demo)
    item['reason'] = 'HTTPS certificate error' if any('curl: (60)' in e for e in errors) else 'Check the signed .flatpakref and remote'
    if signing_issue:
        item['reason']='Publisher key or signature missing or invalid'
    item['checks'] = errors
    if enrich:
        try:
            latest = api(f'repos/{repo}/releases/latest')
            if any(a['name'].endswith('.flatpak') for a in latest['assets']):
                item['release_url'] = f'https://github.com/{repo}/releases/latest'
        except (ValueError,OSError,KeyError,subprocess.SubprocessError):
            pass
    return with_guidance(item, 'signing' if signing_issue else 'tls' if item['reason']=='HTTPS certificate error' else 'reference')


def examine(repo, blocked, enrich=None, validator=None):
    """Inspect a repository and turn what its publisher can fix into a result with guidance."""
    try:
        return inspect(repo,blocked,enrich,validator)
    except InvalidMetadata as exc:
        return with_guidance(dict(repository=repo.lower(),status='excluded',reason=str(exc)),'metadata')
    except ValueError as exc:
        if not str(exc).startswith('HTTP 404 https://api.github.com/repos/'):
            raise
        return with_guidance(dict(repository=repo.lower(),status='excluded',reason='Repository unavailable'),'repository')


def diagnose(repository):
    if not re.fullmatch(NAME,repository) or repository.endswith(('/.', '/..')):
        raise ValueError('Use owner/repository')
    repo=repository.lower()
    index=json.loads(fetch(ROOT+'/api/v1/apps.json')[0])
    blocks=json.loads(fetch(ROOT+'/api/v1/blocked.json')[0])
    validator=shutil.which('appstreamcli')
    result=examine(repo,blocks['blocked-repositories'],validator=validator)
    result['appstreamcli_installed']=bool(validator)
    if not validator:
        result['validation_note']='Install appstreamcli for the full offline XML validation used by the catalogue build.'
    result['json']=next((x['url'] for x in index['apps'] if x['repository']==repo),None)
    result['listed']=bool(result['json'])
    result['instructions']=ROOT+'/AGENTS.md'
    if result['status'] in ('available','demo'):
        if result['listed']:
            live=json.loads(fetch(ROOT+'/apps/'+repo+'.json')[0])
            if all(live.get(k)==result.get(k) for k in ('id','status','flatpakref','categories')):
                return result
        with_guidance(result,'refresh')
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('repository', help='owner/repository')
    args=p.parse_args()
    try:
        result=diagnose(args.repository)
        print(json.dumps(result,indent=2))
        raise SystemExit(1 if 'guidance' in result else 0)
    except Exception as error:
        repo=args.repository if re.fullmatch(NAME,args.repository) else 'OWNER/REPO'
        print(json.dumps({'error':str(error),'guidance':guidance('diagnostic',repo)}))
        raise SystemExit(2)
