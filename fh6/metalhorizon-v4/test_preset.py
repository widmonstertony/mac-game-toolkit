import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET
import setup


class PresetTests(unittest.TestCase):
    def setUp(self):
        self.profile = {'settings': {'ResolutionWidth': {'value': '3472'}},
                        'options': {'DLSSGMode': '1'}}
        self.xml = (b'<UserConfig Version="52"><ResolutionWidth value="1440"/>'
                    b'<option id="DLSSGMode" value="0"/><option id="AudioQuality" value="4"/>'
                    b'<controls value="unchanged"/></UserConfig>')

    def test_matching_fields_only(self):
        with patch.object(setup.json, 'loads', return_value=self.profile):
            edited, keys = setup.graphics(self.xml, False)
            self.assertEqual(keys, ['DLSSGMode'])
            self.assertEqual(setup.graphics(edited, False), (edited, []))
            self.assertEqual(setup.graphics(edited, True)[1], ['ResolutionWidth'])
            doc = ET.fromstring(edited)
            self.assertEqual(doc.find('controls').get('value'), 'unchanged')
            self.assertEqual(doc.find('option[@id="AudioQuality"]').get('value'), '4')

    def test_mismatched_schema(self):
        with patch.object(setup.json, 'loads', return_value=self.profile):
            for raw in (self.xml.replace(b'52', b'51'), self.xml.replace(b'DLSSGMode', b'Other'),
                        self.xml.replace(b'AudioQuality', b'DLSSGMode')):
                with self.assertRaises(ValueError):
                    setup.graphics(raw, False)


if __name__ == '__main__':
    unittest.main()
