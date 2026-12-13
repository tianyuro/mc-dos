import tkinter as tk
from tkinter import ttk, messagebox
import threading
import os
import requests
import zipfile
from concurrent.futures import ThreadPoolExecutor

# ============================================================
#  现代风设计系统（Design Tokens）
#  统一配色 / 圆角感 / 层级 / 间距，全部集中在此处方便调整
# ============================================================
BG          = "#0E1116"   # 窗口底色（深空）
CARD        = "#1A1F29"   # 卡片
CARD_HOVER  = "#212836"   # 卡片悬停
INPUT_BG    = "#0F141B"   # 输入框/下拉框底色
BORDER      = "#2C3442"   # 细描边
TEXT        = "#F5F7FA"   # 主文字
MUTED       = "#98A2B3"   # 次级文字
ACCENT      = "#4C8DF6"   # 主强调色（现代蓝）
ACCENT_HOVER= "#3B78E0"   # 强调色悬停
NAV_BG      = "#0A0D12"   # 底部导航底色
OK          = "#2BB673"   # 成功色
WARN        = "#F2994A"   # 提示色

FONT        = "微软雅黑"   # 字体族（可换 "Segoe UI" / "HarmonyOS Sans SC"）

HEADERS = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'}

# ================= 核心加速区 =================
OFFICIAL_MIRROR = "https://piston-meta.mojang.com/mc/game/version_manifest_v2.json"
PROXY = "https://ghfast.top/"


class ModernButton(tk.Button):
    """带悬停反馈的现代扁平按钮：默认态 / 悬停态 / 禁用态三套配色。"""
    def __init__(self, master, text="", bg=ACCENT, fg="#FFFFFF", hover=None,
                 font=(FONT, 12, "bold"), command=None, state="normal", **kw):
        self._bg, self._fg = bg, fg
        self._hover = hover or self._darken(bg)
        super().__init__(master, text=text, bg=bg, fg=fg, font=font,
                         relief="flat", bd=0, activebackground=self._hover,
                         activeforeground=fg, command=command, state=state, **kw)
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)

    @staticmethod
    def _darken(hex_color, factor=0.82):
        h = hex_color.lstrip("#")
        r, g, b = (int(h[i:i+2], 16) for i in (0, 2, 4))
        return "#%02X%02X%02X" % (int(r*factor), int(g*factor), int(b*factor))

    def _on_enter(self, _):
        if self["state"] == "normal":
            self.config(bg=self._hover)

    def _on_leave(self, _):
        self.config(bg=self._bg)

    def paint(self, bg=None, fg=None, text=None, state=None):
        if bg:   self._bg = bg;   self.config(bg=bg, activebackground=self._darken(bg))
        if fg:   self._fg = fg;   self.config(fg=fg, activeforeground=fg)
        if text: self.config(text=text)
        if state is not None: self.config(state=state)


