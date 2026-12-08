import customtkinter as c
from pathlib import Path
import sys
c.set_appearance_mode('dark')
BG='#151619'; PANEL='#1d1f24'; BORDER='#303239'; MUTED='#989ca8'; TEXT='#e6e7ec'; ACCENT='#8486ef'
PAGES=['Главная','Версии','Ошибки','Аналитика','Классификация','Импорт / экспорт']
class AnimatedButton(c.CTkButton):
 def __init__(self,*a,**kw):
  super().__init__(*a,**kw);self._anim=None;self._rest=self.cget('fg_color')
 def _on_enter(self,event=None):
  if self.cget('state')!='disabled':self._fade(self.cget('hover_color'))
 def _on_leave(self,event=None):self._fade(self._rest)
 def _clicked(self,event=None):
  self._fade('#52557e');super()._clicked(event)
 def _fade(self,target):
  if self._anim:self.after_cancel(self._anim)
  start=self.cget('fg_color')
  if not isinstance(start,str) or not start.startswith('#'):return
  a=[int(start[i:i+2],16) for i in (1,3,5)];b=[int(target[i:i+2],16) for i in (1,3,5)]
  def tick(k=1):
   if not self.winfo_exists():return
   color='#'+''.join(f'{round(x+(y-x)*k/6):02x}' for x,y in zip(a,b))
   super(AnimatedButton,self).configure(fg_color=color)
   self._anim=self.after(16,lambda:tick(k+1)) if k<6 else None
  tick()
 def configure(self,**kw):
  if 'fg_color' in kw:self._rest=kw['fg_color']
  return super().configure(**kw)
