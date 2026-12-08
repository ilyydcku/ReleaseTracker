"""Layout-only QA on disposable demo data; this does not simulate Windows DPI.

Run after interactive mouse QA (the script brings its own window to the front):
    python -m docs.check_layout
Results: docs/screenshots/layout/report.json plus minimum-size/scaling PNGs.
"""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import traceback
import sys

import customtkinter as ctk
from PIL import ImageGrab

from app.database import Database
from app.repository import Repository
from app.services import Service
from app.import_export import import_json
from app.ui.main_window import MainWindow, PAGES
from app.ui.widgets import Button, DataTable

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'docs' / 'screenshots' / 'layout'
SIZES = [(1000, 650), (1280, 720), (1366, 768), (1920, 1080)]


def descendants(widget):
    for child in widget.winfo_children():
        yield child
        yield from descendants(child)


def has_table_parent(widget):
    parent = widget.master
    while parent is not None:
        if isinstance(parent, DataTable):
            return True
        parent = getattr(parent, 'master', None)
    return False


def settle(app, milliseconds=180):
    app.update()
    complete = ctk.BooleanVar(app, False)
    app.after(milliseconds, lambda: complete.set(True))
    app.wait_variable(complete)
    app.update()


def check_page(app, page):
    issues = []
    viewport = app.content._parent_canvas
    left = viewport.winfo_rootx()
    right = left + viewport.winfo_width()
    for name, nav in app.nav.items():
        if not nav.winfo_ismapped():
            issues.append(f'navigation {name}: unmapped')
        if nav.winfo_rootx() < app.winfo_rootx() - 2 or nav.winfo_rootx() + nav.winfo_width() > app.winfo_rootx() + app.winfo_width() + 2:
            issues.append(f'navigation {name}: outside window horizontally')
        if nav.winfo_rooty() < app.winfo_rooty() - 2 or nav.winfo_rooty() + nav.winfo_height() > app.winfo_rooty() + app.winfo_height() + 2:
            issues.append(f'navigation {name}: outside window vertically')
    if app.content.winfo_width() > viewport.winfo_width() + 2:
        issues.append('content wider than its viewport')
    if right > app.winfo_rootx() + app.winfo_width() + 2:
        issues.append('content viewport extends beyond window')
    control_types = (Button, ctk.CTkEntry, ctk.CTkComboBox, ctk.CTkTextbox)
    controls = [w for w in descendants(app.content)
                if isinstance(w, control_types) and not has_table_parent(w)]
    for control in controls:
        if not control.winfo_ismapped():
            continue
        text = control.cget('text') if isinstance(control, Button) else type(control).__name__
        if control.winfo_width() <= 1 or control.winfo_height() <= 1:
            issues.append(f'{text}: zero size')
        x = control.winfo_rootx()
        if x < left - 2 or x + control.winfo_width() > right + 2:
            issues.append(f'{text}: outside content horizontally ({x-left}, {control.winfo_width()}, viewport {right-left})')
        parent = control.master
        if x < parent.winfo_rootx() - 2 or x + control.winfo_width() > parent.winfo_rootx() + parent.winfo_width() + 2:
            issues.append(f'{text}: outside parent horizontally')
    named = {'bugs': ('search', 'search_button', 'bug_version', 'bug_severity', 'bug_status'),
             'analytics': ('start', 'end', 'analytics_choice'),
             'classifier': ('class_text',)}
    for name in named.get(page, ()):
        control = getattr(app, name)
        if not control.winfo_ismapped() or control.winfo_width() <= 50:
            issues.append(f'{name}: unavailable or collapsed')
    return issues


def capture(app, name):
    x, y = app.winfo_rootx(), app.winfo_rooty()
    width, height = app.winfo_width(), app.winfo_height()
    screen = ImageGrab.grab()
    # Do not manufacture off-screen pixels as screenshot evidence.
    if x < 0 or y < 0 or x + width > screen.width or y + height > screen.height:
        return {'saved': False, 'reason': 'window client area does not fit the physical display'}
    path = OUT / f'{name}.png'
    screen.crop((x, y, x + width, y + height)).save(path)
    return {'saved': True, 'file': path.name}