class ModernApp:
    def __init__(self, root):
        self.root = root
        self.root.title("大肥鲸下载器")
        self.root.geometry("420x680")
        self.root.minsize(380, 600)
        self.root.configure(bg=BG)

        self._init_ttk_style()

        self.current_page = "download"
        self.is_downloading = False
        self.save_dir = "/storage/emulated/0/MC_Downloader"

        self.data = {
            "正式版 (Release)": [],
            "快照版 (Snapshot)": [],
            "远古版 (Old/Beta)": []
        }
        self.current_version = None
        self.last_zip_path = ""

        self.dependencies = [
            {"name": "Fabric API (1.20.1)", "url": "https://cdn.modrinth.com/data/P7dR8mSH/versions/r7bcp0zC/fabric-api-0.92.2%2B1.20.1.jar", "size": "2.0 MB"},
            {"name": "Forge API (1.20.1)", "url": "https://maven.minecraftforge.net/net/minecraftforge/forge/1.20.1-47.2.0/forge-1.20.1-47.2.0-installer.jar", "size": "8.5 MB"},
            {"name": "Oculus (光影前置 1.20.1)", "url": "https://cdn.modrinth.com/data/GchcoTOW/versions/2.0.1/oculus-mc1.20.1-1.6.9.jar", "size": "1.2 MB"}
        ]

        self.setup_ui()
        self.switch_page("download")
        self.fetch_versions_bg()

    # ---------- ttk 现代化样式 ----------
    def _init_ttk_style(self):
        self.style = ttk.Style()
        self.style.theme_use("clam")
        self.style.configure("Modern.TCombobox",
                             fieldbackground=INPUT_BG, background=INPUT_BG,
                             foreground=TEXT, arrowcolor=ACCENT,
                             bordercolor=BORDER, lightcolor=BORDER, darkcolor=BORDER,
                             relief="flat", padding=6)
        self.style.map("Modern.TCombobox",
                       fieldbackground=[("readonly", INPUT_BG)],
                       foreground=[("readonly", TEXT)],
                       bordercolor=[("focus", ACCENT)])
        self.style.configure("Modern.Horizontal.TProgressbar",
                             troughcolor=INPUT_BG, bordercolor=BG,
                             background=ACCENT, lightcolor=ACCENT, darkcolor=ACCENT,
                             thickness=8)
        self.style.configure("Modern.Vertical.TScrollbar",
                             background=CARD, troughcolor=BG, bordercolor=BG,
                             arrowcolor=MUTED, relief="flat")

    # ---------- 通用卡片（用内外描边模拟圆角分层） ----------
    def make_card(self, parent, **pack_kw):
        border = tk.Frame(parent, bg=BORDER, padx=1, pady=1)
        card = tk.Frame(border, bg=CARD)
        border.pack(**pack_kw)
        card.pack(fill="both", expand=True)
        return card

    def setup_ui(self):
        # 顶部品牌栏
        top = tk.Frame(self.root, bg=BG)
        top.pack(fill="x", padx=18, pady=(18, 10))
        tk.Frame(top, bg=ACCENT, width=4, height=26).pack(side="left", padx=(0, 10))
        tk.Label(top, text="大肥鲸下载器", bg=BG, fg=TEXT,
                 font=(FONT, 18, "bold")).pack(side="left")
        tk.Label(top, text="MC Java 一键下载", bg=BG, fg=MUTED,
                 font=(FONT, 9)).pack(side="left", padx=(10, 0), pady=(4, 0))

        # 底部导航栏
        self.nav_frame = tk.Frame(self.root, bg=NAV_BG)
        self.nav_frame.pack(fill="x", side="bottom")
        tk.Frame(self.nav_frame, bg=BORDER, height=1).pack(fill="x", side="top")

        self.nav_items = [("核心下载", "download", "⬇"), ("前置库", "library", "❖"), ("设置", "settings", "⚙")]
        self.nav_widgets = {}
        for label, page_id, icon in self.nav_items:
            cell = tk.Frame(self.nav_frame, bg=NAV_BG, cursor="hand2")
            cell.pack(side="left", fill="both", expand=True, pady=8)
            indicator = tk.Frame(cell, bg=NAV_BG, height=3, width=26)
            indicator.pack(pady=(0, 6))
            tk.Label(cell, text=icon, bg=NAV_BG, fg=MUTED, font=(FONT, 13)).pack()
            tk.Label(cell, text=label, bg=NAV_BG, fg=MUTED, font=(FONT, 10)).pack()
            self.nav_widgets[page_id] = cell
            cell.bind("<Button-1>", lambda e, p=page_id: self.switch_page(p))
            for w in cell.winfo_children():
                w.bind("<Button-1>", lambda e, p=page_id: self.switch_page(p))

        self.content_frame = tk.Frame(self.root, bg=BG)
        self.content_frame.pack(fill="both", expand=True, padx=18, pady=(6, 14))

    def _paint_nav(self, active_id):
        for page_id, cell in self.nav_widgets.items():
            active = (page_id == active_id)
            fg = ACCENT if active else MUTED
            ind_color = ACCENT if active else NAV_BG
            cell.config(bg=NAV_BG)
            children = cell.winfo_children()
            children[0].config(bg=ind_color)            # indicator
            for c in children[1:]:
                c.config(fg=fg, bg=NAV_BG)

    def switch_page(self, page_id):
        self.current_page = page_id
        self._paint_nav(page_id)
        for widget in self.content_frame.winfo_children():
            widget.destroy()
        {"download": self.render_download_page,
         "library":  self.render_library_page,
         "settings": self.render_settings_page}[page_id]()

    # ---------- 页面：核心下载 ----------
    def render_download_page(self):
        card1 = self.make_card(self.content_frame, fill="x", pady=(0, 12))
        inner1 = tk.Frame(card1, bg=CARD, padx=18, pady=16); inner1.pack(fill="x")

        tk.Label(inner1, text="版本分类与选择", bg=CARD, fg=TEXT,
                 font=(FONT, 13, "bold")).pack(anchor="w", pady=(0, 12))

        tk.Label(inner1, text="选择分类", bg=CARD, fg=MUTED, font=(FONT, 9)).pack(anchor="w", pady=(0, 3))
        self.category_var = tk.StringVar(value="请选择分类…")
        self.category_combo = ttk.Combobox(inner1, textvariable=self.category_var,
                                           values=list(self.data.keys()), state="readonly",
                                           style="Modern.TCombobox", font=(FONT, 11))
        self.category_combo.pack(fill="x", pady=(0, 12), ipady=2)
        self.category_combo.bind("<<ComboboxSelected>>", self.on_category_selected)

        tk.Label(inner1, text="选择版本", bg=CARD, fg=MUTED, font=(FONT, 9)).pack(anchor="w", pady=(0, 3))
        self.version_var = tk.StringVar(value="请先选择分类…")
        self.version_combo = ttk.Combobox(inner1, textvariable=self.version_var, state="readonly",
                                          style="Modern.TCombobox", font=(FONT, 11))
        self.version_combo.pack(fill="x", ipady=2)
        self.version_combo.bind("<<ComboboxSelected>>", self.on_version_selected)

        card2 = self.make_card(self.content_frame, fill="x")
        inner2 = tk.Frame(card2, bg=CARD, padx=18, pady=16); inner2.pack(fill="x")

        tk.Label(inner2, text="下载与打包进度", bg=CARD, fg=TEXT,
                 font=(FONT, 13, "bold")).pack(anchor="w", pady=(0, 8))
        self.status_label = tk.Label(inner2, text="准备就绪…", bg=CARD, fg=MUTED, font=(FONT, 10))
        self.status_label.pack(anchor="w", pady=(0, 10))

        self.progress = ttk.Progressbar(inner2, orient="horizontal", mode="determinate",
                                        length=100, style="Modern.Horizontal.TProgressbar")
        self.progress.pack(fill="x", pady=(0, 6))

        self.btn_download = ModernButton(inner2, text="请先选择版本", bg="#3A4150", fg="#8A93A3",
                                         hover="#3A4150", font=(FONT, 13, "bold"),
                                         command=self.start_real_download, state="disabled")
        self.btn_download.pack(fill="x", pady=(14, 2), ipady=10)

    def fetch_versions_bg(self):
        def task():
            try:
                res = requests.get(OFFICIAL_MIRROR, headers=HEADERS, timeout=10)
                versions_data = res.json()["versions"]
                for v in versions_data:
                    v_id, v_type = v["id"], v["type"]
                    if v_type == "release": self.data["正式版 (Release)"].append(v_id)
                    elif v_type == "snapshot": self.data["快照版 (Snapshot)"].append(v_id)
                    else: self.data["远古版 (Old/Beta)"].append(v_id)
                self.root.after(0, lambda: self._set_status("版本数据加载完毕", OK))
            except Exception as e:
                self.root.after(0, lambda: self._set_status("获取版本失败，请检查网络", WARN))
        threading.Thread(target=task, daemon=True).start()

    def _set_status(self, text, color=MUTED):
        self.status_label.config(text=text, fg=color)

    def on_category_selected(self, event):
        cat = self.category_var.get()
        self.version_combo['values'] = self.data.get(cat, [])
        if self.data.get(cat):
            self.version_combo.set(self.data[cat][0])
            self.on_version_selected(None)

    def on_version_selected(self, event):
        self.current_version = self.version_var.get()
        self.btn_download.paint(bg=ACCENT, fg="#FFFFFF",
                                text="下载并打包 " + str(self.current_version), state="normal")

    def start_real_download(self):
        if self.is_downloading or not self.current_version: return
        self.is_downloading = True
        self.btn_download.paint(bg="#3A4150", fg="#8A93A3", text="正在下载并打包…", state="disabled")
        self.progress['value'] = 0
        threading.Thread(target=self.download_logic, args=(self.current_version,), daemon=True).start()

    def download_logic(self, version):
        try:
            self.root.after(0, lambda: self._set_status("1/3 正在获取 %s 官方配置…" % version, ACCENT))
            res = requests.get(OFFICIAL_MIRROR, headers=HEADERS, timeout=10)
            manifest = res.json()
            version_url = next((v["url"] for v in manifest["versions"] if v["id"] == version), None)
            if not version_url: raise Exception("找不到该版本")

            v_json_res = requests.get(version_url, headers=HEADERS, timeout=10)
            v_json = v_json_res.json()

            version_dir = os.path.join(self.save_dir, version)
            os.makedirs(version_dir, exist_ok=True)
            with open(os.path.join(version_dir, "%s.json" % version), 'w', encoding='utf-8') as f:
                f.write(v_json_res.text)

            tasks = []
            client_url = v_json.get("downloads", {}).get("client", {}).get("url")
            if client_url:
                tasks.append((PROXY + client_url, os.path.join(version_dir, "%s.jar" % version)))

            for lib in v_json.get("libraries", []):
                artifact = lib.get("downloads", {}).get("artifact")
                if artifact and artifact.get("url") and artifact.get("path"):
                    tasks.append((artifact["url"], os.path.join(self.save_dir, "libraries", artifact["path"].replace("/", os.sep))))

            total = len(tasks)
            if total == 0: raise Exception("没有依赖库")

            self.root.after(0, lambda: self._set_status("2/3 开始下载 %d 个文件（加速中）…" % total, ACCENT))
            self.root.after(0, lambda: self.progress.config(maximum=total))

            success, fail = 0, 0
            def dl_task(task):
                nonlocal success, fail
                url, path = task
                if os.path.exists(path) and os.path.getsize(path) > 0:
                    success += 1
                    self.root.after(0, self.update_progress, success + fail, total)
                    return
                os.makedirs(os.path.dirname(path), exist_ok=True)
                target_url = url.replace("https://libraries.minecraft.net", PROXY + "https://libraries.minecraft.net")
                try:
                    r = requests.get(target_url, stream=True, timeout=15, headers=HEADERS)
                    if r.status_code == 200:
                        with open(path, 'wb') as f:
                            for chunk in r.iter_content(8192): f.write(chunk)
                        success += 1
                    else: fail += 1
                except Exception: fail += 1
                self.root.after(0, self.update_progress, success + fail, total)

            with ThreadPoolExecutor(max_workers=5) as executor:
                executor.map(dl_task, tasks)

            self.root.after(0, lambda: self._set_status("3/3 正在自动压缩文件…", ACCENT))
            self.auto_zip(version)
            self.root.after(0, self.download_finished, success, fail)

        except Exception as e:
            self.root.after(0, lambda: self._set_status("失败：%s" % str(e), WARN))
            self.root.after(0, self.reset_btn)

    def auto_zip(self, version):
        zip_path = os.path.join(self.save_dir, "MC_%s_Ready.zip" % version)
        try:
            with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
                v_dir = os.path.join(self.save_dir, version)
                if os.path.exists(v_dir):
                    for root, dirs, files in os.walk(v_dir):
                        for file in files:
                            p = os.path.join(root, file)
                            zipf.write(p, os.path.join("versions", version, os.path.relpath(p, v_dir)))
                lib_dir = os.path.join(self.save_dir, "libraries")
                if os.path.exists(lib_dir):
                    for root, dirs, files in os.walk(lib_dir):
                        for file in files:
                            p = os.path.join(root, file)
                            zipf.write(p, os.path.relpath(p, self.save_dir))
            self.last_zip_path = zip_path
        except Exception as e:
            print("打包失败:", e)

    def update_progress(self, current, total):
        self.progress['value'] = current
        self._set_status("下载中… %d / %d" % (current, total), ACCENT)

    def download_finished(self, success, fail):
        self._set_status("全部完成！已下载:%d  失败:%d" % (success, fail), OK)
        self.btn_download.paint(bg=ACCENT, fg="#FFFFFF", text="重新下载并打包", state="normal")
        self.is_downloading = False
        messagebox.showinfo("完成", "下载及打包完成！\n文件路径:\n%s\n\n你可以去【前置库】页签查看。" % self.last_zip_path)

    def reset_btn(self):
        self.btn_download.paint(bg=ACCENT, fg="#FFFFFF",
                                text="下载并打包 " + str(self.current_version), state="normal")
        self.is_downloading = False

    # ---------- 页面：前置库 ----------
    def render_library_page(self):
        canvas = tk.Canvas(self.content_frame, bg=BG, highlightthickness=0)
        scrollbar = ttk.Scrollbar(self.content_frame, orient="vertical",
                                  command=canvas.yview, style="Modern.Vertical.TScrollbar")
        scroll_frame = tk.Frame(canvas, bg=BG)
        scroll_frame.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=scroll_frame, anchor="nw", width=360)
        canvas.configure(yscrollcommand=scrollbar.set)
        canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        tk.Label(scroll_frame, text="常用 Mod 前置文件", bg=BG, fg=TEXT,
                 font=(FONT, 13, "bold")).pack(anchor="w", pady=(0, 12))

        for dep in self.dependencies:
            card = self.make_card(scroll_frame, fill="x", pady=6)
            inner = tk.Frame(card, bg=CARD, padx=16, pady=14); inner.pack(fill="x")
            tk.Label(inner, text=dep["name"], bg=CARD, fg=TEXT,
                     font=(FONT, 12, "bold")).pack(anchor="w")
            tk.Label(inner, text="文件大小：%s" % dep["size"], bg=CARD, fg=MUTED,
                     font=(FONT, 10)).pack(anchor="w", pady=(3, 10))
            ModernButton(inner, text="一键下载", bg=ACCENT, font=(FONT, 11, "bold"),
                         command=lambda d=dep: self.download_dependency(d)).pack(anchor="e", ipadx=14, ipady=4)

    def download_dependency(self, dep):
        def task():
            try:
                filename = dep["url"].split("/")[-1]
                save_path = os.path.join(self.save_dir, "mods", filename)
                os.makedirs(os.path.dirname(save_path), exist_ok=True)
                r = requests.get(dep["url"], stream=True, headers=HEADERS)
                with open(save_path, 'wb') as f:
                    for chunk in r.iter_content(8192): f.write(chunk)
                self.root.after(0, lambda: messagebox.showinfo("下载成功", "%s 已保存至:\n%s" % (dep["name"], save_path)))
            except Exception as e:
                self.root.after(0, lambda: messagebox.showerror("下载失败", str(e)))
        messagebox.showinfo("提示", "开始后台下载 %s…" % dep["name"])
        threading.Thread(target=task, daemon=True).start()

    # ---------- 页面：设置 ----------
    def render_settings_page(self):
        card = self.make_card(self.content_frame, fill="x", pady=(0, 12))
        inner = tk.Frame(card, bg=CARD, padx=18, pady=18); inner.pack(fill="x")

        tk.Label(inner, text="默认保存目录", bg=CARD, fg=TEXT,
                 font=(FONT, 13, "bold")).pack(anchor="w", pady=(0, 10))

        entry = tk.Entry(inner, bg=INPUT_BG, fg=TEXT, relief="flat",
                         font=(FONT, 11), insertbackground=ACCENT)
        entry.insert(0, self.save_dir)
        entry.pack(fill="x", pady=(0, 14), ipady=9)
        tk.Frame(inner, bg=BORDER, height=1).pack(fill="x", pady=(0, 14))

        ModernButton(inner, text="保存修改", bg=ACCENT, font=(FONT, 12, "bold"),
                     command=lambda: messagebox.showinfo("提示", "保存成功！")).pack(fill="x", ipady=8)

        about = self.make_card(self.content_frame, fill="x")
        a_inner = tk.Frame(about, bg=CARD, padx=18, pady=16); a_inner.pack(fill="x")
        tk.Label(a_inner, text="关于", bg=CARD, fg=TEXT, font=(FONT, 13, "bold")).pack(anchor="w", pady=(0, 6))
        tk.Label(a_inner, text="大肥鲸下载器 · 现代风界面\n数据源：Mojang 官方清单 + gh 加速代理",
                 bg=CARD, fg=MUTED, font=(FONT, 10), justify="left").pack(anchor="w")


if __name__ == "__main__":
    root = tk.Tk()
    app = ModernApp(root)
    root.mainloop()
