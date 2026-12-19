"""Fail deployment if rendered HTML introduces active or remote content."""
from html.parser import HTMLParser
from pathlib import Path
import base64
import hashlib
import re


class Audit(HTMLParser):
    def __init__(self, root=Path("public")):
        super().__init__()
        self.root = root
        self.policy = ''
        self.integrity = ''

    def handle_starttag(self, tag, attrs):
        fields = dict(attrs)
        if tag in ('iframe','object','embed','base','style','form','svg','math','video','audio'):
            raise ValueError(f'Unexpected element {tag}')
        for key, value in attrs:
            if key.startswith('on') or key in ('style','srcset','srcdoc','ping','formaction'):
                raise ValueError(f'Unexpected attribute {key}')
            if key == 'src' and not re.fullmatch(r'/(?:pack\.svg|badge(?:-(?:de|es|fr))?\.svg|media/[a-f0-9]{64}\.(?:png|webp)|catalogue\.[a-f0-9]{96}\.js)',value):
                raise ValueError('Unexpected asset path')
        if tag=='meta' and 'http-equiv' in fields:
            if fields['http-equiv'].lower()!='content-security-policy':
                raise ValueError('Unexpected HTTP directive')
            self.policy=fields['content']
        if tag=='script':
            src=fields.get('src','')
            if self.integrity or not src.startswith('/catalogue.'):
                raise ValueError('Unexpected script')
            raw=(self.root/src[1:]).read_bytes()
            self.integrity='sha384-'+base64.b64encode(hashlib.sha384(raw).digest()).decode()
            if fields.get('integrity')!=self.integrity:
                raise ValueError('Script digest mismatch')

    def verify(self):
        for item in ["default-src 'none'", "form-action 'none'", "img-src 'self'",
                     "base-uri 'none'", "script-src '"+self.integrity+"'"]:
            if not self.integrity or item not in self.policy:
                raise ValueError('Missing browser controls')


if __name__=='__main__':
    for file in Path('public').rglob('*.html'):
        if file.as_posix()=='public/en/index.html':  # Hugo's fixed default-language alias
            continue
        audit=Audit()
        audit.feed(file.read_text())
        audit.close()
        audit.verify()
