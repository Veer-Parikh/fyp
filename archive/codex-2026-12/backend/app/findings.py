"""Normalize supplied analysis evidence without scanning or following report URLs."""

import hashlib
import json
from .tool_reports import json_tool_report, xml_report

STATES = {'open', 'in_review', 'resolved', 'dismissed'}


def objects(value, limit):
    if not isinstance(value, list) or len(value) > limit or any(not isinstance(item, dict) for item in value):
        raise ValueError('Invalid or excessive SARIF records.')
    return value


def field(value, limit):
    return value[:limit] if isinstance(value, str) else ''


def import_findings(data):
    try:
        raw = data.decode('utf-8-sig').lstrip()
        if raw.startswith('<'):
            return tool_artifact(data, *xml_report(raw))
        report = json.loads(raw)
    except (UnicodeError, RecursionError) as exc:
        raise ValueError('Invalid report encoding or nesting.') from exc
    if not isinstance(report, dict):
        raise ValueError('Expected a report object.')
    if report.get('version') != '2.1.0':
        parsed = json_tool_report(report)
        if parsed:
            return tool_artifact(data, *parsed)
        raise ValueError('Unsupported report format.')
    findings = {}
    count = 0
    for run in objects(report.get('runs'), 100):
        for result in objects(run.get('results', []), 5000):
            count += 1
            if count > 5000:
                raise ValueError('Too many findings.')
            locations = objects(result.get('locations', []), 100)
            physical = locations[0].get('physicalLocation', {}) if locations else {}
            if not isinstance(physical, dict):
                raise ValueError('Invalid location.')
            artifact = physical.get('artifactLocation', {})
            region = physical.get('region', {})
            message = result.get('message', {})
            if not all(isinstance(item, dict) for item in (artifact, region, message)):
                raise ValueError('Invalid finding fields.')
            rule = field(result.get('ruleId'), 128) or 'unclassified'
            location = field(artifact.get('uri'), 512)
            line = region.get('startLine')
            line = line if type(line) is int and 0 < line <= 1_000_000_000 else None
            description = field(message.get('text'), 1000)
            severity = field(result.get('level'), 32)
            identity = hashlib.sha256(json.dumps([rule, location, line, description]).encode()).hexdigest()
            findings.setdefault(identity, {
                'id': identity, 'rule': rule, 'location': location, 'line': line, 'description': description,
                'severity': severity if severity in {'error', 'warning', 'note', 'none'} else 'warning',
                'state': 'open', 'history': [],
            })
    return {'schema': 'findings/v1', 'source': 'sarif', 'input_sha256': hashlib.sha256(data).hexdigest(),
            'findings': list(findings.values())}


def tool_artifact(data, source, services, alerts):
    findings = {}
    for count, alert in enumerate(alerts, start=1):
        if count > 5000:
            raise ValueError('Too many reported alerts.')
        identity = hashlib.sha256(json.dumps([alert['rule'], alert['location'], alert['title']]).encode()).hexdigest()
        findings.setdefault(identity, {'id': identity, **alert, 'line': None, 'state': 'open', 'history': []})
    inventory = {(row['host'], row['protocol'], row['port']): row for row in services}
    return {'schema': 'findings/v1', 'source': source, 'input_sha256': hashlib.sha256(data).hexdigest(),
            'findings': list(findings.values()), 'services': list(inventory.values())}
