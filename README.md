<div align="center">

# 🛡️ Flora Guard

**IP-gated access control for Windows** · دسترسی به دامنه‌ها و IPهای انتخابی، فقط از طریق IP عمومی تاییدشده

`Python 3.9+` · `Windows 10/11` · `MIT`

**English** · [فارسی](README.fa.md)

</div>

## English

Flora Guard blocks a list of domains and IPs on your PC **permanently**, and opens them **only while your public IP is on your approved list**. If your IP changes (or the internet drops), access closes again automatically.

- Dark-orange UI, Persian/RTL, Vazirmatn font, system-tray background mode
- Blocks domains via the `hosts` file (incl. `www.` and IPv6) and IPs/CIDRs via Windows Firewall (outbound rule)
- Public-IP check every **1–60 s** (rotates between several IP services)
- Autostart after Windows logon (Task Scheduler, highest privileges, no UAC prompt)
- Event log, promo banner, About page with developer links, GitHub update checker

### Run from source
```bat
run.bat
```
Installs the dependencies (`customtkinter`, `pystray`, `Pillow`) and starts the app (it asks for admin rights).

### Build the .exe
```powershell
.\scripts\build.ps1
```
Output: `dist\FloraGuard.exe` (+ `.sha256`). Requires Python 3.9+ on Windows.

### Publish on GitHub
1. Edit `branding.json` (your site, Flora Space site, `github.repo` = `username/repo`).
2. `git init && git add . && git commit -m "Flora Guard 1.0.0"`, create the repo, push.
3. Tag a release: `git tag v1.0.0 && git push origin v1.0.0`
   The **Release** workflow builds `FloraGuard.exe` on GitHub and attaches it to the release.
4. Keep `APP_VERSION` in `floraguard.py` equal to the tag (without `v`) — the in-app update checker compares them.

### Branding
Everything shown in About + the banner comes from `branding.json` (kept next to the exe; a copy is bundled inside it).

### Limitations
- Needs administrator rights (hosts file + firewall).
- The `hosts` file does not stop browsers using DNS-over-HTTPS — turn that off in the browser for a strict block.
- Domains behind CDNs can also be reached by IP; add those IPs/CIDRs to the IP list if needed.
- "Exit" in the tray stops monitoring; existing rules stay until you use **Settings → حذف کامل**.
- Some antivirus products warn when the `hosts` file is modified.

## فارسی

فلورا گارد فهرستی از دامنه‌ها و IPها را روی سیستم **دائمی مسدود** می‌کند و فقط وقتی IP عمومی شما یکی از IPهای **تاییدشده** باشد دسترسی را باز می‌کند. با تغییر IP یا قطع اینترنت، دسترسی دوباره بسته می‌شود.

- **اجرا:** `run.bat` (وابستگی‌ها خودکار نصب می‌شوند) یا فایل `FloraGuard.exe` از بخش Releases
- **بار اول:** IP عمومی را ببینید، لیست‌ها را ویرایش کنید، «تایید و اعمال» را بزنید؛ برنامه به tray می‌رود و بعد از هر ورود به ویندوز خودکار اجرا می‌شود
- **ساخت exe:** `.\scripts\build.ps1`
- **برندینگ:** نام، سایت‌ها و آدرس مخزن GitHub در `branding.json`
- **مجوز:** MIT · فونت وزیرمتن با مجوز SIL OFL 1.1

## Credits
[CustomTkinter](https://github.com/TomSchimansky/CustomTkinter) (MIT) · [pystray](https://github.com/moses-palmer/pystray) (LGPL-3.0) · [Pillow](https://python-pillow.org) (HPND) · [Vazirmatn](https://github.com/rastikerdar/vazirmatn) (OFL-1.1)
