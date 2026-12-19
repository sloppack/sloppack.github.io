"""Fetch only publisher or repository images. Never deploy the input bytes."""
import hashlib
import os
from pathlib import Path
import subprocess
import sys

from static.check import fetch, public_host, safe_path

WORKER = str(Path(__file__).with_name('render_media.py'))


def local_image(url, app, icon=False):
    try:
        host = public_host(safe_path(url))
        if host == 'raw.githubusercontent.com':
            if not url.lower().startswith('https://raw.githubusercontent.com/'+app['repository']+'/'):
                return ''
        elif not app.get('remote') or public_host(app['remote']) != host:
            return ''
        data, _ = fetch(url, origin=host)
        result = subprocess.run(
            [sys.executable, '-I', WORKER, 'icon' if icon else 'shot'],
            input=data, capture_output=True, env={'PATH':os.defpath}, timeout=12, check=True)
        if not result.stdout.startswith(b'\x89PNG\r\n\x1a\n') or len(result.stdout)>5_000_000:
            return ''
        name = hashlib.sha256(result.stdout).hexdigest()+'.png'
        (Path('static/media') / name).write_bytes(result.stdout)
        return '/media/'+name
    except (OSError, ValueError, subprocess.SubprocessError):
        return ''


def thumbnail(path):
    data = Path('static'+path).read_bytes()
    result = subprocess.run(
        [sys.executable, '-I', WORKER, 'thumb'],
        input=data, capture_output=True, env={'PATH':os.defpath}, timeout=12, check=True)
    if result.stdout[:4]!=b'RIFF' or result.stdout[8:12]!=b'WEBP':
        raise ValueError('Invalid preview')
    name = hashlib.sha256(result.stdout).hexdigest()+'.webp'
    (Path('static/media') / name).write_bytes(result.stdout)
    return '/media/'+name


def prepare_media(app):
    if app['icon']:
        app['icon'] = local_image(app['icon'], app, icon=True)
    shots = []
    for shot in app['screenshots'][:6]:
        path = local_image(shot['url'], app)
        if path:
            try:
                shots.append(dict(shot, url=path, thumbnail=thumbnail(path)))
            except (ValueError, OSError, subprocess.SubprocessError):
                continue
    app['screenshots'] = shots
