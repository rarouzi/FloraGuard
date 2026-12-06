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
