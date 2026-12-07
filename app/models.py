"""Shared domain constants and input validation."""
from datetime import date

SEVERITIES = {'blocker':'Блокирующая','critical':'Критическая','major':'Значительная','minor':'Незначительная'}
STATUSES = {'open':'Открыта','in_progress':'В работе','fixed':'Исправлена','closed':'Закрыта'}
CATEGORIES = {'':'Не определена','ui':'Интерфейс','auth':'Авторизация','performance':'Производительность','data':'Данные','functional':'Функциональность'}

def clean_text(value, label, required=True):
    if not isinstance(value, str) or (required and not value.strip()):
        raise ValueError(f'{label}: введите текст')
    if '\x00' in value or any(0xD800 <= ord(char) <= 0xDFFF for char in value):
        raise ValueError(f'{label}: недопустимый символ')
    return value.strip()

def valid_date(value, optional=False):
    if optional and value in (None, ''):
        return None
    try:
        if not isinstance(value, str) or date.fromisoformat(value).isoformat() != value:
            raise ValueError
    except (ValueError, TypeError):
        raise ValueError('Дата должна быть в формате ГГГГ-ММ-ДД') from None
    return value

def positive_id(value):
    if type(value) is not int or value <= 0 or value > 2**63-1:
        raise ValueError('Некорректный идентификатор')
    return value

def bug_fields(version_id, title, description, severity, status, category):
    positive_id(version_id)
    for value, choices, label in [(severity, SEVERITIES, 'Критичность'), (status, STATUSES, 'Статус'), (category, CATEGORIES, 'Категория')]:
        if not isinstance(value, str) or value not in choices:
            raise ValueError(f'{label}: недопустимое значение')
    return (version_id, clean_text(title, 'Название'), clean_text(description, 'Описание'), severity, status, category)
