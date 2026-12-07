from pathlib import Path
import pytest
from app.analytics import report, make_figure
from app.database import Database
from app.repository import Repository
from app.import_export import import_json

def test_demo_report(tmp_path):
    repo = Repository(Database(tmp_path / 'test.db'))
    import_json(repo, Path(__file__).resolve().parents[1] / 'data' / 'demo_data.json')
    data = report(repo.bugs(), '2026-11-01', '2026-11-30')
    assert data['total'] == 3
    assert data['severity']['blocker'] == 1
    assert data['status']['closed'] == 1
    assert data['months'] == ['2026-11']
    assert data['registered'] == [3] and data['closed'] == [1]
    assert report(repo.bugs(),'2026-11-05','2026-11-06',1001)['total'] == 2
    fig = make_figure(data)
    fig.savefig(tmp_path / 'report.png')
    assert (tmp_path / 'report.png').stat().st_size > 0

def test_empty_and_invalid():
    assert report([], '2026-01-01','2026-01-01')['total'] == 0
    with pytest.raises(ValueError):
        report([], '2026-02-01','2026-01-01')

def test_months_without_activity():
    bugs = [{'version_id':1,'severity':'major','status':'closed','created_at':'2026-01-15','closed_at':'2026-03-01'}]
    data = report(bugs, '2026-01-01', '2026-04-01')
    assert data['months'] == ['2026-01','2026-02','2026-03','2026-04']
    assert data['registered'] == [1,0,0,0]
    assert data['closed'] == [0,0,1,0]
    assert report([], '2026-01-01','2026-02-01')['registered'] == [0,0]
    with pytest.raises(ValueError, match='120 месяцев'):
        report([], '2000-01-01','2026-01-01')


def test_report_panels_do_not_overlap():
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    fig = make_figure(report([], '2026-11-01', '2026-11-30'))
    canvas = FigureCanvasAgg(fig)
    canvas.draw()
    renderer = canvas.get_renderer()
    left, right, timeline = fig.axes
    for upper in (left, right):
        assert not upper.get_tightbbox(renderer).overlaps(timeline.get_tightbbox(renderer))
    assert timeline.get_ylim()[0] == 0
    assert timeline.get_ylim()[1] >= 1
