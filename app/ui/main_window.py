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
from app.ui.widgets import BG, PANEL, ACCENT, MUTED, configure_tree, table, selection, RecordDialog, Button, Indicator, TEXT, LINE, SELECTED, NAV, AutoScrollFrame
from app.ui.widgets import fit_on_resize, wrap_on_resize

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
        self.grid_rowconfigure(1,weight=1)
        sidebar = ctk.CTkFrame(self, width=208, corner_radius=0, fg_color=NAV)
        sidebar.grid(row=0,column=0,rowspan=2,sticky='nsew')
        sidebar.pack_propagate(False)
        brand=ctk.CTkFrame(sidebar,fg_color='transparent')
        brand.pack(fill='x',padx=22,pady=(24,42))
        ctk.CTkLabel(brand,text='R',width=28,height=28,corner_radius=8,fg_color=ACCENT,text_color=TEXT,font=('Segoe UI',18,'bold')).pack(side='left',padx=(0,10))
        ctk.CTkLabel(brand,text='ReleaseTracker',font=('Segoe UI',16,'bold'),text_color=TEXT).pack(side='left')
        ctk.CTkLabel(sidebar,text='РАБОЧАЯ ОБЛАСТЬ',text_color=MUTED,font=('Segoe UI',11)).pack(anchor='w',padx=24,pady=(0,8))
        self.nav = {}
        from PIL import Image
        for index,(key,label) in enumerate(PAGES.items()):
            button = Button(sidebar,text=label,anchor='w',height=36,fg_color='transparent',hover_color=SELECTED,command=lambda k=key:self.show(k))
            icon_path=Path(__file__).parent/'assets'/f'{index}.png'
            if icon_path.exists():
                button.configure(image=ctk.CTkImage(Image.open(icon_path),size=(18,18)),compound='left')
            button.pack(fill='x',padx=12,pady=2)
            self.nav[key] = button
        ctk.CTkLabel(sidebar,text='ВЕРСИИ ПРОДУКТА',text_color=MUTED,font=('Segoe UI',11)).pack(anchor='w',padx=24,pady=(16,10))
        self.sidebar_versions=ctk.CTkFrame(sidebar,fg_color='transparent')
        self.sidebar_versions.pack(fill='x',padx=12)
        ctk.CTkLabel(sidebar,text='Локальная база',text_color=MUTED,font=('Segoe UI',12)).pack(side='bottom',anchor='w',padx=24,pady=24)
        header=ctk.CTkFrame(self,height=60,fg_color=BG,corner_radius=0)
        header.grid(row=0,column=1,sticky='ew');header.pack_propagate(False)
        self.crumb=self.label(header,'',text_color=MUTED,font=('Segoe UI',13))
        self.crumb.pack(side='left',padx=28)
        import tkinter as tk
        tk.Frame(header,bg=LINE,height=1).place(relx=0,rely=1,relwidth=1,anchor='sw')
        self.content = AutoScrollFrame(self,fg_color=BG,corner_radius=0,scrollbar_button_color='#60515d')
        self.content.grid(row=1,column=1,sticky='nsew',padx=28,pady=28)
        self.show('dashboard')

    def show(self, page):
        for child in self.content.winfo_children():
            child.destroy()
        self.page = page
        for key,button in self.nav.items():
            button.configure(fg_color=SELECTED if key == page else 'transparent')
        self.crumb.configure(text='ReleaseTracker / '+PAGES[page])
        self.content._parent_canvas.yview_moveto(0)
        self.refresh_sidebar()
        self.heading=ctk.CTkFrame(self.content,fg_color='transparent')
        self.heading.pack(fill='x',pady=(0,24))
        self.label(self.heading,'Обзор проекта' if page=='dashboard' else PAGES[page],font=('Segoe UI',28,'bold')).pack(side='left')
        getattr(self, 'page_'+page)()
        self.style_controls(self.content)

    def style_controls(self,parent):
        for child in parent.winfo_children():
            if isinstance(child,ctk.CTkEntry):
                child.configure(height=36,corner_radius=6,border_width=1,fg_color=PANEL,border_color=LINE,text_color=TEXT,font=('Segoe UI',14))
            elif isinstance(child,ctk.CTkComboBox):
                child.configure(height=36,corner_radius=6,border_width=1,fg_color=PANEL,border_color=LINE,button_color=PANEL,button_hover_color=SELECTED,dropdown_fg_color=PANEL,dropdown_text_color=TEXT,font=('Segoe UI',13))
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

    def separator(self,parent,**pack):
        import tkinter as tk
        line=tk.Frame(parent,bg=LINE,height=1)
        line.pack(fill='x',**pack)
        return line

    def heading_action(self,text,command):
        Button(self.heading,text=text,fg_color=ACCENT,command=command).pack(side='right')

    def refresh_sidebar(self):
        for child in self.sidebar_versions.winfo_children():child.destroy()
        bugs=self.service.bugs()
        for v in self.service.versions():
            row=ctk.CTkFrame(self.sidebar_versions,fg_color='transparent',height=36)
            row.pack(fill='x',pady=2);row.pack_propagate(False)
            color='#fb9aab' if blockers(bugs,v['id']) else '#82d9b0'
            dot=ctk.CTkFrame(row,width=8,height=8,corner_radius=4,fg_color=color)
            dot.place(x=17,rely=.5,anchor='w')
            button=Button(row,text=v['name'],anchor='w',width=140,fg_color='transparent',hover_color=SELECTED,command=lambda vid=v['id']:self.open_version(vid))
            button.pack(fill='x',padx=(36,0))
            fit_on_resize(button,v['name'],padding=24)

    def open_version(self,vid):
        self.show('versions');self.version_tree.selection_set(str(vid))

    def split(self,parent):
        body=ctk.CTkFrame(parent,fg_color='transparent');body.pack(fill='x')
        body.grid_columnconfigure(0,weight=1);body.grid_columnconfigure(1,minsize=296)
        work=ctk.CTkFrame(body,fg_color='transparent');work.grid(row=0,column=0,sticky='nsew',padx=(0,28))
        border=ctk.CTkFrame(body,fg_color=LINE,corner_radius=0,width=296)
        border.grid(row=0,column=1,sticky='nsew');border.grid_columnconfigure(0,weight=1)
        detail=ctk.CTkFrame(border,fg_color=BG,corner_radius=0,width=295)
        detail.grid(row=0,column=0,sticky='nsew',padx=(1,0));border.grid_rowconfigure(0,weight=1)
        inner=ctk.CTkFrame(detail,fg_color='transparent',width=270)
        inner.pack(fill='both',expand=True,padx=(24,0))
        layout=[None]
        def resize(event):
            stacked=event.width/body._get_widget_scaling()<960
            if layout[0]==stacked:return
            layout[0]=stacked
            body.grid_columnconfigure(1,minsize=0 if stacked else 296)
            work.grid_configure(padx=(0,0 if stacked else 28))
            border.grid_configure(row=1 if stacked else 0,column=0 if stacked else 1,pady=(24,0) if stacked else 0)
        body.bind('<Configure>',resize)
        return work,inner

    def statistics(self,parent,values):
        stats=ctk.CTkFrame(parent,fg_color='transparent');stats.pack(fill='x',pady=(20,26))
        for i,(name,value,color) in enumerate(values):
            stats.grid_columnconfigure(i,weight=1,uniform='stats')
            box=ctk.CTkFrame(stats,fg_color='transparent');box.grid(row=0,column=i,sticky='ew',padx=(0,16))
            if i:
                import tkinter as tk
                tk.Frame(box,bg=LINE,width=1).pack(side='left',fill='y',padx=(0,24))
            self.label(box,name,text_color=MUTED,font=('Segoe UI',13)).pack(anchor='w')
            self.label(box,str(value),font=('Segoe UI',30),text_color=color).pack(anchor='w',pady=(8,0))
        self.separator(parent,pady=(0,24))

    def page_dashboard(self):
        versions=self.service.versions();bugs=self.service.bugs()
        self.heading_action('Добавить ошибку',self.bug_dialog)
        self.statistics(self.content,[('Версии продукта',len(versions),TEXT),('Готовы к выпуску',sum(not blockers(bugs,v['id']) for v in versions),'#82d9b0'),('Незакрытые ошибки',sum(b['status']!='closed' for b in bugs),TEXT),('Блокирующие',sum(b['severity']=='blocker' and b['status']!='closed' for b in bugs),'#fb9aab')])
        work,detail=self.split(self.content)
        title=ctk.CTkFrame(work,fg_color='transparent');title.pack(fill='x',pady=(26,12))
        self.label(title,'Готовность выпусков',font=('Segoe UI',16,'bold')).pack(side='left')
        Button(title,text='Добавить версию',fg_color=PANEL,command=self.version_dialog).pack(side='right')
        rows={}
        def select_version(v):
            for key,row in rows.items():row.configure(fg_color=SELECTED if key==v['id'] else BG)
            for child in detail.winfo_children():child.destroy()
            blocking=blockers(bugs,v['id']);related=[b for b in bugs if b['version_id']==v['id']]
            self.label(detail,'ВЫБРАННАЯ ВЕРСИЯ',text_color=MUTED,font=('Segoe UI',12)).pack(anchor='w')
            self.label(detail,v['name']+'\n'+v['description'],font=('Segoe UI',22,'bold'),justify='left',wraplength=270).pack(anchor='w',pady=(16,12))
            Indicator(detail,'readiness','Выпуск заблокирован' if blocking else 'Готова к выпуску').pack(anchor='w',pady=(0,12))
            self.label(detail,'План выпуска — '+(v['planned_release_date'] or 'Не задан'),text_color=MUTED,font=('Segoe UI',13)).pack(anchor='w',pady=(0,12))
            for name,value in [('Всего ошибок',len(related)),('Незакрытых',sum(b['status']!='closed' for b in related)),('Блокирующих',len(blocking))]:
                row=ctk.CTkFrame(detail,fg_color='transparent');row.pack(fill='x',pady=6)
                self.label(row,name,text_color=MUTED,font=('Segoe UI',13)).pack(side='left')
                self.label(row,str(value),font=('Segoe UI',13)).pack(side='right')
            for bug in blocking:
                callout=ctk.CTkFrame(detail,fg_color=PANEL,corner_radius=6);callout.pack(fill='x',pady=(20,12))
                self.label(callout,'Нужно закрыть № '+str(bug['id']),text_color='#fb9aab',font=('Segoe UI',13,'bold')).pack(anchor='w',padx=16,pady=(16,6))
                self.label(callout,bug['title'],wraplength=235,justify='left').pack(anchor='w',padx=16,pady=(0,16))
                Button(detail,text='Открыть ошибку',fg_color=PANEL,command=lambda b=bug:self.bug_dialog(b)).pack(fill='x',pady=(0,12))
        for v in versions:
            row=ctk.CTkFrame(work,fg_color=BG,corner_radius=0,height=84);row.pack(fill='x');row.pack_propagate(False);rows[v['id']]=row
            Indicator(row,'readiness','Заблокирована' if blockers(bugs,v['id']) else 'Готова к выпуску').pack(side='right',padx=10)
            copy=ctk.CTkFrame(row,fg_color='transparent');copy.pack(side='left',fill='both',expand=True,padx=10,pady=12)
            for text,font,color in [(v['name'],('Segoe UI',16,'bold'),TEXT),((v['planned_release_date'] or 'Дата не задана')+' · '+v['description'],('Segoe UI',13),MUTED)]:
                label=self.label(copy,text,font=font,text_color=color,anchor='w',width=1)
                label.pack(fill='x');fit_on_resize(label,text)
            self.separator(work)
            def bind_row(widget,version=v):
                widget.bind('<Button-1>',lambda e=None,v=version:select_version(v))
                for child in widget.winfo_children():
                    if isinstance(child,(ctk.CTkFrame,ctk.CTkLabel)):bind_row(child,version)
            bind_row(row)
        if versions:select_version(versions[0])
        else:self.label(work,'Нет версий').pack(anchor='w',pady=16)
        bar=ctk.CTkFrame(work,fg_color='transparent');bar.pack(fill='x',pady=(28,12))
        self.label(bar,'Ошибки проекта '+str(len(bugs)),font=('Segoe UI',16,'bold')).pack(side='left')
        Button(bar,text='Открыть реестр',fg_color='transparent',hover_color=PANEL,command=lambda:self.show('bugs')).pack(side='right')
        filters=ctk.CTkFrame(work,fg_color='transparent');filters.pack(fill='x')
        version_choices={'Все версии':None,**{v['name']:v['id'] for v in versions}}
        choices=[list(version_choices),['Любая критичность',*SEVERITIES.values()],['Любой статус',*STATUSES.values()]]
        combos=[]
        for values,width in zip(choices,(135,190,145)):
            combo=ctk.CTkComboBox(filters,values=values,width=width,state='readonly');combo.set(values[0]);combo.pack(side='left',padx=(0,8));combos.append(combo)
        bt=table(work,[('id','ID',62),('title','Название',220),('severity','Критичность',174),('status','Статус',138),('version','Версия',75)])
        def refresh(value=None):
            bt.delete(*bt.get_children())
            severity=combos[1].get();status=combos[2].get()
            found=self.service.bugs(version_choices[combos[0].get()],reverse(SEVERITIES,severity) if severity in SEVERITIES.values() else None,reverse(STATUSES,status) if status in STATUSES.values() else None)
            names={v['id']:v['name'] for v in versions}
            for b in found:bt.insert('','end',iid=b['id'],values=(b['id'],b['title'],SEVERITIES[b['severity']],STATUSES[b['status']],names[b['version_id']]))
            if found:bt.selection_set(str(found[0]['id']))
        for combo in combos:combo.configure(command=refresh)
        bt.bind('<Double-1>',lambda event:self.bug_dialog(next(b for b in self.service.bugs() if b['id']==selection(bt))))
        refresh()

    def page_versions(self):
        self.heading_action('Добавить версию',self.version_dialog)
        self.version_tree = table(self.content,[('name','Версия',140),('date','План выпуска',140),('state','Готовность',204),('count','Блокирующие',120)])
        bugs=self.service.bugs();versions=self.service.versions()
        for v in versions:
            count=len(blockers(bugs,v['id']))
            self.version_tree.insert('','end',iid=str(v['id']),values=(v['name'],v['planned_release_date'] or 'Не задан','Заблокирована' if count else 'Готова к выпуску',count))
        bar=self.toolbar()
        Button(bar,text='Редактировать',fg_color=PANEL,command=self.edit_version).pack(side='right')
        self.version_title=self.label(bar,'',font=('Segoe UI',16,'bold'),width=1,anchor='w',justify='left',wraplength=500)
        self.version_title.pack(side='left',fill='x',expand=True,padx=(0,16))
        wrap_on_resize(self.version_title)
        self.release_detail=self.label(self.content,'Нет версий' if not versions else '',wraplength=850,justify='left',anchor='w',fg_color=PANEL,corner_radius=6)
        self.release_detail.pack(fill='x',pady=16,ipadx=16,ipady=12)
        wrap_on_resize(self.release_detail,32)
        self.blocker_actions=ctk.CTkFrame(self.content,fg_color='transparent');self.blocker_actions.pack(fill='x')
        self.version_tree.bind('<Double-1>',lambda event:self.edit_version())
        self.version_tree.bind('<<TreeviewSelect>>',lambda event:self.check_release())
        if versions:self.version_tree.selection_set(str(versions[0]['id']))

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
        self.release_detail.configure(text=detail,text_color='#82d9b0' if result['ready'] else '#fb9aab')
        version=next(v for v in self.service.versions() if v['id']==vid)
        self.version_title.configure(text=version['name']+' · '+version['description'])
        for child in self.blocker_actions.winfo_children():child.destroy()
        for bug in result['blockers']:
            Button(self.blocker_actions,text='Открыть ошибку'+(' № '+str(bug['id']) if len(result['blockers'])>1 else ''),fg_color=PANEL,command=lambda b=bug:self.bug_dialog(b)).pack(side='left',padx=(0,8))

    def page_bugs(self):
        self.heading_action('Добавить ошибку',self.bug_dialog)
        filters=self.toolbar()
        self.search=ctk.CTkEntry(filters,placeholder_text='Поиск по названию или описанию',width=230)
        self.search_button=Button(filters,text='Найти',fg_color=PANEL,command=self.refresh_bugs,width=65)
        self.version_choices={'Все версии':None,**{f"{v['id']} · {v['name']}":v['id'] for v in self.service.versions()}}
        self.bug_version=ctk.CTkComboBox(filters,values=list(self.version_choices),state='readonly',width=145)
        self.bug_version.set('Все версии')
        self.bug_severity=ctk.CTkComboBox(filters,values=['Любая критичность',*SEVERITIES.values()],state='readonly',width=190)
        self.bug_severity.set('Любая критичность')
        self.bug_status=ctk.CTkComboBox(filters,values=['Любой статус',*STATUSES.values()],state='readonly',width=145)
        self.bug_status.set('Любой статус')
        reset=Button(filters,text='Сбросить',fg_color=PANEL,command=self.reset_filters,width=85)
        self._filter_layout=None
        def arrange(event=None):
            wide=filters.winfo_width()>=1000
            if self._filter_layout==wide:return
            self._filter_layout=wide
            for child in (self.search,self.search_button,self.bug_version,self.bug_severity,self.bug_status,reset):child.grid_forget()
            for col in range(6):filters.grid_columnconfigure(col,weight=0,minsize=0)
            filters.grid_columnconfigure(0,weight=1)
            if wide:
                for col,child in enumerate((self.search,self.search_button,self.bug_version,self.bug_severity,self.bug_status,reset)):
                    child.grid(row=0,column=col,sticky='ew',padx=(0,8),pady=4)
            else:
                self.search.grid(row=0,column=0,columnspan=3,sticky='ew',padx=(0,8),pady=4)
                self.search_button.grid(row=0,column=3,sticky='e',pady=4)
                for col,child in enumerate((self.bug_version,self.bug_severity,self.bug_status,reset)):
                    child.grid(row=1,column=col,sticky='ew',padx=(0,8),pady=4)
        filters.bind('<Configure>',arrange);arrange()
        self.search.bind('<Return>',lambda event:self.refresh_bugs())
        registry,self.bug_context=self.split(self.content)
        self.bug_tree=table(registry,[('id','ID',62),('title','Название',220),('severity','Критичность',174),('status','Статус',138),('version','Версия',75)])
        self.bug_tree.bind('<Double-1>',lambda event:self.edit_bug())
        self.bug_detail=self.label(registry,'',justify='left',anchor='w',text_color=MUTED,font=('Segoe UI',13))
        self.bug_detail.pack(fill='x',pady=8)
        self.bug_tree.bind('<<TreeviewSelect>>',lambda event:self.show_bug_detail())
        for combo in (self.bug_version,self.bug_severity,self.bug_status):combo.configure(command=lambda value:self.refresh_bugs())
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
            self.bug_tree.insert('','end',iid=str(b['id']),values=(b['id'],b['title'],SEVERITIES[b['severity']],STATUSES[b['status']],names[b['version_id']]))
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
                version=next(v for v in self.service.versions() if v['id']==b['version_id'])
                for name,value in [('Версия',version['name']),('Категория',CATEGORIES[b['category']])]:
                    self.label(self.bug_context,name,text_color=MUTED,font=('Segoe UI',13)).pack(anchor='w',pady=(8,0))
                    self.label(self.bug_context,value).pack(anchor='w',pady=(0,8))
                for name,kind,value in [('Критичность','severity',SEVERITIES[b['severity']]),('Статус','status',STATUSES[b['status']])]:
                    self.label(self.bug_context,name,text_color=MUTED,font=('Segoe UI',13)).pack(anchor='w',pady=(8,4))
                    Indicator(self.bug_context,kind,value).pack(anchor='w',pady=(0,8))
                Button(self.bug_context,text='Редактировать',fg_color=PANEL,command=self.edit_bug).pack(fill='x',pady=16)

    def edit_bug(self):
        bid = selection(self.bug_tree)
        if bid is None:
            self.bug_detail.configure(text='Сначала выберите ошибку.')
            return None
        return self.bug_dialog(next(b for b in self.service.bugs() if b['id']==bid))

    def bug_dialog(self, bug=None):
        versions = {f"{v['id']} · {v['name']}":v['id'] for v in self.service.versions()}
        if not versions:
            self.show('versions')
            self.release_detail.configure(text='Сначала создайте версию.')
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
        self.label(bar,'С',text_color=MUTED).pack(side='left',padx=(0,8))
        self.start = ctk.CTkEntry(bar,width=115)
        self.start.insert(0,today.replace(month=1,day=1).isoformat())
        self.start.pack(side='left',padx=(0,6))
        self.label(bar,'По',text_color=MUTED).pack(side='left',padx=(0,8))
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
        self.analytics_stats=ctk.CTkFrame(self.content,fg_color='transparent')
        self.analytics_stats.pack(fill='x')
        self.chart_frame = ctk.CTkFrame(self.content,fg_color=PANEL)
        self.chart_frame.pack(fill='both',expand=True,pady=8)
        self.analytics_note.pack(fill='x',pady=12)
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
        for child in self.analytics_stats.winfo_children():child.destroy()
        self.statistics(self.analytics_stats,[('Зарегистрировано',data['total'],TEXT),('Последние закрытия',sum(data['closed']),'#82d9b0')])
        self.figure = analytics_figure(data)
        self.canvas = FigureCanvasTkAgg(self.figure,master=self.chart_frame)
        self.canvas.draw()
        self.canvas.get_tk_widget().pack(fill='both',expand=True)
        self.analytics_note.configure(text="Статусы — для ошибок, зарегистрированных за период. Закрытия — последние даты текущих закрытых ошибок.")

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
        self.class_text = ctk.CTkTextbox(self.content,height=110,fg_color=PANEL,border_width=1,border_color=LINE,corner_radius=6,font=('Segoe UI',14))
        self.class_text.pack(fill='x',pady=12)
        bar = self.toolbar()
        self.button(bar,'Классифицировать',self.predict)
        self.button(bar,'Сравнить на выборке',self.evaluate)
        self.class_result = self.label(self.content,'',font=ctk.CTkFont(size=16),justify='left',wraplength=700,anchor='w')
        # Retain the existing result API; successful results are shown in the table.
        self.comparison=table(self.content,[('method','Метод',230),('category','Категория',200),('accuracy','Accuracy',130),('f1','Macro F1',130)])
        self.predictions={};self.scores={}
        self.comparison_charts=ctk.CTkFrame(self.content,fg_color='transparent')
        self.update_comparison()
        self.metrics = self.label(self.content,'Искусственные данные: 200 обучающих / 50 проверочных описаний.',justify='left',wraplength=700,anchor='w',text_color=MUTED)
        self.metrics.pack(fill='x',pady=12)

    def get_classifier(self):
        if self.classifier is None:
            self.classifier = Classifier(self.data_dir)
        return self.classifier

    def predict(self):
        try:
            result = self.get_classifier().predict(self.class_text.get('1.0','end-1c'))
            self.class_result.pack_forget()
            self.predictions=result
            self.update_comparison()
            self.class_result.configure(text=f"Ключевые слова: {CATEGORIES[result['rule']]}\nОбученная модель: {CATEGORIES[result['model']]}")
        except (ValueError,OSError) as exc:
            self.class_result.configure(text=str(exc))
            self.class_result.pack(fill='x',pady=8,before=self.comparison.container)

    def evaluate(self):
        try:
            c = self.get_classifier()
            scores = c.evaluate()
            self.scores=scores
            self.update_comparison()
            self.metrics.configure(text=f"Искусственные данные: {len(c.test_x)} проверочных описаний. Accuracy и Macro F1 не характеризуют реальный производственный поток.")
        except (ValueError,OSError) as exc:
            self.metrics.configure(text=str(exc))

    def update_comparison(self):
        self.comparison.delete(*self.comparison.get_children())
        for i,(key,name) in enumerate([('rule','Ключевые слова'),('model','Обученная модель')]):
            score=self.scores.get(key)
            category=CATEGORIES[self.predictions[key]] if key in self.predictions else '—'
            self.comparison.insert('','end',iid=str(i),values=(name,category,f"{score['accuracy']:.0%}" if score else '—',f"{score['f1']:.3f}" if score else '—'))

        for child in self.comparison_charts.winfo_children():child.destroy()
        if self.scores:
            self.comparison_charts.pack(fill='x',before=self.metrics)
            from app.ui.charts import comparison_figure
            canvas=FigureCanvasTkAgg(comparison_figure(self.scores),master=self.comparison_charts)
            canvas.draw();canvas.get_tk_widget().configure(height=220)
            canvas.get_tk_widget().pack(fill='x')
            self.comparison_canvas=canvas
        else:
            self.comparison_charts.pack_forget()

    def page_exchange(self):
        columns=ctk.CTkFrame(self.content,fg_color='transparent');columns.pack(fill='x',pady=20)
        for i,(title,note) in enumerate([('Импорт JSON','Версии и связанные ошибки'),('Экспорт CSV','Реестр ошибок и готовность версий')]):
            columns.grid_columnconfigure(i,weight=1,uniform='exchange')
            panel=ctk.CTkFrame(columns,fg_color='transparent');panel.grid(row=0,column=i,sticky='nsew',padx=(0,24))
            self.separator(panel,pady=(0,20))
            self.label(panel,title,font=('Segoe UI',16,'bold')).pack(anchor='w')
            self.label(panel,note,text_color=MUTED,wraplength=300).pack(anchor='w',pady=16)
            if i==0:
                Button(panel,text='Выбрать JSON',fg_color=ACCENT,command=self.choose_import).pack(anchor='w')
                self.label(panel,'Дубликаты пропускаются. При конфликте импорт отменяется целиком.',text_color=MUTED,wraplength=320).pack(anchor='w',pady=20)
            else:
                actions=ctk.CTkFrame(panel,fg_color='transparent');actions.pack(fill='x')
                Button(actions,text='Реестр ошибок',fg_color=PANEL,command=lambda:self.choose_export(export_bugs)).pack(side='left',padx=(0,8))
                Button(actions,text='Готовность версий',fg_color=PANEL,command=lambda:self.choose_export(export_readiness)).pack(side='left')
        self.separator(self.content,pady=(24,0))
        self.exchange_result=ctk.CTkFrame(self.content,fg_color='transparent')
        self.exchange_result.pack(fill='x')
        self.exchange_status=self.label(self.content,'',wraplength=700,justify='left',anchor='w')
        self.exchange_status.pack(fill='x',pady=24)

    def choose_import(self):
        path = filedialog.askopenfilename(parent=self,initialdir=self.data_dir,filetypes=[('JSON','*.json')])
        if path:
            try:
                result = import_json(self.service.repo,path)
                self.refresh_sidebar()
                for child in self.exchange_result.winfo_children():child.destroy()
                self.label(self.exchange_result,'Импорт завершён',text_color='#82d9b0').pack(anchor='w',pady=(24,12))
                self.label(self.exchange_result,Path(path).name,text_color=MUTED).pack(anchor='w')
                result_table=table(self.exchange_result,[('versions','Добавлено версий',200),('bugs','Добавлено ошибок',200),('skipped','Пропущено',130)])
                result_table.insert('','end',iid='result',values=(result['versions'],result['bugs'],result['skipped']))
                self.exchange_status.configure(text=f"Добавлено версий: {result['versions']}, ошибок: {result['bugs']}. Пропущено: {result['skipped']}.")
                self.exchange_status.pack_forget()
            except (ValueError,OSError) as exc:
                self.exchange_status.configure(text=str(exc))
                self.exchange_status.pack(fill='x',pady=12)

    def choose_export(self, exporter):
        path = filedialog.asksaveasfilename(parent=self,defaultextension='.csv',filetypes=[('CSV','*.csv')])
        if path:
            try:
                exporter(self.service.repo,path)
                self.exchange_status.configure(text='CSV сохранён.')
                self.exchange_status.pack(fill='x',pady=12)
            except (ValueError,OSError) as exc:
                self.exchange_status.configure(text=str(exc))
                self.exchange_status.pack(fill='x',pady=12)
