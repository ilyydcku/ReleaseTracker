"""Presentation of unchanged analytics/classifier results in Premium Burgundy."""
from matplotlib.figure import Figure
from matplotlib.patches import FancyBboxPatch
from matplotlib.ticker import MaxNLocator
from matplotlib import font_manager

from app.models import SEVERITIES, STATUSES
from app.ui.widgets import BG, TEXT, MUTED, LINE, ACCENT

FONT = 'Segoe UI' if any(font.name == 'Segoe UI' for font in font_manager.fontManager.ttflist) else 'DejaVu Sans'


def _base_figure(height):
    # 100 dpi aligns Matplotlib point sizes with the desktop's logical pixels.
    return Figure(figsize=(11.76, height), dpi=100, facecolor=BG,
                  layout='constrained')


def _rows(ax, title, subtitle, labels, values, colors, *, limit=None, formats=None, bar_start=.34):
    """Label / proportional bar / aligned value, matching the approved charts."""
    ax.set_facecolor(BG)
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.set_axis_off()
    ax.plot([0, 1], [.99, .99], color=LINE, linewidth=.7)
    ax.text(0, .91, title, color=TEXT, fontsize=11, fontweight='bold', fontfamily=FONT, va='top')
    ax.text(0, .78, subtitle, color=MUTED, fontsize=9, fontfamily=FONT, va='top')
    upper = limit if limit is not None else max([1, *values])
    count = len(labels)
    step = .60 / max(count, 1)
    for i, (label, value, color) in enumerate(zip(labels, values, colors)):
        y = .64 - i * step
        ax.text(0, y, label, color=TEXT, fontsize=9.5, fontfamily=FONT, va='center')
        width = (.88 - bar_start) * value / upper
        if width:
            ax.add_patch(FancyBboxPatch(
                (bar_start, y - .035), width, .07,
                boxstyle='round,pad=0,rounding_size=0.006',
                linewidth=0, facecolor=color, antialiased=True))
        value_text = formats[i] if formats is not None else str(value)
        ax.text(.99, y, value_text, color=TEXT, fontsize=9.5, fontfamily=FONT,
                ha='right', va='center')


def analytics_figure(data):
    """Render report() output without changing its cohort or monthly counts."""
    fig = _base_figure(5.3)
    grid = fig.add_gridspec(2, 2, height_ratios=(1.2, 1), hspace=.06, wspace=.05)
    severity = fig.add_subplot(grid[0, 0])
    status = fig.add_subplot(grid[0, 1])
    activity = fig.add_subplot(grid[1, :])
    _rows(severity, 'Критичность', 'Количество ошибок',
          list(SEVERITIES.values()), [data['severity'][key] for key in SEVERITIES],
          ['#fb9aab', '#fb9aab', '#e9c28c', '#bfc2cf'], limit=max(1, data['total']))
    _rows(status, 'Текущий статус', 'Количество ошибок',
          list(STATUSES.values()), [data['status'][key] for key in STATUSES],
          ['#c0c7d9', '#cab2f4', '#e9c28c', '#82d9b0'], limit=max(1, data['total']))
    if len(data['months']) == 1:
        _rows(activity, 'События · ' + data['months'][0], 'Количество ошибок',
              ['Регистрация', 'Последнее закрытие'],
              [data['registered'][0], data['closed'][0]], [ACCENT, '#82d9b0'], bar_start=.17)
    else:
        # Preserve every month, including zero months, for arbitrary date filters.
        activity.set_facecolor(BG)
        activity.spines[['top', 'right']].set_visible(False)
        for spine in activity.spines.values():
            spine.set_color(LINE)
        activity.tick_params(colors=MUTED, labelsize=9, length=0, pad=8)
        activity.yaxis.set_major_locator(MaxNLocator(integer=True))
        activity.grid(axis='y', color=LINE, linewidth=.5, alpha=.65)
        x = range(len(data['months']))
        activity.plot(x, data['registered'], color='#c37791', linewidth=1.6,
                      marker='o', markersize=3, label='Регистрация')
        activity.plot(x, data['closed'], color='#82d9b0', linewidth=1.6,
                      marker='o', markersize=3, label='Последнее закрытие')
        stride = max(1, (len(data['months']) + 5) // 6)
        ticks = list(range(0, len(data['months']), stride))
        if ticks[-1] != len(data['months']) - 1:
            ticks.append(len(data['months']) - 1)
        activity.set_xticks(ticks, [data['months'][i] for i in ticks])
        activity.set_ylim(0, max([1, *data['registered'], *data['closed']]) * 1.18)
        activity.set_title('События за период · количество ошибок', loc='left',
                           color=TEXT, fontsize=11, fontweight='bold', fontfamily=FONT, pad=34)
        activity.legend(loc='lower left', bbox_to_anchor=(0, 1.02), ncols=2,
                        frameon=False, labelcolor=MUTED, fontsize=9, borderaxespad=0)
    return fig


def comparison_figure(scores):
    """Render actual Classifier.evaluate() scores; no evaluation or rounding logic."""
    fig = _base_figure(2.2)
    axes = fig.subplots(1, 2)
    for ax, key, title, subtitle in zip(
            axes, ('accuracy', 'f1'), ('Accuracy', 'Macro F1'),
            ('Доля верных ответов · от 0 до 1', 'Среднее F1 пяти категорий · от 0 до 1')):
        values = [scores[method][key] for method in ('rule', 'model')]
        _rows(ax, title, subtitle, ['Ключевые слова', 'Обученная модель'],
              values, ['#bfc2cf', ACCENT], limit=1,
              formats=[f'{value:.3f}'.rstrip('0').rstrip('.').replace('.', ',')
                       for value in values])
    return fig
