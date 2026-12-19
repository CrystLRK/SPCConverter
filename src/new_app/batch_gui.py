"""Native batch queue, background-only confirmation and pack destination."""
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from batch_import import BatchQueue, BatchStopped, locate, import_one
from pack_library import load_studio_sky_alpha
from package_sources import NativeItem, open_package


def multiple_folders(parent, done):
    from native_gui import dialog
    win = dialog(parent, '选择歌曲文件夹', 760, 540); win.rowconfigure(1, weight=1)
    bar = ttk.Frame(win, padding=12); bar.grid(row=0, column=0, sticky='ew'); bar.columnconfigure(0, weight=1)
    current = tk.StringVar(value=str(Path.home()))
    entry = ttk.Entry(bar, textvariable=current); entry.grid(row=0, column=0, sticky='ew')
    tree = ttk.Treeview(win, columns=('name',), show='headings', selectmode='extended')
    tree.heading('name', text='文件夹'); tree.grid(row=1, column=0, sticky='nsew', padx=12)
    paths = []
    def show(path):
        try:
            new = sorted((p for p in Path(path).iterdir() if p.is_dir()), key=lambda p:p.name.lower())
        except Exception as ex: messagebox.showerror('读取目录', str(ex), parent=win); return
        current.set(str(Path(path).resolve())); paths[:] = new
        tree.delete(*tree.get_children())
        for i, p in enumerate(paths): tree.insert('', 'end', str(i), values=(p.name,))
    def browse():
        value = filedialog.askdirectory(parent=win, initialdir=current.get(), title='选择浏览目录')
        if value: show(value)
    ttk.Button(bar, text='浏览', command=browse).grid(row=0, column=1, padx=6)
    ttk.Button(bar, text='上级', command=lambda:show(Path(current.get()).parent)).grid(row=0, column=2)
    entry.bind('<Return>', lambda e:show(current.get()))
    tree.bind('<Double-1>', lambda e:show(paths[int(tree.selection()[0])]) if tree.selection() else None)
    def accept():
        values = [paths[int(i)] for i in tree.selection()] or [Path(current.get())]
        win.destroy(); done(values)
    ttk.Button(win, text='添加所选文件夹', style='Accent.TButton', command=accept).grid(row=2, column=0, sticky='e', padx=12, pady=12)
    win.protocol('WM_DELETE_WINDOW', lambda:(win.destroy(), parent.grab_set()))
    show(Path.home()); win.grab_set()


class BackgroundWindow:
    def __init__(self, owner, item, candidates, done):
        from native_gui import dialog, preview
        self.app = owner.app; self.owner = owner; self.item = item; self.done = done
        self.win = dialog(owner.win, '选择背景：' + item.title, 860, 570)
        self.win.rowconfigure(0, weight=1); self.selected_background = item.background; self.native = False
        body = ttk.Frame(self.win, padding=14); body.grid(row=0, column=0, sticky='nsew')
        body.columnconfigure(1, weight=1); body.rowconfigure(0, weight=1)
        self.candidates = candidates
        self.listing = tk.Listbox(body, width=28, exportselection=False)
        self.listing.grid(row=0, column=0, sticky='nsew', padx=(0,12))
        self.picture = ttk.Label(body, text='游戏默认背景', anchor='center'); self.picture.grid(row=0, column=1, sticky='nsew')
        self.label = tk.StringVar(value=str(item.background) if item.background else '游戏默认背景')
        ttk.Label(body, textvariable=self.label, wraplength=760).grid(row=1, column=0, columnspan=2, sticky='w', pady=10)
        for path in candidates: self.listing.insert('end', path.name)
        def selected(e=None):
            if self.listing.curselection(): self.set_background(candidates[self.listing.curselection()[0]])
        self.listing.bind('<<ListboxSelect>>', selected)
        buttons = ttk.Frame(self.win, padding=12); buttons.grid(row=1, column=0, sticky='ew')
        def local():
            path = filedialog.askopenfilename(parent=self.win, title='选择背景图片', filetypes=[('图片','*.png *.jpg *.jpeg *.webp')])
            if path: self.set_background(Path(path))
        from native_gui import ImportWindow
        ttk.Button(buttons, text='选择图片', command=local).pack(side='left')
        ttk.Button(buttons, text='游戏静态底图', command=lambda:ImportWindow.pick_native(self)).pack(side='left', padx=8)
        ttk.Button(buttons, text='游戏默认', command=lambda:self.set_background(None)).pack(side='left')
        ttk.Button(buttons, text='确认并加入', style='Accent.TButton', command=self.accept).pack(side='right')
        ttk.Button(buttons, text='跳过此曲', command=self.cancel).pack(side='right', padx=8)
        self.win.protocol('WM_DELETE_WINDOW', self.cancel); self.win.grab_set()
        preview(self.picture, item.background, (480,360), self, '_photo')

    def set_background(self, path, native=False):
        from native_gui import preview
        self.selected_background = path; self.native = native
        self.label.set(str(path) if path else '游戏默认背景')
        preview(self.picture, path, (480,360), self, '_photo')

    def accept(self):
        if self.app.busy: return
        if self.selected_background:
            try:
                from PIL import Image
                with Image.open(self.selected_background) as image: image.verify()
            except Exception as ex: messagebox.showerror('背景图片', str(ex), parent=self.win); return
        self.item.background = self.selected_background; self.item.native = self.native; self.item.confirmed = True
        self.win.destroy(); self.owner.win.grab_set(); self.done(True)

    def cancel(self):
        if self.app.busy: return
        self.win.destroy(); self.owner.win.grab_set(); self.done(False)


