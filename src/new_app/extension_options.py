"""Shared author form for the four chart slots of a song."""
from dataclasses import dataclass, field
from pathlib import Path
import re
import tkinter as tk
from tkinter import colorchooser, filedialog, ttk

from spc_converter import only_anomaly_enabled, read_source

DIFFICULTIES = ("MIN", "EVO", "ULT", "FBD")
LANGUAGES = {"统一文本": None, "简体中文": "sc", "繁体中文": "tc",
             "英文": "en", "日文": "ja", "韩文": "ko"}
LANGUAGE_KEYS = tuple(key for key in LANGUAGES.values() if key is not None)


@dataclass(frozen=True)
class ExtensionEdits:
    styles: dict[int, dict] = field(default_factory=dict)
    videos: dict[int, Path | None] = field(default_factory=dict)
    screens: dict[int, bool] = field(default_factory=dict)

    def style_slots(self):
        return [self.styles.get(slot) for slot in range(4)] if self.styles else None


class ExtensionOptions(ttk.Frame):
    def __init__(self, parent, window, chart_paths, styles=None, videos=None):
        super().__init__(parent, padding=10)
        self.window = window
        self.chart_paths = chart_paths
        self.original_styles = styles if isinstance(styles, list) and len(styles) == 4 else [None] * 4
        self.original_videos = list(videos or [""] * 4)
        self.styles = {}
        self.style_vars = {}
        self.video_vars = {}
        self.screen_vars = {}
        self.screen_buttons = {}
        self.screen_sources = {}
        self.screen_states = {}
        self.screen_edits = {}
        self.syncing = False

        appearance = ttk.LabelFrame(self, text="难度样式", padding=10)
        appearance.grid(row=0, column=0, sticky="ew")
        self.columnconfigure(0, weight=1)
        appearance.columnconfigure(1, weight=1)
        appearance.columnconfigure(2, weight=1)
        ttk.Label(appearance, text="名称语言").grid(row=0, column=0, sticky="w")
        self.language = tk.StringVar(master=self, value="统一文本")
        language = ttk.Combobox(appearance, textvariable=self.language, values=list(LANGUAGES),
                                state="readonly", width=12)
        language.grid(row=0, column=1, sticky="w", pady=(0, 6))
        language.bind("<<ComboboxSelected>>", self.show_styles)
        ttk.Label(appearance, text="清空统一文本可恢复原值，各语言可单独修改。").grid(row=0, column=2, columnspan=2, sticky="w")
        for column, label in enumerate(("难度", "名称", "缩写", "主题色")):
            ttk.Label(appearance, text=label).grid(row=1, column=column, sticky="w", padx=(0, 8))
        for slot, label in enumerate(DIFFICULTIES):
            row = slot + 2
            ttk.Label(appearance, text=label).grid(row=row, column=0, sticky="w")
            for column, key in enumerate(("name", "short_name", "color"), start=1):
                variable = tk.StringVar(master=self)
                self.style_vars[(slot, key)] = variable
                ttk.Entry(appearance, textvariable=variable, width=12 if key == "color" else 20).grid(
                    row=row, column=column, sticky="ew", padx=(0, 6), pady=3)
                variable.trace_add("write", lambda *_args, s=slot, k=key: self.edit_style(s, k))
            ttk.Button(appearance, text="选色", style="Compact.TButton",
                       command=lambda s=slot: self.choose_color(s)).grid(row=row, column=4, sticky="w")
            restore = ttk.Menubutton(appearance, text="恢复")
            menu = tk.Menu(restore, tearoff=False)
            for key, title in (("name", "名称"), ("short_name", "缩写"), ("color", "主题色")):
                menu.add_command(label=title, command=lambda s=slot, k=key: self.reset_style(s, k))
            restore.configure(menu=menu)
            restore.grid(row=row, column=5, sticky="w", padx=(6, 0))
        self.show_styles()

        media = ttk.LabelFrame(self, text="异象重演", padding=10)
        media.grid(row=1, column=0, sticky="ew", pady=(9, 0))
        media.columnconfigure(1, weight=1)
        ttk.Button(media, text="选择共用 MP4", command=self.choose_shared_video).grid(
            row=0, column=1, sticky="w", pady=(0, 6))
        self.screen_status = tk.StringVar(master=self)
        ttk.Label(media, textvariable=self.screen_status, wraplength=710).grid(
            row=5, column=0, columnspan=5, sticky="w", pady=(4, 0))
        for slot, label in enumerate(DIFFICULTIES):
            row = slot + 1
            ttk.Label(media, text=label).grid(row=row, column=0, padx=(0, 8), sticky="w")
            video = tk.StringVar(master=self, value=self.original_videos[slot])
            self.video_vars[slot] = video
            ttk.Entry(media, textvariable=video).grid(row=row, column=1, sticky="ew", pady=3)
            ttk.Button(media, text="选择", style="Compact.TButton",
                       command=lambda v=video: self.choose_video(v)).grid(row=row, column=2, padx=5)
            ttk.Button(media, text="清空", style="Compact.TButton",
                       command=lambda v=video: v.set("")).grid(row=row, column=3, padx=(0, 7))
            enabled = tk.BooleanVar(master=self)
            self.screen_vars[slot] = enabled
            button = ttk.Checkbutton(media, text="仅重演时播放 SCREEN", variable=enabled,
                                     command=lambda s=slot: self.edit_screen(s))
            self.screen_buttons[slot] = button
            button.grid(row=row, column=4, sticky="w")
            button.state(["disabled"])

    def show_styles(self, _event=None):
        language = LANGUAGES[self.language.get()]
        self.syncing = True
        try:
            for (slot, key), control in self.style_vars.items():
                original = self.original_styles[slot]
                original = original.get(key) if isinstance(original, dict) else None
                value = self.styles.get(slot, {}).get(key, original)
                wanted = language if key != "color" else None
                if isinstance(value, dict):
                    if wanted is not None and wanted in value:
                        value = value[wanted]
                    elif wanted is not None and isinstance(original, dict):
                        value = original.get(wanted)
                    elif wanted is not None and isinstance(original, str):
                        value = original
                    else:
                        value = None
                control.set(value if isinstance(value, str) else "")
        finally:
            self.syncing = False

    def edit_style(self, slot, key):
        if self.syncing:
            return
        value = self.style_vars[(slot, key)].get()
        language = LANGUAGES[self.language.get()]
        edits = self.styles.setdefault(slot, {})
        if key == "color" or language is None:
            edits[key] = value
            return
        if key not in edits:
            edits[key] = {}
        elif not isinstance(edits[key], dict):
            edits[key] = dict.fromkeys(LANGUAGE_KEYS, edits[key])
        edits[key][language] = value

    def reset_style(self, slot, key):
        self.styles.setdefault(slot, {})[key] = ""
        self.show_styles()

    def choose_color(self, slot):
        var = self.style_vars[(slot, "color")]
        initial = var.get()
        color = colorchooser.askcolor(initial if re.fullmatch(r"#[0-9a-fA-F]{6}", initial) else None,
                                       parent=self.window, title="选择难度主题色")[1]
        if color:
            var.set(color.upper())

    def pick_video(self):
        return filedialog.askopenfilename(parent=self.window, title="选择异象片头",
                                          filetypes=[("MP4 视频", "*.mp4")])

    def choose_video(self, variable):
        path = self.pick_video()
        if path:
            variable.set(path)

    def choose_shared_video(self):
        path = self.pick_video()
        if path:
            for variable in self.video_vars.values():
                variable.set(path)

    def edit_screen(self, slot):
        self.screen_edits[slot] = self.screen_vars[slot].get()

    def refresh_screens(self):
        charts = self.chart_paths()
        unavailable = []
        for slot in range(4):
            path = charts.get(slot, "")
            if not path:
                self.screen_buttons[slot].state(["disabled"])
                self.screen_vars[slot].set(False)
                self.screen_sources.pop(slot, None)
                self.screen_states.pop(slot, None)
                continue
            if path != self.screen_sources.get(slot):
                self.screen_sources[slot] = path
                try:
                    self.screen_states[slot] = only_anomaly_enabled(read_source(Path(path)))
                except (OSError, ValueError, RuntimeError):
                    self.screen_states[slot] = None
            state = self.screen_states[slot]
            self.screen_buttons[slot].state(["disabled"] if state is None else ["!disabled"])
            if state is None:
                unavailable.append(DIFFICULTIES[slot])
            self.screen_vars[slot].set(self.screen_edits.get(slot, state or False))
        self.screen_status.set("无法读取谱面开关：" + "、".join(unavailable) if unavailable else "")

    def snapshot(self, slots):
        styles, videos, screens = {}, {}, {}
        for slot in slots:
            if slot in self.styles:
                entry = {}
                for key, value in self.styles[slot].items():
                    if isinstance(value, dict):
                        entry[key] = {lang: text.strip() or None for lang, text in value.items()}
                        continue
                    value = value.strip()
                    if key == "color" and value and not re.fullmatch(r"#[0-9a-fA-F]{6}", value):
                        raise ValueError(f"{DIFFICULTIES[slot]} 主题色请填写 #RRGGBB。")
                    entry[key] = (value.upper() if key == "color" else value) or None
                styles[slot] = entry
            video = self.video_vars[slot].get().strip()
            initial = self.original_videos[slot].strip()
            if video != initial:
                path = Path(video) if video else None
                if path is not None and (path.suffix.lower() != ".mp4" or not path.is_file()):
                    raise ValueError(f"请重新选择 {DIFFICULTIES[slot]} 的 MP4 片头。")
                videos[slot] = path
            if slot in self.screen_edits and self.screen_edits[slot] != self.screen_states.get(slot):
                screens[slot] = self.screen_edits[slot]
        return ExtensionEdits(styles, videos, screens)
