"""Real Tk widget smoke tests; no work database is touched."""
import os
from pathlib import Path
import pytest
from app.database import Database
from app.repository import Repository
from app.services import Service

@pytest.fixture
def gui_available():
    if not os.environ.get('GITHUB_ACTIONS'):
        pytest.importorskip('customtkinter')
        if os.name != 'nt' and not os.environ.get('DISPLAY'):
            pytest.skip('A graphical display is required')
@pytest.fixture
def window(tmp_path, gui_available):
    from app.ui.main_window import MainWindow
    w = MainWindow(Service(Repository(Database(tmp_path / 'test.db'))),Path(__file__).resolve().parents[1] / 'data')
    w.update()
    try:
        yield w
    finally:
        w.destroy()

def set_entry(dialog,key,value):
    widget,multiline = dialog.fields[key]
    if multiline:
        widget.delete('1.0','end')
        widget.insert('1.0',value)
    else:
        widget.delete(0,'end')
        widget.insert(0,value)

def test_control_scenario_widgets(window):
    window.show('versions')
    dialog = window.version_dialog()
    assert not dialog.submit()
    set_entry(dialog,'name','1.0')
    assert dialog.submit()
    window.show('bugs')
    for title,severity in [('Обычная','Значительная'),('Блокирующая','Блокирующая')]:
        dialog = window.bug_dialog()
        set_entry(dialog,'title',title)
        set_entry(dialog,'description','Описание ошибки')
        dialog.fields['severity'][0].set(severity)
        assert dialog.submit()
    window.show('versions')
    window.version_tree.selection_set('1')
    window.check_release()
    assert 'заблокирован' in window.release_detail.cget('text')
    window.show('bugs')
    window.bug_tree.selection_set('2')
    dialog = window.edit_bug()
    dialog.fields['status'][0].set('Закрыта')
    assert dialog.submit()
    window.show('versions')
    window.version_tree.selection_set('1')
    window.check_release()
    assert 'готова' in window.release_detail.cget('text')
    assert window.service.bugs(status='open')[0]['title'] == 'Обычная'

def test_other_pages(window,monkeypatch,tmp_path):
    from tkinter import filedialog
    window.show('exchange')
    monkeypatch.setattr(filedialog,'askopenfilename',lambda **kwargs:str(window.data_dir / 'demo_data.json'))
    window.choose_import()
    assert len(window.service.bugs()) == 3
    window.choose_import()
    assert 'Пропущено: 5' in window.exchange_status.cget('text')
    path = tmp_path / 'report.csv'
    monkeypatch.setattr(filedialog,'asksaveasfilename',lambda **kwargs:str(path))
    from app.import_export import export_readiness
    window.choose_export(export_readiness)
    assert path.exists()
    window.show('dashboard')
    window.show('analytics')
    assert window.figure is not None
    window.show('classifier')
    window.class_text.insert('1.0','Пароль пользователя не принимается')
    window.predict()
    assert 'Авторизация' in window.class_result.cget('text')
    window.evaluate()
    assert 'Accuracy' in window.metrics.cget('text')
    window.update()

def test_filters_fit_minimum_window(window):
    window.geometry('1000x650')
    window.show('bugs')
    window.update()
    for widget in (window.search, window.search_button, window.bug_version, window.bug_severity, window.bug_status):
        assert widget.winfo_ismapped()
        assert widget.winfo_width() > 50
        assert widget.winfo_x() + widget.winfo_width() <= widget.master.winfo_width()

def test_plot_export_protects_database(window, monkeypatch):
    from tkinter import filedialog
    window.show('analytics')
    path = window.service.repo.database.path
    before = path.read_bytes()
    monkeypatch.setattr(filedialog, 'asksaveasfilename', lambda **kwargs: str(path))
    window.save_plot()
    assert 'базы данных' in window.analytics_note.cget('text')
    assert path.read_bytes() == before


def test_main_entrypoint_creates_database_and_starts_loop(gui_available, monkeypatch, tmp_path):
    import main
    from app.ui.main_window import MainWindow
    started = []
    original_loop = MainWindow.mainloop
    def capture_loop(self):
        try:
            self.update()
            started.append(self.page)
            assert self.service.versions() == []
            self.after(0, self.quit)
            original_loop(self)
        finally:
            self.destroy()
    monkeypatch.setattr(main, 'ROOT', tmp_path)
    monkeypatch.setattr(MainWindow, 'mainloop', capture_loop)
    main.main()
    assert started == ['dashboard']
    assert (tmp_path / 'data' / 'release_tracker.db').is_file()
