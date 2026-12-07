"""Atomic, idempotent JSON import and CSV exports."""
import csv
import json
import sqlite3
from pathlib import Path
from datetime import date
from app.models import clean_text, positive_id, valid_date, bug_fields
from app.services import blockers

VERSION_FIELDS = ('id','name','description','created_at','planned_release_date')
BUG_FIELDS = ('id','version_id','title','description','severity','status','category','created_at','closed_at')

def validate_record(record, fields):
    if not isinstance(record, dict) or set(record) != set(fields):
        raise ValueError('Неверный набор полей записи')
    positive_id(record['id'])
    return record.copy()

def parse_data(payload):
    if not isinstance(payload, dict) or set(payload) != {'versions','bugs'} or not all(isinstance(payload[k], list) for k in payload):
        raise ValueError('JSON должен содержать массивы versions и bugs')
    versions, bugs = [], []
    for raw in payload['versions']:
        v = validate_record(raw, VERSION_FIELDS)
        v['name'] = clean_text(v['name'], 'Версия')
        v['description'] = clean_text(v['description'], 'Описание', False)
        v['created_at'] = valid_date(v['created_at'])
        v['planned_release_date'] = valid_date(v['planned_release_date'], True)
        versions.append(v)
    for raw in payload['bugs']:
        b = validate_record(raw, BUG_FIELDS)
        keys = BUG_FIELDS[1:7]
        b.update(zip(keys, bug_fields(*(b[k] for k in keys))))
        b['created_at'] = valid_date(b['created_at'])
        b['closed_at'] = valid_date(b['closed_at'], True)
        if (b['status'] == 'closed') != (b['closed_at'] is not None) or (b['closed_at'] and b['closed_at'] < b['created_at']):
            raise ValueError('Дата закрытия не соответствует статусу или дате создания')
        bugs.append(b)
    today = date.today().isoformat()
    if any(r['created_at'] > today for r in versions + bugs) or any(b['closed_at'] and b['closed_at'] > today for b in bugs):
        raise ValueError('Дата регистрации или закрытия не может быть в будущем')
    return versions, bugs

def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f'Повторяющийся ключ JSON: {key}')
        result[key] = value
    return result

def import_json(repo, path):
    try:
        payload = json.loads(Path(path).read_text(encoding='utf-8-sig'), object_pairs_hook=unique_object)
    except (UnicodeError, json.JSONDecodeError, RecursionError) as exc:
        raise ValueError('Некорректный JSON') from exc
    versions, bugs = parse_data(payload)
    counts = {'versions':0,'bugs':0,'skipped':0}
    try:
        with repo.database.connect() as conn:
            conn.execute('BEGIN IMMEDIATE')
            for table, fields, records in [('versions', VERSION_FIELDS, versions), ('bugs', BUG_FIELDS, bugs)]:
                for record in records:
                    old = conn.execute(f'SELECT * FROM {table} WHERE id=?', (record['id'],)).fetchone()
                    if old is not None:
                        if dict(old) != record:
                            raise ValueError(f'Конфликт идентификатора {table}: {record["id"]}')
                        counts['skipped'] += 1
                        continue
                    conn.execute(f'INSERT INTO {table} ({",".join(fields)}) VALUES ({",".join("?" for _ in fields)})', tuple(record[k] for k in fields))
                    counts[table] += 1
    except sqlite3.IntegrityError as exc:
        raise ValueError('Импорт отклонён: нарушена уникальность или связь записей') from exc
    return counts

def safe_cell(value):
    # Avoid formula execution when opening exported text in a spreadsheet.
    if isinstance(value, str) and value.lstrip().startswith(('=', '+', '-', '@')):
        return "'" + value
    return value

def write_csv(path, fields, rows):
    with Path(path).open('w', encoding='utf-8-sig', newline='') as stream:
        writer = csv.writer(stream, delimiter=';')
        writer.writerow(fields)
        writer.writerows([safe_cell(row[k]) for k in fields] for row in rows)

def validate_output_path(repo, path, suffix):
    target = Path(path)
    database = repo.database.path
    if target.resolve() == database.resolve() or (target.exists() and database.exists() and target.samefile(database)):
        raise ValueError('Нельзя перезаписывать файл базы данных')
    if target.suffix.lower() != suffix:
        raise ValueError(f'Файл должен иметь расширение {suffix}')

def export_bugs(repo, path):
    validate_output_path(repo, path, '.csv')
    write_csv(path, BUG_FIELDS, repo.bugs())

def export_readiness(repo, path):
    validate_output_path(repo, path, '.csv')
    bugs = repo.bugs()
    rows = [{'id': v['id'], 'version': v['name'], 'ready': 'yes' if not blockers(bugs, v['id']) else 'no', 'blockers': len(blockers(bugs, v['id']))} for v in repo.versions()]
    write_csv(path, ('id','version','ready','blockers'), rows)
