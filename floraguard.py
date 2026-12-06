"""Flora Guard - دسترسی به دامنه/IPهای تعیین‌شده فقط از طریق IP عمومی تاییدشده (Windows)."""
import sys, os, re, json, time, ctypes, subprocess, threading, socket, ipaddress, traceback, webbrowser
import urllib.request, urllib.error

APP, APP_VERSION = "FloraGuard", "1.0.0"
DATA = os.path.join(os.environ.get("ProgramData", r"C:\ProgramData"), APP)
CFG, LOG = os.path.join(DATA, "config.json"), os.path.join(DATA, "floraguard.log")
HOSTS = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "drivers", "etc", "hosts")
MARK_B, MARK_E = "# >>> FLORAGUARD BEGIN", "# <<< FLORAGUARD END"
FW_RULE, TASK, PORT, NOWIN = "FloraGuard-Block", "FloraGuard", 48653, 0x08000000
FROZEN = getattr(sys, "frozen", False)
BASE = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))

BG, SIDE, CARD, ROW, BORDER = "#0D0D0F", "#131316", "#18181C", "#1F1F24", "#2A2A30"
ORANGE, ORANGE_H, ORANGE_DIM = "#FF6A00", "#FF8A33", "#2B1B0E"
TEXT, MUTED, GREEN, RED = "#F4F4F5", "#8B8B94", "#22C55E", "#EF4444"
FONT, ICON, MONO = "Vazirmatn", "Segoe MDL2 Assets", "Consolas"
FONT_URL = "https://cdn.jsdelivr.net/gh/rastikerdar/vazirmatn@v33.003/fonts/ttf/{}"

DEFAULT = {
    "domains": [
        # --- Anthropic / Claude ---
        "claude.ai", "claude.com", "anthropic.com",
        "api.anthropic.com", "platform.claude.com", "code.claude.com",
        "downloads.claude.ai", "claudeusercontent.com", "bridge.claudeusercontent.com",
        "support.claude.com", "docs.claude.com", "console.anthropic.com",
        # --- OpenAI / ChatGPT ---
        "chatgpt.com", "ws.chatgpt.com", "openai.com",
        "chat.openai.com", "auth.openai.com", "auth0.openai.com", "setup.auth.openai.com",
        "android.chat.openai.com", "ios.chat.openai.com", "desktop.chat.openai.com",
        "tcr9i.chat.openai.com",
        "oaistatic.com", "oaiusercontent.com", "files.oaiusercontent.com",
        "oaistatsig.com", "cdn.openaimerge.com",
        "api.openai.com", "platform.openai.com", "cdn.openai.com",
    ],
    "block_ips": [],      
    "approved_ips": [],
    "configured": False,
    "interval": 30,
}

BRAND = {
    "developer": {"name": "Reza Arouzi", "role": "Developer", "site": "https://arouzi.ir"},
    "flora": {"name": "Flora Space", "tagline": "خرید و وریفای اکانت‌های هوش مصنوعی",
              "site": "https://floraspace.ir"},
    "github": {"repo": "rarouzi/FloraGuard"},
    "banner": {"title": "وریفای و خرید اکانت‌های هوش مصنوعی",
               "subtitle": "ChatGPT · Claude · Gemini و بیشتر — تحویل سریع و مطمئن", "button": "ورود به سایت"},
}


def _load_brand():
    here = os.path.dirname(sys.executable if FROZEN else os.path.abspath(__file__))
    for p in (os.path.join(here, "branding.json"), os.path.join(BASE, "branding.json")):
        try:
            with open(p, encoding="utf-8") as f:
                user = json.load(f)
            for k, v in user.items():
                BRAND[k] = {**BRAND.get(k, {}), **v} if isinstance(v, dict) else v
            return
        except Exception:
            continue


_load_brand()


def host(u):
    return re.sub(r"^https?://(www\.)?", "", u).rstrip("/")


def _vt(v):
    return tuple(int(x) for x in re.findall(r"\d+", v)[:3])


def is_admin():
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def elevate():
    """اجرای مجدد با دسترسی ادمین. مسیر اسکریپت مطلق است چون پوشه کاری بعد از UAC به System32 تغییر می‌کند."""
    if FROZEN:
        exe, args = sys.executable, sys.argv[1:]
    else:
        exe = sys.executable.replace("python.exe", "pythonw.exe")
        args = [os.path.abspath(sys.argv[0])] + sys.argv[1:]
    workdir = os.path.dirname(os.path.abspath(sys.argv[0]))
    ctypes.windll.shell32.ShellExecuteW(None, "runas", exe, " ".join(f'"{a}"' for a in args), workdir, 1)
    sys.exit()


def ensure_deps():
    if FROZEN:
        return
    need = []
    for mod, pkg in (("customtkinter", "customtkinter"), ("pystray", "pystray"), ("PIL", "pillow")):
        try:
            __import__(mod)
        except ImportError:
            need.append(pkg)
    if need:
        subprocess.check_call([sys.executable, "-m", "pip", "install", "--quiet", *need], creationflags=NOWIN)


def ensure_fonts():
    """وزیرمتن: از assets/fonts کنار برنامه، یا دانلود یک‌باره در ProgramData. در صورت شکست از Tahoma استفاده می‌شود."""
    global FONT
    ok = False
    dirs = [os.path.join(BASE, "assets", "fonts"), os.path.join(DATA, "fonts")]
    for name in ("Vazirmatn-Regular.ttf", "Vazirmatn-Bold.ttf"):
        path = next((os.path.join(d, name) for d in dirs if os.path.exists(os.path.join(d, name))), None)
        if not path:
            try:
                os.makedirs(dirs[1], exist_ok=True)
                req = urllib.request.Request(FONT_URL.format(name), headers={"User-Agent": "Mozilla/5.0"})
                with urllib.request.urlopen(req, timeout=15) as r:
                    data = r.read()
                path = os.path.join(dirs[1], name)
                with open(path, "wb") as f:
                    f.write(data)
            except Exception:
                continue
        ok = bool(ctypes.windll.gdi32.AddFontResourceExW(path, 0x10, 0)) or ok  # FR_PRIVATE
    if not ok:
        FONT = "Tahoma"