def check_long_text(app):
    issues = []
    # Test whether Tk requests more text space than was actually allocated.
    for table in (w for w in descendants(app.content) if isinstance(w, DataTable)):
        for iid, cells in table.rows.items():
            for cell in cells:
                for label in cell.winfo_children():
                    if isinstance(label, ctk.CTkLabel) and hasattr(label, '_label'):
                        actual = label._label
                        if actual.winfo_reqheight() > actual.winfo_height() + 2:
                            issues.append(f'record {iid}: multiline text clipped vertically')
    for widget in descendants(app.sidebar_versions):
        if isinstance(widget, Button) and widget._text_label is not None:
            label = widget._text_label
            if label.winfo_reqwidth() > label.winfo_width() + 2:
                issues.append('long sidebar version label clipped without fitting')
    return issues


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    records = []
    callback_errors = []
    with TemporaryDirectory() as tmp:
        repo = Repository(Database(Path(tmp) / 'layout.db'))
        import_json(repo, ROOT / 'data/demo_data.json')
        service = Service(repo)
        app = MainWindow(service, ROOT / 'data')
        app.report_callback_exception = lambda *exc: callback_errors.append(''.join(traceback.format_exception(*exc)))
        app.attributes('-topmost', True)
        try:
            cases = [(f'{w}x{h}', w, h, 1.0, False) for w, h in SIZES]
            cases += [('maximized', 1440, 1000, 1.0, True),
                      ('ctk-125', 1000, 650, 1.25, False),
                      ('ctk-150', 1000, 650, 1.5, False)]
            if '--long-only' in sys.argv: cases=[]
            for name, width, height, scale, maximized in cases:
                app.state('normal')
                ctk.set_widget_scaling(scale)
                ctk.set_window_scaling(scale)
                app.geometry(f'{width}x{height}+0+0')
                if maximized:
                    app.state('zoomed')
                for page in PAGES:
                    app.show(page)
                    settle(app)
                    result = {'case': name, 'page': page,
                              'requested_logical_size': [width, height],
                              'actual_client_pixels': [app.winfo_width(), app.winfo_height()],
                              'ctk_scale': scale, 'maximized': maximized,
                              'issues': check_page(app, page)}
                    if name in ('1000x650', 'ctk-125', 'ctk-150'):
                        result['screenshot'] = capture(app, f'{name}-{page}')
                    records.append(result)
                    print(f"{name} / {page}: {'FAIL' if result['issues'] else 'OK'}", flush=True)
            ctk.set_widget_scaling(1)
            ctk.set_window_scaling(1)
            app.state('normal')
            app.geometry('1000x650+0+0')
            version = service.versions()[0]
            service.save_version('2026.12.0-release-candidate-enterprise',
                                 'Проверка переноса длинного описания версии без выхода за границы панели.',
                                 version['planned_release_date'], version['id'])
            bug_id = service.save_bug(
                version['id'],
                'Ошибка сохранения настроек подключения после повторной авторизации пользователя и переключения рабочей области',
                'Полное описание ошибки должно оставаться доступным в контекстной панели и форме редактирования.',
                'blocker', 'in_progress', 'functional')
            for page in ('dashboard', 'versions', 'bugs'):
                app.show(page)
                if page == 'bugs':
                    app.bug_tree.selection_set(str(bug_id))
                settle(app)
                records.append({'case': 'long-text', 'page': page,
                                'issues': check_page(app, page) + check_long_text(app),
                                'screenshot': capture(app, f'long-text-{page}')})
        finally:
            app.destroy()
            ctk.set_widget_scaling(1)
            ctk.set_window_scaling(1)
    failures = sum(bool(record['issues']) for record in records)
    payload = {'windows_dpi_modes_tested': False,
               'scale_note': 'CTk widget/window scaling only; these results do not prove Windows 125% or 150% DPI behavior.',
               'cases': records, 'callback_errors': callback_errors,
               'failed_cases': failures}
    (OUT / 'report.json').write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding='utf-8')
    print(f'{len(records)} page layouts; failed: {failures}; callback errors: {len(callback_errors)}')
    if failures or callback_errors:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
