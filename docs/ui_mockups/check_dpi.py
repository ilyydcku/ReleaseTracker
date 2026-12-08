from prototype_v2 import *
from PIL import ImageGrab
import json
app=Prototype();app.attributes('-topmost',True);out=Path(__file__).parent/'v3';results=[]
cases=[(1000,650,1),(1280,720,1),(1366,768,1),(1280,720,1.25),(1000,650,1.5)]
def step(i=0):
 if i==len(cases):
  (out/'dpi-checks.json').write_text(json.dumps(results,indent=2));app.destroy();return
 w,h,s=cases[i];c.set_widget_scaling(s);c.set_window_scaling(s);app.geometry(f'{w}x{h}');app.show(0);app.after(600,lambda:save(i))
def save(i):
 w,h,s=cases[i];x,y=app.winfo_rootx(),app.winfo_rooty();ImageGrab.grab(bbox=(x,y,x+app.winfo_width(),y+app.winfo_height())).save(out/f'dpi-{w}-{h}-{s}.png');results.append({'logical':[w,h],'scale':s,'physical':[app.winfo_width(),app.winfo_height()],'engine':c.DrawEngine.preferred_drawing_method if hasattr(c,'DrawEngine') else 'font_shapes','note':'CustomTkinter scaling; Windows setting unchanged'});app.after(100,lambda:step(i+1))
app.after(600,step);app.mainloop()