def make_icon(S=256):
    from PIL import Image, ImageDraw
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((0, 0, S - 1, S - 1), radius=int(S * .22), fill=(255, 106, 0, 255))
    p = lambda x, y: (x * S, y * S)
    d.polygon([p(.5, .17), p(.79, .28), p(.79, .53), p(.5, .83), p(.21, .53), p(.21, .28)], fill="white")
    d.polygon([p(.5, .30), p(.67, .36), p(.67, .51), p(.5, .70), p(.33, .51), p(.33, .36)], fill=(255, 106, 0, 255))
    return img


def load():
    try:
        with open(CFG, encoding="utf-8") as f:
            c = {**DEFAULT, **json.load(f)}
        c["interval"] = min(60, max(1, int(c.get("interval", 30))))
        return c
    except Exception:
        return dict(DEFAULT)


def save(c):
    os.makedirs(DATA, exist_ok=True)
    with open(CFG, "w", encoding="utf-8") as f:
        json.dump(c, f, ensure_ascii=False, indent=2)


def run(args):
    return subprocess.run(args, capture_output=True, text=True, creationflags=NOWIN)


def read_hosts():
    with open(HOSTS, encoding="utf-8", errors="ignore") as f:
        return f.read()


def strip_block(text):
    out, skip = [], False
    for line in text.splitlines():
        s = line.strip()
        if s == MARK_B:
            skip = True
        elif s == MARK_E:
            skip = False
        elif not skip:
            out.append(line)
    return "\n".join(out).rstrip() + "\n"


def write_hosts(text):
    try:
        os.chmod(HOSTS, 0o666)
    except Exception:
        pass
    with open(HOSTS, "w", encoding="utf-8", newline="\r\n") as f:
        f.write(text)
    run(["ipconfig", "/flushdns"])


def fw_clear():
    run(["netsh", "advfirewall", "firewall", "delete", "rule", f"name={FW_RULE}"])


def fw_block(ips):
    fw_clear()
    if ips:
        run(["netsh", "advfirewall", "firewall", "add", "rule", f"name={FW_RULE}", "dir=out",
             "action=block", f"remoteip={','.join(ips)}", "enable=yes"])


def apply(cfg, want):
    base = strip_block(read_hosts())
    if want == "blocked":
        lines = [MARK_B]
        for d in cfg["domains"]:
            for h in (d, "www." + d):
                lines += [f"0.0.0.0 {h}", f":: {h}"]
        lines.append(MARK_E)
        base = base.rstrip() + "\n\n" + "\n".join(lines) + "\n"
        fw_block(cfg["block_ips"])
    else:
        fw_clear()
    if base != read_hosts():
        write_hosts(base)


def remove_all():
    fw_clear()
    write_hosts(strip_block(read_hosts()))


_rot = [0]


def get_ip():
    urls = ["https://api.ipify.org", "https://icanhazip.com", "https://ifconfig.me/ip", "https://api64.ipify.org"]
    _rot[0] = (_rot[0] + 1) % len(urls) 
    for u in urls[_rot[0]:] + urls[:_rot[0]]:
        try:
            req = urllib.request.Request(u, headers={"User-Agent": "curl/8.0"})
            with urllib.request.urlopen(req, timeout=4) as r:
                ip = r.read().decode().strip()
            ipaddress.ip_address(ip)
            return ip
        except Exception:
            continue
    return None


def autostart_on():
    if FROZEN:
        exe, arg = sys.executable, "--background"
    else:
        exe = sys.executable.replace("python.exe", "pythonw.exe")
        arg = f'"{os.path.abspath(sys.argv[0])}" --background'
    ps = (
        "$u=\"$env:USERDOMAIN\\$env:USERNAME\";"
        f"$a=New-ScheduledTaskAction -Execute '{exe}' -Argument '{arg}';"
        "$t=New-ScheduledTaskTrigger -AtLogOn -User $u;"
        "$s=New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries "
        "-ExecutionTimeLimit (New-TimeSpan -Seconds 0) -StartWhenAvailable;"
        "$p=New-ScheduledTaskPrincipal -UserId $u -LogonType Interactive -RunLevel Highest;"
        f"Register-ScheduledTask -TaskName {TASK} -Action $a -Trigger $t -Settings $s -Principal $p -Force"
    )
    run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps])


def autostart_off():
    run(["schtasks", "/delete", "/tn", TASK, "/f"])


def autostart_exists():
    return run(["schtasks", "/query", "/tn", TASK]).returncode == 0


def norm_domain(d):
    d = d.strip().lower()
    for p in ("http://", "https://"):
        if d.startswith(p):
            d = d[len(p):]
    d = d.split("/")[0]
    if d.startswith("www."):
        d = d[4:]
    if not d or " " in d or "." not in d:
        raise ValueError("دامنه نامعتبر است (مثال: example.com)")
    return d


def norm_ip_or_cidr(v):
    try:
        v = v.strip()
        return str(ipaddress.ip_network(v, strict=False)) if "/" in v else str(ipaddress.ip_address(v))
    except ValueError:
        raise ValueError("IP یا CIDR نامعتبر است (مثال: 1.2.3.4 یا 1.2.3.0/24)")


def norm_ip(v):
    try:
        return str(ipaddress.ip_address(v.strip()))
    except ValueError:
        raise ValueError("IP نامعتبر است (مثال: 1.2.3.4)")


