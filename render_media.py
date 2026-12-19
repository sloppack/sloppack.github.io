"""Resource-limited image conversion worker. Reads stdin and emits a new PNG."""
import io
import re
import resource
import subprocess
import sys
from xml.etree import ElementTree as ET

from PIL import Image


def rasterize(data):
    # Reconstruct simple geometry only. No external resources, CSS or scripting.
    if len(data)>150000 or b'\0' in data or b'<!DOCTYPE' in data.upper() or b'<!ENTITY' in data.upper():
        raise ValueError('Unsupported SVG')
    original = ET.fromstring(data.decode('utf-8-sig'))
    if original.tag != '{http://www.w3.org/2000/svg}svg':
        raise ValueError('Expected SVG')
    nodes = list(original.iter())
    if len(nodes)>1000:
        raise ValueError('Complex SVG')
    elements = {'svg','g','circle','ellipse','line','path','rect','polygon','polyline'}
    numbers = set('x y x1 x2 y1 y2 rx ry cx cy r width height stroke-width opacity viewBox points'.split())
    for node in nodes:
        node.tag = node.tag.removeprefix('{http://www.w3.org/2000/svg}')
        if node.tag not in elements:
            raise ValueError('Unsupported SVG element')
        node.text = node.tail = None
        for key,val in list(node.attrib.items()):
            if key in numbers and re.fullmatch(r'[0-9.eE+, -]+',val):
                continue
            if key in ('stroke','fill') and re.fullmatch(r'#[0-9a-fA-F]{3,8}|[a-zA-Z]+',val):
                continue
            if key=='d' and re.fullmatch(r'[MmLlHhVvCcSsQqTtAaZz0-9.eE+, -]+',val):
                continue
            if key in ('stroke-linejoin','stroke-linecap') and val in ('round','square','butt','miter','bevel'):
                continue
            del node.attrib[key]
    original.set('xmlns','http://www.w3.org/2000/svg')
    return subprocess.run(['rsvg-convert','-w','192','-h','192','-a'],
                          input=ET.tostring(original), capture_output=True, timeout=5, check=True).stdout


if __name__=='__main__':
    resource.setrlimit(resource.RLIMIT_AS,(768<<20,768<<20))
    resource.setrlimit(resource.RLIMIT_CPU,(6,7))
    data = sys.stdin.buffer.read(4000001)
    if sys.argv[1]=='icon':
        data = rasterize(data)
    with Image.open(io.BytesIO(data),formats=['PNG','JPEG','WEBP']) as img:
        if img.width*img.height>12000000 or getattr(img,'is_animated',False):
            raise ValueError('Unsupported dimensions or animation')
        if sys.argv[1]=='thumb':
            img.thumbnail((560,480))
        else:
            img.thumbnail((1600,1200))
        clean=img.convert('RGBA')
        clean.info.clear()
        if sys.argv[1]=='thumb':
            clean.save(sys.stdout.buffer,format='WEBP',quality=78)
        else:
            clean.save(sys.stdout.buffer,format='PNG')
