import csv
import json
from pathlib import Path
import pytest
from app.database import Database
from app.repository import Repository
from app.import_export import import_json, export_readiness, export_bugs

DEMO = Path(__file__).resolve().parents[1] / 'data' / 'demo_data.json'

@pytest.fixture
def repo(tmp_path):
    return Repository(Database(tmp_path / 'test.db'))

def test_repeat_and_export(repo, tmp_path):
    assert import_json(repo, DEMO) == {'versions':2,'bugs':3,'skipped':0}
    assert import_json(repo, DEMO) == {'versions':0,'bugs':0,'skipped':5}
    path = tmp_path / 'ready.csv'
    export_readiness(repo, path)
    with path.open(encoding='utf-8-sig') as f:
        rows = list(csv.DictReader(f, delimiter=';'))
    assert [(r['ready'],r['blockers']) for r in rows] == [('no','1'),('yes','0')]
    export_bugs(repo, path)
    with path.open(encoding='utf-8-sig') as f:
        assert len(list(csv.DictReader(f, delimiter=';'))) == 3

def test_atomic_bad_fk(repo, tmp_path):
    data = json.loads(DEMO.read_text(encoding='utf-8'))
    data['bugs'][-1]['version_id'] = 9999
    path = tmp_path / 'bad.json'
    path.write_text(json.dumps(data), encoding='utf-8')
    with pytest.raises(ValueError):
        import_json(repo, path)
    assert repo.versions() == repo.bugs() == []

def test_conflict(repo, tmp_path):
    import_json(repo, DEMO)
    data = json.loads(DEMO.read_text(encoding='utf-8'))
    data['bugs'][0]['title'] = 'Конфликт'
    path = tmp_path / 'conflict.json'
    path.write_text(json.dumps(data), encoding='utf-8')
    before = repo.bugs()
    with pytest.raises(ValueError, match='Конфликт'):
        import_json(repo, path)
    assert repo.bugs() == before

def test_invalid_json(repo, tmp_path):
    path = tmp_path / 'bad.json'
    path.write_text('{', encoding='utf-8')
    with pytest.raises(ValueError):
        import_json(repo, path)
    assert repo.versions() == []

def test_future_event_rejected(repo, tmp_path):
    data = json.loads(DEMO.read_text(encoding='utf-8'))
    data['bugs'][0]['created_at'] = '9999-12-31'
    path = tmp_path / 'future.json'
    path.write_text(json.dumps(data), encoding='utf-8')
    with pytest.raises(ValueError, match='будущем'):
        import_json(repo, path)
    assert repo.versions() == repo.bugs() == []

def test_duplicate_json_key(repo, tmp_path):
    path = tmp_path / 'duplicate.json'
    path.write_text('{"versions":[],"bugs":[1],"bugs":[]}', encoding='utf-8')
    with pytest.raises(ValueError, match='Повторяющийся ключ'):
        import_json(repo, path)
    assert repo.versions() == repo.bugs() == []

def test_bad_unicode_import(repo, tmp_path):
    data = json.loads(DEMO.read_text(encoding='utf-8'))
    data['bugs'][0]['title'] = '\ud800'
    path = tmp_path / 'unicode.json'
    path.write_text(json.dumps(data), encoding='utf-8')
    with pytest.raises(ValueError, match='недопустимый символ'):
        import_json(repo, path)
    assert repo.versions() == repo.bugs() == []

@pytest.mark.parametrize('exporter', [export_bugs, export_readiness])
def test_protect_database(repo, tmp_path, exporter):
    import_json(repo, DEMO)
    before = repo.bugs()
    with pytest.raises(ValueError, match='базы данных'):
        exporter(repo, repo.database.path)
    with pytest.raises(ValueError, match='расширение'):
        exporter(repo, tmp_path / 'wrong.json')
    assert repo.bugs() == before

def test_nested_json_is_rejected(repo, tmp_path):
    path = tmp_path / 'nested.json'
    path.write_text('[' * 10000 + ']' * 10000, encoding='utf-8')
    with pytest.raises(ValueError):
        import_json(repo, path)
    assert repo.versions() == repo.bugs() == []