class Engine(threading.Thread):
    def __init__(self):
        super().__init__(daemon=True)
        self.wake, self.ip, self.state, self.applied = threading.Event(), None, "starting", None
        self.n, self.err, self.last, self.logs = 0, "", None, []
        self._pip = object()

    def log(self, msg):
        line = f"{time.strftime('%H:%M:%S')}  {msg}"
        self.logs = (self.logs + [line])[-500:]
        try:
            os.makedirs(DATA, exist_ok=True)
            if os.path.exists(LOG) and os.path.getsize(LOG) > 512_000:
                os.remove(LOG)
            with open(LOG, "a", encoding="utf-8") as f:
                f.write(time.strftime("%Y-%m-%d ") + line + "\n")
        except Exception:
            pass

    def force(self):
        self.applied = None
        self.wake.set()

    def run(self):
        self.log("برنامه شروع به کار کرد")
        while True:
            cfg = load()
            self.ip = get_ip()
            self.last = time.time()
            if self.ip != self._pip:
                self.log(f"IP عمومی: {self.ip or 'نامشخص (آفلاین)'}")
                self._pip = self.ip
            if cfg["configured"]:
                want = "open" if (self.ip and self.ip in cfg["approved_ips"]) else "blocked"
                if want != self.applied or self.n % 10 == 0:
                    try:
                        apply(cfg, want)
                        if want != self.applied:
                            self.log("دسترسی باز شد" if want == "open" else "دسترسی مسدود شد")
                        self.applied, self.err = want, ""
                    except Exception as e:
                        self.err = str(e)
                        self.log(f"خطا در اعمال: {e}")
                self.state = want
            else:
                self.state = "unconfigured"
            self.n += 1
            self.wake.wait(cfg["interval"])
            self.wake.clear()


if __name__ == "__main__" and os.name == "nt":
    if not is_admin():
        elevate()
    ensure_deps()
try:
    import customtkinter as ctk
except Exception:
    os.makedirs(DATA, exist_ok=True)
    with open(os.path.join(DATA, "crash.log"), "a", encoding="utf-8") as _f:
        _f.write(traceback.format_exc() + "\n")
    raise


def F(size=13, bold=False, family=None):
    return ctk.CTkFont(family=family or FONT, size=size, weight="bold" if bold else "normal")


def lbl(m, text, size=13, bold=False, color=TEXT, anchor="e", **kw):
    return ctk.CTkLabel(m, text=text, font=F(size, bold), text_color=color, anchor=anchor,
                        justify="right" if anchor == "e" else "left", **kw)


def ilbl(m, glyph, size=18, color=MUTED, **kw):
    return ctk.CTkLabel(m, text=glyph, font=F(size, family=ICON), text_color=color, **kw)


def card(m, **kw):
    return ctk.CTkFrame(m, fg_color=CARD, corner_radius=14, border_width=1, border_color=BORDER, **kw)


def btn(m, text, cmd, primary=False, danger=False, w=120, h=38):
    fg = ORANGE if primary else ("#3A1515" if danger else ROW)
    hv = ORANGE_H if primary else ("#5A1D1D" if danger else BORDER)
    return ctk.CTkButton(m, text=text, command=cmd, width=w, height=h, corner_radius=10, font=F(12, True),
                         fg_color=fg, hover_color=hv, text_color="#111" if primary else (RED if danger else TEXT))


def dark_titlebar(win):
    try:
        hwnd = ctypes.windll.user32.GetParent(win.winfo_id())
        v = ctypes.c_int(1)
        ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(v), 4)
    except Exception:
        pass


def dialog(root, title, msg, confirm=True, danger=False):
    d = ctk.CTkToplevel(root)
    d.title(title)
    d.geometry("460x230")
    d.resizable(False, False)
    d.configure(fg_color=CARD)
    d.transient(root)
    res = {"v": False}

    def done(v):
        res["v"] = v
        d.destroy()

    lbl(d, title, 17, True).pack(fill="x", padx=26, pady=(24, 6))
    ctk.CTkLabel(d, text=msg, font=F(12), text_color=MUTED, anchor="e", justify="right",
                 wraplength=405).pack(fill="x", padx=26)
    row = ctk.CTkFrame(d, fg_color="transparent")
    row.pack(side="bottom", fill="x", padx=26, pady=22)
    btn(row, "تایید" if confirm else "باشه", lambda: done(True), primary=not danger, danger=danger,
        w=100).pack(side="right")
    if confirm:
        btn(row, "انصراف", lambda: done(False), w=100).pack(side="right", padx=8)
    d.protocol("WM_DELETE_WINDOW", lambda: done(False))
    d.after(120, lambda: (d.grab_set(), d.focus_force(), dark_titlebar(d)))
    root.wait_window(d)
    return res["v"]


class Nav(ctk.CTkFrame):
    def __init__(self, m, icon, text, cmd):
        super().__init__(m, fg_color="transparent", corner_radius=10, height=44, cursor="hand2")
        self.pack_propagate(False)
        self.active = False
        self.i = ilbl(self, icon, 16, MUTED)
        self.i.pack(side="right", padx=(6, 16), anchor="center")
        self.t = lbl(self, text, 13, color=MUTED)
        self.t.pack(side="right", anchor="center")
        for w in (self, self.i, self.t):
            w.bind("<Button-1>", lambda e: cmd())
            w.bind("<Enter>", lambda e: not self.active and self.configure(fg_color=ROW))
            w.bind("<Leave>", lambda e: not self.active and self.configure(fg_color="transparent"))

    def set(self, on):
        self.active = on
        self.configure(fg_color=ORANGE_DIM if on else "transparent")
        self.i.configure(text_color=ORANGE if on else MUTED)
        self.t.configure(text_color=TEXT if on else MUTED)


