"""Generate real sample reports without touching the working database."""
from pathlib import Path
from tempfile import TemporaryDirectory

from app.analytics import make_figure, report
from app.database import Database
from app.import_export import export_bugs, export_readiness, import_json
from app.repository import Repository

ROOT = Path(__file__).resolve().parents[1]

def main():
    output = ROOT / 'reports'
    output.mkdir(exist_ok=True)
    with TemporaryDirectory() as tmp:
        repo = Repository(Database(Path(tmp) / 'demo.db'))
        import_json(repo, ROOT / 'data' / 'demo_data.json')
        result = report(repo.bugs(), '2026-11-01', '2026-11-30')
        make_figure(result).savefig(output / 'sample_report.png', dpi=150)
        export_readiness(repo, output / 'sample_readiness.csv')
        export_bugs(repo, output / 'sample_bugs.csv')
    print(f'Reports saved: {output}')

if __name__ == '__main__':
    main()
