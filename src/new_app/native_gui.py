from __future__ import annotations
import sys,os,json,queue,threading,uuid,traceback
from time import monotonic
from pathlib import Path
BASE=Path(getattr(sys,'_MEIPASS',Path(__file__).parent))
sys.path.insert(0,str(BASE/'backend'))
import tkinter as tk
from tkinter import ttk,filedialog,messagebox
from PIL import Image,ImageTk,ImageOps
from ascii_log import ascii_text
from pack_library import (discover_game_installs, load_preferred_game_root, save_preferred_game_root,
                          load_studio_sky_alpha, save_studio_sky_alpha)
from song_package import DIFFICULTY_SLOTS
from spc_converter import batch_convert, timing_warnings
from library_service import LibraryService,game_running
from import_service import load_source,backgrounds,native_backgrounds,import_project,read_import_edits

VERSION='2.1.0'
TITLE=f'SPCConverter NEW {VERSION}'
COLORS={'background':'#14171d','surface':'#1c2027','line':'#343b48','text':'#edf2fa','muted':'#aab8cb','accent':'#79b3ff','accent_soft':'#22324a','hover':'#293341','disabled':'#222833','disabled_text':'#8290a4','danger':'#ff97a3'}

def preview(label,path,size,owner,attribute):
    try:
        if path is None:raise ValueError('No image')
        with Image.open(path) as source:
            im=ImageOps.exif_transpose(source).convert('RGB');im.thumbnail(size)
        photo=ImageTk.PhotoImage(im);setattr(owner,attribute,photo);label.configure(image=photo,text='')
    except Exception:
        setattr(owner,attribute,None);label.configure(image='',text='暂无图片' if path is None else path.name)

def install_theme(root):
    c=COLORS
    root.configure(background=c['background'])
    style=ttk.Style(root);style.theme_use('clam')
    style.configure('.',font=('Microsoft YaHei UI',10),background=c['background'],foreground=c['text'],bordercolor=c['line'],lightcolor=c['line'],darkcolor=c['line'],troughcolor=c['background'],focuscolor=c['accent'])
    style.configure('TFrame',background=c['background'])
    style.configure('TLabel',background=c['background'],foreground=c['text'])
    style.configure('TButton',padding=(12,7),relief='flat',borderwidth=1,background=c['surface'],foreground=c['text'],bordercolor=c['line'])
    style.map('TButton',background=[('disabled',c['disabled']),('pressed',c['accent_soft']),('active',c['hover'])],foreground=[('disabled',c['disabled_text'])],bordercolor=[('focus',c['accent'])])
    style.configure('Accent.TButton',background=c['accent'],foreground='#101c2c',bordercolor=c['accent'])
    style.map('Accent.TButton',background=[('disabled',c['disabled']),('pressed','#5c9ae5'),('active','#9ec9ff')],foreground=[('disabled',c['disabled_text']),('!disabled','#101c2c')])
    style.configure('Danger.TButton',foreground=c['danger'])
    style.map('Danger.TButton',foreground=[('disabled',c['disabled_text']),('!disabled',c['danger'])])
    style.configure('Surface.TFrame',background=c['surface']);style.configure('Surface.TLabel',background=c['surface'],foreground=c['text'])
    style.configure('Muted.TLabel',foreground=c['muted'])
    style.configure('Title.TLabel',font=('Microsoft YaHei UI',16,'bold'))
    style.configure('Section.TLabel',font=('Microsoft YaHei UI',11,'bold'))
    for name in ('TEntry','TCombobox'):
        style.configure(name,fieldbackground=c['surface'],background=c['surface'],foreground=c['text'],insertcolor=c['text'],selectbackground=c['accent_soft'],selectforeground=c['text'],arrowcolor=c['text'],padding=5)
        style.map(name,fieldbackground=[('disabled',c['disabled']),('readonly',c['surface'])],foreground=[('disabled',c['disabled_text']),('readonly',c['text'])],background=[('disabled',c['disabled']),('active',c['hover'])],arrowcolor=[('disabled',c['disabled_text']),('!disabled',c['text'])],bordercolor=[('focus',c['accent']),('!focus',c['line'])])
    style.configure('Treeview',background=c['surface'],fieldbackground=c['surface'],foreground=c['text'],borderwidth=1,rowheight=34)
    style.configure('Treeview.Heading',font=('Microsoft YaHei UI',10,'bold'),background='#242b35',foreground=c['text'],padding=(7,8),relief='flat')
    style.map('Treeview',background=[('selected',c['accent_soft'])],foreground=[('selected',c['text'])])
    style.map('Treeview.Heading',background=[('active',c['hover'])])
    style.configure('TLabelframe',background=c['background'],bordercolor=c['line'])
    style.configure('TLabelframe.Label',background=c['background'],foreground=c['muted'])
    style.configure('TCheckbutton',background=c['background'],foreground=c['text'],indicatorbackground=c['surface'],indicatorforeground=c['accent'])
    style.map('TCheckbutton',background=[('active',c['background'])],foreground=[('disabled',c['disabled_text'])],indicatorbackground=[('selected',c['accent']),('!selected',c['surface'])])
    style.configure('TSeparator',background=c['line'])
    style.configure('TNotebook',background=c['background'],bordercolor=c['line'])
    style.configure('TNotebook.Tab',background=c['surface'],foreground=c['muted'],padding=(16,9))
    style.map('TNotebook.Tab',background=[('selected',c['accent_soft']),('active',c['hover'])],foreground=[('selected',c['text'])])
    style.configure('Compact.TButton',padding=(7,5))
    style.configure('TPanedwindow',background=c['line'])
    for name in ('Vertical.TScrollbar','Horizontal.TScrollbar'):
        style.configure(name,background=c['line'],troughcolor=c['background'],arrowcolor=c['muted'],bordercolor=c['background'],relief='flat')
        style.map(name,background=[('pressed',c['accent']),('active',c['muted'])])
    root.option_add('*Toplevel.background',c['background'])
    for pattern in ('*Listbox','*TCombobox*Listbox'):
        for option,value in {'background':c['surface'],'foreground':c['text'],'selectBackground':c['accent_soft'],'selectForeground':c['text'],'highlightBackground':c['line'],'highlightColor':c['accent'],'font':('Microsoft YaHei UI',10)}.items():root.option_add(pattern+'.'+option,value)
    for option,value in {'background':c['surface'],'foreground':c['text'],'activeBackground':c['accent_soft'],'activeForeground':c['text'],'disabledForeground':c['disabled_text'],'borderWidth':1,'relief':'solid','font':('Microsoft YaHei UI',10)}.items():root.option_add('*Menu.'+option,value)


