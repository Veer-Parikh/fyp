"""Words both tools use."""

import re

SERVICES = {21: 'FTP', 22: 'SSH', 23: 'Telnet', 25: 'Email', 53: 'DNS', 80: 'Web', 110: 'Mail', 139: 'File sharing', 143: 'Mail', 389: 'Directory', 443: 'Secure web', 445: 'File sharing',
            1433: 'SQL Server', 3306: 'MySQL', 3389: 'Remote desktop', 5432: 'PostgreSQL', 5900: 'Screen sharing', 6379: 'Redis', 8080: 'Web', 8443: 'Secure web', 9200: 'Elasticsearch', 27017: 'MongoDB'}


def service_name(port: int, fallback: str = '') -> str:
    return SERVICES.get(port) or (fallback.upper() if fallback and len(fallback) < 5 else fallback.capitalize()) or f'Port {port}'


def duration(seconds: float) -> str:
    if seconds < 1:
        return 'under a second'
    if seconds < 90:
        n = round(seconds)
        return f'{n} second{"s" if n != 1 else ""}'
    minutes = round(seconds / 60)
    return f'{minutes} minutes'


def about_security(text: str) -> bool:
    """Whether a question is about security at large, such as how port scans work, and not about the record on screen."""
    return bool(re.search(r'\bwhat (is|are) an? |\bhow does |\bhow do (?!i |we |you |they )|\bexplain how |\bexamples?\b', text.lower()))


def listed(items: list[str]) -> str:
    return ' and '.join([', '.join(items[:-1]), items[-1]] if len(items) > 1 else items)


def shorten(text: str, most: int) -> str:
    """Fit long outside text in a limit: end at a sentence when a good part of it survives, otherwise at a word."""
    text = text.strip()
    if len(text) < most:
        return text
    cut = text[:most - 1]
    stops = [m.end() for m in re.finditer(r'[.!?](?=\s)', cut)]
    if stops and stops[-1] >= most // 2:
        return cut[:stops[-1]]
    word = max(text.rfind(space, 0, most) for space in ' \n\t')
    return (text[:word] if word > 0 else cut).rstrip(' ,;:(') + '…'
