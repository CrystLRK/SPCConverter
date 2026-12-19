"""Falsum export picker, using the application's single background job queue."""
from pathlib import Path
import queue
import sys
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

from falsum_export import SLOTS, export_batch
from falsum_sources import OfficialCatalog, custom_list


def nearby_library():
    base = Path(sys.executable if getattr(sys, 'frozen', False) else __file__).resolve().parent
    for root in (base.parent / 'FalsumEditor', base, base.parent):
        directory = root / 'GameplayBackgrounds'
        if directory.is_dir():
            return str(directory)
    return ''


class ExportWindow:
    def __init__(self, app, dialog):
        self.app = app
        self.service = app.service
        self.entries = []
        self.stop = threading.Event()
        self.pending = queue.SimpleQueue()
        self.running = False
        win = self.win = dialog(app.root, '导出 Falsum 工程', 980, 680)
        win.minsize(760, 540)
        win.rowconfigure(1, weight=1)
        win.protocol('WM_DELETE_WINDOW', self.close)
        win.grab_set()
        self.source = tk.StringVar(value='官方曲库')
        self.pack = tk.StringVar(value='全部曲包')
        self.search = tk.StringVar()
        self.library = tk.StringVar(value=nearby_library())
        self.status = tk.StringVar()
        self.count = tk.StringVar()
        self.slots = [tk.BooleanVar(value=True) for _ in SLOTS]
        top = ttk.Frame(win, padding=(16, 14, 16, 10))
        top.grid(row=0, column=0, sticky='ew')
        top.columnconfigure(2, weight=1)
        self.selector = ttk.Combobox(top, textvariable=self.source,
            values=('官方曲库', '自制曲库'), state='readonly', width=11)
        self.selector.grid(row=0, column=0)
        self.selector.bind('<<ComboboxSelected>>', self.reload)
        self.group = ttk.Combobox(top, textvariable=self.pack, state='readonly', width=21)
        self.group.grid(row=0, column=1, padx=8)
        self.group.bind('<<ComboboxSelected>>', self.filter)
        box = ttk.Entry(top, textvariable=self.search)
        box.grid(row=0, column=2, sticky='ew')
        self.refresh = ttk.Button(top, text='刷新列表', command=self.reload)
        self.refresh.grid(row=0, column=3, padx=(8, 0))
        panel = ttk.Frame(win, padding=(16, 0))
        panel.grid(row=1, column=0, sticky='nsew')
        panel.columnconfigure(0, weight=1)
        panel.rowconfigure(0, weight=1)
        self.table = ttk.Treeview(panel, show='headings', selectmode='extended',
            columns=('title', 'id', 'artist', 'pack', 'slots'))
        for key, label, width in zip(self.table['columns'],
                ('曲名', '内部 ID', '曲师', '曲包', '可用难度 / 状态'), (205, 150, 160, 145, 185)):
            self.table.heading(key, text=label)
            self.table.column(key, width=width, minwidth=68)
        scroll = ttk.Scrollbar(panel, command=self.table.yview)
        self.table.configure(yscrollcommand=scroll.set)
        self.table.grid(row=0, column=0, sticky='nsew')
        scroll.grid(row=0, column=1, sticky='ns')
        self.table.bind('<<TreeviewSelect>>', self.update_count)
        self.table.bind('<Control-a>', self.select_all)
        foot = ttk.Frame(win, padding=16)
        foot.grid(row=2, column=0, sticky='ew')
        foot.columnconfigure(0, weight=1)
        select = ttk.Frame(foot)
        select.grid(row=0, column=0, sticky='ew')
        ttk.Button(select, text='全选当前列表', command=self.select_all).pack(side='left')
        ttk.Label(select, textvariable=self.count).pack(side='left', padx=12)
        for i in reversed(range(4)):
            ttk.Checkbutton(select, text=SLOTS[i], variable=self.slots[i]).pack(side='right', padx=6)
        ttk.Label(select, text='导出难度').pack(side='right', padx=6)
        line = ttk.Frame(foot)
        line.grid(row=1, column=0, sticky='ew', pady=(10, 4))
        ttk.Label(line, text='背景库').pack(side='left')
        ttk.Button(line, text='选择目录', command=self.choose_library).pack(side='right')
        ttk.Entry(line, textvariable=self.library).pack(side='left', padx=8, fill='x', expand=True)
        ttk.Label(foot, text='可按曲名、曲师或 ID 搜索，Ctrl / Shift 多选。背景未匹配时使用默认图，不导出视频与官方特殊演出。',
                  style='Muted.TLabel', wraplength=720).grid(row=2, column=0, sticky='w')
        self.bar = ttk.Progressbar(foot)
        self.bar.grid(row=3, column=0, sticky='ew', pady=10)
        actions = ttk.Frame(foot)
        actions.grid(row=4, column=0, sticky='ew')
        self.submit = ttk.Button(actions, text='选择目录并导出…', command=self.start, style='Accent.TButton')
        self.submit.pack(side='right')
        self.dismiss = ttk.Button(actions, text='关闭', command=self.close)
        self.dismiss.pack(side='right', padx=8)
        ttk.Label(actions, textvariable=self.status, wraplength=410).pack(side='left')
        self.search.trace_add('write', self.filter)
        self.reload()

    def reload(self, *_):
        if self.app.busy:
            return
        official = self.source.get() == '官方曲库'
        self.entries = []
        self.pack.set('全部曲包')
        self.search.set('')
        self.group['values'] = ('全部曲包',)
        self.status.set('正在读取游戏资源目录…' if official else '正在读取自制曲库…')
        self.selector.configure(state='disabled')
        self.refresh.configure(state='disabled')
        self.submit.configure(state='disabled')

        def work():
            try:
                if official:
                    return OfficialCatalog(self.service.game_root).songs()
                return custom_list(self.service)
            except Exception as exc:
                return [], [str(exc)]

        def done(result):
            self.entries, errors = result
            self.group['values'] = ['全部曲包', *sorted({s.pack for s in self.entries})]
            self.filter()
            self.reset()
            self.status.set(f'已读取 {len(self.entries)} 首，更新游戏后可刷新列表')
            if errors:
                self.status.set(f'有 {len(errors)} 项无法读取')
                messagebox.showwarning('曲库读取提示', '\n'.join(errors[:6]), parent=self.win)

        self.app.run_job('正在读取导出列表…', work, done)

    def filter(self, *_):
        self.table.delete(*self.table.get_children())
        query = self.search.get().strip().casefold()
        pack = self.pack.get()
        for i, song in enumerate(self.entries):
            if pack != '全部曲包' and song.pack != pack:
                continue
            if query not in ' '.join((song.title, song.artist, song.key)).casefold():
                continue
            levels = ' '.join(SLOTS[n] for n in song.charts)
            self.table.insert('', 'end', iid=str(i), values=(song.title, song.key, song.artist,
                              song.pack, '未安装或资源缺失' if song.unavailable else levels))
        self.update_count()

    def select_all(self, *_):
        self.table.selection_set(self.table.get_children())
        return 'break'

    def update_count(self, *_):
        self.count.set(f'已选 {len(self.table.selection())} / {len(self.table.get_children())} 首')

    def choose_library(self):
        selected = filedialog.askdirectory(parent=self.win, title='选择 Falsum 的 GameplayBackgrounds 文件夹')
        if selected:
            self.library.set(selected)

    def start(self):
        if self.app.busy:
            return
        songs = [self.entries[int(i)] for i in self.table.selection()]
        slots = [i for i, v in enumerate(self.slots) if v.get()]
        if not slots or not songs:
            messagebox.showinfo('选择导出内容', '请选择歌曲和至少一个难度。', parent=self.win)
            return
        selected = filedialog.askdirectory(parent=self.win, title='选择游戏目录以外的导出位置')
        if not selected:
            return
        directory = Path(selected)
        library = Path(self.library.get().strip()) if self.library.get().strip() else None
        self.stop.clear()
        self.running = True
        self.timer = self.win.after(100, self.poll)
        self.bar.configure(maximum=len(songs), value=0)
        self.dismiss.configure(text='完成本首后停止')
        for control in (self.submit, self.selector, self.refresh):
            control.configure(state='disabled')

        def work():
            try:
                return export_batch(self.service.game_root, songs, slots, directory, library,
                                    lambda *values: self.pending.put(values), self.stop)
            except Exception as exc:
                return exc

        def done(result):
            self.win.after_cancel(self.timer)
            self.drain()
            self.reset()
            if isinstance(result, Exception):
                self.status.set('导出未完成')
                self.app.error(result)
                return
            summary, report, details = result
            self.status.set(summary)
            self.app.status.set(summary)
            if not self.stop.is_set():
                self.bar['value'] = len(songs)
            if messagebox.askyesno('导出结果', f'{summary}\n{report}\n\n打开报告查看各档结果？', parent=self.win):
                import os
                os.startfile(report)

        self.app.run_job('正在导出 Falsum 工程…', work, done)

    def reset(self):
        self.running = False
        self.dismiss.configure(text='关闭', state='normal')
        self.selector.configure(state='readonly')
        self.refresh.configure(state='normal')
        self.submit.configure(state='normal' if self.entries else 'disabled')
        self.app.status.set('已读取导出列表')

    def drain(self):
        while not self.pending.empty():
            index, total, title = self.pending.get_nowait()
            self.status.set(f'{index} / {total}  {title[:28]}')
            self.bar['value'] = index - 1

    def poll(self):
        self.drain()
        self.timer = self.win.after(100, self.poll)

    def close(self):
        if self.running:
            self.stop.set()
            self.dismiss.configure(text='正在停止…', state='disabled')
        elif not self.app.busy:
            self.win.destroy()