class BatchWindow:
    def __init__(self, app, package_path=None, paths=None):
        from native_gui import dialog
        self.app = app; self.service = app.service; self.queue = BatchQueue(); self.packages = []
        self.package = None; self.incoming = []; self.loading = False; self.running = False
        self.closed = False; self.stop = False; self.todo = []; self.cursor = 0; self.target_pack = None; self.states = {}
        self.win = dialog(app.root, '批量导入', 1160, 720); self.win.minsize(980,580)
        self.win.batch_window = self
        self.win.rowconfigure(1, weight=1); self.win.protocol('WM_DELETE_WINDOW', self.close); self.win.close_source = self.close
        bar = ttk.Frame(self.win, padding=14); bar.grid(row=0, column=0, sticky='ew')
        self.add_buttons = []
        for text, fn in [('添加文件夹',self.folders),('添加 Falsum / IFS+ / if 压缩包',self.files),('导入曲包',self.pick_package)]:
            button = ttk.Button(bar, text=text, command=fn); button.pack(side='left', padx=(0,8)); self.add_buttons.append(button)
        self.tree = ttk.Treeview(self.win, columns=('title','artist','levels','id','background','source','state'), show='headings', selectmode='extended')
        for key, text, width in [('title','歌曲',160),('artist','作曲',100),('levels','难度',105),('id','内部 ID',130),('background','背景',100),('source','来源',180),('state','状态',100)]:
            self.tree.heading(key,text=text); self.tree.column(key,width=width,minwidth=70)
        self.tree.grid(row=1,column=0,sticky='nsew',padx=14)
        self.progress = tk.StringVar(value='添加歌曲后选择目标曲包')
        self.errors = []
        footer = ttk.Frame(self.win,padding=14); footer.grid(row=2,column=0,sticky='ew'); footer.columnconfigure(0,weight=1)
        ttk.Label(footer,textvariable=self.progress,wraplength=850).grid(row=0,column=0,columnspan=4,sticky='w',pady=(0,12))
        self.remove_btn=ttk.Button(footer,text='移除所选',command=self.remove);self.remove_btn.grid(row=1,column=0,sticky='w')
        self.clear_btn=ttk.Button(footer,text='清空',command=self.clear);self.clear_btn.grid(row=1,column=1,padx=8)
        self.stop_btn=ttk.Button(footer,text='暂停',command=self.request_stop);self.stop_btn.grid(row=1,column=2,padx=8)
        self.start_btn=ttk.Button(footer,text='导入',style='Accent.TButton',command=self.start);self.start_btn.grid(row=1,column=3)
        self.win.grab_set();self.controls()
        if package_path:self.win.after(0,lambda:self.load_package(package_path))
        elif paths:self.win.after(0,lambda:self.add(paths))

    def controls(self):
        busy=self.loading or self.running or self.app.busy
        for button in self.add_buttons+[self.remove_btn,self.clear_btn,self.start_btn]: button.configure(state='disabled' if busy else 'normal')
        self.stop_btn.configure(state='normal' if self.running else 'disabled')

    def files(self):
        paths=filedialog.askopenfilenames(parent=self.win,title='选择歌曲包',filetypes=[('歌曲包','*.falsum *.zip')])
        if paths:self.add([Path(p) for p in paths])

    def folders(self): multiple_folders(self.win,lambda values:(self.win.grab_set(),self.add(values)))

    def pick_package(self):
        path=filedialog.askopenfilename(parent=self.win,title='选择曲包压缩包',filetypes=[('曲包压缩包','*.zip')])
        if path:self.load_package(Path(path))

    def load_package(self,path):
        if self.loading or self.running or self.app.busy:return
        def shown(package):
            self.packages.append(package);self.package=package;self.add(package.paths)
        self.app.run_job('正在读取曲包…',lambda:open_package(path),shown)

    def add(self,paths):
        if self.loading or self.running or self.app.busy:return
        self.check_warnings = 0
        self.incoming.extend(paths);self.loading=True;self.controls();self.next_source()

    def next_source(self):
        if not self.incoming:
            from native_gui import warning_summary
            self.loading=False;self.controls()
            self.progress.set(f'{len(self.queue.items)} 首待导入'+warning_summary(self.check_warnings))
            return
        path=self.incoming.pop(0);self.progress.set('正在检查：'+str(path))
        def work():
            try:return self.queue.load(path),None
            except Exception as ex:return None,str(ex)
        def done(value,count):
            self.check_warnings += count
            loaded,error=value
            if error:
                messagebox.showwarning('已跳过歌曲',str(path)+'\n'+error,parent=self.win);self.win.after(0,self.next_source);return
            item,candidates=loaded
            def confirmed(accept):
                try:
                    if accept:self.queue.append(item);self.insert(item)
                    else:item.close()
                except Exception as ex:item.close();messagebox.showwarning('已跳过歌曲',str(ex),parent=self.win)
                self.win.after(0,self.next_source)
            if isinstance(item,NativeItem):
                if item.warnings:messagebox.showwarning('已跳过难度',item.title+'\n'+'\n'.join(item.warnings),parent=self.win)
                if item.media_warnings:
                    messagebox.showwarning('异象片头不可用', item.title+'\n'+'\n'.join(item.media_warnings), parent=self.win)
                confirmed(True)
            else:BackgroundWindow(self,item,candidates,confirmed)
        self.app.run_job('正在检查歌曲…',work,done,with_warning_count=True)

    def insert(self,item):
        self.states[id(item)]='待导入'
        labels=('MIN','EVO','ULT','FBD')
        self.tree.insert('','end',str(id(item)),values=(item.title,item.artist,' / '.join(labels[s] for s in item.slots),item.identity,
            '保留原配置' if isinstance(item,NativeItem) else item.background.name if item.background else '游戏默认',getattr(item,'display_path',str(item.path)),'待导入'))

    def state(self,item,text):
        self.states[id(item)]=text;self.tree.set(str(id(item)),'state',text)

    def remove(self):
        if self.loading or self.running:return
        selected=set(self.tree.selection())
        for item in list(self.queue.items):
            if str(id(item)) in selected:self.tree.delete(str(id(item)));self.queue.remove(item);self.states.pop(id(item),None)
        self.todo=[];self.target_pack=None

    def clear(self):
        if self.loading or self.running:return
        self.queue.close();self.tree.delete(*self.tree.get_children());self.states.clear();self.todo=[];self.target_pack=None;self.errors.clear()
        for package in self.packages:package.close()
        self.packages.clear();self.package=None

    def start(self):
        if self.loading or self.running or self.app.busy:return
        if self.todo and self.cursor<len(self.todo):self.resume();return
        if not self.queue.items:return
        self.choose_pack()

    def choose_pack(self):
        from native_gui import dialog
        win=dialog(self.win,'选择目标曲包',620,270);body=ttk.Frame(win,padding=18);body.grid(sticky='nsew');body.columnconfigure(0,weight=1)
        var=tk.StringVar();pack_map={}
        combo=ttk.Combobox(body,textvariable=var,state='readonly');combo.grid(row=0,column=0,columnspan=2,sticky='ew',pady=12)
        def refresh(preferred=None):
            packs,errors=self.service.scan();pack_map.clear();pack_map.update({p.info.label:p.info for p in packs});combo.configure(values=list(pack_map))
            key=next((label for label,p in pack_map.items() if p.folder==preferred),None)
            if key:var.set(key)
            elif pack_map and var.get() not in pack_map:var.set(next(iter(pack_map)))
        refresh(self.app.current_pack.info.folder if self.app.current_pack else None)
        def new():
            def created(pack):refresh(pack.folder);win.grab_set()
            self.app.create_pack(parent=win,done=created,package=self.package)
        def accept():
            pack=pack_map.get(var.get())
            if not pack:return
            self.target_pack=pack;win.destroy();self.win.grab_set()
            self.import_warnings = 0
            self.todo=[i for i in self.queue.items if self.states[id(i)]!='成功'];self.cursor=0;self.resume()
        ttk.Button(body,text='新建曲包',command=new).grid(row=1,column=0,sticky='w',pady=16)
        ttk.Button(body,text='导入到此曲包',style='Accent.TButton',command=accept).grid(row=1,column=1,sticky='e')
        win.protocol('WM_DELETE_WINDOW',lambda:(win.destroy(),self.win.grab_set()));win.grab_set()
        if self.package:new()

    def resume(self):
        if self.cursor == 0:
            self.studio_sky_alpha = load_studio_sky_alpha()
        self.running=True;self.stop=False;self.controls();self.win.after(0,self.next_item)

    def request_stop(self):self.stop=True;self.progress.set('当前歌曲完成后暂停')

    def next_item(self):
        if self.stop:
            self.running=False;self.controls();self.progress.set('已暂停，点击导入继续');return
        if self.cursor>=len(self.todo):
            self.running=False;self.todo=[];self.controls();self.app.refresh(self.target_pack.folder)
            counts={label:sum(v==label for v in self.states.values()) for label in ('成功','跳过','失败')}
            from native_gui import warning_summary
            self.progress.set('，'.join(f'{k} {v}' for k,v in counts.items())+warning_summary(self.import_warnings))
            messagebox.showinfo('导入完成',self.progress.get()+('\n\n'+'\n'.join(self.errors[:20]) if self.errors else ''),parent=self.win);return
        item=self.todo[self.cursor];self.progress.set(f'{self.cursor+1}/{len(self.todo)}：{item.title}')
        def work():
            try:return locate(self.service,self.target_pack,item),None,False
            except Exception as ex:return None,str(ex),isinstance(ex,BatchStopped)
        def checked(value):
            located,error,stopped=value
            if stopped:self.running=False;self.controls();messagebox.showerror('导入已暂停',error,parent=self.win);return
            if error:self.failed(item,error);return
            target,expected=located
            if expected is not None:
                decision=messagebox.askyesnocancel('歌曲 ID 已存在',item.title+'\n'+item.identity+'\n\n是：覆盖\n否：跳过\n取消：暂停',parent=self.win)
                if decision is None:self.stop=True;self.next_item();return
                if not decision:self.state(item,'跳过');self.advance();return
            def publish():
                try:return import_one(self.service,self.target_pack,item,target,expected,
                                      studio_sky_alpha=self.studio_sky_alpha),None,False
                except Exception as ex:
                    import errno
                    from disk_budget import DiskSpaceError
                    stopped=isinstance(ex,BatchStopped) or self.service.recovery_required
                    stopped=stopped or isinstance(ex,DiskSpaceError) or isinstance(ex,OSError) and ex.errno==errno.ENOSPC
                    try:
                        from batch_import import check_library
                        check_library(self.service,self.target_pack)
                    except Exception:stopped=True
                    return None,str(ex),stopped
            def published(result,count):
                self.import_warnings += count
                output,error,stopped=result
                if stopped:self.running=False;self.controls();messagebox.showerror('导入已暂停',error,parent=self.win);return
                if error:self.failed(item,error);return
                self.app.log('Batch import completed: '+str(output[0]));self.state(item,'成功');self.advance()
            self.app.run_job('正在导入：'+item.title,publish,published,with_warning_count=True)
        self.app.run_job('正在检查目标歌曲…',work,checked)

    def failed(self,item,error):
        self.state(item,'失败');self.app.log('Batch import failed: '+item.title+': '+error)
        self.errors.append(item.title+'：'+error)
        self.tree.set(str(id(item)),'state','失败：'+error);self.advance()

    def advance(self):self.cursor+=1;self.win.after(0,self.next_item)

    def close(self):
        if self.app.busy or self.loading or self.running:
            messagebox.showinfo('任务进行中','请先暂停并等待当前任务完成。',parent=self.win);return
        if self.closed:return
        self.closed=True;self.queue.close()
        for package in self.packages:package.close()
        self.win.destroy()