def warning_summary(count):
    return f'，警告 {count} 条' if count else ''


def dialog(parent,title,width=650,height=450):
    win=tk.Toplevel(parent);win.configure(background=COLORS['background']);win.title(title);win.geometry(f'{width}x{height}');win.minsize(min(width,570),min(height,380));win.transient(parent)
    win.columnconfigure(0,weight=1);return win

class App:
    def __init__(self,root,game_root=None):
        self.root=root;self.service=None;self.packs=[];self.current_pack=None;self.current_song=None;self.busy=False;self.messages=queue.Queue();self.keep=[]
        self.game_active=False;self.launch_deadline=0.0
        root.title(TITLE);root.geometry('1280x800');root.minsize(1020,670);install_theme(root)
        root.columnconfigure(0,weight=1);root.rowconfigure(2,weight=1)
        header=ttk.Frame(root,padding=(20,15));header.grid(row=0,column=0,sticky='ew');header.columnconfigure(0,weight=1)
        ttk.Label(header,text='SPCConverter NEW',style='Title.TLabel').grid(row=0,column=0,sticky='w')
        ttk.Label(header,text=VERSION,style='Muted.TLabel').grid(row=1,column=0,sticky='w')
        self.import_btn=ttk.Button(header,text='导入歌曲 ▾',style='Accent.TButton',command=self.import_menu);self.import_btn.grid(row=0,column=1,rowspan=2,padx=(8,6))
        self.more_btn=ttk.Button(header,text='更多工具 ▾',command=self.tools_menu);self.more_btn.grid(row=0,column=2,rowspan=2)
        loc=ttk.Frame(root,padding=(20,0,20,12));loc.grid(row=1,column=0,sticky='ew');loc.columnconfigure(1,weight=1)
        ttk.Label(loc,text='当前游戏').grid(row=0,column=0,padx=(0,10));self.game_var=tk.StringVar(value='正在检测 Steam 游戏目录…')
        ttk.Entry(loc,textvariable=self.game_var,state='readonly').grid(row=0,column=1,sticky='ew')
        self.choose_btn=ttk.Button(loc,text='选择目录',command=self.choose_game);self.choose_btn.grid(row=0,column=2,padx=(8,0))
        self.refresh_btn=ttk.Button(loc,text='刷新曲库',command=self.refresh);self.refresh_btn.grid(row=0,column=3,padx=(8,0))
        self.launch_btn=ttk.Button(loc,text='启动游戏',command=self.launch_game,state='disabled')
        self.launch_btn.grid(row=0,column=4,padx=(8,0))
        panes=ttk.PanedWindow(root,orient='horizontal');panes.grid(row=2,column=0,sticky='nsew',padx=20)
        left=ttk.Frame(panes,padding=12);center=ttk.Frame(panes,padding=12);details=ttk.Frame(panes,style='Surface.TFrame')
        panes.add(left,weight=2);panes.add(center,weight=6);panes.add(details,weight=3)
        details.columnconfigure(0,weight=1);details.rowconfigure(0,weight=1)
        self.detail_canvas=tk.Canvas(details,background=COLORS['surface'],highlightthickness=0,width=280)
        self.detail_canvas.grid(row=0,column=0,sticky='nsew')
        detail_scroll=ttk.Scrollbar(details,orient='vertical',command=self.detail_canvas.yview);detail_scroll.grid(row=0,column=1,sticky='ns')
        self.detail_canvas.configure(yscrollcommand=detail_scroll.set)
        right=ttk.Frame(self.detail_canvas,padding=14,style='Surface.TFrame')
        detail_window=self.detail_canvas.create_window((0,0),window=right,anchor='nw')
        right.bind('<Configure>',lambda event:self.detail_canvas.configure(scrollregion=self.detail_canvas.bbox('all')))
        self.detail_canvas.bind('<Configure>',lambda event:self.detail_canvas.itemconfigure(detail_window,width=event.width))
        from local_wheel import LocalWheel
        self.detail_wheel=LocalWheel(self.detail_canvas,right)
        for frame in (left,center):frame.columnconfigure(0,weight=1);frame.rowconfigure(1,weight=1)
        ttk.Label(left,text='自制曲包',style='Section.TLabel').grid(row=0,column=0,sticky='w',pady=(0,12))
        self.pack_tree=ttk.Treeview(left,columns=('count',),show='tree headings',selectmode='browse');self.pack_tree.heading('#0',text='曲包');self.pack_tree.heading('count',text='歌曲');self.pack_tree.column('#0',width=155,minwidth=100);self.pack_tree.column('count',width=48,minwidth=40,stretch=False);self.pack_tree.grid(row=1,column=0,sticky='nsew')
        self.pack_tree.bind('<<TreeviewSelect>>',self.select_pack)
        left_actions=ttk.Frame(left);left_actions.grid(row=2,column=0,sticky='ew',pady=(10,0))
        self.new_btn=ttk.Button(left_actions,text='新建曲包',command=self.create_pack);self.new_btn.pack(fill='x')
        self.edit_pack_btn=ttk.Button(left_actions,text='编辑曲包',command=lambda:self.edit_existing('pack'));self.edit_pack_btn.pack(fill='x',pady=(6,0))
        self.del_pack_btn=ttk.Button(left_actions,text='删除曲包…',style='Danger.TButton',command=self.delete_pack);self.del_pack_btn.pack(fill='x',pady=(6,0))
        self.pack_title=tk.StringVar(value='选择曲包');ttk.Label(center,textvariable=self.pack_title,style='Section.TLabel').grid(row=0,column=0,sticky='w',pady=(0,12))
        songs=ttk.Frame(center);songs.grid(row=1,column=0,sticky='nsew');songs.columnconfigure(0,weight=1);songs.rowconfigure(0,weight=1)
        self.song_tree=ttk.Treeview(songs,columns=('title','artist','levels','indicators'),show='headings',selectmode='browse')
        for key,label,width in [('title','歌曲',180),('artist','作曲',120),('levels','难度',184),('indicators','角标',132)]:self.song_tree.heading(key,text=label);self.song_tree.column(key,width=width,minwidth=72 if key!='levels' else 110)
        self.song_tree.grid(row=0,column=0,sticky='nsew');scroll=ttk.Scrollbar(songs,orient='vertical',command=self.song_tree.yview);scroll.grid(row=0,column=1,sticky='ns');self.song_tree.configure(yscrollcommand=scroll.set)
        self.song_tree.bind('<<TreeviewSelect>>',self.select_song)
        right.columnconfigure(0,weight=1)
        self.jacket_label=ttk.Label(right,text='选择歌曲',style='Surface.TLabel',anchor='center');self.jacket_label.grid(row=0,column=0,sticky='ew',pady=(8,16))
        self.detail_title=tk.StringVar(value='歌曲详情');ttk.Label(right,textvariable=self.detail_title,style='Surface.TLabel',font=('Microsoft YaHei UI',13,'bold'),wraplength=245).grid(row=1,column=0,sticky='w')
        self.detail_artist=tk.StringVar();ttk.Label(right,textvariable=self.detail_artist,style='Surface.TLabel',wraplength=245).grid(row=2,column=0,sticky='w',pady=(5,12))
        self.detail_text=tk.StringVar(value='选择歌曲后显示配置、难度与背景。');ttk.Label(right,textvariable=self.detail_text,style='Surface.TLabel',wraplength=245,justify='left').grid(row=3,column=0,sticky='w')
        ttk.Separator(right).grid(row=4,column=0,sticky='ew',pady=16);ttk.Label(right,text='当前背景',style='Surface.TLabel').grid(row=5,column=0,sticky='w')
        self.bg_label=ttk.Label(right,text='未设置',style='Surface.TLabel',anchor='center',wraplength=235);self.bg_label.grid(row=6,column=0,sticky='ew',pady=(8,14))
        self.open_btn=ttk.Button(right,text='打开歌曲目录',command=self.open_song);self.open_btn.grid(row=7,column=0,sticky='ew',pady=3)
        self.edit_song_btn=ttk.Button(right,text='编辑歌曲',command=lambda:self.edit_existing('song'));self.edit_song_btn.grid(row=8,column=0,sticky='ew',pady=3)
        self.del_song_btn=ttk.Button(right,text='删除歌曲…',style='Danger.TButton',command=self.delete_song);self.del_song_btn.grid(row=9,column=0,sticky='ew',pady=3)
        self.restore_btn=ttk.Button(right,text='删除记录与恢复',command=self.restore_dialog);self.restore_btn.grid(row=10,column=0,sticky='ew',pady=(15,3))
        self.status=tk.StringVar(value='就绪');footer=ttk.Frame(root,padding=(20,12));footer.grid(row=3,column=0,sticky='ew');footer.columnconfigure(0,weight=1)
        ttk.Label(footer,textvariable=self.status,wraplength=1000).grid(row=0,column=0,sticky='w');self.game_state=tk.StringVar();ttk.Label(footer,textvariable=self.game_state,style='Muted.TLabel').grid(row=1,column=0,sticky='w',pady=(4,0))
        root.protocol('WM_DELETE_WINDOW',self.close);root.after(80,self.poll);root.after(500,self.update_guard)
        root.after(100,lambda:self.detect(game_root))

    def log(self,message):
        try:
            directory=Path(os.environ.get('LOCALAPPDATA',Path.home()))/'SPCConverter NEW Demo';directory.mkdir(parents=True,exist_ok=True)
            with (directory/'demo.log').open('a',encoding='ascii') as f:f.write(ascii_text(message)+'\n')
        except OSError:
            pass  # The log is optional, even after a successful import.

    def error(self,error):
        self.log('Operation failed: '+str(error));self.status.set(str(error));messagebox.showerror('操作未完成',str(error),parent=self.root)

    def run_job(self,label,work,done,*,with_warning_count=False):
        if self.busy:return
        self.busy=True;self.status.set(label);self.update_controls()
        def worker():
            warnings = {}
            token = timing_warnings.set(warnings)
            try:
                value, error = work(), None
            except Exception as ex:
                value, error = None, ex
                self.log(traceback.format_exc())
            finally:
                timing_warnings.reset(token)
            self.messages.put(('done', value, error, done, warnings, with_warning_count))
        threading.Thread(target=worker,daemon=True).start()

    def poll(self):
        try:
            while True:
                item=self.messages.get_nowait()
                if item[0]=='ask-audio':
                    _,label,candidates,event,result=item
                    try:
                        win=dialog(self.root,'选择 '+label,720,420);win.rowconfigure(0,weight=1)
                        listing=tk.Listbox(win,selectmode='browse',font=('Microsoft YaHei UI',10));listing.grid(row=0,column=0,sticky='nsew',padx=15,pady=15)
                        for p in candidates:listing.insert('end',str(p))
                        def choose():
                            selected=listing.curselection()
                            if selected:result.append(candidates[selected[0]]);win.destroy()
                        ttk.Button(win,text='使用所选音频',command=choose).grid(row=1,column=0,pady=12);win.grab_set();self.root.wait_window(win)
                    finally:event.set()
                else:
                    _,value,error,done,warnings,with_count=item
                    self.busy=False;self.update_controls()
                    count = len(warnings)
                    if count:
                        try:
                            self.log('\n'.join(f'[WARN] {path}: {message}' for path, message in warnings))
                        except OSError:
                            pass  # Diagnostics cannot invalidate a completed export.
                    if error:self.error(error)
                    else:
                        try:
                            if with_count:
                                done(value, count)
                            else:
                                done(value)
                                if count and not self.busy:
                                    self.status.set(f'操作完成，警告 {count} 条')
                        except Exception as ex:self.error(ex)
        except queue.Empty:pass
        self.root.after(80,self.poll)

    def audio_chooser(self,configured,label,candidates):
        event=threading.Event();result=[];self.messages.put(('ask-audio',label,candidates,event,result));event.wait();return result[0] if result else None

    def detect(self,explicit=None):
        if explicit:self.set_game(Path(explicit));return
        installs=discover_game_installs();preferred=load_preferred_game_root()
        chosen=next((p.install_dir for p in installs if p.install_dir==preferred),installs[0].install_dir if installs else None)
        if chosen:self.set_game(chosen)
        else:self.game_var.set('未检测到游戏，请手动选择正式版游戏目录。');self.update_controls()

    def choose_game(self):
        if self.busy:return
        path=filedialog.askdirectory(title='选择包含 infalsus.exe 的游戏目录',parent=self.root)
        if path:self.set_game(Path(path))

    def set_game(self,path):
        try:
            self.service=LibraryService(path);self.service.recovery_required=True;self.game_var.set(str(self.service.game_root))
            from edit_transaction import pending
            service=self.service
            def checked(items):
                service.recovery_required=bool(items)
                if items:self.recover_edits()
                else:self.refresh()
            self.run_job('正在检查曲库…',lambda:pending(service),checked)
        except Exception as ex:self.error(ex)

    def refresh(self,preferred=None,preferred_song=None):
        if self.busy or self.service is None:return
        previous=preferred or (self.current_pack.info.folder if self.current_pack else None);service=self.service
        self.preferred_song=preferred_song or (self.current_song.folder if self.current_song else None)
        def done(value):
            self.packs,errors=value;self.pack_tree.delete(*self.pack_tree.get_children());pick=None
            for i,pack in enumerate(self.packs):
                iid='p'+str(i);self.pack_tree.insert('','end',iid,text=pack.info.title,values=(len(pack.songs),))
                if pack.info.folder==previous:pick=iid
            self.status.set(f'{len(self.packs)} 个曲包，{sum(len(p.songs) for p in self.packs)} 首歌曲'+(f'，{len(errors)} 项待检查' if errors else ''))
            for error in errors:self.log('Library item unavailable: '+error)
            ids=self.pack_tree.get_children()
            if ids:self.pack_tree.selection_set(pick or ids[0])
            else:self.current_pack=None;self.song_tree.delete(*self.song_tree.get_children());self.current_song=None;self.pack_title.set('暂无自制曲包，可新建曲包后导入');self.show_details()
            self.update_controls()
        self.run_job('正在读取自制曲库…',service.scan,done)

    def select_pack(self,event=None):
        selected=self.pack_tree.selection()
        if not selected:return
        index=int(selected[0][1:])
        if index>=len(self.packs):return
        self.current_pack=self.packs[index];self.current_song=None;self.pack_title.set(self.current_pack.info.title+'（'+str(len(self.current_pack.songs))+' 首）')
        self.song_tree.delete(*self.song_tree.get_children())
        for i,s in enumerate(self.current_pack.songs):self.song_tree.insert('','end','s'+str(i),values=(s.title,s.artist,s.levels or ('配置异常' if s.error else '—'),s.indicators or '—'))
        ids=self.song_tree.get_children()
        if ids:
            preferred=getattr(self,'preferred_song',None)
            selected=next(('s'+str(i) for i,s in enumerate(self.current_pack.songs) if s.folder==preferred),ids[0])
            self.song_tree.selection_set(selected)
        else:self.show_details()
        self.update_controls()

    def select_song(self,event=None):
        selected=self.song_tree.selection()
        if not selected or not self.current_pack:return
        index=int(selected[0][1:])
        if index<len(self.current_pack.songs):self.current_song=self.current_pack.songs[index];self.show_details();self.update_controls()

    def show_details(self):
        song=self.current_song
        self.detail_title.set(song.title if song else '歌曲详情');self.detail_artist.set(song.artist if song else '')
        self.detail_text.set(f'内部 ID：{song.identity}\n\n{song.levels}\n\n目录：{song.folder.name}'+('\n\n配置异常：'+song.error if song.error else '') if song else '选择歌曲后显示配置、难度与背景。')
        preview(self.jacket_label,song.jacket if song else None,(225,225),self,'_jacket');preview(self.bg_label,song.background if song else None,(245,125),self,'_bg')

    def update_controls(self):
        allowed=self.service is not None and not self.busy and not self.service.recovery_required
        label = '游戏运行中' if self.game_active else ('启动中…' if self.launch_deadline else '启动游戏')
        can_launch = allowed and not self.game_active and not self.launch_deadline
        self.launch_btn.configure(text=label, state='normal' if can_launch else 'disabled')
        for control in [self.new_btn,self.del_pack_btn,self.del_song_btn,self.restore_btn,self.edit_pack_btn,self.edit_song_btn]:control.configure(state='normal' if allowed else 'disabled')
        if self.current_pack is None:self.edit_pack_btn.configure(state='disabled')
        if self.current_song is None:self.edit_song_btn.configure(state='disabled')
        if self.current_pack is None:self.del_pack_btn.configure(state='disabled')
        if self.current_song is None:self.del_song_btn.configure(state='disabled')
        self.open_btn.configure(state='normal' if self.current_song else 'disabled')
        for control in [self.choose_btn,self.refresh_btn,self.import_btn,self.more_btn]:control.configure(state='disabled' if self.busy else 'normal')

    def launch_game(self):
        if (self.service is None or self.busy or self.service.recovery_required
                or self.game_active or self.launch_deadline):
            return

        def launched(requested):
            if requested:
                self.launch_deadline = monotonic() + 30
            self.status.set('已发送启动请求' if requested else '游戏已在运行')
            self.refresh_game_state()

        self.run_job('正在启动游戏…', self.service.launch_game, launched)

    def refresh_game_state(self):
        self.game_active = game_running()
        if self.game_active:
            self.launch_deadline = 0.0
            message = '游戏运行中，可正常管理曲库。修改完成后请在游戏设置中点击「重载自制谱」。'
        elif self.launch_deadline and monotonic() < self.launch_deadline:
            message = '正在等待游戏启动…'
        else:
            if self.launch_deadline:
                self.launch_deadline = 0.0
                if not self.busy:
                    self.status.set('尚未检测到游戏进程，请检查启动状态或重试。')
            message = '可导入和管理曲库'
        self.game_state.set(message)
        self.update_controls()

    def update_guard(self):
        self.refresh_game_state()
        self.root.after(1800,self.update_guard)

    def create_pack(self,parent=None,done=None,package=None):
        if not self.service:return
        win=dialog(parent or self.root,'新建曲包',540,310);body=ttk.Frame(win,padding=20);body.grid(sticky='nsew');body.columnconfigure(1,weight=1)
        name=tk.StringVar();folder=tk.StringVar();identity=tk.StringVar(value='custom-'+uuid.uuid4().hex[:10])
        for i,(label,var) in enumerate([('曲包名称',name),('文件夹名称',folder),('曲包内部 ID',identity)]):ttk.Label(body,text=label).grid(row=i,column=0,sticky='w',pady=7,padx=(0,10));ttk.Entry(body,textvariable=var).grid(row=i,column=1,sticky='ew',pady=7)
        name.trace_add('write',lambda *_:folder.set(name.get()))
        if package:
            from library_service import text
            name.set(text(package.config.get('name'),text(package.config.get('title'),package.title_hint)))
            folder.set(name.get())
            if package.config.get('id'):identity.set(package.config['id'])
        def create():
            values=(name.get(),folder.get(),identity.get());win.destroy();service=self.service
            def work():
                if package:
                    from package_sources import create_imported_pack
                    return create_imported_pack(service,*values,package)
                return service.create_pack(*values)
            self.run_job('正在创建曲包…',work,done or (lambda p:self.refresh(p.folder)))
        win.protocol('WM_DELETE_WINDOW',lambda:(win.destroy(),parent.grab_set() if parent else None))
        ttk.Button(body,text='创建曲包',style='Accent.TButton',command=create).grid(row=3,column=1,sticky='e',pady=(15,0));win.grab_set()

    def edit_existing(self,kind):
        if self.busy or not self.service:return
        selected=self.current_pack.info.folder if kind=='pack' and self.current_pack else self.current_song.folder if kind=='song' and self.current_song else None
        if selected is None:return
        from existing_editor import snapshot
        from existing_gui import ExistingWindow
        service=self.service
        self.run_job('正在读取编辑信息…',lambda:snapshot(service,selected,kind),lambda value:ExistingWindow(self,value))

    def recover_edits(self):
        if self.busy or not self.service:return
        from edit_transaction import recover
        service=self.service
        if not messagebox.askyesno('恢复未完成编辑','恢复上次保存前的内容？',parent=self.root):self.refresh();return
        self.run_job('正在恢复编辑…',lambda:recover(service),lambda value:self.refresh())

    def edit_history(self):
        if self.busy or not self.service:return
        from edit_transaction import history,restore
        service=self.service
        def shown(items):
            items=[(p,r) for p,r in items if r['state']=='committed']
            win=dialog(self.root,'编辑记录与恢复',900,460);win.rowconfigure(0,weight=1)
            tree=ttk.Treeview(win,columns=('time','source','target','status'),show='headings',selectmode='browse');tree.grid(row=0,column=0,sticky='nsew',padx=15,pady=15)
            for key,label in [('time','时间'),('source','原位置'),('target','保存位置'),('status','恢复状态')]:tree.heading(key,text=label);tree.column(key,width=200)
            for index,(entry,record) in enumerate(items):tree.insert('','end',str(index),values=(record['created'][:19],record['source'],record['target'],record.get('restore_status','')))
            def apply():
                if not tree.selection():return
                entry,record=items[int(tree.selection()[0])]
                if not messagebox.askyesno('恢复此次编辑','恢复「'+Path(record['source']).name+'」保存前的内容？',parent=win):return
                win.destroy()
                self.run_job('正在恢复编辑…',lambda:restore(service,entry),lambda path:self.refresh(path if record['kind']=='pack' else path.parent,path if record['kind']=='song' else None))
            ttk.Button(win,text='恢复此次编辑',style='Accent.TButton',command=apply).grid(row=1,column=0,sticky='e',padx=15,pady=(0,15));win.grab_set()
        self.run_job('正在读取编辑记录…',lambda:history(service),shown)

    def delete_pack(self):
        pack=self.current_pack;service=self.service
        if not pack or not service:return
        if messagebox.askyesno('删除曲包',f'将「{pack.info.title}」及其中 {len(pack.songs)} 首歌曲移至备份？',parent=self.root):
            self.run_job('正在备份并移出曲包…',lambda:service.remove(pack.info.folder,'pack'),self.after_remove)

    def delete_song(self):
        song=self.current_song;service=self.service
        if not song or not service:return
        if messagebox.askyesno('删除歌曲',f'将「{song.title}」移至备份？',parent=self.root):
            self.run_job('正在备份并移出歌曲…',lambda:service.remove(song.folder,'song',song.config_digest),self.after_remove)

    def after_remove(self,path):
        self.log('Removal backup retained: '+str(path));self.refresh();messagebox.showinfo('已移至备份',str(path),parent=self.root)

    def restore_dialog(self):
        if not self.service or self.busy:return
        service=self.service
        try:history=service.history()
        except Exception as ex:self.error(ex);return
        win=dialog(self.root,'删除记录与恢复',820,430);win.rowconfigure(0,weight=1)
        tree=ttk.Treeview(win,columns=('time','kind','source'),show='headings',selectmode='browse');tree.grid(row=0,column=0,sticky='nsew',padx=15,pady=15)
        for c,t,w in [('time','删除时间',180),('kind','类型',70),('source','原目录',480)]:tree.heading(c,text=t);tree.column(c,width=w)
        for i,(p,r) in enumerate(history):tree.insert('','end',str(i),values=(r['created'][:19].replace('T',' '),'曲包' if r['kind']=='pack' else '歌曲',r['source']))
        def restore():
            selected=tree.selection()
            if not selected:return
            entry=history[int(selected[0])][0];win.destroy();self.run_job('正在恢复…',lambda:service.restore(entry),lambda p:self.refresh())
        ttk.Button(win,text='恢复到原位置',style='Accent.TButton',command=restore).grid(row=1,column=0,sticky='e',padx=15,pady=(0,15));win.grab_set()

    def open_song(self):
        if self.current_song:os.startfile(self.current_song.folder)

    def import_menu(self):
        menu=tk.Menu(self.root,tearoff=False);menu.add_command(label='选择 ZIP / Falsum / 工程文件…',command=self.pick_file);menu.add_command(label='选择歌曲文件夹…',command=self.pick_folder);menu.add_separator();menu.add_command(label='批量导入',command=self.open_batch);menu.add_command(label='导入曲包…',command=lambda:self.open_batch(True));menu.tk_popup(self.import_btn.winfo_rootx(),self.import_btn.winfo_rooty()+self.import_btn.winfo_height())

    def open_batch(self,package=False):
        if self.busy:return
        if not self.service:self.choose_game();return
        path=None
        if package:
            path=filedialog.askopenfilename(parent=self.root,title='选择曲包压缩包',filetypes=[('曲包压缩包','*.zip')])
            if not path:return
        from batch_gui import BatchWindow
        BatchWindow(self,package_path=Path(path) if path else None)

    def pick_file(self):
        if not self.service:self.choose_game();return
        path=filedialog.askopenfilename(parent=self.root,title='导入 IFS+ / Falsum',filetypes=[('工程或歌曲包','*.zip *.falsum *.json'),('全部文件','*.*')])
        if path:self.load_path(Path(path))

    def pick_folder(self):
        if not self.service:self.choose_game();return
        path=filedialog.askdirectory(parent=self.root,title='选择 IFS+ 工程文件夹或 Falsum 所在文件夹')
        if path:self.load_path(Path(path))

    def load_path(self,path):
        try:
            from package_sources import is_native
            if is_native(path):
                from batch_gui import BatchWindow
                BatchWindow(self,paths=[path]);return
        except Exception as ex:self.error(ex);return
        if not self.packs:messagebox.showinfo('需要目标曲包','请先新建一个自制曲包。',parent=self.root);return
        def work():
            src=load_source(path,self.audio_chooser)
            try:return src,backgrounds(src)
            except Exception:src.close();raise
        self.run_job('正在读取工程与背景候选…',work,lambda value:ImportWindow(self,*value))

    def tools_menu(self):
        menu=tk.Menu(self.root,tearoff=False);menu.add_command(label='SPC 格式互转…',command=lambda:ConverterWindow(self));menu.add_command(label='独立导出源工程…',command=self.pick_file)
        menu.add_command(label='导出 Falsum 工程…',command=self.export_falsum)
        menu.add_command(label='设置…',command=self.converter_settings)
        menu.add_separator();menu.add_command(label='编辑记录与恢复',command=self.edit_history);menu.add_command(label='恢复未完成编辑',command=self.recover_edits);menu.add_command(label='删除记录与恢复…',command=self.restore_dialog);menu.tk_popup(self.more_btn.winfo_rootx(),self.more_btn.winfo_rooty()+self.more_btn.winfo_height())

    def export_falsum(self):
        if self.busy:return
        if not self.service:self.choose_game();return
        from falsum_gui import ExportWindow
        ExportWindow(self,dialog)

    def converter_settings(self):
        window = dialog(self.root, '设置', 520, 168)
        enabled = tk.BooleanVar(master=window, value=load_studio_sky_alpha())
        panel = ttk.Frame(window, padding=18)
        panel.pack(fill='both', expand=True)
        ttk.Checkbutton(panel, text='Studio+ 天空区透明度转换', variable=enabled).pack(anchor='w')
        ttk.Label(panel, text='导入 Studio+ 工程到游戏时转换 SkyArea 的显式透明度。').pack(anchor='w', pady=(8, 16))

        def save():
            try:
                save_studio_sky_alpha(enabled.get())
            except OSError as error:
                messagebox.showerror('设置保存失败', str(error), parent=window)
                return
            window.destroy()

        ttk.Button(panel, text='保存', command=save).pack(side='right')
        ttk.Button(panel, text='取消', command=window.destroy).pack(side='right', padx=(0, 8))

    def close(self):
        if self.busy:messagebox.showinfo('任务进行中','请等待任务完成。',parent=self.root);return
        for child in self.root.winfo_children():
            if isinstance(child,tk.Toplevel):
                batch=getattr(child,'batch_window',None)
                if batch is not None and (batch.loading or batch.running):
                    messagebox.showinfo('任务进行中','请先暂停并等待当前任务完成。',parent=self.root);return
        for child in self.root.winfo_children():
            if isinstance(child,tk.Toplevel):
                callback=getattr(child,'close_source',None)
                if callback:callback()
        self.root.destroy()

