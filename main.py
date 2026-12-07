"""Start the desktop application."""
from pathlib import Path
from app.database import Database
from app.repository import Repository
from app.services import Service

ROOT = Path(__file__).resolve().parent

def main():
    from app.ui.main_window import MainWindow
    service = Service(Repository(Database(ROOT / 'data' / 'release_tracker.db')))
    window = MainWindow(service, ROOT / 'data')
    window.mainloop()

if __name__ == '__main__':
    main()