class ListEditor(ctk.CTkFrame):
    def __init__(self, m, title, hint, icon, validate, placeholder):
        super().__init__(m, fg_color=CARD, corner_radius=14, border_width=1, border_color=BORDER)
        self.validate, self.items = validate, []
        head = ctk.CTkFrame(self, fg_color="transparent")
        head.pack(fill="x", padx=18, pady=(16, 2))
        ilbl(head, icon, 18, ORANGE).pack(side="right", padx=(8, 0))
        lbl(head, title, 15, True).pack(side="right")
        self.cnt = lbl(head, "0", 12, MUTED, anchor="w")
        self.cnt.pack(side="left")
        lbl(self, hint, 11, MUTED).pack(fill="x", padx=18)
        row = ctk.CTkFrame(self, fg_color="transparent")
        row.pack(fill="x", padx=18, pady=(12, 2))
        btn(row, "افزودن", self.add, primary=True, w=84, h=36).pack(side="left")
        self.ent = ctk.CTkEntry(row, height=36, font=F(13, family=MONO), fg_color=BG, border_color=BORDER,
                                text_color=TEXT, placeholder_text=placeholder, justify="left")
        self.ent.pack(side="right", fill="x", expand=True, padx=(0, 8))
        self.ent.bind("<Return>", lambda e: self.add())
        self.err = lbl(self, "", 11, RED)
        self.err.pack(fill="x", padx=18)
        self.sc = ctk.CTkScrollableFrame(self, fg_color="transparent", scrollbar_button_color=BORDER,
                                         scrollbar_button_hover_color=ORANGE)
        self.sc.pack(fill="both", expand=True, padx=10, pady=(2, 12))

    def set_items(self, items):
        self.items = list(dict.fromkeys(items))
        self.refresh()

    def add_value(self, v):
        if v not in self.items:
            self.items.append(v)
            self.refresh()

    def add(self):
        try:
            v = self.validate(self.ent.get())
        except ValueError as e:
            self.err.configure(text=str(e))
            return
        self.err.configure(text="")
        self.ent.delete(0, "end")
        self.add_value(v)

    def remove(self, v):
        self.items.remove(v)
        self.refresh()

    def refresh(self):
        for w in self.sc.winfo_children():
            w.destroy()
        self.cnt.configure(text=f"{len(self.items)} مورد")
        if not self.items:
            lbl(self.sc, "موردی وجود ندارد", 12, MUTED, anchor="center").pack(pady=24)
        for it in self.items:
            r = ctk.CTkFrame(self.sc, fg_color=ROW, corner_radius=8, height=38)
            r.pack(fill="x", pady=3, padx=4)
            r.pack_propagate(False)
            ctk.CTkLabel(r, text=it, font=F(13, family=MONO), anchor="w").pack(side="left", padx=12)
            ctk.CTkButton(r, text="\uE74D", font=F(13, family=ICON), width=32, height=28, fg_color="transparent",
                          hover_color="#3A1515", text_color=MUTED, corner_radius=6,
                          command=lambda x=it: self.remove(x)).pack(side="right", padx=6)