class ImportWindow:
    def __init__(self,app,source,candidates):
        self.app=app;self.source=source;self.candidates=candidates;self.selected_background=None;self.native=False;self.confirmed=False;self.closed=False
        self.win=win=dialog(app.root,'导入歌曲',1080,740);win.minsize(960,620);win.rowconfigure(1,weight=1);win.close_source=self.close;win.protocol('WM_DELETE_WINDOW',self.close)
        p=source.project;self.title=tk.StringVar(value=p.title);self.artist=tk.StringVar(value=p.artist);self.identity=tk.StringVar(value=p.automatic_id.value if p.automatic_id else p.source_code_hint or p.title)
        self.pack_var=tk.StringVar();self.pack_by_label={x.info.label:x.info for x in app.packs};self.pack_var.set(app.current_pack.info.label if app.current_pack else next(iter(self.pack_by_label)))
        self.bg_text=tk.StringVar(value='请选择背景');self.override=tk.BooleanVar(value=False)
        header=ttk.Frame(win,padding=14);header.grid(row=0,column=0,sticky='ew');header.columnconfigure(1,weight=1)
        ttk.Label(header,text='目标曲包').grid(row=0,column=0,sticky='w',padx=(0,12));ttk.Combobox(header,textvariable=self.pack_var,values=list(self.pack_by_label),state='readonly').grid(row=0,column=1,sticky='ew')
        self.notebook=book=ttk.Notebook(win);book.grid(row=1,column=0,sticky='nsew',padx=14,pady=(0,8))
        pages={}
        for key,label in [('info','歌曲信息'),('difficulties','难度'),('resources','资源与预览'),('background','背景')]:
            page=ttk.Frame(book,padding=12);book.add(page,text=label);pages[key]=page
        chart_author,jacket_author=p.author_defaults()
        values={'chart_designer':chart_author,'jacket_designer':jacket_author,'copyright':'','audio':str(p.audio),'jacket_large':str(p.jacket or ''),'jacket_small':str(p.jacket or ''),'preview_audio':'','preview_start':str(p.preview_start_seconds),'preview_end':str(p.preview_end_seconds) if p.preview_end_seconds>p.preview_start_seconds else ''}
        self.fields={key:tk.StringVar(value=value) for key,value in values.items()}
        info=pages['info'];info.columnconfigure(1,weight=1)
        for row,(label,var) in enumerate([('歌曲名称',self.title),('作曲',self.artist),('内部代号',self.identity),('谱师',self.fields['chart_designer']),('曲绘作者',self.fields['jacket_designer']),('版权（可选）',self.fields['copyright'])]):
            ttk.Label(info,text=label).grid(row=row,column=0,sticky='w',padx=(0,10),pady=5);ttk.Entry(info,textvariable=var).grid(row=row,column=1,sticky='ew',pady=5)
        resources=pages['resources'];resources.columnconfigure(1,weight=1)
        for row,(key,label,kind) in enumerate([('audio','歌曲音频','audio'),('jacket_large','封面大图','image'),('jacket_small','封面小图','image'),('preview_audio','预览音频','audio')]):
            ttk.Label(resources,text=label).grid(row=row,column=0,sticky='w',padx=(0,10),pady=5);ttk.Entry(resources,textvariable=self.fields[key]).grid(row=row,column=1,sticky='ew',pady=5);ttk.Button(resources,text='选择',style='Compact.TButton',command=lambda k=key,t=kind:self.browse_path(self.fields[k],t)).grid(row=row,column=2,padx=(8,0))
        for row,(key,label) in enumerate([('preview_start','预览开始（秒）'),('preview_end','预览结束（秒）')],start=4):
            ttk.Label(resources,text=label).grid(row=row,column=0,sticky='w',pady=5);ttk.Entry(resources,textvariable=self.fields[key],width=16).grid(row=row,column=1,sticky='w',pady=5)
        diffs=pages['difficulties'];diffs.columnconfigure(2,weight=2);diffs.columnconfigure(7,weight=2);self.slots={};self.diff_fields={}
        for column,label in enumerate(['导入','难度','谱面','','Rating','定数','角标','背景','']):ttk.Label(diffs,text=label).grid(row=0,column=column,sticky='w',padx=(0,8),pady=(0,14))
        originals={d.index:d for d in p.difficulties}
        for slot,label in DIFFICULTY_SLOTS:
            slot=int(slot);d=originals.get(slot);included=tk.BooleanVar(value=d is not None and not d.is_empty);self.slots[slot]=included
            row_values={'constant':'','chart':str(d.chart or '') if d else '', 'rating':str(d.rating) if d else '0','indicator':d.level_section_indicator if d else '?','background':str(d.background or '') if d else ''}
            fields={key:tk.StringVar(value=value) for key,value in row_values.items()};self.diff_fields[slot]=fields;row=slot+1
            ttk.Checkbutton(diffs,variable=included).grid(row=row,column=0,sticky='w',pady=5);ttk.Label(diffs,text=label).grid(row=row,column=1,sticky='w',padx=(0,10))
            ttk.Entry(diffs,textvariable=fields['chart'],width=20).grid(row=row,column=2,sticky='ew',padx=(0,6));ttk.Button(diffs,text='选择',style='Compact.TButton',command=lambda v=fields['chart'],i=included:self.browse_path(v,'chart',i)).grid(row=row,column=3,padx=(0,10))
            ttk.Entry(diffs,textvariable=fields['constant'],width=6).grid(row=row,column=5,padx=(0,8))
            ttk.Entry(diffs,textvariable=fields['rating'],width=6).grid(row=row,column=4,padx=(0,8));ttk.Entry(diffs,textvariable=fields['indicator'],width=9).grid(row=row,column=6,padx=(0,10))
            ttk.Entry(diffs,textvariable=fields['background'],width=15).grid(row=row,column=7,sticky='ew',padx=(0,6));ttk.Button(diffs,text='选择',style='Compact.TButton',command=lambda v=fields['background']:self.browse_path(v,'background')).grid(row=row,column=8)
        ttk.Label(diffs, text="定数可留空。请填写正数，最多一位小数，例如 12.5。").grid(row=5, column=0, columnspan=9, sticky="w", pady=(10, 0))
        bg=pages['background'];bg.columnconfigure(1,weight=1);bg.rowconfigure(0,weight=1)
        self.bg_list=tk.Listbox(bg,font=('Microsoft YaHei UI',10),width=30,exportselection=False);self.bg_list.grid(row=0,column=0,sticky='nsew',padx=(0,14));self.bg_list.bind('<<ListboxSelect>>',self.preview_candidate)
        for item in candidates:self.bg_list.insert('end',item.name)
        self.preview_label=ttk.Label(bg,text='选择图片预览',anchor='center');self.preview_label.grid(row=0,column=1,sticky='nsew')
        buttons=ttk.Frame(bg);buttons.grid(row=1,column=0,columnspan=2,sticky='ew',pady=(12,0))
        ttk.Button(buttons,text='采用图片',command=self.apply_candidate).pack(side='left');ttk.Button(buttons,text='本地图片',command=self.pick_image).pack(side='left',padx=6);ttk.Button(buttons,text='游戏背景',command=self.pick_native).pack(side='left');ttk.Button(buttons,text='游戏默认',command=self.default_background).pack(side='left',padx=6)
        ttk.Label(bg,textvariable=self.bg_text,wraplength=850).grid(row=2,column=0,columnspan=2,sticky='w',pady=(10,0));ttk.Checkbutton(bg,text='全部难度使用此背景',variable=self.override).grid(row=3,column=0,columnspan=2,sticky='w',pady=(6,0))
        actions=ttk.Frame(win,padding=(14,0,14,12));actions.grid(row=2,column=0,sticky='ew');ttk.Button(actions,text='取消',command=self.close).pack(side='left');self.folder_btn=ttk.Button(actions,text='独立导出',command=lambda:self.submit(True));self.folder_btn.pack(side='right',padx=(6,0));self.submit_btn=ttk.Button(actions,text='导入',style='Accent.TButton',command=self.submit);self.submit_btn.pack(side='right')
        from extension_options import ExtensionOptions
        self.extension = ExtensionOptions(book, win, self.extension_charts)
        book.add(self.extension, text="扩展功能")
        book.bind("<<NotebookTabChanged>>", self.refresh_extension, add="+")
        if candidates:self.bg_list.selection_set(0);self.preview_candidate()
        win.grab_set()

    def extension_charts(self):
        return {slot: self.diff_fields[slot]["chart"].get() for slot, include in self.slots.items()
                if include.get() and self.diff_fields[slot]["chart"].get()}

    def refresh_extension(self, _event=None):
        if self.notebook.select() == str(self.extension):
            self.extension.refresh_screens()

    def browse_path(self,var,kind,include=None):
        if self.app.busy:return
        kinds={'audio':[('音频','*.wav *.ogg *.mp3 *.flac *.m4a')],'image':[('图片','*.png *.jpg *.jpeg *.webp')],'chart':[('谱面','*.spc *.json')],'background':[('背景','*.png *.jpg *.jpeg *.webp *.mp4')]}
        path=filedialog.askopenfilename(parent=self.win,title='选择文件',filetypes=kinds[kind]+[('全部文件','*.*')])
        if path:
            var.set(path)
            if include is not None:include.set(True)

    def snapshot(self):
        fields={key:var.get() for key,var in self.fields.items()}
        rows=[{'slot':slot,**{key:var.get() for key,var in self.diff_fields[slot].items()}} for slot,var in self.slots.items() if var.get()]
        return read_import_edits(fields, rows, self.extension.snapshot(self.extension_charts()))

    def preview_candidate(self,event=None):
        selected=self.bg_list.curselection()
        if selected:preview(self.preview_label,self.candidates[selected[0]],(450,235),self,'_preview')

    def set_background(self,path,native=False):
        self.selected_background=path;self.native=native;self.confirmed=True;self.bg_text.set('已选：'+path.name if path else '使用游戏默认背景');preview(self.preview_label,path,(450,235),self,'_preview')

    def apply_candidate(self):
        selected=self.bg_list.curselection()
        if selected:self.set_background(self.candidates[selected[0]])

    def pick_image(self):
        path=filedialog.askopenfilename(parent=self.win,title='选择歌曲背景',filetypes=[('背景图片','*.png *.jpg *.jpeg *.webp'),('已有背景视频','*.mp4')])
        if path:self.set_background(Path(path))

    def default_background(self):self.set_background(None)

    def pick_native(self):
        rows,error=native_backgrounds(BASE,self.app.service.game_root)
        if error:messagebox.showerror('静态背景不可用',error,parent=self.win);return
        win=dialog(self.win,'游戏背景静态底图',850,570);win.rowconfigure(0,weight=1)
        def dismiss():
            win.destroy()
            if self.win.winfo_exists():self.win.grab_set()
        win.protocol('WM_DELETE_WINDOW',dismiss)
        body=ttk.Frame(win,padding=16);body.grid(row=0,column=0,sticky='nsew');body.columnconfigure(1,weight=1);body.rowconfigure(0,weight=1)
        listing=tk.Listbox(body,width=35,font=('Microsoft YaHei UI',10),exportselection=False);listing.grid(row=0,column=0,sticky='nsew',padx=(0,14));picture=ttk.Label(body,text='选择静态底图',anchor='center');picture.grid(row=0,column=1,sticky='nsew')
        for name,path,item in rows:listing.insert('end',name)
        def select(event=None):
            if not listing.curselection() or self.app.busy:return
            row=rows[listing.curselection()[0]]
            from native_background_service import extract
            def shown(path):
                if win.winfo_exists():preview(picture,path,(470,330),win,'_photo')
            self.app.run_job('正在从本地游戏解出静态背景…',lambda:extract(self.app.service.game_root,row),shown)
        def accept():
            if self.app.busy or not listing.curselection():return
            row=rows[listing.curselection()[0]]
            from native_background_service import extract
            def applied(path):
                self.set_background(path,True);win.destroy();self.win.grab_set()
            self.app.run_job('正在核对本地静态背景…',lambda:extract(self.app.service.game_root,row),applied)
        listing.bind('<<ListboxSelect>>',select)
        ttk.Label(body,text='从游戏资源提取静态背景',wraplength=750).grid(row=1,column=0,columnspan=2,sticky='w',pady=10);ttk.Button(body,text='采用背景',style='Accent.TButton',command=accept).grid(row=2,column=1,sticky='e');win.grab_set()
        if rows:listing.selection_set(0);select()

    def submit(self,folder=False):
        if self.app.busy:return
        if not self.confirmed:self.notebook.select(3);messagebox.showinfo('选择背景','请选择图片或游戏默认背景。',parent=self.win);return
        try:edits=self.snapshot()
        except Exception as ex:messagebox.showerror('检查导入信息',str(ex),parent=self.win);return
        slots=[row.slot for row in edits.difficulties]
        out=None
        if folder:
            chosen=filedialog.askdirectory(parent=self.win,title='选择独立导出目录')
            if not chosen:return
            out=Path(chosen)
        service=self.app.service;pack=self.pack_by_label[self.pack_var.get()]
        try:
            if not folder:service.require_write()
            if not self.title.get().strip():raise ValueError('请填写歌曲名称。')
        except Exception as ex:messagebox.showerror('无法导入',str(ex),parent=self.win);return
        if not messagebox.askyesno('确认导出' if folder else '确认导入',f'歌曲：{self.title.get()}\n目标：{out or pack.folder}\n难度：{len(slots)}',parent=self.win):return
        values=dict(identity=self.identity.get(),title=self.title.get(),artist=self.artist.get(),slots=slots,background=self.selected_background,native_base=BASE if self.native else None,folder_export=out,replace_difficulty_backgrounds=self.override.get(),edits=edits)
        src=self.source
        if src.session:src.session.retain()
        self.submit_btn.configure(state='disabled');self.folder_btn.configure(state='disabled')
        def work():
            try:return import_project(src,service,pack,**values)
            finally:
                if src.session:src.session.release()
        def done(result,count):
            self.app.log('Import completed: '+str(result.folder));self.close();self.app.refresh(pack.folder);messagebox.showinfo('已导出' if folder else '已导入',str(result.folder)+warning_summary(count),parent=self.app.root)
        self.app.run_job('正在转换并写入歌曲目录…',work,done,with_warning_count=True)
        # Controls recover even when a worker fails; a new submission still goes through all gates.
        def enable():
            if self.closed:return
            if not self.app.busy:self.submit_btn.configure(state='normal');self.folder_btn.configure(state='normal')
            else:self.win.after(150,enable)
        self.win.after(150,enable)

    def close(self):
        if self.closed:return
        if self.app.busy:messagebox.showinfo('任务进行中','请等待当前任务结束后关闭。',parent=self.win);return
        self.closed=True;self.source.close();self.win.destroy()

