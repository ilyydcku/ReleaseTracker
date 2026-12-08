"""Reusable desktop widgets and record forms."""
import tkinter as tk
from tkinter import ttk, messagebox
import customtkinter as ctk

BG = '#19171c'
PANEL = '#221c24'
ACCENT = '#852443'
MUTED = '#c9bfc6'
TEXT = '#f4efec'
LINE = '#42323e'
SELECTED = '#30212d'
NAV = '#141217'

def configure_tree(root):
    style = ttk.Style(root)
    style.theme_use('clam')
    style.configure('Treeview', background=PANEL, fieldbackground=PANEL, foreground='#edf2fa', rowheight=52, borderwidth=0, font=('Segoe UI', 10))
    style.configure('Treeview.Heading', background=BG, foreground='#edf2fa', relief='flat', font=('Segoe UI', 10, 'bold'))
    style.map('Treeview', background=[('selected', SELECTED)], foreground=[('selected', 'white')])
    style.map('Treeview.Heading', background=[('active','#404d66')])

def table(parent, columns):
    frame = ctk.CTkFrame(parent, fg_color=BG, corner_radius=0)
    frame.pack(fill='both', expand=True, pady=12)
    tree = DataTable(frame, columns)
    tree.pack(fill='both',expand=True)
    return tree

class DataTable(ctk.CTkScrollableFrame):
    """Scrollable native CTk rows; keeps the existing selection contract."""
    def __init__(self, parent, columns):
        super().__init__(parent,fg_color=BG,corner_radius=0,height=220,orientation='horizontal',scrollbar_button_color='#60515d')
        self.columns=columns; self.records={}; self.rows={}; self.chosen=(); self.callbacks={}
        for j,(key,label,width) in enumerate(columns):
            minimum=max(width,204 if key=='state' else 174 if key=='severity' else 138 if key=='status' else width)
            self.grid_columnconfigure(j,minsize=minimum,weight=3 if key in ('title','name','version') else 1)
            ctk.CTkLabel(self,text=label,text_color=MUTED,font=('Segoe UI',13),anchor='center' if key in ('state','status','severity','count') else 'w').grid(row=0,column=j,sticky='ew',padx=10,pady=12)
    def insert(self,parent,index,iid,values):
        iid=str(iid);self.records[iid]=values;row=len(self.records);self.rows[iid]=[]
        for j,((key,label,width),value) in enumerate(zip(self.columns,values)):
            cell=ctk.CTkFrame(self,fg_color=BG,corner_radius=0,height=52,width=max(width,204 if key=='state' else 174 if key=='severity' else 138 if key=='status' else width))
            cell.grid(row=row,column=j,sticky='nsew');cell.pack_propagate(False)
            kind={'state':'readiness','severity':'severity','status':'status'}.get(key)
            if kind:
                content=Indicator(cell,kind,str(value));content.place(relx=.5,rely=.5,anchor='center')
            else:
                content=ctk.CTkLabel(cell,text=str(value),text_color=TEXT,font=('Segoe UI',14),anchor='w',wraplength=max(width-20,100))
                content.pack(fill='both',expand=True,padx=10,pady=8)
            line=ctk.CTkFrame(cell,height=1,fg_color=LINE,corner_radius=0);line.place(relx=0,rely=1,relwidth=1,anchor='sw')
            self.rows[iid].append(cell)
            def bind_children(widget):
                widget.bind('<Button-1>',lambda e=None,k=iid:self.selection_set(k))
                widget.bind('<Double-Button-1>',lambda e=None,k=iid:self._double(k,e))
                for child in widget.winfo_children():
                    if isinstance(child,(ctk.CTkFrame,ctk.CTkLabel)):bind_children(child)
            bind_children(cell)
        self.configure(height=max(110,52*len(self.records)+50))
    def _double(self,key,event):
        self.selection_set(key)
        if '<Double-1>' in self.callbacks:self.callbacks['<Double-1>'](event)
    def bind(self,sequence=None,command=None,add=None,**kwargs):
        if sequence in ('<<TreeviewSelect>>','<Double-1>'):
            self.callbacks[sequence]=command
        else:super().bind(sequence,command,add,**kwargs)
    def selection(self):return self.chosen
    def selection_set(self,key):
        key=str(key);self.chosen=(key,) if key in self.records else ()
        for ident,cells in self.rows.items():
            for cell in cells:cell.configure(fg_color=SELECTED if ident==key else BG)
        if '<<TreeviewSelect>>' in self.callbacks:self.callbacks['<<TreeviewSelect>>'](None)
    def get_children(self):return tuple(self.records)
    def delete(self,*keys):
        for key in keys:
            for cell in self.rows.pop(str(key),[]):cell.destroy()
            self.records.pop(str(key),None)
        self.chosen=()


