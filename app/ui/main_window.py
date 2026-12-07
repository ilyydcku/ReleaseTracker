"""ReleaseTracker desktop interface; rules and SQL live in separate modules."""
from datetime import date
from pathlib import Path
from tkinter import filedialog, messagebox
import customtkinter as ctk
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from app.models import SEVERITIES, STATUSES, CATEGORIES
from app.services import blockers
from app.analytics import report, make_figure
from app.classifier import Classifier
from app.import_export import import_json, export_bugs, export_readiness, validate_output_path
from app.ui.widgets import BG, PANEL, ACCENT, MUTED, configure_tree, table, selection, RecordDialog

PAGES = {'dashboard':'Главная','versions':'Версии','bugs':'Ошибки','analytics':'Аналитика','classifier':'Классификация','exchange':'Импорт / экспорт'}

def reverse(mapping, value):
    return next(k for k,v in mapping.items() if v == value)

class MainWindow(ctk.CTk):
    def __init__(self, service, data_dir):
        ctk.set_appearance_mode('dark')
        super().__init__()
        self.service = service
        self.data_dir = Path(data_dir)
        self.classifier = None
        self.title('ReleaseTracker — планирование выпуска')
        self.geometry('1200x780')
        self.minsize(1000,650)
        self.configure(fg_color=BG)
        configure_tree(self)
        self.grid_columnconfigure(1,weight=1)
        self.grid_rowconfigure(0,weight=1)
        sidebar = ctk.CTkFrame(self, width=210, corner_radius=0, fg_color=PANEL)
        sidebar.grid(row=0,column=0,sticky='nsew')
        sidebar.pack_propagate(False)
        ctk.CTkLabel(sidebar,text='ReleaseTracker',font=ctk.CTkFont(size=21,weight='bold')).pack(pady=(30,3))
        ctk.CTkLabel(sidebar,text='Контроль готовности релиза',text_color=MUTED,font=ctk.CTkFont(size=11)).pack(pady=(0,30))
        self.nav = {}
        for key,label in PAGES.items():
            button = ctk.CTkButton(sidebar,text=label,anchor='w',height=40,fg_color='transparent',hover_color='#39425a',command=lambda k=key:self.show(k))
            button.pack(fill='x',padx=12,pady=3)
            self.nav[key] = button
        ctk.CTkLabel(sidebar,text='Локальная база SQLite',text_color=MUTED).pack(side='bottom',pady=20)
        self.content = ctk.CTkFrame(self,fg_color=BG,corner_radius=0)
        self.content.grid(row=0,column=1,sticky='nsew',padx=22,pady=20)
        self.show('dashboard')

    def show(self, page):
        for child in self.content.winfo_children():
            child.destroy()
        self.page = page
        for key,button in self.nav.items():
            button.configure(fg_color=ACCENT if key == page else 'transparent')
        ctk.CTkLabel(self.content,text=PAGES[page],font=ctk.CTkFont(size=28,weight='bold'),anchor='w').pack(fill='x',pady=(0,12))
        getattr(self, 'page_'+page)()

    def label(self, parent, text, **kwargs):
        return ctk.CTkLabel(parent, text=text, **kwargs)

    def toolbar(self):
        bar = ctk.CTkFrame(self.content,fg_color='transparent')
        bar.pack(fill='x',pady=(0,5))
        return bar

    def button(self, parent, text, command, **kwargs):
        b = ctk.CTkButton(parent,text=text,command=command,fg_color=ACCENT,**kwargs)
        b.pack(side='left',padx=(0,8),pady=4)
        return b

    def page_dashboard(self):
        versions = self.service.versions()
        bugs = self.service.bugs()
        open_count = sum(b['status'] != 'closed' for b in bugs)
        blocked = sum(b['severity']=='blocker' and b['status']!='closed' for b in bugs)
        ready_count = sum(not blockers(bugs,v['id']) for v in versions)
        cards = ctk.CTkFrame(self.content,fg_color='transparent')
        cards.pack(fill='x',pady=10)
        for i,(label,value,color) in enumerate([('Версии',len(versions),'white'),('Незакрытые ошибки',open_count,'white'),('Блокирующие',blocked,'#ff9292'),('Готовы к выпуску',ready_count,'#72e4a0')]):
            cards.grid_columnconfigure(i,weight=1)
            frame = ctk.CTkFrame(cards,fg_color=PANEL)
            frame.grid(row=0,column=i,sticky='nsew',padx=4)
            self.label(frame,label,text_color=MUTED,wraplength=170).pack(pady=(12,5))
            self.label(frame,str(value),text_color=color,font=ctk.CTkFont(size=32,weight='bold')).pack(pady=(0,12))
        self.label(self.content,'Готовность версий',font=ctk.CTkFont(size=18,weight='bold')).pack(anchor='w',pady=(14,0))
        tree = table(self.content,[('version','Версия',160),('state','Готовность',230),('count','Незакрытые блокирующие',190)])
        for v in versions:
            n = len(blockers(bugs,v['id']))
            tree.insert('', 'end',iid=str(v['id']),values=(v['name'],'Заблокирована' if n else 'Готова к выпуску',n))
        self.label(self.content,'Выпуск разрешён только после закрытия всех блокирующих ошибок.',text_color=MUTED,wraplength=700).pack(anchor='w')

    def page_versions(self):
        bar = self.toolbar()
        self.button(bar,'Добавить версию',lambda:self.version_dialog())
        self.button(bar,'Редактировать',lambda:self.edit_version())
        self.button(bar,'Проверить выпуск',self.check_release)
        self.version_tree = table(self.content,[('id','ID',65),('name','Версия',140),('date','Дата выпуска',140),('state','Готовность',200),('count','Блокирующие',120)])
        bugs = self.service.bugs()
        for v in self.service.versions():
            count = len(blockers(bugs,v['id']))
            self.version_tree.insert('','end',iid=str(v['id']),values=(v['id'],v['name'],v['planned_release_date'] or '—','Заблокирована' if count else 'Готова',count))
        self.version_tree.bind('<Double-1>',lambda event:self.edit_version())
        self.release_detail = self.label(self.content,'Выберите версию для проверки.',wraplength=720,justify='left',anchor='w',text_color=MUTED)
        self.release_detail.pack(fill='x',pady=8)

    def edit_version(self):
        vid = selection(self.version_tree)
        if vid is None:
            self.release_detail.configure(text='Сначала выберите версию.')
            return None
        return self.version_dialog(next(v for v in self.service.versions() if v['id']==vid))

    def version_dialog(self, version=None):
        v = version or {}
        fields = [('name','Номер версии',v.get('name',''),None,False),('description','Описание',v.get('description',''),None,True),('planned','Дата выпуска (ГГГГ-ММ-ДД, необязательно)',v.get('planned_release_date') or '',None,False)]
        def save(values):
            self.service.save_version(values['name'],values['description'],values['planned'],v.get('id'))
            self.show('versions')
        return RecordDialog(self,'Версия продукта',fields,save)

    def check_release(self):
        vid = selection(self.version_tree)
        if vid is None:
            self.release_detail.configure(text='Сначала выберите версию.')
            return
        result = self.service.readiness(vid)
        detail = 'Версия готова к выпуску.' if result['ready'] else 'Выпуск заблокирован: '+ '; '.join(f"#{b['id']} {b['title']} ({STATUSES[b['status']]})" for b in result['blockers'])
        self.release_detail.configure(text=detail,text_color='#72e4a0' if result['ready'] else '#ff9292')

    def page_bugs(self):
        bar = self.toolbar()
        self.button(bar,'Добавить ошибку',lambda:self.bug_dialog())
        self.button(bar,'Редактировать',self.edit_bug)
        filters = self.toolbar()
        self.search = ctk.CTkEntry(filters,placeholder_text='Поиск по названию или описанию',width=240)
        self.search.pack(side='left',fill='x',expand=True,padx=(0,8))
        self.search_button = self.button(filters,'Найти',self.refresh_bugs,width=75)
        filters = self.toolbar()
        self.version_choices = {'Все версии':None,**{f"{v['id']} · {v['name']}":v['id'] for v in self.service.versions()}}
        self.bug_version = ctk.CTkComboBox(filters,values=list(self.version_choices),state='readonly',width=145)
        self.bug_version.set('Все версии')
        self.bug_version.pack(side='left',padx=(0,8))
        self.bug_severity = ctk.CTkComboBox(filters,values=['Любая критичность',*SEVERITIES.values()],state='readonly',width=150)
        self.bug_severity.set('Любая критичность')
        self.bug_severity.pack(side='left',padx=(0,8))
        self.bug_status = ctk.CTkComboBox(filters,values=['Любой статус',*STATUSES.values()],state='readonly',width=130)
        self.bug_status.set('Любой статус')
        self.bug_status.pack(side='left',padx=(0,8))
        self.search.bind('<Return>',lambda event:self.refresh_bugs())
        self.bug_tree = table(self.content,[('id','ID',55),('version','Версия',100),('title','Название',210),('severity','Критичность',130),('status','Статус',110),('category','Категория',120)])
        self.bug_tree.bind('<Double-1>',lambda event:self.edit_bug())
        self.bug_detail = self.label(self.content,'Выберите ошибку для просмотра описания.',wraplength=700,justify='left',anchor='w',text_color=MUTED)
        self.bug_detail.pack(fill='x')
        self.bug_tree.bind('<<TreeviewSelect>>',lambda event:self.show_bug_detail())
        self.refresh_bugs()

    def refresh_bugs(self):
        self.bug_tree.delete(*self.bug_tree.get_children())
        severity = self.bug_severity.get()
        status = self.bug_status.get()
        bugs = self.service.bugs(self.version_choices[self.bug_version.get()],reverse(SEVERITIES,severity) if severity in SEVERITIES.values() else None,reverse(STATUSES,status) if status in STATUSES.values() else None,self.search.get())
        names = {v['id']:v['name'] for v in self.service.versions()}
        for b in bugs:
            self.bug_tree.insert('','end',iid=str(b['id']),values=(b['id'],names[b['version_id']],b['title'],SEVERITIES[b['severity']],STATUSES[b['status']],CATEGORIES[b['category']]))
        self.bug_detail.configure(text=f'Найдено ошибок: {len(bugs)}')

    def show_bug_detail(self):
        bid = selection(self.bug_tree)
        if bid is not None:
            b = next((b for b in self.service.bugs() if b['id']==bid),None)
            if b:
                self.bug_detail.configure(text=b['description'] if len(b['description']) <= 400 else b['description'][:400] + '… (полный текст — в карточке ошибки)')

    def edit_bug(self):
        bid = selection(self.bug_tree)
        if bid is None:
            self.bug_detail.configure(text='Сначала выберите ошибку.')
            return None
        return self.bug_dialog(next(b for b in self.service.bugs() if b['id']==bid))

    def bug_dialog(self, bug=None):
        versions = {f"{v['id']} · {v['name']}":v['id'] for v in self.service.versions()}
        if not versions:
            self.bug_detail.configure(text='Сначала создайте версию в разделе «Версии».')
            return None
        b = bug or {}
        version_label = reverse(versions,b['version_id']) if bug else next(iter(versions))
        fields = [('version','Версия',version_label,versions,False),('title','Название',b.get('title',''),None,False),('description','Описание',b.get('description',''),None,True),('severity','Критичность',SEVERITIES[b.get('severity','major')],SEVERITIES.values(),False),('status','Статус',STATUSES[b.get('status','open')],STATUSES.values(),False),('category','Категория',CATEGORIES[b.get('category','')],CATEGORIES.values(),False)]
        def save(values):
            self.service.save_bug(versions[values['version']],values['title'],values['description'],reverse(SEVERITIES,values['severity']),reverse(STATUSES,values['status']),reverse(CATEGORIES,values['category']),b.get('id'))
            self.show('bugs')
        return RecordDialog(self,'Программная ошибка',fields,save)

    def page_analytics(self):
        bar = self.toolbar()
        today = date.today()
        self.start = ctk.CTkEntry(bar,width=115)
        self.start.insert(0,today.replace(month=1,day=1).isoformat())
        self.start.pack(side='left',padx=(0,6))
        self.end = ctk.CTkEntry(bar,width=115)
        self.end.insert(0,today.isoformat())
        self.end.pack(side='left',padx=(0,8))
        self.analytics_versions = {'Все версии':None,**{f"{v['id']} · {v['name']}":v['id'] for v in self.service.versions()}}
        self.analytics_choice = ctk.CTkComboBox(bar,values=list(self.analytics_versions),state='readonly',width=170)
        self.analytics_choice.set('Все версии')
        self.analytics_choice.pack(side='left',padx=(0,8))
        self.button(bar,'Построить',self.refresh_analytics,width=100)
        self.button(bar,'Сохранить PNG',self.save_plot,width=120)
        self.analytics_note = self.label(self.content,'',wraplength=700,justify='left',anchor='w',text_color=MUTED)
        self.analytics_note.pack(fill='x')
        self.chart_frame = ctk.CTkFrame(self.content,fg_color=PANEL)
        self.chart_frame.pack(fill='both',expand=True,pady=8)
        self.figure = None
        self.refresh_analytics()

    def refresh_analytics(self):
        try:
            data = report(self.service.bugs(),self.start.get(),self.end.get(),self.analytics_versions[self.analytics_choice.get()])
        except ValueError as exc:
            self.analytics_note.configure(text=str(exc))
            self.figure = None
            for child in self.chart_frame.winfo_children():
                child.destroy()
            return
        for child in self.chart_frame.winfo_children():
            child.destroy()
        self.figure = make_figure(data)
        self.canvas = FigureCanvasTkAgg(self.figure,master=self.chart_frame)
        self.canvas.draw()
        self.canvas.get_tk_widget().pack(fill='both',expand=True)
        self.analytics_note.configure(text=f"Зарегистрировано за период: {data['total']}. Критичность и статус — текущие для зарегистрированных ошибок; закрытия — последние даты текущих закрытых ошибок.")

    def save_plot(self):
        if self.figure is None:
            return
        path = filedialog.asksaveasfilename(parent=self,defaultextension='.png',filetypes=[('PNG','*.png')])
        if path:
            try:
                validate_output_path(self.service.repo, path, '.png')
                self.figure.savefig(path,dpi=150)
                self.analytics_note.configure(text='График сохранён.')
            except (ValueError, OSError) as exc:
                self.analytics_note.configure(text=str(exc))

    def page_classifier(self):
        self.label(self.content,'Введите описание ошибки. Категория не влияет на готовность релиза.',text_color=MUTED,wraplength=700).pack(anchor='w')
        self.class_text = ctk.CTkTextbox(self.content,height=125,fg_color=PANEL)
        self.class_text.pack(fill='x',pady=12)
        bar = self.toolbar()
        self.button(bar,'Классифицировать',self.predict)
        self.button(bar,'Сравнить на выборке',self.evaluate)
        self.class_result = self.label(self.content,'',font=ctk.CTkFont(size=16),justify='left',wraplength=700,anchor='w')
        self.class_result.pack(fill='x',pady=12)
        self.metrics = self.label(self.content,'200 учебных описаний для обучения, 50 отдельных для проверки.',justify='left',wraplength=700,anchor='w',text_color=MUTED)
        self.metrics.pack(fill='x',pady=12)

    def get_classifier(self):
        if self.classifier is None:
            self.classifier = Classifier(self.data_dir)
        return self.classifier

    def predict(self):
        try:
            result = self.get_classifier().predict(self.class_text.get('1.0','end-1c'))
            self.class_result.configure(text=f"Ключевые слова: {CATEGORIES[result['rule']]}\nОбученная модель: {CATEGORIES[result['model']]}")
        except (ValueError,OSError) as exc:
            self.class_result.configure(text=str(exc))

    def evaluate(self):
        try:
            c = self.get_classifier()
            scores = c.evaluate()
            self.metrics.configure(text=f"Проверочная выборка: {len(c.test_x)} описаний.\nПравило: Accuracy {scores['rule']['accuracy']:.1%} · macro F1 {scores['rule']['f1']:.3f}\nМодель: Accuracy {scores['model']['accuracy']:.1%} · macro F1 {scores['model']['f1']:.3f}\nДанные искусственные; показатели не характеризуют реальный производственный поток.")
        except (ValueError,OSError) as exc:
            self.metrics.configure(text=str(exc))

    def page_exchange(self):
        self.label(self.content,'Импорт JSON сохраняет связи версий и ошибок. Повторный импорт одинаковых записей пропускает их; при конфликте весь импорт отменяется.',wraplength=700,justify='left',anchor='w',text_color=MUTED).pack(fill='x',pady=10)
        for label,callback in [('Загрузить JSON',self.choose_import),('Выгрузить реестр ошибок CSV',lambda:self.choose_export(export_bugs)),('Выгрузить готовность версий CSV',lambda:self.choose_export(export_readiness))]:
            row = self.toolbar()
            self.button(row,label,callback,width=280)
        self.exchange_status = self.label(self.content,'',wraplength=700,justify='left',anchor='w')
        self.exchange_status.pack(fill='x',pady=12)

    def choose_import(self):
        path = filedialog.askopenfilename(parent=self,initialdir=self.data_dir,filetypes=[('JSON','*.json')])
        if path:
            try:
                result = import_json(self.service.repo,path)
                self.exchange_status.configure(text=f"Добавлено версий: {result['versions']}, ошибок: {result['bugs']}. Пропущено: {result['skipped']}.")
            except (ValueError,OSError) as exc:
                self.exchange_status.configure(text=str(exc))

    def choose_export(self, exporter):
        path = filedialog.asksaveasfilename(parent=self,defaultextension='.csv',filetypes=[('CSV','*.csv')])
        if path:
            try:
                exporter(self.service.repo,path)
                self.exchange_status.configure(text='CSV сохранён.')
            except (ValueError,OSError) as exc:
                self.exchange_status.configure(text=str(exc))
