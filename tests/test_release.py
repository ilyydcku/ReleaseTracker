import pytest
from app.database import Database
from app.repository import Repository
from app.services import Service

@pytest.fixture
def service(tmp_path):
    return Service(Repository(Database(tmp_path / 'test.db')))

def test_control_scenario(service):
    v = service.save_version('1.0')
    service.save_bug(v, 'Обычная', 'Описание')
    b = service.save_bug(v, 'Блокирующая', 'Описание', 'blocker')
    assert not service.readiness(v)['ready']
    service.save_bug(v, 'Блокирующая', 'Описание', 'blocker', 'fixed', bug_id=b)
    assert not service.readiness(v)['ready']
    service.save_bug(v, 'Блокирующая', 'Описание', 'blocker', 'closed', bug_id=b)
    assert service.readiness(v)['ready']
    assert service.bugs(status='open')[0]['title'] == 'Обычная'
    service.save_bug(v, 'Блокирующая', 'Описание', 'blocker', 'open', bug_id=b)
    assert not service.readiness(v)['ready']
    assert service.bugs(severity='blocker')[0]['closed_at'] is None

def test_empty_and_isolation(service):
    a = service.save_version('1.0')
    b = service.save_version('2.0')
    assert service.readiness(a)['ready']
    service.save_bug(b, 'Блокирующая', 'Описание', 'blocker')
    assert service.readiness(a)['ready']
    assert not service.readiness(b)['ready']

@pytest.mark.parametrize('name,day', [('', None), ('1', '2026-02-30'), ('1', '20260101')])
def test_invalid_version(service, name, day):
    with pytest.raises(ValueError):
        service.save_version(name, planned_release_date=day)
    assert service.versions() == []

def test_invalid_bug(service):
    v = service.save_version('1')
    for args in [(999,'a','b','major'),(v,'','b','major'),(v,'a','b','bad'),(True,'a','b','major')]:
        with pytest.raises(ValueError):
            service.save_bug(*args)
    assert service.bugs() == []

def test_edit_search_duplicate(service):
    v = service.save_version('1')
    with pytest.raises(ValueError):
        service.save_version('1')
    service.save_version('2', version_id=v)
    b = service.save_bug(v,'Кнопка','Не работает')
    service.save_bug(v,'Кнопка','Исправлено','minor','closed',bug_id=b)
    assert service.bugs(search='КНОПКА', severity='minor')[0]['status'] == 'closed'
    assert service.versions()[0]['name'] == '2'

@pytest.mark.parametrize('text', ['\ud800', 'abc\x00def'])
def test_invalid_text(service, text):
    with pytest.raises(ValueError, match='недопустимый символ'):
        service.save_version(text)
    assert service.versions() == []
