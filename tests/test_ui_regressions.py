"""UI regressions through Tk events, each in a separate interpreter.

These tests supplement OS-level mouse QA; event_generate does not replace it.
Run: python -m pytest -q tests/test_ui_regressions.py
"""
import os
from pathlib import Path
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _run_case(name):
    if os.name != 'nt' and not os.environ.get('DISPLAY'):
        pytest.skip('A graphical display is required')
    result = subprocess.run(
        [sys.executable, str(Path(__file__).resolve()), '--case', name],
        cwd=ROOT, capture_output=True, text=True, encoding='utf-8',
        errors='replace', timeout=30,
        env={**os.environ, 'PYTHONIOENCODING': 'utf-8'},
    )
    assert result.returncode == 0, result.stdout + result.stderr


def test_button_mouse_event_bindings():
    _run_case('button')


def test_table_expansion_overflow_and_empty_reset():
    _run_case('table')


def test_indicator_dimensions_and_centering():
    _run_case('indicators')


def _pump(root, milliseconds=180):
    # CTk's first mainloop deiconifies the window and can process a pending quit
    # while setting its Windows title bar. Map first, then schedule the loop exit.
    root.update()
    root.after(milliseconds, root.quit)
    root.mainloop()
    root.update()


def _mouse_event(widget, sequence):
    widget.event_generate(sequence, x=max(1, widget.winfo_width() // 2),
                          y=max(1, widget.winfo_height() // 2), when='tail')


def _button_case(root):
    from app.ui.widgets import Button, ACCENT
    calls = []
    button = Button(root, text='Проверить', fg_color=ACCENT,
                    command=lambda: calls.append('clicked'))
    button.pack(padx=20, pady=20)
    root.update()
    assert button.winfo_height() == round(button._apply_widget_scaling(36))
    for target in (button._canvas, button._text_label):
        before = len(calls)
        for event in ('<Enter>', '<ButtonPress-1>', '<ButtonRelease-1>'):
            _mouse_event(target, event)
            root.update()
        _pump(root)
        assert len(calls) == before + 1, 'Canvas and label must each dispatch exactly once'
        _mouse_event(target, '<Leave>')
        _pump(root)
        assert button.cget('fg_color') == ACCENT, 'Hover must not mutate the configured palette'
        button.configure(state='disabled')
        for event in ('<Enter>', '<ButtonPress-1>', '<ButtonRelease-1>', '<Leave>'):
            _mouse_event(target, event)
            root.update()
        _pump(root)
        assert len(calls) == before + 1, 'Disabled buttons must not dispatch'
        button.configure(state='normal')
    before = len(calls)
    for event in ('<Enter>', '<ButtonPress-1>', '<Leave>', '<ButtonRelease-1>'):
        _mouse_event(button._canvas, event)
        root.update()
    assert len(calls) == before, 'Releasing outside the button must cancel the action'


def _table_case(root):
    import customtkinter as ctk
    from app.ui.widgets import DataTable
    root.geometry('1000x500')
    table = DataTable(root, [('title', 'Название', 200),
                            ('severity', 'Критичность', 174),
                            ('status', 'Статус', 138)])
    table.pack(fill='both', expand=True)
    for i in range(6):
        table.insert('', 'end', iid=str(i),
                     values=('Проверяемая ошибка', 'Незначительная', 'Открыта'))
    _pump(root)
    canvas = table._parent_canvas
    assert abs(table.winfo_width() - canvas.winfo_width()) <= 2
    assert not table._scrollbar.winfo_ismapped(), 'No horizontal scrollbar when rows fit'
    first = next(child for child in table.rows['1'][0].winfo_children()
                 if isinstance(child, ctk.CTkLabel))
    for event in ('<ButtonPress-1>', '<ButtonRelease-1>'):
        _mouse_event(first._label, event)
        root.update()
    assert table.selection() == ('1',), 'Clicking row text must select its record'
    root.geometry('400x500')
    _pump(root)
    assert table.winfo_width() > canvas.winfo_width()
    assert table._scrollbar.winfo_ismapped(), 'Overflow must remain reachable'
    root.geometry('1000x500')
    _pump(root)
    assert not table._scrollbar.winfo_ismapped(), 'Scrollbar must disappear after expansion'
    long_title = 'Ошибка сохранения настроек подключения после повторной авторизации ' * 4
    table.insert('', 'end', iid='long', values=(long_title, 'Блокирующая', 'В работе'))
    _pump(root)
    title = next(w for w in table.rows['long'][0].winfo_children() if isinstance(w, ctk.CTkLabel))
    assert title.full_text == long_title
    assert title.cget('text').endswith('…')
    assert title._label.winfo_reqheight() <= title._label.winfo_height() + 2
    table.delete(*table.get_children())
    _pump(root)
    assert table.get_children() == ()
    assert table.selection() == ()
    assert not table.rows
    assert table.cget('height') <= 110, 'Empty filter results must release the old row height'


def _indicators_case(root):
    from app.ui.widgets import Indicator
    groups = {
        'readiness': ('Готова к выпуску', 'Выпуск заблокирован'),
        'severity': ('Блокирующая', 'Критическая', 'Значительная', 'Незначительная'),
        'status': ('Открыта', 'В работе', 'Исправлена', 'Закрыта'),
    }
    for kind, labels in groups.items():
        widgets = [Indicator(root, kind, label) for label in labels]
        for widget in widgets:
            widget.pack(pady=2)
        root.update()
        dimensions = {(widget.winfo_width(), widget.winfo_height()) for widget in widgets}
        expected = (round(widgets[0]._apply_widget_scaling(Indicator.WIDTHS[kind])),
                    round(widgets[0]._apply_widget_scaling(28)))
        assert dimensions == {expected}, (kind, dimensions)
        for widget in widgets:
            content = next(child for child in widget.winfo_children()
                           if hasattr(child, 'cget') and child.winfo_manager() == 'place')
            assert abs(content.winfo_x() + content.winfo_width() / 2 - widget.winfo_width() / 2) <= 1
            assert abs(content.winfo_y() + content.winfo_height() / 2 - widget.winfo_height() / 2) <= 1
            font = content.cget('font')
            import tkinter.font as tkfont
            measured = tkfont.Font(root=root, family=font[0],
                                   size=-round(content._apply_widget_scaling(font[1]))).measure(content.cget('text'))
            assert measured <= content.winfo_width() - content._apply_widget_scaling(16), (kind, content.cget('text'))
        for widget in widgets:
            widget.destroy()


def _main(name):
    sys.path.insert(0, str(ROOT))
    import customtkinter as ctk
    ctk.set_appearance_mode('dark')
    ctk.set_widget_scaling(1)
    ctk.set_window_scaling(1)
    root = ctk.CTk()
    root.geometry('1000x500')
    errors = []
    root.report_callback_exception = lambda *args: errors.append(args)
    try:
        {'button': _button_case, 'table': _table_case,
         'indicators': _indicators_case}[name](root)
        assert not errors, f'Tk callbacks raised: {errors!r}'
    finally:
        root.destroy()


if __name__ == '__main__':
    _main(sys.argv[2])
