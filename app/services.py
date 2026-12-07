"""Application rules, independent from graphical interface."""
import sqlite3
from datetime import date
from app.models import clean_text, valid_date, positive_id, bug_fields

def blockers(bugs, version_id):
    return [b for b in bugs if b['version_id'] == version_id and b['severity'] == 'blocker' and b['status'] != 'closed']

class Service:
    def __init__(self, repo):
        self.repo = repo

    def versions(self):
        return self.repo.versions()

    def bugs(self, version_id=None, severity=None, status=None, search=''):
        query = search.casefold().strip()
        return [b for b in self.repo.bugs()
                if (version_id is None or b['version_id'] == version_id)
                and (not severity or b['severity'] == severity)
                and (not status or b['status'] == status)
                and (not query or query in (b['title'] + ' ' + b['description']).casefold())]

    def save_version(self, name, description='', planned_release_date=None, version_id=None):
        name = clean_text(name, 'Версия')
        description = clean_text(description, 'Описание', False)
        planned_release_date = valid_date(planned_release_date, True)
        try:
            if version_id is None:
                return self.repo.create_version(name, description, date.today().isoformat(), planned_release_date)
            if not self.repo.update_version(positive_id(version_id), name, description, planned_release_date):
                raise ValueError('Версия не найдена')
            return version_id
        except sqlite3.IntegrityError as exc:
            raise ValueError('Версия с таким номером уже существует') from exc

    def save_bug(self, version_id, title, description, severity='major', status='open', category='', bug_id=None):
        fields = bug_fields(version_id, title, description, severity, status, category)
        if version_id not in {v['id'] for v in self.versions()}:
            raise ValueError('Версия не найдена')
        now = date.today().isoformat()
        if bug_id is None:
            return self.repo.create_bug(*fields, now, now if status == 'closed' else None)
        if not self.repo.update_bug(positive_id(bug_id), *fields, now):
            raise ValueError('Ошибка не найдена')
        return bug_id

    def readiness(self, version_id):
        if positive_id(version_id) not in {v['id'] for v in self.versions()}:
            raise ValueError('Версия не найдена')
        blocking = blockers(self.bugs(), version_id)
        return {'ready': not blocking, 'blockers': blocking}
