"""The scanner and the intrusion detection are separate tools. This keeps them that way."""
import ast
from pathlib import Path

ROOT = Path(__file__).parents[1] / 'parallax'


def imported(folder: str) -> set[str]:
    """Top-level parts of Parallax that the files in this folder import."""
    found = set()
    for file in (ROOT / folder).rglob('*.py'):
        here = ('parallax', *file.relative_to(ROOT).parts[:-1])
        for node in ast.walk(ast.parse(file.read_text(encoding='utf-8'))):
            names = [a.name for a in node.names] if isinstance(node, ast.Import) else []
            if isinstance(node, ast.ImportFrom):
                base = '.'.join(here[:len(here) - node.level + 1]) if node.level else ''
                module = '.'.join(x for x in (base, node.module) if x)
                names = [module, *(f'{module}.{a.name}' for a in node.names)]
            found |= {n.split('.')[1] for n in names if n.startswith('parallax.')}
    return found


def test_neither_tool_uses_the_other():
    assert 'scanner' not in imported('ids') and 'chat' not in imported('ids')
    assert 'ids' not in imported('scanner') and 'chat' not in imported('scanner')
    assert {'wording', 'pdf', 'service'} <= imported('ids') & imported('scanner'), 'the check itself works'


def test_the_assistant_knows_neither_tool():
    assert not {'ids', 'scanner'} & imported('chat')
