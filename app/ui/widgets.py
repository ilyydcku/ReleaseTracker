"""Reusable desktop widgets and record forms."""
import tkinter as tk
from tkinter import ttk, messagebox
import customtkinter as ctk

BG = '#151922'
PANEL = '#202633'
ACCENT = '#5865d8'
MUTED = '#aab5c8'

def configure_tree(root):
    style = ttk.Style(root)
    style.theme_use('clam')
    style.configure('Treeview', background=PANEL, fieldbackground=PANEL, foreground='#edf2fa', rowheight=32, borderwidth=0, font=('Segoe UI', 10))
    style.configure('Treeview.Heading', background='#30394b', foreground='#edf2fa', relief='flat', font=('Segoe UI', 10, 'bold'))
    style.map('Treeview', background=[('selected', ACCENT)], foreground=[('selected', 'white')])
    style.map('Treeview.Heading', background=[('active','#404d66')])

def table(parent, columns):
    frame = ctk.CTkFrame(parent, fg_color=PANEL)
    frame.pack(fill='both', expand=True, pady=10)
    frame.grid_rowconfigure(0, weight=1)
    frame.grid_columnconfigure(0, weight=1)
    tree = ttk.Treeview(frame, columns=[c[0] for c in columns], show='headings', selectmode='browse')
    for key, label, width in columns:
        tree.heading(key, text=label)
        tree.column(key, width=width, minwidth=50, stretch=True)
    sy = ttk.Scrollbar(frame, orient='vertical', command=tree.yview)
    sx = ttk.Scrollbar(frame, orient='horizontal', command=tree.xview)
    tree.configure(yscrollcommand=sy.set, xscrollcommand=sx.set)
    tree.grid(row=0,column=0,sticky='nsew')
    sy.grid(row=0,column=1,sticky='ns')
    sx.grid(row=1,column=0,sticky='ew')
    return tree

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
        content.pack(fill='both', expand=True, padx=20, pady=(15,5))
        for key, label, value, choices, multiline in fields:
            ctk.CTkLabel(content, text=label, anchor='w').pack(fill='x', pady=(8,2))
            if choices is not None:
                widget = ctk.CTkComboBox(content, values=list(choices), state='readonly')
                widget.set(value)
            elif multiline:
                widget = ctk.CTkTextbox(content, height=92, fg_color=PANEL)
                widget.insert('1.0', value or '')
            else:
                widget = ctk.CTkEntry(content)
                widget.insert(0, value or '')
            widget.pack(fill='x')
            self.fields[key] = (widget, multiline)
        self.error = ctk.CTkLabel(self, text='', text_color='#ff9292', wraplength=500)
        self.error.pack(fill='x', padx=15)
        buttons = ctk.CTkFrame(self, fg_color='transparent')
        buttons.pack(fill='x', padx=20, pady=(5,15))
        ctk.CTkButton(buttons, text='Отмена', fg_color='#414b5f', command=self.destroy).pack(side='right', padx=(8,0))
        self.save_button = ctk.CTkButton(buttons, text='Сохранить', command=self.submit, fg_color=ACCENT)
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
