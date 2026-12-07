"""Counts and plots for a creation-date cohort and monthly activity."""
from collections import Counter
from app.models import SEVERITIES, STATUSES, valid_date
from matplotlib.figure import Figure

def report(bugs, start, end, version_id=None):
    start, end = valid_date(start), valid_date(end)
    if start > end:
        raise ValueError('Начало периода позже окончания')
    scoped = [b for b in bugs if version_id is None or b['version_id'] == version_id]
    cohort = [b for b in scoped if start <= b['created_at'] <= end]
    severities = Counter(b['severity'] for b in cohort)
    statuses = Counter(b['status'] for b in cohort)
    registered = Counter(b['created_at'][:7] for b in cohort)
    closed = Counter(b['closed_at'][:7] for b in scoped if b['closed_at'] and start <= b['closed_at'] <= end)
    # Preserve empty months so the timeline has a uniform monthly scale.
    first_year, first_month = map(int, start[:7].split('-'))
    last_year, last_month = map(int, end[:7].split('-'))
    first = first_year * 12 + first_month - 1
    last = last_year * 12 + last_month - 1
    if last - first + 1 > 120:
        raise ValueError('Выберите период не более 120 месяцев')
    months = [f'{i // 12:04d}-{i % 12 + 1:02d}' for i in range(first, last + 1)]
    return {'start':start, 'end':end, 'total':len(cohort),
            'severity':{k:severities[k] for k in SEVERITIES},
            'status':{k:statuses[k] for k in STATUSES},
            'months':months, 'registered':[registered[m] for m in months],
            'closed':[closed[m] for m in months]}

def make_figure(data):
    fig = Figure(figsize=(9, 6), layout='constrained', facecolor='#20242e')
    grid = fig.add_gridspec(2, 2)
    a = fig.add_subplot(grid[0, 0])
    b = fig.add_subplot(grid[0, 1])
    c = fig.add_subplot(grid[1, :])
    for ax in (a,b,c):
        ax.set_facecolor('#272c38')
        ax.tick_params(colors='#e5e7eb', labelsize=8)
        for spine in ax.spines.values():
            spine.set_color('#495164')
        ax.yaxis.get_major_locator().set_params(integer=True)
    for ax, title, counts, labels in [(a,'Критичность',data['severity'],SEVERITIES),(b,'Текущий статус',data['status'],STATUSES)]:
        ax.bar(list(labels.values()), [counts[k] for k in labels], color='#818cf8')
        ax.tick_params(axis='x', labelrotation=20)
        ax.set_title(title, color='white', fontsize=11)
    c.plot(data['months'], data['registered'], marker='o', label='Регистрация', color='#60a5fa')
    c.plot(data['months'], data['closed'], marker='o', label='Последнее закрытие', color='#4ade80')
    c.set_ylim(bottom=0)
    if c.get_ylim()[1] < 1:
        c.set_ylim(top=1)
    c.set_title('События за период', color='white', fontsize=11)
    c.set_xticks(range(0, len(data['months']), max(1, (len(data['months']) + 11) // 12)))
    c.tick_params(axis='x', labelrotation=30)
    c.legend(loc='best', fontsize=8)
    fig.suptitle(f"Количество ошибок · {data['start']} — {data['end']}", color='white', fontsize=12)
    return fig