class Prototype(c.CTk):
 def __init__(self):
  super().__init__();self.title('ReleaseTracker — дизайн-прототип v3');self.geometry('1280x800');self.minsize(1000,650);self.configure(fg_color=BG)
  self.grid_columnconfigure(1,weight=1);self.grid_rowconfigure(0,weight=1)
  nav=c.CTkFrame(self,width=205,corner_radius=0,fg_color='#191a1e');nav.grid(row=0,column=0,sticky='nsew');nav.grid_propagate(False)
  self.label(nav,'ReleaseTracker',21).pack(anchor='w',padx=22,pady=(28,4));self.label(nav,'Планирование выпуска',12,MUTED).pack(anchor='w',padx=22,pady=(0,30))
  self.nav=[]
  for i,p in enumerate(PAGES):
   b=self.button(nav,p,lambda i=i:self.show(i));b.configure(anchor='w',width=177);b.pack(padx=14,pady=4);self.nav.append(b)
   from PIL import Image
   icon=Path(__file__).parent/'icons'/f'{i}.png'
   if icon.exists():b.configure(image=c.CTkImage(Image.open(icon),size=(18,18)),compound='left')
  self.label(nav,'Учебный прототип\nЛокальные данные',12,MUTED).pack(side='bottom',pady=24)
  self.content=c.CTkScrollableFrame(self,fg_color=BG,corner_radius=0,scrollbar_button_color=BORDER);self.content.grid(row=0,column=1,sticky='nsew',padx=26,pady=22)
  self.show(0)
 def label(self,p,s,size=14,color=TEXT):return c.CTkLabel(p,text=s,font=('Segoe UI',size),text_color=color,anchor='w',justify='left')
 def button(self,p,s,cmd=None,primary=False):return AnimatedButton(p,text=s,command=cmd or (lambda:None),height=34,corner_radius=6,font=('Segoe UI',13),fg_color=ACCENT if primary else '#25272e',hover_color='#9698fa' if primary else '#343741',text_color='#101116' if primary else TEXT,border_width=0 if primary else 1,border_color=BORDER)
 def panel(self,p=None):
  f=c.CTkFrame(p or self.content,fg_color=PANEL,corner_radius=8,border_width=1,border_color=BORDER);f.pack(fill='x',pady=9);return f
 def note(self,s,color=MUTED):self.label(self.content,s,13,color).pack(anchor='w',pady=8)
 def actions(self,items):
  f=c.CTkFrame(self.content,fg_color='transparent');f.pack(fill='x',pady=10)
  for i,(s,cmd) in enumerate(items):self.button(f,s,cmd,i==0).pack(side='left',padx=(0,10))
 def table(self,heads,rows):
  f=self.panel()
  for j in range(len(heads)):f.grid_columnconfigure(j,weight=3 if j==1 else 2,uniform='cols')
  for i,row in enumerate([heads]+rows):
   for j,s in enumerate(row):
    color=MUTED if i==0 else '#ee929d' if s in ['Заблокирована','Блокирующая'] else '#80cdb1' if s in ['Готова к выпуску','Закрыта'] else TEXT
    cell=self.label(f,s,12 if i==0 else 13,color);cell.grid(row=i,column=j,sticky='ew',padx=15,pady=14)
 def metrics(self):
  f=c.CTkFrame(self.content,fg_color='transparent');f.pack(fill='x',pady=12)
  for i,(name,value,note) in enumerate([('Всего версий','2','В учебном проекте'),('Готовы к выпуску','1','Нет блокирующих'),('Незакрытые ошибки','2','В одной версии'),('Блокирующие','1','Требует закрытия')]):
   f.grid_columnconfigure(i,weight=1,uniform='m');p=c.CTkFrame(f,fg_color=PANEL,border_width=1,border_color=BORDER,corner_radius=8);p.grid(row=0,column=i,sticky='ew',padx=(0,8));self.label(p,name,12,MUTED).pack(anchor='w',padx=16,pady=(15,2));self.label(p,value,30,ACCENT if i!=3 else '#ee929d').pack(anchor='w',padx=16);self.label(p,note,11,MUTED).pack(anchor='w',padx=16,pady=(2,15))
 def show(self,i):
  self.page=i
  for w in self.content.winfo_children():w.destroy()
  for n,b in enumerate(self.nav):b.configure(fg_color='#30303f' if n==i else '#191a1e',border_width=0,text_color=TEXT if n==i else MUTED)
  self.label(self.content,'ПРОЕКТ  /  ОБЗОР' if i==0 else 'ПРОЕКТ  /  '+PAGES[i].upper(),11,MUTED).pack(anchor='w')
  self.label(self.content,PAGES[i],28).pack(anchor='w',pady=(8,2));self.note('Демонстрационные данные · изменения не сохраняются')
  if i==0:
   self.actions([('Добавить ошибку',lambda:self.form(False)),('Добавить версию',lambda:self.form(True))]);self.metrics()
   p=self.panel();self.label(p,'Выпуск 1.0.0 требует внимания',18,'#ee929d').pack(anchor='w',padx=18,pady=(16,4));self.label(p,'Ошибка № 1002 «Не работает вход» блокирует выпуск.',14).pack(anchor='w',padx=18);self.button(p,'Открыть ошибку',lambda:self.form(False)).pack(anchor='w',padx=18,pady=16)
   self.note('ГОТОВНОСТЬ ВЕРСИЙ');self.versions();self.note('Только статус «Закрыта» снимает блокировку. «Исправлена» ещё не разрешает выпуск.')
  elif i==1:
   self.actions([('Добавить версию',lambda:self.form(True)),('Редактировать',lambda:self.form(True)),('Проверить выпуск',lambda:self.note('1.0.0: выпуск заблокирован ошибкой № 1002.','#ee929d'))]);self.versions();self.note('Выбрана 1.0.0 · Контрольный пример');self.table(['Блокирующая ошибка','Статус','Категория'],[['№ 1002 · Не работает вход','Открыта','Авторизация']])
  elif i==2:
   self.actions([('Добавить ошибку',lambda:self.form(False)),('Редактировать',lambda:self.form(False))]);e=c.CTkEntry(self.content,placeholder_text='Поиск по названию или описанию',height=36,fg_color=PANEL,border_color=BORDER);e.pack(fill='x',pady=8)
   f=c.CTkFrame(self.content,fg_color='transparent');f.pack(fill='x',pady=8)
   for values in [['Все версии','1.0.0','1.1.0'],['Любая критичность','Блокирующая','Критическая','Значительная','Незначительная'],['Любой статус','Открыта','В работе','Исправлена','Закрыта']]:c.CTkOptionMenu(f,values=values,width=190,fg_color=PANEL,button_color=BORDER,button_hover_color='#424550',dropdown_fg_color=PANEL).pack(side='left',padx=(0,10))
   self.table(['ID / версия','Название','Критичность','Статус'],[['1002 / 1.0.0','Не работает вход','Блокирующая','Открыта'],['1001 / 1.0.0','Нет подсказки','Незначительная','Открыта'],['1003 / 1.1.0','Медленная загрузка','Значительная','Закрыта']]);self.note('Показано 3 из 3 · демонстрация реестра');self.note('№ 1002 / Авторизация\nОшибка авторизации при входе. Блокирует выпуск 1.0.0.')
  elif i==3:
   self.note('Период: 01.11.2026 — 30.11.2026 · Все версии');self.actions([('Построить',None),('Сохранить PNG',None)])
   from matplotlib.figure import Figure
   from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
   fig=Figure(figsize=(8.5,4.5),dpi=100,facecolor=PANEL,layout='constrained');axs=fig.subplots(1,2)
   for ax,title,labels,vals in [(axs[0],'Критичность',['Блокир.','Критич.','Значит.','Незнач.'],[1,0,1,1]),(axs[1],'Текущий статус',['Открыта','В работе','Исправл.','Закрыта'],[2,0,0,1])]:
    ax.set_facecolor(PANEL);ax.bar(labels,vals,color=ACCENT,width=.45);ax.set_title(title,color=TEXT,fontsize=12,pad=18);ax.tick_params(colors=MUTED,labelsize=9);ax.set_yticks([0,1,2,3]);ax.set_ylabel('Ошибки, шт.',color=MUTED);ax.spines[['top','right']].set_visible(False)
    for sp in ax.spines.values():sp.set_color(BORDER)
   canvas=FigureCanvasTkAgg(fig,master=self.content);canvas.draw();canvas.get_tk_widget().pack(fill='x',pady=12);self.note('Ноябрь 2026: зарегистрировано 3 · последних закрытий 1.\nСтатусы текущие; закрытия не являются историей всех переходов.')
  elif i==4:
   self.note('Описание ошибки');t=c.CTkTextbox(self.content,height=100,fg_color=PANEL,border_width=1,border_color=BORDER);t.pack(fill='x');t.insert('1.0','Пароль пользователя не принимается');self.actions([('Классифицировать',None),('Сравнить на выборке',None)]);self.table(['Метод','Пример результата','Accuracy / Macro F1'],[['Ключевые слова','Авторизация','62% / 0,742'],['Обученная модель','Авторизация','84% / 0,839']]);self.note('Accuracy — доля верных ответов. Macro F1 — среднее F1 пяти категорий.\n200 обучающих и 50 проверочных описаний. Данные искусственные.\nВ прототипе показаны контрольные значения из документации.')
  else:
   for title,desc,buttons in [('Импорт JSON','Версии и связанные ошибки. Совпадающие записи пропускаются.\nПри конфликте весь импорт отменяется.',['Выбрать JSON']),('Экспорт CSV','UTF-8 · разделитель «;» · выбор места сохранения',['Реестр ошибок','Готовность версий'])]:
    p=self.panel();self.label(p,title,20).pack(anchor='w',padx=20,pady=(18,8));self.label(p,desc,14,MUTED).pack(anchor='w',padx=20)
    for b in buttons:self.button(p,b).pack(anchor='w',padx=20,pady=12)
   self.note('Пример результата: добавлено версий 2 · ошибок 3 · пропущено 0.','#80cdb1')
 def versions(self):self.table(['Версия','План выпуска','Готовность','Блокирующие'],[['1.0.0','15.12.2026','Заблокирована','1'],['1.1.0','Не задан','Готова к выпуску','0']])
 def form(self,version):
  w=c.CTkToplevel(self);w.title('Версия' if version else 'Ошибка');w.geometry('540x650');w.configure(fg_color=BG);w.transient(self)
  self.label(w,'Новая версия' if version else 'Редактирование ошибки',24).pack(anchor='w',padx=24,pady=20)
  for label,value in ([('Номер версии *','1.2.0'),('Описание','Следующая версия'),('Дата выпуска','2026-12-25')] if version else [('Версия *','1.0.0'),('Название *','Не работает вход'),('Описание *','Ошибка авторизации при входе'),('Критичность *','Блокирующая'),('Статус *','Открыта'),('Категория','Авторизация')]):
   self.label(w,label,12,MUTED).pack(anchor='w',padx=24,pady=(8,3));e=c.CTkEntry(w,height=34,fg_color=PANEL,border_color=BORDER);e.pack(fill='x',padx=24);e.insert(0,value)
  self.button(w,'Закрыть прототип формы',w.destroy).pack(side='bottom',pady=22)
if __name__=='__main__':
 if '--scale' in sys.argv:
  scale=float(sys.argv[sys.argv.index('--scale')+1]);c.set_widget_scaling(scale);c.set_window_scaling(scale)
 app=Prototype()
 if '--scale' in sys.argv:app.geometry('1000x650+0+0')
 app.attributes('-topmost',True)
 app.after(12000,lambda:app.attributes('-topmost',False))
 if '--capture' in sys.argv:
  from PIL import ImageGrab
  out=Path(__file__).parent/('v3-dpi-'+str(scale) if '--scale' in sys.argv else 'v3');out.mkdir(exist_ok=True)
  def capture(i=0):
   app.show(i);app.update();app.after(700,lambda:save(i))
  def save(i):
   x,y=app.winfo_rootx(),app.winfo_rooty();ImageGrab.grab(bbox=(x,y,x+app.winfo_width(),y+app.winfo_height())).save(out/f'screen-{i+1}.png')
   if i<5:app.after(100,lambda:capture(i+1))
   else:app.show(0);app.after(1000,app.destroy)
  app.after(1500,capture)
 app.mainloop()
