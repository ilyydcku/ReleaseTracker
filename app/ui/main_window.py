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
from app.ui.widgets import BG, PANEL, ACCENT, MUTED, configure_tree, table, selection, RecordDialog, Button, Indicator, TEXT, LINE, SELECTED, NAV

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
        self.geometry('1440x1000')
        self.minsize(1000,650)
        self.configure(fg_color=BG)
        configure_tree(self)
        self.grid_columnconfigure(1,weight=1)
        self.grid_rowconfigure(0,weight=1)
        sidebar = ctk.CTkFrame(self, width=208, corner_radius=0, fg_color=NAV)
        sidebar.grid(row=0,column=0,sticky='nsew')
        sidebar.pack_propagate(False)
        ctk.CTkLabel(sidebar,text='ReleaseTracker',font=ctk.CTkFont(size=17,weight='bold')).pack(pady=(30,3))
        ctk.CTkLabel(sidebar,text='РАБОЧАЯ ОБЛАСТЬ',text_color=MUTED,font=ctk.CTkFont(size=11)).pack(pady=(0,30))
        self.nav = {}
        from PIL import Image
        for index,(key,label) in enumerate(PAGES.items()):
            button = Button(sidebar,text=label,anchor='w',height=36,fg_color='transparent',hover_color=SELECTED,command=lambda k=key:self.show(k))
            icon_path=Path(__file__).parent/'assets'/f'{index}.png'
            if icon_path.exists():
                button.configure(image=ctk.CTkImage(Image.open(icon_path),size=(18,18)),compound='left')
            button.pack(fill='x',padx=12,pady=3)
            self.nav[key] = button
        ctk.CTkLabel(sidebar,text='Локальная база SQLite',text_color=MUTED).pack(side='bottom',pady=20)
        self.content = ctk.CTkScrollableFrame(self,fg_color=BG,corner_radius=0,scrollbar_button_color='#60515d')
        self.content.grid(row=0,column=1,sticky='nsew',padx=28,pady=24)
        self.show('dashboard')

    def show(self, page):
        for child in self.content.winfo_children():
            child.destroy()
        self.page = page
        for key,button in self.nav.items():
            button.configure(fg_color=SELECTED if key == page else 'transparent')
        ctk.CTkLabel(self.content,text='ReleaseTracker / '+PAGES[page],text_color=MUTED,font=('Segoe UI',12),anchor='w').pack(fill='x',pady=(0,28))
        ctk.CTkLabel(self.content,text='Обзор проекта' if page=='dashboard' else PAGES[page],font=ctk.CTkFont(size=28,weight='bold'),anchor='w').pack(fill='x',pady=(0,12))
        getattr(self, 'page_'+page)()
        self.style_controls(self.content)

    def style_controls(self,parent):
        for child in parent.winfo_children():
            if isinstance(child,ctk.CTkEntry):
                child.configure(height=36,corner_radius=6,fg_color=PANEL,border_color=LINE,text_color=TEXT)
            elif isinstance(child,ctk.CTkComboBox):
                child.configure(height=36,corner_radius=6,fg_color=PANEL,border_color=LINE,button_color=LINE,dropdown_fg_color=PANEL,dropdown_text_color=TEXT)
            self.style_controls(child)

    def label(self, parent, text, **kwargs):
        kwargs.setdefault('text_color',TEXT)
        kwargs.setdefault('font',('Segoe UI',14))
        return ctk.CTkLabel(parent, text=text, **kwargs)

    def toolbar(self):
        bar = ctk.CTkFrame(self.content,fg_color='transparent')
        bar.pack(fill='x',pady=(0,5))
        return bar

    def button(self, parent, text, command, **kwargs):
        b = Button(parent,text=text,command=command,fg_color=ACCENT if text in ('Добавить версию','Добавить ошибку','Построить','Классифицировать','Загрузить JSON') else PANEL,**kwargs)
        b.pack(side='left',padx=(0,8),pady=4)
        return b

    def page_dashboard(self):
        versions=self.service.versions();bugs=self.service.bugs()
        bar=self.toolbar()
        Button(bar,text='Добавить ошибку',fg_color=ACCENT,command=lambda:self.show('bugs')).pack(side='right')
        stats=ctk.CTkFrame(self.content,fg_color='transparent');stats.pack(fill='x',pady=(20,24))
        values=[('Версии продукта',len(versions),TEXT),('Готовы к выпуску',sum(not blockers(bugs,v['id']) for v in versions),'#82d9b0'),('Незакрытые ошибки',sum(b['status']!='closed' for b in bugs),TEXT),('Блокирующие',sum(b['severity']=='blocker' and b['status']!='closed' for b in bugs),'#fb9aab')]
        for i,(name,value,color) in enumerate(values):
            stats.grid_columnconfigure(i,weight=1,uniform='stats')
            box=ctk.CTkFrame(stats,fg_color='transparent');box.grid(row=0,column=i,sticky='ew',padx=(0,16))
            self.label(box,name,text_color=MUTED,font=('Segoe UI',13),wraplength=170).pack(anchor='w')
            self.label(box,str(value),font=('Segoe UI',30),text_color=color).pack(anchor='w',pady=(8,0))
        body=ctk.CTkFrame(self.content,fg_color='transparent');body.pack(fill='both',expand=True)
        body.grid_columnconfigure(0,weight=1);body.grid_columnconfigure(1,minsize=270)
        work=ctk.CTkFrame(body,fg_color='transparent');work.grid(row=0,column=0,sticky='nsew',padx=(0,24))
        detail=ctk.CTkFrame(body,fg_color='transparent',width=270);detail.grid(row=0,column=1,sticky='nsew')
        self.label(work,'Готовность выпусков',font=('Segoe UI',16,'bold')).pack(anchor='w')
        vt=table(work,[('version','Версия',130),('date','План выпуска',150),('state','Готовность',204)])
        for v in versions:vt.insert('','end',iid=v['id'],values=(v['name'],v['planned_release_date'] or 'Не задан','Заблокирована' if blockers(bugs,v['id']) else 'Готова к выпуску'))
        def show_detail(event=None):
            for child in detail.winfo_children():child.destroy()
            vid=selection(vt)
            if vid is None:return
            v=next(v for v in versions if v['id']==vid);blocking=blockers(bugs,vid)
            self.label(detail,'ВЫБРАННАЯ ВЕРСИЯ',text_color=MUTED,font=('Segoe UI',12)).pack(anchor='w')
            self.label(detail,v['name'],font=('Segoe UI',24,'bold')).pack(anchor='w',pady=(18,8))
            self.label(detail,v['description'],wraplength=250).pack(anchor='w')
            Indicator(detail,'readiness','Заблокирована' if blocking else 'Готова к выпуску').pack(anchor='w',pady=16)
            self.label(detail,'План выпуска: '+(v['planned_release_date'] or 'Не задан'),text_color=MUTED).pack(anchor='w')
            for bug in blocking:
                self.label(detail,'№ '+str(bug['id'])+' · '+bug['title'],text_color='#fb9aab',wraplength=250).pack(anchor='w',pady=12)
                Button(detail,text='Открыть ошибку',fg_color=PANEL,command=lambda b=bug:self.bug_dialog(b)).pack(anchor='w')
        vt.bind('<<TreeviewSelect>>',show_detail)
        if versions:vt.selection_set(str(versions[0]['id']))
        else:
            self.label(work,'Нет версий').pack(anchor='w');Button(work,text='Добавить версию',fg_color=ACCENT,command=self.version_dialog).pack(anchor='w')
        self.label(work,'Ошибки проекта · '+str(len(bugs)),font=('Segoe UI',16,'bold')).pack(anchor='w',pady=(24,0))
        bt=table(work,[('id','ID',65),('title','Название',220),('severity','Критичность',174),('status','Статус',138)])
        for bug in bugs:bt.insert('','end',iid=bug['id'],values=(bug['id'],bug['title'],SEVERITIES[bug['severity']],STATUSES[bug['status']]))
        bt.bind('<Double-1>',lambda event:self.bug_dialog(next(b for b in bugs if b['id']==selection(bt))))

    def page_versions(self):
        bar = self.toolbar()
        self.button(bar,'Добавить версию',lambda:self.version_dialog())
        self.button(bar,'Редактировать',lambda:self.edit_version())
        self.button(bar,'Проверить выпуск',self.check_release)
        self.version_tree = table(self.content,[('id','ID',65),('name','Версия',140),('date','Дата выпуска',140),('state','Готовность',200),('count','Блокирующие',120)])
        bugs = self.service.bugs()
        for v in self.service.versions():
            count = len(blockers(bugs,v['id']))
            self.version_tree.insert('','end',iid=str(v['id']),values=(v['id'],v['name'],v['planned_release_date'] or '—','Заблокирована' if count else 'Готова к выпуску',count))
        self.version_tree.bind('<Double-1>',lambda event:self.edit_version())
        self.version_tree.bind('<<TreeviewSelect>>',lambda event:self.check_release())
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
        self.bug_severity = ctk.CTkComboBox(filters,values=['Любая критичность',*SEVERITIES.values()],state='readonly',width=200)
        self.bug_severity.set('Любая критичность')
        self.bug_severity.pack(side='left',padx=(0,8))
        self.bug_status = ctk.CTkComboBox(filters,values=['Любой статус',*STATUSES.values()],state='readonly',width=160)
        self.bug_status.set('Любой статус')
        self.bug_status.pack(side='left',padx=(0,8))
        self.search.bind('<Return>',lambda event:self.refresh_bugs())
        body=ctk.CTkFrame(self.content,fg_color='transparent');body.pack(fill='both',expand=True,pady=16)
        body.grid_columnconfigure(0,weight=1);body.grid_columnconfigure(1,minsize=270)
        registry=ctk.CTkFrame(body,fg_color='transparent');registry.grid(row=0,column=0,sticky='nsew',padx=(0,24))
        self.bug_context=ctk.CTkFrame(body,fg_color='transparent',width=270);self.bug_context.grid(row=0,column=1,sticky='nsew')
        self.bug_tree = table(registry,[('id','ID',55),('version','Версия',80),('title','Название',220),('severity','Критичность',174),('status','Статус',138)])
        self.bug_tree.bind('<Double-1>',lambda event:self.edit_bug())
        self.bug_detail = self.label(self.content,'Выберите ошибку для просмотра описания.',wraplength=700,justify='left',anchor='w',text_color=MUTED)
        self.bug_detail.pack(fill='x')
        self.bug_tree.bind('<<TreeviewSelect>>',lambda event:self.show_bug_detail())
        self.button(filters,'Сбросить',self.reset_filters,width=90)
        for combo in (self.bug_version,self.bug_severity,self.bug_status):
            combo.configure(command=lambda value:self.refresh_bugs())
        self.refresh_bugs()

    def reset_filters(self):
        self.search.delete(0,'end')
        self.bug_version.set('Все версии')
        self.bug_severity.set('Любая критичность')
        self.bug_status.set('Любой статус')
        self.refresh_bugs()

    def refresh_bugs(self):
        self.bug_tree.delete(*self.bug_tree.get_children())
        severity = self.bug_severity.get()
        status = self.bug_status.get()
        bugs = self.service.bugs(self.version_choices[self.bug_version.get()],reverse(SEVERITIES,severity) if severity in SEVERITIES.values() else None,reverse(STATUSES,status) if status in STATUSES.values() else None,self.search.get())
        names = {v['id']:v['name'] for v in self.service.versions()}
        for b in bugs:
            self.bug_tree.insert('','end',iid=str(b['id']),values=(b['id'],names[b['version_id']],b['title'],SEVERITIES[b['severity']],STATUSES[b['status']]))
        self.bug_detail.configure(text=f'Найдено ошибок: {len(bugs)}')
        for child in self.bug_context.winfo_children():child.destroy()
        if bugs:self.bug_tree.selection_set(str(bugs[0]['id']))

    def show_bug_detail(self):
        bid = selection(self.bug_tree)
        if bid is not None:
            b = next((b for b in self.service.bugs() if b['id']==bid),None)
            if b:
                for child in self.bug_context.winfo_children():child.destroy()
                self.label(self.bug_context,'ОШИБКА № '+str(bid),text_color=MUTED,font=('Segoe UI',12)).pack(anchor='w')
                self.label(self.bug_context,b['title'],font=('Segoe UI',22,'bold'),wraplength=250).pack(anchor='w',pady=18)
                self.label(self.bug_context,b['description'],wraplength=250,justify='left').pack(anchor='w',pady=(0,20))
                self.label(self.bug_context,CATEGORIES[b['category']],text_color=MUTED).pack(anchor='w')
                Indicator(self.bug_context,'severity',SEVERITIES[b['severity']]).pack(anchor='w',pady=12)
                Indicator(self.bug_context,'status',STATUSES[b['status']]).pack(anchor='w',pady=12)
                Button(self.bug_context,text='Редактировать',fg_color=PANEL,command=self.edit_bug).pack(anchor='w',pady=12)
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
        from app.ui.charts import analytics_figure
        self.figure = analytics_figure(data)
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
        self.label(self.content,'Описание ошибки',text_color=MUTED,wraplength=700).pack(anchor='w')
        self.class_text = ctk.CTkTextbox(self.content,height=125,fg_color=PANEL)
        self.class_text.pack(fill='x',pady=12)
        bar = self.toolbar()
        self.button(bar,'Классифицировать',self.predict)
        self.button(bar,'Сравнить на выборке',self.evaluate)
        self.class_result = self.label(self.content,'',font=ctk.CTkFont(size=16),justify='left',wraplength=700,anchor='w')
        self.class_result.pack(fill='x',pady=12)
        self.comparison=table(self.content,[('method','Метод',230),('category','Категория',200),('accuracy','Accuracy',130),('f1','Macro F1',130)])
        self.predictions={};self.scores={}
        self.metrics = self.label(self.content,'200 учебных описаний для обучения, 50 отдельных для проверки.',justify='left',wraplength=700,anchor='w',text_color=MUTED)
        self.metrics.pack(fill='x',pady=12)

    def get_classifier(self):
        if self.classifier is None:
            self.classifier = Classifier(self.data_dir)
        return self.classifier

    def predict(self):
        try:
            result = self.get_classifier().predict(self.class_text.get('1.0','end-1c'))
            self.predictions=result
            self.update_comparison()
            self.class_result.configure(text=f"Ключевые слова: {CATEGORIES[result['rule']]}\nОбученная модель: {CATEGORIES[result['model']]}")
        except (ValueError,OSError) as exc:
            self.class_result.configure(text=str(exc))

    def evaluate(self):
        try:
            c = self.get_classifier()
            scores = c.evaluate()
            self.scores=scores
            self.update_comparison()
            self.metrics.configure(text=f"Проверочная выборка: {len(c.test_x)} описаний.\nПравило: Accuracy {scores['rule']['accuracy']:.1%} · macro F1 {scores['rule']['f1']:.3f}\nМодель: Accuracy {scores['model']['accuracy']:.1%} · macro F1 {scores['model']['f1']:.3f}\nДанные искусственные; показатели не характеризуют реальный производственный поток.")
        except (ValueError,OSError) as exc:
            self.metrics.configure(text=str(exc))

    def update_comparison(self):
        self.comparison.delete(*self.comparison.get_children())
        for i,(key,name) in enumerate([('rule','Ключевые слова'),('model','Обученная модель')]):
            score=self.scores.get(key)
            category=CATEGORIES[self.predictions[key]] if key in self.predictions else '—'
            self.comparison.insert('','end',iid=str(i),values=(name,category,f"{score['accuracy']:.0%}" if score else '—',f"{score['f1']:.3f}" if score else '—'))

    def page_exchange(self):
        columns=ctk.CTkFrame(self.content,fg_color='transparent');columns.pack(fill='x',pady=20)
        for i,(title,note) in enumerate([('Импорт JSON','Версии и связанные ошибки'),('Экспорт CSV','Реестр ошибок и готовность версий')]):
            columns.grid_columnconfigure(i,weight=1,uniform='exchange')
            panel=ctk.CTkFrame(columns,fg_color='transparent');panel.grid(row=0,column=i,sticky='nsew',padx=(0,24))
            self.label(panel,title,font=('Segoe UI',18,'bold')).pack(anchor='w')
            self.label(panel,note,text_color=MUTED,wraplength=300).pack(anchor='w',pady=16)
            if i==0:
                Button(panel,text='Выбрать JSON',fg_color=ACCENT,command=self.choose_import).pack(anchor='w')
                self.label(panel,'Дубликаты пропускаются. При конфликте импорт отменяется целиком.',text_color=MUTED,wraplength=320).pack(anchor='w',pady=20)
            else:
                Button(panel,text='Реестр ошибок',fg_color=PANEL,command=lambda:self.choose_export(export_bugs)).pack(anchor='w',pady=(0,12))
                Button(panel,text='Готовность версий',fg_color=PANEL,command=lambda:self.choose_export(export_readiness)).pack(anchor='w')
        self.exchange_status=self.label(self.content,'',wraplength=700,justify='left',anchor='w')
        self.exchange_status.pack(fill='x',pady=24)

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
