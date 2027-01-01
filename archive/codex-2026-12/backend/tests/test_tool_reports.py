import json
import unittest

from app.findings import import_findings


class ToolReportTests(unittest.TestCase):
    def test_nmap_inventory_keeps_open_services_distinct(self):
        result = import_findings(b'''<?xml version="1.0"?>
        <!DOCTYPE nmaprun><nmaprun><host><address addr="192.0.2.10" addrtype="ipv4"/>
        <ports><port protocol="tcp" portid="443"><state state="open"/><service name="https"/></port>
        <port protocol="tcp" portid="22"><state state="filtered"/></port></ports></host></nmaprun>''')
        self.assertEqual(result['source'], 'nmap')
        self.assertEqual(result['findings'], [])
        self.assertEqual([(row['port'], row['service']) for row in result['services']], [(443, 'https')])

    def test_zap_deduplicates_and_removes_sensitive_url_parts(self):
        alert = {'pluginid': '10001', 'name': 'Review response headers', 'riskcode': '2',
                 'solution': '<p>Set the missing header</p>',
                 'instances': [{'uri': 'https://user:secret@example.test/account?token=secret#private'}]}
        result = import_findings(json.dumps({'site': [{'alerts': [alert, alert]}]}).encode())
        self.assertEqual(result['source'], 'zap')
        finding, = result['findings']
        self.assertEqual(finding['location'], 'https://example.test/account')
        self.assertEqual(finding['severity'], 'warning')
        self.assertNotIn('secret', str(result))

    def test_zap_xml_and_legacy_combined_json(self):
        xml = b'<OWASPZAPReport><site name="https://example.test"><alerts><alertitem><pluginid>1</pluginid><alert>Review cookie</alert><riskcode>1</riskcode></alertitem></alerts></site></OWASPZAPReport>'
        self.assertEqual(import_findings(xml)['findings'][0]['severity'], 'note')
        saved = {'result': {'target': 'example.test', 'nmap': {'ports': [
            {'port': 443, 'protocol': 'tcp', 'state': 'open', 'service': 'https'}]}, 'zap': {'alerts': [
            {'pluginId': '1', 'alert': 'Review cookie', 'risk': 'Low', 'url': 'https://example.test/'}]}}}
        combined = import_findings(json.dumps(saved).encode())
        self.assertEqual(combined['source'], 'legacy')
        self.assertEqual(len(combined['services']), 1)
        self.assertEqual(len(combined['findings']), 1)

    def test_xml_entities_are_rejected(self):
        with self.assertRaises(ValueError):
            import_findings(b'<!DOCTYPE nmaprun [<!ENTITY v "content">]><nmaprun>&v;</nmaprun>')
