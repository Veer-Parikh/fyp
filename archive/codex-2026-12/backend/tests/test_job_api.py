import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.foundation import app


class JobApiTests(unittest.TestCase):
    def test_worker_and_owner_boundary(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict(
            'os.environ', {'IDS_DB_PATH': str(Path(directory) / 'queue.db')}
        ), TestClient(app) as client:
            alice = client.post('/api/v1/sessions').json()['token']
            bob = client.post('/api/v1/sessions').json()['token']
            headers = {'Authorization': f'Bearer {alice}', 'Idempotency-Key': 'fixture'}
            path = '/api/v1/jobs/check'
            result = client.post(path, headers=headers, content=b'fixture')
            self.assertEqual(result.status_code, 202)
            job_id = result.json()['id']
            self.assertEqual(client.post(path, headers=headers, content=b'fixture').json()['id'], job_id)
            artifact = f'/api/v1/artifacts/{job_id}'
            for _ in range(30):
                response = client.get(artifact, headers=headers)
                if response.status_code == 200:
                    break
                time.sleep(0.05)
            self.assertEqual(response.json(), {'verified': True, 'bytes': 7})
            for protected in (artifact, f'/api/v1/jobs/{job_id}'):
                self.assertEqual(client.get(protected, headers={'Authorization': f'Bearer {bob}'}).status_code, 404)
            recent = '/api/v1/jobs/recent/check'
            self.assertEqual(client.get(recent, headers=headers).json()[0]['id'], job_id)
            self.assertEqual(client.get(recent, headers={'Authorization': f'Bearer {bob}'}).json(), [])
            self.assertIn('ids_jobs{state="succeeded"} 1', client.get('/health/metrics').text)
