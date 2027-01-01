import io
import json
import logging
import re
import unittest

from fastapi.testclient import TestClient

from app.foundation import app
from app.observability import JsonLogFormatter


class FoundationTests(unittest.TestCase):
    def setUp(self):
        self.client = self.enterContext(TestClient(app))

    def test_health_and_readiness(self):
        self.assertEqual(self.client.get('/health/live').json(), {'status': 'ok'})
        self.assertEqual(self.client.get('/health/ready').json(), {'status': 'ready'})

    def test_grounded_answer_and_unsupported_question(self):
        answer = self.client.post('/api/chat', json={'message': 'What is least privilege?'}).json()
        self.assertTrue(answer['context_used'])
        self.assertIn('access control', answer['response'].lower())
        self.assertEqual(answer['source'], 'OWASP sample: Broken Access Control')

        unmatched = self.client.post('/api/chat', json={'message': 'How does DNS work?'}).json()
        self.assertFalse(unmatched['context_used'])
        self.assertIsNone(unmatched['source'])

    def test_bad_input_has_a_bounded_error(self):
        for payload in ({'message': '   '}, {'message': 'a' * 2001}, {'other': 'secret'}, {'message': 123}):
            with self.subTest(payload_type=type(payload.get('message'))):
                response = self.client.post('/api/chat', json=payload)
                self.assertEqual(response.status_code, 422)
                self.assertEqual(response.json(), {'detail': 'Enter a question between 1 and 2000 characters.'})

    def test_request_logging_omits_client_data(self):
        stream = io.StringIO()
        handler = logging.StreamHandler(stream)
        handler.setFormatter(JsonLogFormatter())
        logger = logging.getLogger('ids.api')
        logger.addHandler(handler)
        self.addCleanup(logger.removeHandler, handler)

        chat = self.client.post('/api/chat?token=private-query', json={'message': 'private-message'},
                                headers={'X-Request-ID': 'private-header'})
        unknown = self.client.get('/private-path')
        events = [json.loads(line) for line in stream.getvalue().splitlines()]

        self.assertEqual(len(events), 2)
        self.assertEqual(events[0]['request_id'], chat.headers['X-Request-ID'])
        self.assertIsNotNone(re.fullmatch(r'[a-f0-9]{32}', events[0]['request_id']))
        self.assertEqual(events[0]['route'], '/api/chat')
        self.assertEqual(events[0]['status'], 200)
        self.assertGreaterEqual(events[0]['duration_ms'], 0)
        self.assertEqual(events[1]['route'], '<unmatched>')
        self.assertEqual(events[1]['status'], 404)
        self.assertEqual(unknown.status_code, 404)
        self.assertNotIn('private-', stream.getvalue())

    def test_legacy_scan_routes_are_absent(self):
        self.assertEqual(self.client.get('/scan/combined').status_code, 404)
