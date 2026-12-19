import unittest
from xml.etree.ElementTree import fromstring

from sloppack.metadata import enrich


class MetadataTest(unittest.TestCase):
    def test_publisher_fields_and_fallback(self):
        doc = fromstring("""<component>
          <name>Demo</name><summary>Draw</summary><summary xml:lang="de">Zeichnen</summary>
          <description><p>Paint.</p><p xml:lang="de">Malen.</p></description>
          <url type="help">javascript:alert(1)</url>
          <screenshots>
            <screenshot><image>https://example.org/image.png</image><caption>Welcome</caption></screenshot>
            <screenshot><image>file:///etc/passwd</image></screenshot>
          </screenshots>
          <releases><release version="1.0"><description><p>First</p></description></release></releases>
        </component>""")
        app = enrich({'repository':'artist/example'}, doc)
        self.assertEqual(app['path'], '/apps/artist/example/')
        self.assertEqual(app['translations']['de']['description'], ['Malen.'])
        self.assertEqual(app['translations']['de']['summary'], 'Zeichnen')
        self.assertTrue(app['translations']['fr']['fallback'])
        self.assertEqual(app['releases'][0]['notes']['es'], ['First'])
        self.assertEqual(len(app['screenshots']), 1)
        self.assertEqual(app['screenshots'][0]['captions']['fr'], 'Welcome')
        self.assertEqual(app['links'], {})
