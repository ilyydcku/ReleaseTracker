"""Additional end-to-end and boundary checks for stage 9."""
import csv
import json
from pathlib import Path

import pytest

from app.analytics import report
from app.classifier import Classifier, LABELS
from app.database import Database
from app.import_export import import_json, export_bugs
from app.models import SEVERITIES, STATUSES
from app.repository import Repository
from app.services import Service

DATA = Path(__file__).resolve().parents[1] / 'data'


@pytest.fixture
def service(tmp_path):
    return Service(Repository(Database(tmp_path / 'test.db')))


@pytest.mark.parametrize('severity', SEVERITIES)
@pytest.mark.parametrize('status', STATUSES)
def test_release_matrix(service, severity, status):
    vid = service.save_version('1.0')
    bid = service.save_bug(vid, 'Ошибка', 'Описание', severity, status)
    expected = severity != 'blocker' or status == 'closed'
    result = service.readiness(vid)
    assert result['ready'] is expected
    assert [b['id'] for b in result['blockers']] == ([] if expected else [bid])


def test_multiple_blockers_and_move(service):
    a, b = service.save_version('1.0'), service.save_version('2.0')
    first = service.save_bug(a, 'Первая', 'Описание', 'blocker')
    second = service.save_bug(a, 'Вторая', 'Описание', 'blocker')
    service.save_bug(a, 'Обычная', 'Описание')
    service.save_bug(a, 'Первая', 'Описание', 'blocker', 'closed', bug_id=first)
    assert [x['id'] for x in service.readiness(a)['blockers']] == [second]
    service.save_bug(b, 'Вторая', 'Описание', 'blocker', bug_id=second)
    assert service.readiness(a)['ready'] and not service.readiness(b)['ready']
    restored = Service(Repository(Database(service.repo.database.path)))
    assert restored.readiness(a)['ready'] and not restored.readiness(b)['ready']


def test_failed_edit_preserves_state(service):
    a, b = service.save_version('1.0'), service.save_version('2.0')
    bid = service.save_bug(a, 'Ошибка', 'Описание')
    before = service.versions(), service.bugs()
    with pytest.raises(ValueError):
        service.save_version('2.0', version_id=a)
    with pytest.raises(ValueError):
        service.save_bug(999, 'Ошибка', 'Описание', bug_id=bid)
    with pytest.raises(ValueError):
        service.readiness(999)
    assert (service.versions(), service.bugs()) == before


def test_import_conflict_rolls_back_new_rows(service, tmp_path):
    import_json(service.repo, DATA / 'demo_data.json')
    before = service.versions(), service.bugs()
    data = json.loads((DATA / 'demo_data.json').read_text(encoding='utf-8'))
    data['versions'].insert(0, dict(data['versions'][0], id=2000, name='3.0'))
    data['bugs'][0]['title'] = 'Конфликт'
    path = tmp_path / 'conflict.json'
    path.write_text(json.dumps(data), encoding='utf-8')
    with pytest.raises(ValueError, match='Конфликт'):
        import_json(service.repo, path)
    assert (service.versions(), service.bugs()) == before


def test_csv_escaping_and_sql_literals(service, tmp_path):
    vid = service.save_version("1'; DROP TABLE versions;--")
    service.save_bug(vid, '=1+1', 'Текст; с кавычками "и"\nпереносом')
    target = tmp_path / 'bugs.csv'
    export_bugs(service.repo, target)
    with target.open(encoding='utf-8-sig', newline='') as stream:
        row = next(csv.DictReader(stream, delimiter=';'))
    assert row['title'] == "'=1+1"
    assert row['description'] == 'Текст; с кавычками "и"\nпереносом'
    assert len(service.versions()) == 1 and len(service.bugs()) == 1


def test_analytics_period_boundaries():
    bugs = [
        dict(version_id=1, severity='major', status='closed', created_at='2025-12-31', closed_at='2026-01-01'),
        dict(version_id=1, severity='blocker', status='open', created_at='2026-01-31', closed_at=None),
        dict(version_id=2, severity='minor', status='open', created_at='2026-01-01', closed_at=None),
        dict(version_id=1, severity='minor', status='open', created_at='2026-02-01', closed_at=None),
    ]
    result = report(bugs, '2026-01-01', '2026-01-31', 1)
    assert result['total'] == 1
    assert sum(result['severity'].values()) == sum(result['status'].values()) == 1
    assert result['registered'] == [1] and result['closed'] == [1]


def test_classifier_reproducible():
    first, second = Classifier(DATA), Classifier(DATA)
    assert first.evaluate() == second.evaluate()
    assert set(first.test_y) == set(LABELS)
    assert first.predict('Пароль не принимается') == second.predict('Пароль не принимается')
