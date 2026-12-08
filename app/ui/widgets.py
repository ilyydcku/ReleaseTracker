"""Reusable desktop widgets and record forms."""
import tkinter as tk
import tkinter.font as tkfont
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

def fit_text(widget, text, width, lines=1):
    """Fit presentation text to physical pixels without shrinking its font."""
    font = tkfont.Font(root=widget, font=widget._apply_font_scaling(widget.cget('font')))
    remaining = ' '.join(str(text).split())
    result = []
    for line in range(lines):
        if font.measure(remaining) <= width:
            result.append(remaining)
            break
        suffix = '…' if line == lines - 1 else ''
        low, high = 0, len(remaining)
        while low < high:
            middle = (low + high + 1) // 2
            if font.measure(remaining[:middle] + suffix) <= width: low = middle
            else: high = middle - 1
        cut = low
        if not suffix and ' ' in remaining[:cut]: cut = remaining.rfind(' ', 0, cut)
        result.append(remaining[:cut].rstrip() + suffix)
        remaining = remaining[cut:].lstrip()
    fitted = '\n'.join(result)
    if widget.cget('text') != fitted: widget.configure(text=fitted)

def fit_on_resize(widget, text, lines=1, padding=0):
    widget.full_text = str(text)
    widget.bind('<Configure>', lambda event: fit_text(widget, widget.full_text,
                max(1, widget.winfo_width() - widget._apply_widget_scaling(padding)), lines), add='+')

def wrap_on_resize(widget, padding=0):
    def resize(event):
        width=round(max(40,widget.winfo_width()/widget._get_widget_scaling()-padding))
        if widget.cget('wraplength')!=width:widget.configure(wraplength=width)
    widget.bind('<Configure>',resize,add='+')

class AutoScrollFrame(ctk.CTkScrollableFrame):
    """Expose scrolling only when content actually exceeds the viewport."""
    def __init__(self,master,**kwargs):
        super().__init__(master,**kwargs)
        self._parent_canvas.configure(yscrollcommand=self._set_scroll)
    def _set_scroll(self,first,last):
        self._scrollbar.set(first,last)
        if float(first)<=0 and float(last)>=1:self._scrollbar.grid_remove()
        else:self._scrollbar.grid()

def configure_tree(root):
    style = ttk.Style(root)
    style.theme_use('clam')
    style.configure('Treeview', background=PANEL, fieldbackground=PANEL, foreground='#edf2fa', rowheight=52, borderwidth=0, font=('Segoe UI', 10))
    style.configure('Treeview.Heading', background=BG, foreground='#edf2fa', relief='flat', font=('Segoe UI', 10, 'bold'))
    style.map('Treeview', background=[('selected', SELECTED)], foreground=[('selected', 'white')])
    style.map('Treeview.Heading', background=[('active','#404d66')])

def table(parent, columns):
    frame = ctk.CTkFrame(parent, fg_color=BG, corner_radius=0)
    frame.pack(fill='x', pady=12)
    tree = DataTable(frame, columns)
    tree.container = frame
    tree.pack(fill='both',expand=True)
    return tree

class DataTable(ctk.CTkScrollableFrame):
    """Scrollable native CTk rows; keeps the existing selection contract."""
    def __init__(self, parent, columns):
        super().__init__(parent,fg_color=BG,corner_radius=0,height=220,orientation='horizontal',scrollbar_button_color='#60515d')
        self.columns=columns; self.records={}; self.rows={}; self.chosen=(); self.callbacks={}
        self.minimum_width=sum(max(width,204 if key=='state' else 174 if key=='severity' else 138 if key=='status' else width) for key,_,width in columns)
        self._parent_canvas.bind('<Configure>',self._fit_width,add='+')
        self._parent_canvas.configure(xscrollcommand=self._scroll_changed)
        for j,(key,label,width) in enumerate(columns):
            minimum=max(width,204 if key=='state' else 174 if key=='severity' else 138 if key=='status' else width)
            self.grid_columnconfigure(j,minsize=minimum,weight=1 if key in ('title','name','method','date') else 0)
            ctk.CTkLabel(self,text=label,text_color=MUTED,font=('Segoe UI',13),anchor='center' if key in ('state','status','severity') else 'e' if key in ('count','accuracy','f1') else 'w').grid(row=0,column=j,sticky='ew',padx=10,pady=12)
    def _fit_width(self,event):
        width=round(max(event.width,self._apply_widget_scaling(self.minimum_width)))
        if round(float(self._parent_canvas.itemcget(self._create_window_id,'width')))!=width:
            self._parent_canvas.itemconfigure(self._create_window_id,width=width)
    def _scroll_changed(self,first,last):
        self._scrollbar.set(first,last)
        visible=not (float(first)<=0 and float(last)>=1)
        if visible!=getattr(self,'_scroll_visible',None):
            self._scroll_visible=visible
            if visible:self._scrollbar.grid()
            else:self._scrollbar.grid_remove()
    def _wrap_cell(self,event,label):
        fit_text(label,label.full_text,max(1,event.width-self._apply_widget_scaling(20)),2)
    def insert(self,parent,index,iid,values):
        iid=str(iid);self.records[iid]=values;row=len(self.records);self.rows[iid]=[]
        for j,((key,label,width),value) in enumerate(zip(self.columns,values)):
            cell=ctk.CTkFrame(self,fg_color=BG,corner_radius=0,height=52,width=max(width,204 if key=='state' else 174 if key=='severity' else 138 if key=='status' else width))
            cell.grid(row=row,column=j,sticky='nsew');cell.pack_propagate(False)
            kind={'state':'readiness','severity':'severity','status':'status'}.get(key)
            if kind:
                content=Indicator(cell,kind,str(value));content.place(relx=.5,rely=.5,anchor='center')
            else:
                content=ctk.CTkLabel(cell,text=str(value),text_color=TEXT,font=('Segoe UI',14),anchor='e' if key in ('count','accuracy','f1') else 'w',justify='left')
                content.full_text=str(value)
                content.pack(fill='both',expand=True,padx=10,pady=8)
                cell.bind('<Configure>',lambda event,w=content:self._wrap_cell(event,w),add='+')
            line=tk.Frame(cell,height=1,bg=LINE);line.place(relx=0,rely=1,relwidth=1,anchor='sw')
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
        self.configure(height=max(100,52*len(self.records)+50))


