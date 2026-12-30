"""The check of one repository. The catalogue build and the publisher's check action both run this."""
import json
from pathlib import Path
import re

from jsonschema import Draft202012Validator
import yaml

from sloppack.metadata import enrich
from sloppack.quarantine import problem
from static.check import NAME, examine, with_guidance

LISTED = ('available','pending','demo')
DUPLICATE = 'An older repository already lists this app ID'
ROOT = Path(__file__).resolve().parent.parent


def blocked():
    blocks = yaml.safe_load((ROOT/'blocked.yml').read_text())['blocked-repositories']
    assert all(re.fullmatch(NAME,k) and isinstance(v,str) and v.strip() for k,v in blocks.items())
    return {k.lower():v for k,v in blocks.items()}


def check_repository(repo, blocks, validator):
    """Return the app or the reason it is rejected. Raise if it could not be checked."""
    app = examine(repo,blocks,enrich,validator)
    if app['status'] in LISTED:
        schema = Draft202012Validator(json.loads((ROOT/'static/api/v1/app.schema.json').read_text()))
        # Images are optional. The build converts them later and drops the unusable ones.
        reason = problem(dict(app,icon='',screenshots=[]),schema)
        if reason:
            return with_guidance(dict(repository=app['repository'],status='error',reason=reason),'build')
    return app
