"""Native editing forms for existing custom-library objects."""
from pathlib import Path
from PIL import Image, ImageTk
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from existing_editor import fields, save
from score_migration import ScoreConflicts, member


class ExistingWindow:
    def __init__(self, app, snapshot):
        from native_gui import dialog, COLORS
        self.app = app; self.service = app.service; self.snapshot_data = snapshot; self.closed = False
        self.win = win = dialog(app.root, '编辑曲包' if snapshot['kind'] == 'pack' else '编辑歌曲', 1080, 760)
        win.minsize(900, 600); win.rowconfigure(1, weight=1)
        win.protocol('WM_DELETE_WINDOW', self.close)
        self.identity = tk.StringVar(value=snapshot['identity'])
        self.folder = tk.StringVar(value=snapshot['folder'].name)
        top = ttk.Frame(win, padding=12); top.grid(row=0, column=0, sticky='ew'); top.columnconfigure(1, weight=1)
        for row, (label, var) in enumerate([('内部 ID', self.identity), ('文件夹名', self.folder)]):
            ttk.Label(top, text=label).grid(row=row, column=0, sticky='w', padx=(0, 10), pady=3)
            ttk.Entry(top, textvariable=var).grid(row=row, column=1, sticky='ew', pady=3)
        self.pack_var=None
        if snapshot['kind']=='song':
            self.pack_map={p.info.label:p.info.folder for p in app.packs}
            label=next((label for label,path in self.pack_map.items() if path==snapshot['folder'].parent),'')
            self.pack_var=tk.StringVar(value=label)
            ttk.Label(top,text='所属曲包').grid(row=2,column=0,sticky='w',padx=(0,12),pady=3)
            ttk.Combobox(top,textvariable=self.pack_var,values=list(self.pack_map),state='readonly').grid(row=2,column=1,sticky='ew',pady=3)
        book = ttk.Notebook(win); book.grid(row=1, column=0, sticky='nsew', padx=16, pady=(0, 8))
        pages = {}; counters = {}; self.variables = {}
        page_labels = [('info', '曲包信息'), ('resources', '曲包图片')] if snapshot['kind'] == 'pack' else [
            ('info', '歌曲信息'), ('difficulties', '难度'), ('resources', '资源与预览'), ('background', '背景')]
        self.canvases = []
        self.wheels=[]
        for key, label in page_labels:
            wrapper = ttk.Frame(book); wrapper.columnconfigure(0, weight=1); wrapper.rowconfigure(0, weight=1)
            canvas = tk.Canvas(wrapper, background=COLORS['background'], highlightthickness=0)
            canvas.grid(row=0, column=0, sticky='nsew')
            scrollbar = ttk.Scrollbar(wrapper, orient='vertical', command=canvas.yview); scrollbar.grid(row=0, column=1, sticky='ns')
            canvas.configure(yscrollcommand=scrollbar.set)
            body = ttk.Frame(canvas, padding=12); body.columnconfigure(1, weight=1)
            item = canvas.create_window((0, 0), window=body, anchor='nw')
            body.bind('<Configure>', lambda event, c=canvas: c.configure(scrollregion=c.bbox('all')))
            canvas.bind('<Configure>', lambda event, c=canvas, i=item: c.itemconfigure(i, width=event.width))
            from local_wheel import LocalWheel
            self.wheels.append(LocalWheel(canvas,body))
            book.add(wrapper, text=label); pages[key] = body; counters[key] = 0; self.canvases.append(canvas)
        self.crops = {}
        self.crop_buttons = {}
        self.crop_traces = []
        descriptors=fields(snapshot)
        if snapshot['kind']=='song':
            table=pages['difficulties'];table.columnconfigure(1,weight=0);table.columnconfigure(2,weight=2);table.columnconfigure(7,weight=2)
            for column,label in enumerate(['启用','难度','谱面','','Rating','定数','角标','背景','']):
                ttk.Label(table,text=label).grid(row=0,column=column,sticky='w',padx=(0,8),pady=(0,14))
            section='sp' if any(f['path'][0]=='sp' for f in descriptors) else 'level_section_indicator'
            for slot,label in enumerate(('MIN','EVO','ULT','FBD')):
                row=slot+1;controls={}
                for key in ('chart','lv','constant',section,'background'):
                    field=next(f for f in descriptors if f['path']==(key,slot))
                    var=tk.StringVar(value=field['initial']);self.variables[field['path']]=(var,field);controls[key]=var
                included=tk.BooleanVar(value=bool(controls['chart'].get()))
                def toggle(v=controls['chart'],enabled=included,original=controls['chart'].get()):
                    v.set(original if enabled.get() else '')
                ttk.Checkbutton(table,variable=included,command=toggle).grid(row=row,column=0,sticky='w',pady=5)
                def chart_changed(*_, v=controls['chart'], enabled=included, constant=controls['constant'],
                                  original=controls['chart'].get(), initial=controls['constant'].get()):
                    enabled.set(bool(v.get()))
                    if v.get() == original:
                        constant.set(initial)
                    elif constant.get() == initial:
                        constant.set('')
                controls['chart'].trace_add('write', chart_changed)
                ttk.Label(table,text=label).grid(row=row,column=1,sticky='w',padx=(0,10))
                ttk.Entry(table,textvariable=controls['chart'],width=16).grid(row=row,column=2,sticky='ew',padx=(0,6))
                field=self.variables[('chart',slot)][1]
                ttk.Button(table,text='选择',style='Compact.TButton',command=lambda v=controls['chart'],f=field:self.browse(v,f)).grid(row=row,column=3,padx=(0,10))
                ttk.Entry(table,textvariable=controls['constant'],width=6).grid(row=row,column=5,padx=(0,8))
                ttk.Entry(table,textvariable=controls['lv'],width=6).grid(row=row,column=4,padx=(0,8))
                ttk.Entry(table,textvariable=controls[section],width=9).grid(row=row,column=6,padx=(0,10))
                ttk.Entry(table,textvariable=controls['background'],width=16).grid(row=row,column=7,sticky='ew',padx=(0,6))
                field=self.variables[('background',slot)][1]
                ttk.Button(table,text='选择',style='Compact.TButton',command=lambda v=controls['background'],f=field:self.browse(v,f)).grid(row=row,column=8)
            ttk.Label(table, text="定数可留空。请填写正数，最多一位小数，例如 12.5。").grid(row=5, column=0, columnspan=9, sticky="w", pady=(10, 0))
        self.extension = None
        if snapshot['kind'] == 'song':
            from extension_options import ExtensionOptions
            videos = [field['initial'] for field in descriptors if field['kind'] == 'anomaly']
            self.extension = ExtensionOptions(book, win, self.extension_charts,
                                              snapshot['raw'].get('difficulty_style'), videos)
            book.add(self.extension, text='扩展功能')
            book.bind('<<NotebookTabChanged>>', lambda _event:
                      self.extension.refresh_screens() if book.select() == str(self.extension) else None,
                      add='+')
        for field in descriptors:
            if snapshot['kind'] == 'song' and (field['page'] == 'difficulties' or field['kind'] == 'anomaly'):
                continue
            body = pages[field['page']]; row = counters[field['page']]; counters[field['page']] += 1
            variable = self.variables[field['path']][0] if field['path'] in self.variables else tk.StringVar(value=field['initial']); self.variables[field['path']] = (variable, field)
            ttk.Label(body, text=field['label'], wraplength=240).grid(row=row, column=0, sticky='w', padx=(0, 10), pady=4)
            ttk.Entry(body, textvariable=variable).grid(row=row, column=1, sticky='ew', pady=4)
            if field['kind'] in ('chart', 'audio', 'image', 'background', 'anomaly'):
                ttk.Button(body, text='选择', style='Compact.TButton', command=lambda v=variable, f=field:self.browse(v, f)).grid(row=row, column=2, padx=(8, 0))
                ttk.Button(body, text='清空', style='Compact.TButton', command=lambda v=variable:v.set('')).grid(row=row, column=3, padx=(6, 0))
                if field['kind'] in ('image', 'background'):
                    ttk.Button(body, text='预览', style='Compact.TButton', command=lambda v=variable,f=field:self.preview(v,f)).grid(row=row, column=4, padx=(6, 0))
                if field['path'][0] == 'visuals':
                    path = field['path']
                    button = ttk.Button(body, text='裁剪', style='Compact.TButton',
                                        command=lambda p=path: self.crop(p))
                    button.grid(row=row, column=5, padx=(6, 0))
                    self.crop_buttons[path] = button
                    trace = variable.trace_add('write', lambda *_args, p=path: self.drop_crop(p))
                    self.crop_traces.append((variable, trace))
                if field['kind'] == 'background':
                    ttk.Button(body, text='游戏背景', style='Compact.TButton', command=lambda v=variable:self.native_background(v)).grid(row=row, column=5, padx=(6, 0))
        if self.crop_traces:
            win.bind('<Destroy>', self.release_crops, add='+')
        actions = ttk.Frame(win, padding=(16, 0, 16, 16)); actions.grid(row=2, column=0, sticky='ew')
        ttk.Button(actions, text='取消', command=self.close).pack(side='left')
        self.save_button = ttk.Button(actions, text='保存', style='Accent.TButton', command=self.submit); self.save_button.pack(side='right')
        win.grab_set()

    def browse(self, variable, field):
        if self.app.busy: return
        kinds = {'audio':[('音频', '*.wav *.ogg *.mp3 *.flac *.m4a')],
                 'chart':[('谱面', '*.spc *.json')], 'image':[('图片', '*.png *.jpg *.jpeg *.webp')],
                 'background':[('背景', '*.png *.jpg *.jpeg *.webp *.mp4')],
                 'anomaly':[('异象片头', '*.mp4')]}
        chosen = filedialog.askopenfilename(parent=self.win, title='选择文件', filetypes=kinds[field['kind']] + [('全部文件','*.*')])
        if chosen and field['path'][0] == 'visuals' and field['path'][1] in (
                'backingImage', 'selected', 'selectedHover'):
            self.crop(field['path'], chosen)
        elif chosen:
            variable.set(chosen)

    def release_crops(self, event):
        if event.widget is self.win:
            for var, token in self.crop_traces:
                var.trace_remove('write', token)
            self.crop_traces.clear()
            self.crops.clear()

    def drop_crop(self, path):
        self.crops.pop(path, None)
        self.crop_buttons[path].configure(text='裁剪')

    def crop(self, path, chosen=None):
        if self.app.busy: return
        from pack_crop_dialog import PackCropDialog
        value = chosen or self.variables[path][0].get()
        if not value:
            value = filedialog.askopenfilename(parent=self.win, title='选择裁剪源图',
                filetypes=[('图片','*.png *.jpg *.jpeg *.webp'), ('全部文件','*.*')])
        if not value: return
        targets = {p: self.variables[p][1] for p in self.crop_buttons}
        try:
            PackCropDialog(self.win, Path(value), path, targets, self.crops, self.apply_crops)
        except (OSError, ValueError, Image.DecompressionBombError) as error:
            messagebox.showerror('无法读取图片', str(error), parent=self.win)

    def apply_crops(self, updates):
        for path, spec in updates.items():
            self.variables[path][0].set(str(spec.source))
            self.crops[path] = spec
            self.crop_buttons[path].configure(text='已裁剪')

    def preview(self, variable, field):
        from native_gui import dialog, preview
        win = dialog(self.win, '图片预览', 760, 520); win.rowconfigure(0, weight=1)
        label = ttk.Label(win, anchor='center'); label.grid(row=0, column=0, sticky='nsew', padx=15, pady=15)
        spec = self.crops.get(field['path'])
        if spec is None and variable.get() and field['path'][0] == 'visuals' and field['path'][1] in (
                'backingImage', 'selected', 'selectedHover'):
            # A saved PNG already includes the crop, mask and effects.
            from pack_crop import load_source, ratio
            try:
                source, _ = load_source(Path(variable.get()), thumbnail=True)
                with source:
                    shown = source.resize((708, round(708 / ratio(field['path'][1]))), Image.Resampling.LANCZOS)
                    win._preview = ImageTk.PhotoImage(shown, master=win)
                    label.configure(image=win._preview)
            except (OSError, ValueError, Image.DecompressionBombError) as error:
                win.destroy()
                messagebox.showerror('无法预览图片', str(error), parent=self.win)
            return
        if spec is None:
            preview(label, Path(variable.get()) if variable.get() else None, (710, 440), win, '_preview')
            return
        from pack_crop import load_source, render
        try:
            source, _ = load_source(spec.source, spec.fingerprint, thumbnail=True)
            result = render(source, field['path'][1], spec.frame, spec.shaped, 708, spec.dark, spec.blur)
            win._preview = ImageTk.PhotoImage(result, master=win)
            label.configure(image=win._preview)
        except (OSError, ValueError, Image.DecompressionBombError) as error:
            win.destroy()
            messagebox.showerror('无法预览图片', str(error), parent=self.win)

    def native_background(self, variable):
        if self.app.busy: return
        from native_gui import ImportWindow
        self.background_variable = variable
        ImportWindow.pick_native(self)

    def set_background(self, path, native=False):
        self.background_variable.set(str(path) if path else '')

    def extension_charts(self):
        return {slot: self.variables[('chart', slot)][0].get() for slot in range(4)
                if self.variables[('chart', slot)][0].get()}

    def submit(self):
        if self.app.busy: return
        changes = {path:var.get() for path,(var,field) in self.variables.items() if var.get() != field['initial']}
        # Explicitly include a re-entered value even if the previous chart had the same constant.
        for slot in range(4):
            if ('chart', slot) in changes:
                key = ('constant', slot)
                changes[key] = self.variables[key][0].get()
        changes.update(self.crops)
        target_pack=self.pack_map[self.pack_var.get()] if self.pack_var is not None else None
        try:
            extension = self.extension.snapshot(self.extension_charts()) if self.extension else None
        except ValueError as error:
            messagebox.showerror('检查扩展功能', str(error), parent=self.win)
            return
        arguments = (self.identity.get(), self.folder.get(), changes, target_pack, extension)
        if not messagebox.askyesno('保存修改', '保存到「' + self.folder.get() + '」？', parent=self.win): return
        self.perform(arguments, {})

    def perform(self, arguments, choices):
        self.save_button.configure(state='disabled')
        service = self.service
        def work():
            try:
                return {'result': save(service, self.snapshot_data, *arguments[:3], choices=choices,
                                       target_pack=arguments[3], extension=arguments[4])}
            except ScoreConflicts as error: return {'conflicts':error.conflicts}
        def done(value,count):
            from native_gui import warning_summary
            if 'conflicts' in value:
                self.resolve_conflicts(value['conflicts'], arguments, choices); return
            target, backup = value['result']; self.closed = True; self.win.destroy()
            self.app.refresh(target if self.snapshot_data['kind']=='pack' else target.parent,
                             target if self.snapshot_data['kind']=='song' else None)
            messagebox.showinfo('已保存', str(target)+warning_summary(count), parent=self.app.root)
        self.app.run_job('正在保存修改…', work, done, with_warning_count=True)
        def enable():
            if self.closed: return
            if not self.app.busy: self.save_button.configure(state='normal')
            else: self.win.after(150, enable)
        self.win.after(150, enable)

    def resolve_conflicts(self, conflicts, arguments, choices):
        from native_gui import dialog
        current = conflicts[0]
        win = dialog(self.win, '成绩冲突', 700, 340); body = ttk.Frame(win, padding=20); body.grid(sticky='nsew')
        original = current['source']; destination = current['target']
        difficulty = member(original, 'difficulty')
        title = member(destination, 'packId') + ' / ' + member(destination, 'songId') + ' / ' + difficulty
        ttk.Label(body, text=title, wraplength=640).grid(row=0, column=0, columnspan=3, sticky='w', pady=(0,20))
        for row, (label, entry) in enumerate([('原成绩', original), ('目标成绩', destination)], start=1):
            best = member(entry, 'best', {})
            ttk.Label(body, text=f'{label}：{member(best,"score",0)} 分，Combo {member(best,"maxCombo",0)}').grid(row=row, column=0, columnspan=3, sticky='w', pady=4)
        def choose(value):
            choices[current['token']] = value; win.destroy()
            remaining = conflicts[1:]
            if remaining: self.resolve_conflicts(remaining, arguments, choices)
            else: self.perform(arguments, choices)
        ttk.Button(body, text='保留目标成绩', command=lambda:choose('target')).grid(row=3,column=0,pady=20,padx=(0,8))
        ttk.Button(body, text='使用原成绩', command=lambda:choose('source')).grid(row=3,column=1,pady=20,padx=8)
        ttk.Button(body, text='取消保存', command=win.destroy).grid(row=3,column=2,pady=20,padx=8)
        win.grab_set()

    def close(self):
        if self.app.busy:
            messagebox.showinfo('任务进行中', '请等待任务完成。', parent=self.win); return
        self.closed = True; self.win.destroy()
