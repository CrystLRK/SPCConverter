"""Modal editor for one source image with independent display-space framing."""
import tkinter as tk
from tkinter import ttk
from PIL import Image, ImageTk
from pack_crop import CARDS, Crop, Frame, load_source, ratio, render
from local_wheel import LocalWheel


class PackCropDialog:
    def __init__(self, parent, source, path, fields, drafts, apply):
        from native_gui import COLORS, dialog
        old = drafts.get(path)
        image, fingerprint = load_source(source, thumbnail=True)
        self.source, self.image, self.fingerprint = source, image, fingerprint
        self.frames = {ratio(key): Frame() for key in CARDS}
        for other, draft in drafts.items():
            if draft.source == source and draft.fingerprint == fingerprint:
                self.frames[ratio(other[1])] = draft.frame
        self.apply, self.key, self.current = apply, path[1], path
        self.pending = self.drag = self.bounds = None
        if old and old.fingerprint == fingerprint:
            self.frames[ratio(self.key)] = old.frame
        self.parent = parent
        win = self.win = dialog(parent, '裁剪曲包图片', 980, 630)
        win.minsize(780, 510)
        win.rowconfigure(1, weight=1)
        self.shaped = tk.BooleanVar(win, value=old.shaped if old else True)
        prior = next((v for p, v in drafts.items() if p[1] == 'backingImage' and
                      v.source == source and v.fingerprint == fingerprint), None)
        self.dark = tk.DoubleVar(win, value=prior.dark if prior else 1.)
        self.blur = tk.DoubleVar(win, value=prior.blur if prior else 1.)
        self.zoom = tk.DoubleVar(win, value=self.frame.zoom)
        self.label = tk.StringVar(win)
        self.roles = {}
        self.targets = {}
        header = ttk.Frame(win, padding=(16,14,16,8))
        header.grid(row=0, column=0, columnspan=2, sticky='ew')
        ttk.Label(header, text='调整取景', style='Title.TLabel').pack(side='left')
        ttk.Label(header, text='拖动移动图片  ·  滚轮缩放  ·  双击重置',
                  style='Muted.TLabel').pack(side='left', padx=16)
        body = ttk.Frame(win, padding=(16,6,8,0))
        body.grid(row=1, column=0, sticky='nsew')
        body.columnconfigure(0, weight=1)
        body.rowconfigure(1, weight=1)
        tabs = ttk.Frame(body)
        tabs.grid(row=0, column=0, sticky='ew', pady=(0,8))
        self.tabs = {}
        for a, label in ((2,'封面'), (ratio('selected'),'选中大卡'), (4,'小卡 / 轮廓'), (ratio('backingImage'),'背景')):
            self.tabs[a] = ttk.Button(tabs, text=label, command=lambda a=a: self.switch(self.roles[a]))
            self.tabs[a].pack(side='left', padx=(0,6))
        self.canvas = canvas = tk.Canvas(body, width=1, height=1, bg='#0d1016',
                                         highlightthickness=0, cursor='fleur')
        canvas.grid(row=1, column=0, sticky='nsew')
        canvas.bind('<Configure>', self.schedule)
        canvas.bind('<ButtonPress-1>', self.press)
        canvas.bind('<B1-Motion>', self.move)
        canvas.bind('<ButtonRelease-1>', self.release)
        canvas.bind('<Double-Button-1>', self.reset)
        canvas.bind('<MouseWheel>', self.wheel)
        ttk.Label(body, textvariable=self.label).grid(row=2, column=0, pady=(8,4))
        bar = ttk.Frame(body)
        bar.grid(row=3, column=0, sticky='ew')
        ttk.Button(bar, text='－', width=3, command=lambda: self.scale(self.frame.zoom/1.15)).pack(side='left')
        ttk.Scale(bar, from_=1., to=8., variable=self.zoom, command=self.scale).pack(
            side='left', fill='x', expand=True, padx=8)
        ttk.Button(bar, text='＋', width=3, command=lambda: self.scale(self.frame.zoom*1.15)).pack(side='left')
        ttk.Button(bar, text='居中', width=6, command=self.center).pack(side='left', padx=6)
        ttk.Button(bar, text='重置', width=6, command=self.reset).pack(side='left')

        side = ttk.Frame(win, padding=(8,6,16,0))
        side.grid(row=1, column=1, sticky='nsew')
        side.rowconfigure(2, weight=1)
        ttk.Label(side, text='应用到').grid(row=0, column=0, sticky='w')
        ttk.Label(side, text='勾选同步，点名称切换预览', style='Muted.TLabel').grid(
            row=1, column=0, sticky='w', pady=(4,8))
        scroller = tk.Canvas(side, width=248, height=1, bg=COLORS['background'], highlightthickness=0)
        scroller.grid(row=2, column=0, sticky='ns')
        scroll = ttk.Scrollbar(side, orient='vertical', command=scroller.yview)
        scroll.grid(row=2, column=1, sticky='ns')
        scroller.configure(yscrollcommand=scroll.set)
        rows = ttk.Frame(scroller)
        scroller.create_window(0, 0, window=rows, anchor='nw', width=246)
        rows.bind('<Configure>', lambda _: scroller.configure(scrollregion=scroller.bbox('all')))
        self.local_wheel = LocalWheel(scroller, rows)
        self.buttons = {}
        self.labels = {}
        for target, field in fields.items():
            key = target[1]
            self.roles.setdefault(ratio(key), target)
            self.labels[target] = field['label']
            row = ttk.Frame(rows)
            row.pack(fill='x', pady=2)
            flag = self.targets[target] = tk.BooleanVar(win, value=target == path)
            check = ttk.Checkbutton(row, variable=flag, command=self.schedule)
            check.pack(side='left')
            if target == path:
                check.state(['disabled'])
            self.buttons[target] = ttk.Button(row, text=field['label'], command=lambda t=target:self.switch(t))
            self.buttons[target].pack(side='left', fill='x', expand=True)
        ttk.Checkbutton(side, text='使用游戏外形和透明留白', variable=self.shaped,
                        command=self.schedule).grid(row=3, column=0, sticky='w', pady=(12,6))
        ttk.Label(side, text='关闭后输出完整矩形 PNG', style='Muted.TLabel').grid(row=4, column=0, sticky='w')
        self.effects = ttk.Frame(side)
        self.effects.grid(row=5, column=0, sticky='ew', pady=(8,0))
        self.effects.columnconfigure(1, weight=1)
        for i, (name, v) in enumerate((('暗化', self.dark), ('虚化', self.blur))):
            ttk.Label(self.effects, text=name).grid(row=i,column=0,sticky='w')
            ttk.Scale(self.effects, from_=0., to=2., variable=v, command=self.schedule).grid(
                row=i,column=1,sticky='ew',padx=6)
            ttk.Button(self.effects, text='关闭', width=5, style='Compact.TButton',
                       command=lambda var=v: self.disable_effect(var)).grid(row=i,column=2)
        ttk.Button(self.effects, text='恢复游戏预设', command=self.reset_effects).grid(
            row=2,column=0,columnspan=3,sticky='ew',pady=(4,0))
        foot = ttk.Frame(win, padding=16)
        foot.grid(row=2, column=0, columnspan=2, sticky='ew')
        self.summary = ttk.Label(foot, style='Muted.TLabel')
        self.summary.pack(side='left')
        ttk.Button(foot, text='应用裁剪', style='Accent.TButton', command=self.accept).pack(side='right')
        ttk.Button(foot, text='取消', command=self.close).pack(side='right', padx=8)
        win.protocol('WM_DELETE_WINDOW', self.close)
        win.bind('<Escape>', self.close)
        win.grab_set()
        self.switch(path)

    @property
    def frame(self):
        return self.frames[ratio(self.key)]

    def disable_effect(self, var):
        var.set(0.)
        self.schedule()

    def reset_effects(self):
        self.dark.set(1.)
        self.blur.set(1.)
        self.schedule()

    def switch(self, path):
        self.drag = None
        self.current, self.key = path, path[1]
        self.bounds = None
        if self.key == 'backingImage':
            self.effects.grid()
        else:
            self.effects.grid_remove()
        self.roles[ratio(self.key)] = path
        self.zoom.set(self.frame.zoom)
        for a, button in self.tabs.items():
            button.configure(style='Accent.TButton' if a == ratio(self.key) else 'TButton')
            button.state(['!disabled'] if a in self.roles else ['disabled'])
        for target, button in self.buttons.items():
            button.configure(style='Accent.TButton' if target == path else 'TButton')
        self.schedule()

    def schedule(self, event=None):
        if self.pending is None:
            self.pending = self.win.after(16, self.draw)

    def draw(self):
        self.pending = None
        canvas = self.canvas
        a = ratio(self.key)
        width = max(8, int(min(1280, canvas.winfo_width()-32, (canvas.winfo_height()-32)*a)))
        height = round(width / a)
        left, top = (canvas.winfo_width()-width)//2, (canvas.winfo_height()-height)//2
        self.bounds = left, top, width, height
        result = render(self.image, self.key, self.frame, self.shaped.get(), width, self.dark.get(), self.blur.get())
        if getattr(self, 'grid_size', None) != result.size:
            self.grid_size = result.size
            tile = Image.new('RGB',(2,2))
            tile.putdata([(39,45,56),(53,60,72),(53,60,72),(39,45,56)])
            self.grid = Image.new('RGB',result.size)
            tile = tile.resize((24,24), Image.Resampling.NEAREST)
            for y in range(0,height,24):
                for x in range(0,width,24):
                    self.grid.paste(tile, (x,y))
        bg = self.grid.copy()
        bg.paste(result, mask=result.getchannel('A'))
        self.photo = ImageTk.PhotoImage(bg, master=canvas)
        canvas.delete('all')
        canvas.create_image(left, top, image=self.photo, anchor='nw')
        canvas.create_rectangle(left-1,top-1,left+width,top+height,outline='#79b3ff')
        if self.drag:
            for part in (1/3,2/3):
                x, y = left+width*part, top+height*part
                canvas.create_line(x,top,x,top+height,fill='#deeaff',dash=(3,5))
                canvas.create_line(left,y,left+width,y,fill='#deeaff',dash=(3,5))
        w,h = CARDS[self.key][0]
        self.label.set(f'{self.labels[self.current]}   ·   {w} × {h}   ·   {self.frame.zoom:.2f}×')
        count = sum(flag.get() for flag in self.targets.values())
        self.summary.configure(text=f'已选 {count} 项   ·   保存曲包后生效，原图不变')

    def press(self, event):
        if self.bounds:
            self.drag = event.x, event.y, self.frame
            self.schedule()

    def move(self, event):
        if not self.drag: return
        x,y,start = self.drag
        _,_,w,h = self.bounds
        a = ratio(self.key)
        sx,sy = start.span(self.image.size,a)
        self.frames[a] = start.moved(self.image.size,a,(x-event.x)*sx/w,(y-event.y)*sy/h)
        self.schedule()

    def release(self, event):
        self.drag = None
        self.schedule()

    def scale(self, value, anchor=(0.,0.)):
        a = ratio(self.key)
        frame = self.frame
        new = frame.moved(self.image.size,a,0,0,float(value))
        sx,sy = frame.span(self.image.size,a)
        dx,dy = new.span(self.image.size,a)
        self.frames[a] = frame.moved(self.image.size,a,anchor[0]*(sx-dx),anchor[1]*(sy-dy),new.zoom)
        self.zoom.set(new.zoom)
        self.drag = None
        self.schedule()

    def wheel(self, event):
        if self.bounds:
            x,y,w,h = self.bounds
            anchor = tuple(min(.5,max(-.5,v-.5)) for v in ((event.x-x)/w,(event.y-y)/h))
            self.scale(self.frame.zoom * 1.12**max(-4,min(4,event.delta/120)), anchor)
        return 'break'

    def center(self):
        self.frames[ratio(self.key)] = Frame(zoom=self.frame.zoom)
        self.schedule()

    def reset(self, event=None):
        self.frames[ratio(self.key)] = Frame()
        self.scale(1.)

    def accept(self):
        self.apply({path: Crop(self.source,self.fingerprint,self.frames[ratio(path[1])],self.shaped.get(),
                               self.dark.get(),self.blur.get())
                    for path, flag in self.targets.items() if flag.get()})
        self.close()

    def close(self, event=None):
        if self.pending is not None:
            self.win.after_cancel(self.pending)
        self.image.close()
        self.win.destroy()
        self.parent.grab_set()
        self.parent.focus_set()