def selection(tree):
    chosen = tree.selection()
    return int(chosen[0]) if chosen else None

class RecordDialog(ctk.CTkToplevel):
    def __init__(self, parent, title, fields, on_save):
        super().__init__(parent)
        self.title(title)
        self.geometry('560x620')
        self.minsize(440, 450)
        self.transient(parent)
        self.configure(fg_color=BG)
        self.fields = {}
        self.on_save = on_save
        content = ctk.CTkScrollableFrame(self, fg_color=BG)
        ctk.CTkLabel(self,text=title,font=('Segoe UI',24),text_color=TEXT).pack(anchor='w',padx=24,pady=(20,0))
        content.pack(fill='both', expand=True, padx=20, pady=(15,5))
        for key, label, value, choices, multiline in fields:
            ctk.CTkLabel(content, text=label+(' *' if key in ('name','title','description','version','severity','status') and not (key=='description' and len(fields)==3) else ''), anchor='w',text_color=MUTED,font=('Segoe UI',13)).pack(fill='x', pady=(8,2))
            if choices is not None:
                widget = ctk.CTkComboBox(content, values=list(choices), state='readonly',height=36,corner_radius=6,fg_color=PANEL,border_color=LINE,button_color=LINE,dropdown_fg_color=PANEL,dropdown_text_color=TEXT)
                widget.set(value)
            elif multiline:
                widget = ctk.CTkTextbox(content, height=92, fg_color=PANEL)
                widget.insert('1.0', value or '')
            else:
                widget = ctk.CTkEntry(content,height=36,corner_radius=6,fg_color=PANEL,border_color=LINE,text_color=TEXT)
                widget.insert(0, value or '')
            widget.pack(fill='x')
            self.fields[key] = (widget, multiline)
        self.error = ctk.CTkLabel(self, text='', text_color='#ff9292', wraplength=500)
        self.error.pack(fill='x', padx=15)
        buttons = ctk.CTkFrame(self, fg_color='transparent')
        buttons.pack(fill='x', padx=20, pady=(5,15))
        Button(buttons, text='Отмена', fg_color=PANEL, command=self.destroy).pack(side='right', padx=(8,0))
        self.save_button = Button(buttons, text='Сохранить', command=self.submit, fg_color=ACCENT)
        self.save_button.pack(side='right')
        self.update_idletasks()
        self.grab_set()

    def submit(self):
        values = {k:(w.get('1.0','end-1c') if multi else w.get()) for k,(w,multi) in self.fields.items()}
        try:
            self.on_save(values)
        except (ValueError, OSError) as exc:
            self.error.configure(text=str(exc))
            return False
        self.destroy()
        return True

class Button(ctk.CTkButton):
    """Consistent keyboard-accessible controls with nonblocking hover."""
    def __init__(self, master, **kwargs):
        defaults = dict(height=36, corner_radius=6, font=('Segoe UI',13), text_color=TEXT, hover_color='#982b4c', border_spacing=10)
        defaults.update(kwargs)
        super().__init__(master, **defaults)
        self._animation=None
    def _on_enter(self,event=None):
        if self.cget('state')!='disabled':
            self._base_color=self.cget('fg_color')
            self._fade(self.cget('hover_color'))
    def _on_leave(self,event=None):
        if hasattr(self,'_base_color'):self._fade(self._base_color)
    def _fade(self,target):
        if self._animation:self.after_cancel(self._animation)
        start=self.cget('fg_color')
        if not isinstance(start,str) or not start.startswith('#') or not isinstance(target,str) or not target.startswith('#'):return
        a=[int(start[i:i+2],16) for i in (1,3,5)];b=[int(target[i:i+2],16) for i in (1,3,5)]
        def tick(k=1):
            self.configure(fg_color='#'+''.join(f'{round(x+(y-x)*k/6):02x}' for x,y in zip(a,b)))
            self._animation=self.after(20,lambda:tick(k+1)) if k<6 else None
        tick()
    def destroy(self):
        if self._animation:self.after_cancel(self._animation)
        super().destroy()

class Indicator(ctk.CTkFrame):
    WIDTHS={'readiness':184,'severity':154,'status':118}
    def __init__(self, master, kind, text):
        color = '#82d9b0' if text in ('Готова','Готова к выпуску','Закрыта') else '#fb9aab' if text in ('Заблокирована','Блокирующая','Критическая') else '#e9c28c' if text in ('Значительная','Незначительная','Исправлена') else '#cab2f4' if text=='В работе' else '#c0c7d9'
        super().__init__(master,width=self.WIDTHS[kind],height=28,corner_radius=5,border_width=1,border_color=color,fg_color='transparent')
        self.pack_propagate(False)
        ctk.CTkLabel(self,text=text,text_color=color,font=('Segoe UI',13),height=20,fg_color='transparent').place(relx=.5,rely=.5,anchor='center')
