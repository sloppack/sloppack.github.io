import unittest
from unittest.mock import patch

from sloppack.metadata import enrich
from static.check import display_text, parse_metadata, safe_path, fetch
from sloppack.render_media import rasterize


class Boundaries(unittest.TestCase):
    def test_languages(self):
        for label in ('東京', 'ผลงาน', 'العَرَبِيَّة', 'हिन्दी', 'یادداشت‌ها', '👩🏾‍💻'):
            self.assertEqual(display_text(label,72),label)
        self.assertEqual(display_text('Cafe\u0301',72),'Café')
        self.assertEqual(display_text('a\u202eb\u2066c\n  d',72),'abc d')
        self.assertLessEqual(len(display_text('a'+'\u0300'*5000,72)),7)

    def test_bounds(self):
        big='漢'*10000
        doc=parse_metadata(f"""<component><name>{big}</name><summary>{big}</summary>
             <description><p>{big}</p></description><releases>
             {'<release version="1"/>'*100}</releases></component>""".encode())
        app=enrich({'repository':'owner/app'},doc)
        copy=app['translations']['en']
        self.assertEqual(len(copy['name']),72)
        self.assertEqual(len(copy['summary']),180)
        self.assertLessEqual(sum(map(len,copy['description'])),2400)
        self.assertEqual(len(app['releases']),50)

    def test_xml(self):
        for invalid in (b'<!DOCTYPE component><component/>',b'<component>'+b'<a>'*30+b'</a>'*30+b'</component>',
                        b' '*512001, '<component/>'.encode('utf-16')):
            with self.assertRaises(ValueError):
                parse_metadata(invalid)
        with self.assertRaises(ValueError):
            rasterize(b'<svg xmlns="http://www.w3.org/2000/svg"><script/></svg>')

    def test_paths(self):
        for path in ('http://example.org/', 'https://localhost/', 'https://127.0.0.1/',
                     'https://user@example.org/', 'https://example.org/../x',
                     'https://example.org/file?x=1', 'https://example.org/file;more',
                     'https://example.org/file\n', 'https://example.org/{a,b}'):
            with self.assertRaises(ValueError):
                safe_path(path)

    @patch('static.check.subprocess.run')
    @patch('static.check.socket.gethostbyname',return_value='192.168.1.1')
    def test_internal_dns(self,resolve,run):
        with self.assertRaises(ValueError):
            fetch('https://example.org/app')
        run.assert_not_called()