class ConverterWindow:
    def __init__(self,app):
        self.app=app;self.paths=[];self.win=win=dialog(app.root,'SPC 格式互转',780,510);win.rowconfigure(1,weight=1)
        top=ttk.Frame(win,padding=14);top.grid(row=0,column=0,sticky='ew');ttk.Button(top,text='添加文件…',command=self.add_files).pack(side='left');self.target=tk.StringVar(value='v1');ttk.Label(top,text='  输出格式  ').pack(side='left');ttk.Combobox(top,textvariable=self.target,values=['v0','v1','json'],state='readonly',width=12).pack(side='left')
        self.listing=tk.Listbox(win,font=('Microsoft YaHei UI',10));self.listing.grid(row=1,column=0,sticky='nsew',padx=14)
        ttk.Button(win,text='选择目录并开始转换',style='Accent.TButton',command=self.start).grid(row=2,column=0,sticky='e',padx=14,pady=14);win.grab_set()
        win.protocol('WM_DELETE_WINDOW',lambda:None if app.busy else win.destroy())
    def add_files(self):
        for p in filedialog.askopenfilenames(parent=self.win,filetypes=[('SPC / JSON','*.spc *.json')]):
            if Path(p) not in self.paths:self.paths.append(Path(p));self.listing.insert('end',p)
    def start(self):
        if not self.paths or self.app.busy:return
        out=filedialog.askdirectory(parent=self.win,title='转换输出目录')
        if not out:return
        paths=list(self.paths);target=self.target.get();self.app.run_job('正在转换…',lambda:batch_convert(paths,target,Path(out),overwrite=False,unique_names=True),lambda result,count:messagebox.showinfo('转换完成',f'已转换 {len(result)} 个文件'+warning_summary(count)+'。',parent=self.win),with_warning_count=True)

def main():
    import argparse
    parser=argparse.ArgumentParser();parser.add_argument('--game-root');parser.add_argument('--diagnose');parser.add_argument('--diagnose-game');args=parser.parse_args()
    try:
        import ctypes
        ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
    except Exception:pass
    root=tk.Tk()
    if args.diagnose:
        root.withdraw();root.update();import UnityPy
        report={'app':TITLE,'python':sys.version,'frozen':bool(getattr(sys,'frozen',False)),'tk':root.tk.call('info','patchlevel'),'native_background_mode':'read installed game on demand; no bundled game images','unitypy':True,'webview':False,'electron':False,'backend':'1.4.0 frozen snapshot'}
        if args.diagnose_game:
            from native_background_service import catalog,extract
            game=Path(args.diagnose_game);rows=catalog(game);row=next(r for r in rows if r[2]['name']=='Mei_Studio');image=extract(game,row)
            report.update(background_count=len(rows),actual_local_extraction=str(image),extraction_ok=image.is_file())
        Path(args.diagnose).write_text(json.dumps(report,indent=2),encoding='utf-8');root.destroy();return
    App(root,args.game_root);root.mainloop()

if __name__=='__main__':main()
