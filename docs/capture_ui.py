from pathlib import Path
from tempfile import TemporaryDirectory
from PIL import ImageGrab
from app.database import Database
from app.repository import Repository
from app.services import Service
from app.import_export import import_json
from app.ui.main_window import MainWindow,PAGES
ROOT=Path(__file__).resolve().parents[1]
def main():
 with TemporaryDirectory() as tmp:
  repo=Repository(Database(Path(tmp)/'visual.db'));import_json(repo,ROOT/'data/demo_data.json')
  app=MainWindow(Service(repo),ROOT/'data');
  def fail(*args):
   import traceback
   traceback.print_exception(*args);app.destroy();raise SystemExit(1)
  app.report_callback_exception=fail
  app.geometry('1440x1000+0+0');app.attributes('-topmost',True)
  out=ROOT/'docs/screenshots';out.mkdir(exist_ok=True);pages=list(PAGES)
  def capture(i=0):
   app.show(pages[i])
   if pages[i]=='classifier':
    app.class_text.insert('1.0','Пароль пользователя не принимается');app.predict();app.evaluate()
   app.update();app.after(500,lambda:save(i))
  def save(i):
   x,y=app.winfo_rootx(),app.winfo_rooty();ImageGrab.grab(bbox=(x,y,x+app.winfo_width(),y+app.winfo_height())).save(out/(pages[i]+'.png'))
   if i+1<len(pages):app.after(100,lambda:capture(i+1))
   else:forms(0)
  def forms(i):
   dialog=app.version_dialog(repo.versions()[0]) if i==0 else app.bug_dialog(repo.bugs()[0])
   app.update()
   def snap():
    x,y=dialog.winfo_rootx(),dialog.winfo_rooty();ImageGrab.grab(bbox=(x,y,x+dialog.winfo_width(),y+dialog.winfo_height())).save(out/('version-form.png' if i==0 else 'bug-form.png'));dialog.destroy()
    if i==0:app.after(200,lambda:forms(1))
    else:resize(0)
   app.after(500,snap)
  sizes=[(1000,650),(1280,720),(1366,768),(1920,1080)]
  def resize(i):
   if i==len(sizes):app.destroy();return
   width,height=sizes[i];app.geometry(f'{width}x{height}+0+0');app.show('bugs');app.update()
   for widget in (app.search,app.search_button,app.bug_version,app.bug_severity,app.bug_status):
    assert widget.winfo_ismapped()
    assert widget.winfo_x()+widget.winfo_width()<=widget.master.winfo_width(),(width,str(widget))
   app.after(200,lambda:resize(i+1))
  app.after(800,capture);app.mainloop()
if __name__=='__main__':main()