class App:
    def __init__(self, background, srv):
        self.srv = srv
        ctk.set_appearance_mode("dark")
        self.root = ctk.CTk(fg_color=BG)
        self.root.title("Flora Guard")
        self.root.geometry("1060x740")
        self.root.minsize(940, 660)
        self.root.protocol("WM_DELETE_WINDOW", self.hide)
        self.eng, self._prefilled = Engine(), False
        os.makedirs(DATA, exist_ok=True)
        self.ico = os.path.join(DATA, "floraguard.ico")
        make_icon().save(self.ico, format="ICO", sizes=[(16, 16), (32, 32), (48, 48), (256, 256)])
        self.root.after(300, lambda: (self.root.iconbitmap(self.ico), dark_titlebar(self.root)))

        self.root.grid_columnconfigure(0, weight=1)
        self.root.grid_rowconfigure(0, weight=1)
        self.build_sidebar()
        self.build_content()
        self.load_into_ui()
        self.tray()
        self.eng.start()
        threading.Thread(target=self.server, daemon=True).start()
        self.poll()
        self.show_page("dash")
        self.root.after(8000, lambda: self.check_update(silent=True))
        if background and load()["configured"]:
            self.root.withdraw()

    def build_sidebar(self):
        sb = ctk.CTkFrame(self.root, fg_color=SIDE, corner_radius=0, width=240, border_width=0)
        sb.grid(row=0, column=1, sticky="ns")
        sb.pack_propagate(False)
        logo = ctk.CTkFrame(sb, fg_color="transparent")
        logo.pack(fill="x", padx=20, pady=(26, 22))
        img = ctk.CTkImage(make_icon(128), size=(42, 42))
        ctk.CTkLabel(logo, image=img, text="").pack(side="right")
        tcol = ctk.CTkFrame(logo, fg_color="transparent")
        tcol.pack(side="right", padx=12)
        ctk.CTkLabel(tcol, text="Flora Guard", font=F(18, True), anchor="e").pack(anchor="e")
        lbl(tcol, "کنترل دسترسی مبتنی بر IP", 10, MUTED).pack(anchor="e")
        self.navs = {}
        for key, icon, text in (("dash", "\uE80F", "داشبورد"), ("rules", "\uE774", "دامنه‌ها و IPهای محدود"),
                                ("approved", "\uE8FB", "IPهای تاییدشده"), ("logs", "\uE81C", "گزارش رویدادها"),
                                ("settings", "\uE713", "تنظیمات"), ("about", "\uE946", "درباره و توسعه‌دهندگان")):
            n = Nav(sb, icon, text, lambda k=key: self.show_page(k))
            n.pack(fill="x", padx=14, pady=2)
            self.navs[key] = n
        foot = ctk.CTkFrame(sb, fg_color="transparent")
        foot.pack(side="bottom", fill="x", padx=20, pady=18)
        self.dot = lbl(foot, "● ...", 11, MUTED)
        self.dot.pack(fill="x")
        lbl(foot, f"نسخه {APP_VERSION}", 10, MUTED).pack(fill="x")

    def build_content(self):
        c = ctk.CTkFrame(self.root, fg_color="transparent")
        c.grid(row=0, column=0, sticky="nsew", padx=28, pady=22)
        c.grid_columnconfigure(0, weight=1)
        c.grid_rowconfigure(1, weight=1)
        top = ctk.CTkFrame(c, fg_color="transparent")
        top.grid(row=0, column=0, sticky="ew", pady=(0, 16))
        self.title = lbl(top, "", 24, True)
        self.title.pack(side="right")
        btn(top, "تایید و اعمال", self.apply_cfg, primary=True, w=140, h=40).pack(side="left")
        self.flash_l = lbl(top, "", 12, GREEN, anchor="w")
        self.flash_l.pack(side="left", padx=14)
        self.upd_l = lbl(top, "", 12, ORANGE_H, anchor="w")
        self.upd_l.pack(side="left")
        self.upd_l.bind("<Button-1>", lambda e: self.open(self.releases_url()))
        host_f = ctk.CTkFrame(c, fg_color="transparent")
        host_f.grid(row=1, column=0, sticky="nsew")
        host_f.grid_columnconfigure(0, weight=1)
        host_f.grid_rowconfigure(0, weight=1)
        self.pages = {k: ctk.CTkFrame(host_f, fg_color="transparent") for k in self.navs}
        for p in self.pages.values():
            p.grid(row=0, column=0, sticky="nsew")
        self.page_dash(self.pages["dash"])
        self.page_rules(self.pages["rules"])
        self.page_approved(self.pages["approved"])
        self.page_logs(self.pages["logs"])
        self.page_settings(self.pages["settings"])
        self.page_about(self.pages["about"])
        self.titles = {"dash": "داشبورد", "rules": "دامنه‌ها و IPهای محدود", "approved": "IPهای تاییدشده",
                       "logs": "گزارش رویدادها", "settings": "تنظیمات", "about": "درباره و توسعه‌دهندگان"}

    def show_page(self, k):
        self.pages[k].tkraise()
        self.title.configure(text=self.titles[k])
        for n, w in self.navs.items():
            w.set(n == k)

    def open(self, url):
        webbrowser.open(url)

    def releases_url(self):
        return f"https://github.com/{BRAND['github']['repo']}/releases/latest"

    def page_dash(self, p):
        p.grid_columnconfigure((0, 1, 2, 3), weight=1, uniform="s")
        self.hero = card(p)
        self.hero.grid(row=0, column=0, columnspan=4, sticky="ew")
        self.circle = ctk.CTkFrame(self.hero, width=68, height=68, corner_radius=34, fg_color=ROW)
        self.circle.pack(side="right", padx=24, pady=20)
        self.circle.pack_propagate(False)
        self.h_icon = ilbl(self.circle, "\uE895", 28, MUTED)
        self.h_icon.place(relx=.5, rely=.5, anchor="center")
        col = ctk.CTkFrame(self.hero, fg_color="transparent")
        col.pack(side="right", fill="x", expand=True)
        self.h_title = lbl(col, "...", 22, True)
        self.h_title.pack(fill="x", pady=(24, 2))
        self.h_desc = lbl(col, "", 12, MUTED)
        self.h_desc.pack(fill="x")
        btn(self.hero, "بررسی مجدد", self.eng.force, w=110).pack(side="left", padx=24)

        ipc = card(p)
        ipc.grid(row=1, column=0, columnspan=4, sticky="ew", pady=12)
        lbl(ipc, "IP عمومی شما", 12, MUTED).pack(fill="x", padx=24, pady=(16, 0))
        r = ctk.CTkFrame(ipc, fg_color="transparent")
        r.pack(fill="x", padx=24, pady=(2, 16))
        self.ip_l = ctk.CTkLabel(r, text="—", font=F(26, True, MONO), anchor="w", text_color=ORANGE)
        self.ip_l.pack(side="left")
        btn(r, "کپی", self.copy_ip, w=70, h=34).pack(side="right")
        self.stats = {}
        for i, (key, text, icon) in enumerate((("dom", "دامنه محدود", "\uE774"), ("blk", "IP محدود", "\uE72E"),
                                               ("apr", "IP تاییدشده", "\uE8FB"), ("chk", "آخرین بررسی", "\uE81C"))):
            c = card(p)
            c.grid(row=2, column=3 - i, sticky="ew", padx=(0 if i == 3 else 7, 0 if i == 0 else 7))
            ilbl(c, icon, 16, ORANGE).pack(anchor="e", padx=18, pady=(14, 0))
            v = lbl(c, "0", 22, True)
            v.pack(fill="x", padx=18)
            lbl(c, text, 11, MUTED).pack(fill="x", padx=18, pady=(0, 14))
            self.stats[key] = v
        self.banner = ctk.CTkFrame(p, fg_color=ORANGE_DIM, corner_radius=14, border_width=1, border_color=ORANGE)
        self.banner.grid(row=3, column=0, columnspan=4, sticky="ew", pady=(12, 0))
        lbl(self.banner, "راه‌اندازی اولیه: لیست‌ها را بررسی/ویرایش کنید، سپس «تایید و اعمال» را بزنید. "
            "IP فعلی به‌صورت خودکار به تاییدشده‌ها اضافه شده است.", 12, ORANGE_H,
            wraplength=720).pack(fill="x", padx=20, pady=12)
        self.ad_banner(p, 4)

    def ad_banner(self, p, row):
        b, fl = BRAND["banner"], BRAND["flora"]
        ad = ctk.CTkFrame(p, fg_color=ORANGE, corner_radius=14)
        ad.grid(row=row, column=0, columnspan=4, sticky="ew", pady=(12, 0))
        dk = "#170B02"
        ico = ctk.CTkFrame(ad, width=52, height=52, corner_radius=26, fg_color=dk)
        ico.pack(side="right", padx=20, pady=16)
        ico.pack_propagate(False)
        ilbl(ico, "\uE774", 20, ORANGE).place(relx=.5, rely=.5, anchor="center")
        col = ctk.CTkFrame(ad, fg_color="transparent")
        col.pack(side="right", fill="x", expand=True)
        lbl(col, f"تبلیغات  ·  {fl['name']}", 10, color="#5A2A00").pack(fill="x", pady=(14, 0))
        lbl(col, b["title"], 16, True, dk).pack(fill="x")
        lbl(col, f"{b['subtitle']}   |   {host(fl['site'])}", 11, color="#3D1C00").pack(fill="x", pady=(0, 14))
        ctk.CTkButton(ad, text=b["button"], width=120, height=38, corner_radius=10, font=F(12, True),
                      fg_color=dk, hover_color="#2E1707", text_color="white",
                      command=lambda: self.open(fl["site"])).pack(side="left", padx=20)

    def page_rules(self, p):
        p.grid_columnconfigure((0, 1), weight=1, uniform="r")
        p.grid_rowconfigure(0, weight=1)
        self.ed_blk = ListEditor(p, "IPهای محدود", "IP یا CIDR - فایروال ویندوز", "\uE72E", norm_ip_or_cidr, "203.0.113.10")
        self.ed_blk.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        self.ed_dom = ListEditor(p, "دامنه‌های محدود", "www و IPv6 به‌صورت خودکار پوشش داده می‌شود", "\uE774",
                                 norm_domain, "example.com")
        self.ed_dom.grid(row=0, column=1, sticky="nsew", padx=(8, 0))

    def page_approved(self, p):
        p.grid_columnconfigure(0, weight=1)
        p.grid_rowconfigure(1, weight=1)
        top = ctk.CTkFrame(p, fg_color="transparent")
        top.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        lbl(top, "فقط وقتی IP عمومی شما یکی از این‌هاست، دسترسی باز می‌شود.", 12, MUTED).pack(side="right")
        btn(top, "افزودن IP فعلی", self.add_current, w=130, h=34).pack(side="left")
        self.ed_apr = ListEditor(p, "IPهای تاییدشده", "با تغییر IP، دسترسی خودکار بسته می‌شود", "\uE8FB", norm_ip, "198.51.100.7")
        self.ed_apr.grid(row=1, column=0, sticky="nsew")

    def page_logs(self, p):
        p.grid_columnconfigure(0, weight=1)
        p.grid_rowconfigure(0, weight=1)
        self.logbox = ctk.CTkTextbox(p, fg_color=CARD, border_width=1, border_color=BORDER, corner_radius=14,
                                     font=F(12, family=MONO), text_color=TEXT, state="disabled")
        self.logbox.grid(row=0, column=0, sticky="nsew")
        self._loglen = -1

    def page_settings(self, p):
        p.grid_columnconfigure(0, weight=1)
        c1 = card(p)
        c1.grid(row=0, column=0, sticky="ew")
        top = ctk.CTkFrame(c1, fg_color="transparent")
        top.pack(fill="x", padx=22, pady=(18, 0))
        lbl(top, "بازه‌ی بررسی IP عمومی", 14, True).pack(side="right")
        self.ivl_l = lbl(top, "", 14, True, ORANGE, anchor="w")
        self.ivl_l.pack(side="left")
        lbl(c1, "از ۱ تا ۶۰ ثانیه؛ هر چند ثانیه یک‌بار IP بررسی شود", 11, MUTED).pack(fill="x", padx=22)
        self.sl = ctk.CTkSlider(c1, from_=1, to=60, number_of_steps=59, progress_color=ORANGE, button_color=ORANGE,
                                button_hover_color=ORANGE_H, fg_color=BORDER, command=self.on_slider)
        self.sl.set(load()["interval"])
        self.sl.pack(fill="x", padx=22, pady=(12, 2))
        self.sl.bind("<ButtonRelease-1>", lambda e: self.set_interval(self.sl.get()))
        self.ivl_hint = lbl(c1, "", 11, MUTED)
        self.ivl_hint.pack(fill="x", padx=22, pady=(0, 16))
        self.on_slider(self.sl.get())

        c2 = card(p)
        c2.grid(row=1, column=0, sticky="ew", pady=14)
        r = ctk.CTkFrame(c2, fg_color="transparent")
        r.pack(fill="x", padx=22, pady=18)
        col = ctk.CTkFrame(r, fg_color="transparent")
        col.pack(side="right")
        lbl(col, "اجرای خودکار با ویندوز", 14, True).pack(fill="x")
        lbl(col, "اجرا در پس‌زمینه بعد از ورود به ویندوز (با دسترسی ادمین)", 11, MUTED).pack(fill="x")
        self.sw = ctk.CTkSwitch(r, text="", progress_color=ORANGE, button_color=TEXT, fg_color=BORDER,
                                command=self.toggle_autostart)
        self.sw.pack(side="left")
        if autostart_exists():
            self.sw.select()
        c3 = card(p)
        c3.grid(row=2, column=0, sticky="ew")
        r = ctk.CTkFrame(c3, fg_color="transparent")
        r.pack(fill="x", padx=22, pady=18)
        col = ctk.CTkFrame(r, fg_color="transparent")
        col.pack(side="right")
        lbl(col, "حذف کامل", 14, True, RED).pack(fill="x")
        lbl(col, "برداشتن همه محدودیت‌ها و حذف اجرای خودکار", 11, MUTED).pack(fill="x")
        btn(r, "حذف و بازگردانی", self.uninstall, danger=True, w=140).pack(side="left")

    def link_card(self, p, row, icon, title, sub, buttons):
        c = card(p)
        c.grid(row=row, column=0, sticky="ew", pady=4)
        b = ctk.CTkFrame(c, width=46, height=46, corner_radius=23, fg_color=ORANGE_DIM)
        b.pack(side="right", padx=20, pady=16)
        b.pack_propagate(False)
        ilbl(b, icon, 18, ORANGE).place(relx=.5, rely=.5, anchor="center")
        col = ctk.CTkFrame(c, fg_color="transparent")
        col.pack(side="right", fill="x", expand=True)
        lbl(col, title, 14, True).pack(fill="x", pady=(16, 0))
        lbl(col, sub, 11, MUTED).pack(fill="x", pady=(0, 14))
        for i, (text, cmd) in enumerate(buttons):
            btn(c, text, cmd, w=130, h=34).pack(side="left", padx=(20 if i == 0 else 0, 10))

    def page_about(self, p):
        p.grid_columnconfigure(0, weight=1)
        hero = card(p)
        hero.grid(row=0, column=0, sticky="ew")
        ctk.CTkLabel(hero, image=ctk.CTkImage(make_icon(160), size=(64, 64)), text="").pack(side="right", padx=24, pady=22)
        col = ctk.CTkFrame(hero, fg_color="transparent")
        col.pack(side="right", fill="x", expand=True)
        ctk.CTkLabel(col, text=f"Flora Guard  v{APP_VERSION}", font=F(20, True), anchor="e").pack(fill="x", pady=(26, 0))
        lbl(col, "دسترسی به دامنه‌ها و IPهای انتخابی فقط از طریق IP عمومی تاییدشده.", 12, MUTED).pack(fill="x")
        lbl(p, "توسعه‌دهندگان و لینک‌ها", 14, True).grid(row=1, column=0, sticky="ew", pady=(18, 8))
        dv, fl, gh = BRAND["developer"], BRAND["flora"], BRAND["github"]
        self.link_card(p, 2, "\uE77B", f"{dv['name']}  ·  {dv['role']}", f"وب‌سایت: {host(dv['site'])}",
                       [("وب‌سایت من", lambda: self.open(dv["site"]))])
        self.link_card(p, 3, "\uE774", f"{fl['name']}  ·  {fl['tagline']}", f"وب‌سایت: {host(fl['site'])}",
                       [("ورود به سایت", lambda: self.open(fl["site"]))])
        repo_url = f"https://github.com/{gh['repo']}"
        self.link_card(p, 4, "\uE943", "GitHub  ·  بروزرسانی برنامه", repo_url,
                       [("بررسی بروزرسانی", self.check_update), ("مشاهده مخزن", lambda: self.open(repo_url))])
        lbl(p, "کتابخانه‌ها و مجوزها", 14, True).grid(row=10, column=0, sticky="ew", pady=(18, 6))
        lbl(p, "CustomTkinter (MIT) · pystray (LGPL-3.0) · Pillow (HPND) · فونت وزیرمتن (SIL OFL 1.1) · آیکون‌ها: Segoe MDL2 Assets",
            11, MUTED, wraplength=700).grid(row=11, column=0, sticky="ew")

    def load_into_ui(self):
        cfg = load()
        self.ed_dom.set_items(cfg["domains"])
        self.ed_blk.set_items(cfg["block_ips"])
        self.ed_apr.set_items(cfg["approved_ips"])

    def flash(self, text, color=GREEN):
        self.flash_l.configure(text=text, text_color=color)
        self.root.after(3500, lambda: self.flash_l.configure(text=""))

    def check_update(self, silent=False):
        repo = BRAND["github"]["repo"]
        if "YOUR-USERNAME" in repo:
            if not silent:
                self.flash("آدرس مخزن GitHub در branding.json تنظیم نشده است", RED)
            return

        def work():
            try:
                req = urllib.request.Request(f"https://api.github.com/repos/{repo}/releases/latest",
                                             headers={"User-Agent": APP, "Accept": "application/vnd.github+json"})
                with urllib.request.urlopen(req, timeout=8) as r:
                    tag = json.load(r)["tag_name"]
                self.root.after(0, lambda: self.on_update(_vt(tag) > _vt(APP_VERSION), tag, silent))
            except urllib.error.HTTPError as e:
                msg = "هنوز نسخه‌ای در GitHub منتشر نشده است" if e.code == 404 else "خطا در بررسی بروزرسانی"
                if not silent:
                    self.root.after(0, lambda: self.flash(msg, RED))
            except Exception:
                if not silent:
                    self.root.after(0, lambda: self.flash("خطا در اتصال به GitHub", RED))

        threading.Thread(target=work, daemon=True).start()

    def on_update(self, new, tag, silent):
        if new:
            self.upd_l.configure(text=f"⬆ نسخه {tag} موجود است")
            if not silent and dialog(self.root, "بروزرسانی", f"نسخه {tag} در GitHub منتشر شده است. صفحه دانلود باز شود؟"):
                self.open(self.releases_url())
        elif not silent:
            self.flash("نسخه شما بروز است")

    def copy_ip(self):
        if self.eng.ip:
            self.root.clipboard_clear()
            self.root.clipboard_append(self.eng.ip)
            self.flash("IP کپی شد")

    def add_current(self):
        if self.eng.ip:
            self.ed_apr.add_value(self.eng.ip)
        else:
            self.flash("IP فعلی در دسترس نیست", RED)

    def apply_cfg(self):
        dom, blk, apr = self.ed_dom.items, self.ed_blk.items, self.ed_apr.items
        if not apr:
            dialog(self.root, "خطا", "حداقل یک IP تاییدشده لازم است.", confirm=False)
            return
        cfg = load()
        if not cfg["configured"]:
            if not dialog(self.root, "تایید نهایی",
                          "از این پس دسترسی به دامنه‌ها و IPهای فهرست‌شده به‌طور دائمی بسته می‌شود و فقط با IP تاییدشده "
                          f"({', '.join(apr)}) باز خواهد بود. برنامه بعد از هر ریستارت خودکار اجرا می‌شود. ادامه می‌دهید؟"):
                return
            autostart_on()
            self.sw.select()
            self.eng.log("پیکربندی اولیه تایید شد و اجرای خودکار فعال شد")
        cfg.update(domains=list(dom), block_ips=list(blk), approved_ips=list(apr), configured=True)
        save(cfg)
        self.eng.log("تنظیمات ذخیره و اعمال شد")
        self.eng.force()
        self.flash("✓ تنظیمات اعمال شد")
        self.show_page("dash")

    def on_slider(self, v):
        v = int(round(v))
        self.ivl_l.configure(text=f"{v} ثانیه")
        self.ivl_hint.configure(text="بازه‌ی خیلی کوتاه درخواست زیادی به سرویس‌های تشخیص IP می‌فرستد." if v < 5 else "")

    def set_interval(self, v):
        cfg = load()
        cfg["interval"] = int(round(v))
        save(cfg)
        self.eng.wake.set()

    def toggle_autostart(self):
        autostart_on() if self.sw.get() else autostart_off()

    def uninstall(self):
        if dialog(self.root, "حذف کامل", "همه محدودیت‌ها و اجرای خودکار حذف شود؟", danger=True):
            remove_all()
            autostart_off()
            self.sw.deselect()
            cfg = load()
            cfg["configured"] = False
            save(cfg)
            self._prefilled = False
            self.eng.log("همه محدودیت‌ها و اجرای خودکار حذف شد")
            self.eng.force()

    STATES = {
        "open": ("\uE785", GREEN, "دسترسی باز است", "به IP تاییدشده متصل هستید"),
        "blocked": ("\uE72E", RED, "دسترسی مسدود است", "IP فعلی در فهرست تاییدشده‌ها نیست"),
        "unconfigured": ("\uE7BA", ORANGE, "در انتظار تایید شما", "هنوز محدودیتی اعمال نشده است"),
        "starting": ("\uE895", MUTED, "در حال راه‌اندازی...", ""),
    }

    def poll(self):
        e, cfg = self.eng, load()
        ic, col, title, desc = self.STATES[e.state]
        if e.state == "blocked" and not e.ip:
            desc = "اتصال اینترنت برقرار نیست؛ برای امنیت مسدود ماند"
        if e.err:
            desc = "خطا: " + e.err
        self.h_icon.configure(text=ic, text_color=col)
        self.circle.configure(fg_color=ORANGE_DIM if e.state == "unconfigured" else ROW)
        self.h_title.configure(text=title, text_color=col if e.state != "starting" else TEXT)
        self.h_desc.configure(text=desc)
        self.ip_l.configure(text=e.ip or "نامشخص")
        self.stats["dom"].configure(text=str(len(cfg["domains"])))
        self.stats["blk"].configure(text=str(len(cfg["block_ips"])))
        self.stats["apr"].configure(text=str(len(cfg["approved_ips"])))
        self.stats["chk"].configure(text=time.strftime("%H:%M:%S", time.localtime(e.last)) if e.last else "—")
        self.dot.configure(text="● " + title, text_color=col)
        if cfg["configured"]:
            self.banner.grid_remove()
        else:
            self.banner.grid()
            if e.ip and not self._prefilled and not self.ed_apr.items:
                self.ed_apr.add_value(e.ip)
                self._prefilled = True
        if len(e.logs) != self._loglen:
            self._loglen = len(e.logs)
            self.logbox.configure(state="normal")
            self.logbox.delete("1.0", "end")
            self.logbox.insert("1.0", "\n".join(reversed(e.logs)))
            self.logbox.configure(state="disabled")
        self.root.after(1500, self.poll)

    def tray(self):
        import pystray
        menu = pystray.Menu(pystray.MenuItem("نمایش", lambda: self.root.after(0, self.show), default=True),
                            pystray.MenuItem("خروج", lambda: self.root.after(0, self.quit)))
        self.icon = pystray.Icon(APP, make_icon(64), "Flora Guard", menu)
        self.icon.run_detached()

    def show(self):
        self.root.deiconify()
        self.root.lift()
        self.root.focus_force()

    def hide(self):
        self.root.withdraw()

    def quit(self):
        self.icon.stop()
        os._exit(0) 

    def server(self):
        while True:
            c, _ = self.srv.accept()
            c.close()
            self.root.after(0, self.show)

    def run(self):
        self.root.mainloop()


def main():
    if os.name != "nt":
        sys.exit("این برنامه فقط برای ویندوز است.")
    srv = socket.socket()
    try:
        srv.bind(("127.0.0.1", PORT))
        srv.listen(1)
    except OSError: 
        try:
            socket.create_connection(("127.0.0.1", PORT), timeout=2).close()
        finally:
            sys.exit()
    ensure_fonts()
    app = App("--background" in sys.argv, srv)
    app.run()


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except Exception:
        os.makedirs(DATA, exist_ok=True)
        with open(os.path.join(DATA, "crash.log"), "a", encoding="utf-8") as f:
            f.write(traceback.format_exc() + "\n")
        raise
