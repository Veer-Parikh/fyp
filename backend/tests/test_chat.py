import json
from pathlib import Path

import httpx
import numpy as np
import pytest

from parallax.chat import assistant, library
from parallax.chat.encoder import encoder

RECORD = assistant.Record('system', 'Shop', {'R1': 'Shop has 1 weak point.', 'W1': 'critical: Path traversal (CVE-2021-41773), behind P1.'}, lambda q: [{'text': 'Update Apache.', 'cites': ['W1']}] if 'fix' in q else None, ['What should I fix first?'])
said = lambda a: ' '.join(b['text'] for b in a['blocks'])


def gemini(monkeypatch, blocks, sent=None):
    def post(url, **k):
        if sent is not None:
            sent.update(k)
        return httpx.Response(200, json={'candidates': [{'content': {'parts': [{'text': json.dumps(blocks)}]}}]}, request=httpx.Request('POST', url))
    monkeypatch.setenv('GEMINI_API_KEY', 'test-key')
    monkeypatch.setattr(httpx, 'post', post)


def test_the_encoder_matches_the_original_model():
    """Reference vectors made by the published model in PyTorch."""
    rows = json.loads((Path(__file__).parent / 'bge_reference.json').read_text(encoding='utf-8'))
    close = (encoder().encode([r['text'] for r in rows]) * np.array([r['vector'] for r in rows])).sum(1)
    assert close.min() > .999


@pytest.mark.parametrize('question,topic', [('how do I stop people seeing other customers invoices by changing the number in the link', 'A01'), ('is md5 ok for passwords', 'A02'), ('we use an old version of a library', 'A06'),
                                            ('how does ssrf reach cloud metadata', 'A10'), ('what is a syn flood', 'Parallax guide'), ('how do I protect redis', 'Parallax guide'), ('what is sql injection', 'A03')])
def test_everyday_questions_find_the_right_subject(question, topic):
    assert topic in library.guidance(question)[0]['topic']


@pytest.mark.parametrize('question', ['what is a good pasta recipe', 'who won the cricket match yesterday', 'tell me a joke', 'how do I center a div'])
def test_unrelated_questions_find_nothing(question, monkeypatch):
    monkeypatch.delenv('GEMINI_API_KEY', raising=False)
    answer = assistant.reply(question, [])
    assert library.guidance(question) == [] and 'nothing on that' in said(answer) and answer['sources'] == []


def test_a_vulnerability_is_matched_exactly_or_not_at_all(monkeypatch):
    gemini(monkeypatch, [{'text': 'It is bad.', 'cites': ['CVE-2021-41773']}])
    known = assistant.reply('What is cve 2021 41773?', [], gemini=False)
    assert known['sources'][0]['id'] == 'CVE-2021-41773' and 'path traversal' in said(known).lower()
    unknown = assistant.reply('What is CVE-2021-99999999?', [])
    assert unknown['by'] == 'library' and "won't guess" in said(unknown) and not unknown['sources'], 'Gemini is not asked about a number nobody knows'
    assert library.numbers('CVE-2020-0001 and cve-2020-0001') == ['CVE-2020-0001']
    assert "won't guess" in said(assistant.reply('Compare CVE-2021-41773 and CVE-2021-99999999', [], gemini=False))


def test_vulnerabilities_can_be_searched_by_subject():
    found = library.records('which redis vulnerabilities were published in 2022')
    assert found and all(r['id'].startswith('CVE-2022-') and 'redis' in r['summary'].lower() for r in found)
    assert library.records('how do I make redis faster') == []


def test_a_follow_up_keeps_the_subject():
    history = [{'role': 'you', 'text': 'What is SQL injection?'}, {'role': 'assistant', 'text': '...'}]
    answer = assistant.reply('How do I prevent it?', history, gemini=False)
    assert any('A03' in s['title'] for s in answer['sources'])
    flaw = assistant.reply('How serious is it?', [{'role': 'you', 'text': 'What is CVE-2021-41773?'}], gemini=False)
    assert flaw['sources'][0]['id'] == 'CVE-2021-41773'


def test_the_open_record_is_used_and_only_when_it_is_open():
    answer = assistant.reply('What should I fix?', [], RECORD, gemini=False)
    assert said(answer) == 'Update Apache.' and answer['sources'] == [{'id': 'W1', 'kind': 'record', 'title': 'Shop', 'text': RECORD.facts['W1']}]
    here = assistant.reply('What is CVE-2021-41773?', [], RECORD, gemini=False)
    assert 'matches software found on this system' in said(here)
    assert 'matches software' not in said(assistant.reply('What is CVE-2021-41773?', [], gemini=False))


def test_gemini_is_held_to_the_evidence(monkeypatch):
    sent = {}
    gemini(monkeypatch, [{'text': 'Use prepared statements.', 'cites': ['O1', 'NOPE']}, {'text': 'Also see CVE-2019-0708.', 'cites': []}, {'text': 'D7 shows it.', 'cites': []}, {'text': 'Input is never trusted.', 'cites': []}], sent)
    monkeypatch.setattr(library, 'guidance', lambda text: [{'id': 1, 'topic': 'OWASP A03', 'title': 'Injection', 'question': 'q', 'answer': 'a'}])
    answer = assistant.reply('How do I stop SQL injection?', [{'role': 'you', 'text': 'hi'}], RECORD)
    assert answer['by'] == 'gemini' and [(b['text'], b['cites']) for b in answer['blocks']] == [('Use prepared statements.', ['O1']), ('Input is never trusted.', [])]
    assert sent['headers'] == {'x-goog-api-key': 'test-key'} and 'W1' in sent['json']['contents'][-1]['parts'][0]['text'] and len(sent['json']['contents']) == 2


@pytest.mark.parametrize('blocks,words', [([{'text': 'See CVE-2019-0708.', 'cites': []}], 'thrown away'), ('nonsense', 'did not answer'), ([1], 'did not answer')])
def test_a_bad_answer_from_gemini_falls_back_to_the_library(monkeypatch, blocks, words):
    gemini(monkeypatch, blocks)
    answer = assistant.reply('How do I stop SQL injection?', [])
    assert answer['by'] == 'library' and words in answer['note'] and answer['sources']


@pytest.mark.parametrize('codes,by,words', [([503, 200], 'gemini', None), ([503, 503], 'library', 'busy'), ([429, 429], 'library', 'limit'), ([400], 'library', 'Check the key')])
def test_a_busy_gemini_is_asked_once_more(monkeypatch, codes, by, words):
    left = list(codes)
    good = {'candidates': [{'content': {'parts': [{'text': json.dumps([{'text': 'Use prepared statements.', 'cites': []}])}]}}]}
    monkeypatch.setenv('GEMINI_API_KEY', 'test-key')
    monkeypatch.setattr(assistant, 'PAUSE', 0)
    monkeypatch.setattr(httpx, 'post', lambda url, **k: httpx.Response(left.pop(0), json=good, request=httpx.Request('POST', url)))
    answer = assistant.reply('How do I stop SQL injection?', [])
    assert answer['by'] == by and not left and (words is None or words in answer['note'])


def test_without_gemini_nothing_is_sent(monkeypatch):
    monkeypatch.setenv('GEMINI_API_KEY', 'test-key')
    monkeypatch.setattr(httpx, 'post', lambda *a, **k: pytest.fail('a question left the computer'))
    assert assistant.reply('How do I stop SQL injection?', [], RECORD, gemini=False)['by'] == 'library'
    assert 'answer questions' in said(assistant.reply('hello', []))
