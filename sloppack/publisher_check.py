"""Check a published app from its own workflow, with the code that builds the catalogue."""
import json
import os
import shutil
import subprocess
import sys
import time

from sloppack.repository import DUPLICATE, blocked, check_repository
from static.check import ROOT, fetch, with_guidance

# A new Pages deployment can take a few minutes to reach every server.
SETTLING = ('reference','signing','tls')


def live(path):
    return json.loads(fetch(ROOT+path)[0])


def rival(app, index):
    """Another listed repository of the same owner that already has this app ID."""
    repos = [entry['repository'] for entry in index]
    if app['repository'] in repos:
        return False
    owner = app['repository'].split('/')[0]+'/'
    return any(live('/apps/'+repo+'.json')['id'].lower()==app['id'].lower()
               for repo in repos if repo.startswith(owner))


def verdict(repo, blocks, validator, minutes=5, sleep=time.sleep):
    """Return ok, failed or unknown with a reason and guidance."""
    try:
        app = check_repository(repo,blocks,validator)
        for _ in range(minutes*2):
            if app.get('guidance',{}).get('code') not in SETTLING:
                break
            sleep(30)
            app = check_repository(repo,blocks,validator)
    except (OSError,ValueError,subprocess.SubprocessError) as error:
        return 'unknown', 'GitHub could not be reached: '+type(error).__name__, {}
    if app['status'] not in ('available','demo'):
        return 'failed', app['reason'], app
    try:
        index = live('/api/v1/apps.json')['apps']
        if rival(app,index):
            return 'failed', DUPLICATE, with_guidance(app,'metadata')
    except (OSError,ValueError,KeyError,subprocess.SubprocessError):
        return 'ok', 'The app is ready. Sloppack could not be reached to see whether it is listed.', {}
    if any(entry['repository']==app['repository'] for entry in index):
        return 'ok', f'The app is ready and listed at {ROOT}/apps/{app["repository"]}/', {}
    return 'ok', f'The app is ready. It appears after the next refresh, see {ROOT}/build/', {}


def report(result, reason, details):
    lines = ['## Sloppack: '+{'ok':'passed','failed':'failed','unknown':'not checked'}[result], '', reason]
    fix = details.get('guidance',{})
    for title, key in (('How to fix it','agent_action'),('For the repository owner','owner_action')):
        if fix.get(key):
            lines += ['', f'**{title}:** {fix[key]}']
    if details.get('checks'):
        lines += ['', 'Addresses tried:', '']+['    '+' '.join(line.split()) for line in details['checks']]
    if fix:
        lines += ['', 'Instructions: '+fix['instructions']]
    return '\n'.join(lines)+'\n'


def main():
    validator = shutil.which('appstreamcli')
    if not validator:
        raise RuntimeError('Install appstreamcli')
    result, reason, details = verdict(os.environ['REPOSITORY'],blocked(),validator,int(os.getenv('WAIT_MINUTES') or 5))
    text = report(result,reason,details)
    # Indented, so that no line can form a GitHub workflow command.
    print('\n'.join('  '+line for line in text.splitlines()))
    level = {'ok':'notice','failed':'error','unknown':'warning'}[result]
    print(f'::{level} title=Sloppack::'+' '.join(reason.split()).replace('%','%25'))
    if os.getenv('GITHUB_STEP_SUMMARY'):
        with open(os.environ['GITHUB_STEP_SUMMARY'],'a') as summary:
            summary.write(text)
    return result=='failed'


if __name__=='__main__':
    sys.exit(main())
