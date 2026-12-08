"""Interactive QA against a disposable demo database; no production data writes."""
from pathlib import Path
from tempfile import TemporaryDirectory
from app.database import Database
from app.repository import Repository
from app.services import Service
from app.import_export import import_json
from app.ui.main_window import MainWindow

def main():
    root = Path(__file__).resolve().parents[1]
    with TemporaryDirectory() as directory:
        repo = Repository(Database(Path(directory) / 'manual.db'))
        import_json(repo, root / 'data/demo_data.json')
        app = MainWindow(Service(repo), root / 'data')
        app.geometry('1440x1000+0+0')
        app.mainloop()

if __name__ == '__main__':
    main()