def selection(tree):
    chosen = tree.selection()
    return int(chosen[0]) if chosen else None

class RecordDialog(ctk.CTkToplevel):
    def __init__(self, parent, title, fields, on_save):
        super().__init__(parent)
        self.title(title)
        height=490 if len(fields)==3 else 760
        height=min(height,parent.winfo_screenheight()-100)
        x=max(0,parent.winfo_rootx()+(parent.winfo_width()-560)//2)
        y=max(0,parent.winfo_rooty()+(parent.winfo_height()-height)//2)
        self.geometry(f'560x{height}+{x}+{y}')
        self.minsize(440, 450)
        self.transient(parent)
        self.configure(fg_color=BG)
        self.fields = {}
        self.on_save = on_save
        content = AutoScrollFrame(self, fg_color=BG)
        ctk.CTkLabel(self,text=title,font=('Segoe UI',24),text_color=TEXT).pack(anchor='w',padx=24,pady=(20,0))
        content.pack(fill='both', expand=True, padx=20, pady=(15,5))
        for key, label, value, choices, multiline in fields:
            ctk.CTkLabel(content, text=label+(' *' if key in ('name','title','description','version','severity','status') and not (key=='description' and len(fields)==3) else ''), anchor='w',text_color=MUTED,font=('Segoe UI',13)).pack(fill='x', pady=(8,2))
            if choices is not None:
                widget = ctk.CTkComboBox(content, values=list(choices), state='readonly',height=36,corner_radius=6,border_width=1,fg_color=PANEL,border_color=LINE,button_color=PANEL,button_hover_color=SELECTED,dropdown_fg_color=PANEL,dropdown_text_color=TEXT,font=('Segoe UI',14))
                widget.set(value)
            elif multiline:
                widget = ctk.CTkTextbox(content, height=92, fg_color=PANEL,border_width=1,border_color=LINE,corner_radius=6,font=('Segoe UI',14))
                widget.insert('1.0', value or '')
            else:
                widget = ctk.CTkEntry(content,height=36,corner_radius=6,border_width=1,fg_color=PANEL,border_color=LINE,text_color=TEXT,font=('Segoe UI',14))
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
        self.lift()
        self.bind('<Escape>',lambda event:self.destroy())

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
        defaults = dict(height=36, corner_radius=6, font=('Segoe UI',13), text_color=TEXT, hover_color='#982b4c', border_spacing=6)
        if kwargs.get('fg_color')==PANEL:defaults.update(border_width=1,border_color=LINE,hover_color=SELECTED)
        defaults.update(kwargs)
        super().__init__(master, **defaults)
        self._animation=None
    def _on_enter(self,event=None):
        self._mouse_inside = True
        if self.cget('state')!='disabled':
            self._fade(self.cget('hover_color'))
    def _on_leave(self,event=None):
        self._mouse_inside = False
        self._click_animation_running = False
        self._fade(self.cget('fg_color'))
    def _fade(self,target):
        if self._animation:self.after_cancel(self._animation)
        if target == 'transparent':target=self.cget('bg_color')
        target=self._apply_appearance_mode(target)
        start=getattr(self,'_display_color',target)
        if not isinstance(start,str) or not start.startswith('#') or not isinstance(target,str) or not target.startswith('#'):return
        a=[int(start[i:i+2],16) for i in (1,3,5)];b=[int(target[i:i+2],16) for i in (1,3,5)]
        def tick(k=1):
            color='#'+''.join(f'{round(x+(y-x)*k/6):02x}' for x,y in zip(a,b))
            self._display_color=color
            self._canvas.itemconfig('inner_parts',fill=color,outline=color)
            for label in (self._text_label,self._image_label):
                if label is not None:label.configure(bg=color)
            self._animation=self.after(20,lambda:tick(k+1)) if k<6 else None
        tick()
    def destroy(self):
        if self._animation:self.after_cancel(self._animation)
        super().destroy()

class Indicator(ctk.CTkFrame):
    WIDTHS={'readiness':184,'severity':154,'status':118}
    def __init__(self, master, kind, text):
        color = '#82d9b0' if text in ('Готова','Готова к выпуску','Закрыта') else '#fb9aab' if text in ('Заблокирована','Выпуск заблокирован','Блокирующая','Критическая') else '#e9c28c' if text in ('Значительная','Незначительная','Исправлена') else '#cab2f4' if text=='В работе' else '#c0c7d9'
        super().__init__(master,width=self.WIDTHS[kind],height=28,corner_radius=0,fg_color='transparent')
        self.pack_propagate(False)
        from PIL import Image, ImageDraw
        width=self.WIDTHS[kind]
        artwork=Image.new('RGBA',(width*4,112))
        ImageDraw.Draw(artwork).rounded_rectangle((2,2,width*4-3,109),radius=20,outline=color,width=4)
        self.outline=ctk.CTkImage(artwork,size=(width,28))
        ctk.CTkLabel(self,text=text,text_color=color,font=('Segoe UI',13),height=28,width=width,image=self.outline,compound='center',fg_color='transparent').place(relx=.5,rely=.5,anchor='center')
