import unittest
import json
from pathlib import Path

from app.knowledge import load_knowledge, retrieve, retrieve_evidence
from app.evaluate import ranking_comparison, retrieval_report


class KnowledgeTests(unittest.TestCase):
    def test_paraphrases_typos_and_multiple_sources(self):
        index = load_knowledge(Path(__file__).resolve().parents[1] / 'data' / 'knowledge.json')
        for question, expected in [
            ('How do I keep leaked credentials out of our repository?', ['secrets-management']),
            ('What authenication safeguards should administrators use?', ['authentication']),
            ('How do I restrict file uploads and what should our audit log record?', ['file-upload', 'security-logging']),
            ('Which browser cookie flags help protect sessions?', ['session-management']),
            ('How do I configure a DNS resolver?', []),
        ]:
            with self.subTest(question=question):
                self.assertEqual([row['id'] for row in retrieve_evidence(index, question)], expected)

    def test_reference_evaluation(self):
        path = Path(__file__).resolve().parents[1] / 'data' / 'knowledge.json'
        index = load_knowledge(path)
        self.assertEqual(index, load_knowledge(path))
        for query, expected in (
            ('How should I enforce least privilege?', 'access-control'),
            ('Do parameterized queries help with SQL injection?', 'injection-prevention'),
            ('What should go into a security audit log?', 'security-logging'),
            ('Should administrators use MFA?', 'authentication'),
        ):
            with self.subTest(query=query):
                self.assertEqual(retrieve(index, query)['id'], expected)
        self.assertIsNone(retrieve(index, 'How does DNS work?'))

    def test_release_evaluation_set(self):
        root = Path(__file__).resolve().parent
        cases = json.loads((root / 'fixtures' / 'knowledge-eval.json').read_text(encoding='utf-8'))
        self.assertEqual(
            retrieval_report(root.parent / 'data' / 'knowledge.json', cases),
            {'cases': 16, 'correct': 16, 'accuracy': 1.0, 'unsupported': 4, 'false_coverage': 0},
        )

    def test_ranked_retrieval_improves_reference_coverage(self):
        root = Path(__file__).resolve().parent
        cases = json.loads((root / 'fixtures' / 'knowledge-ranking-eval.json').read_text(encoding='utf-8'))
        report = ranking_comparison(root.parent / 'data' / 'knowledge.json', cases)
        self.assertEqual(report['ranked_retrieval']['false_coverage'], 0)
        self.assertGreater(report['ranked_retrieval']['citation_recall'], report['keyword_baseline']['citation_recall'])
        self.assertEqual(report['ranked_retrieval']['citation_precision'], 1)
