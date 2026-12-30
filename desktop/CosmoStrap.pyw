import json
import os
import re
import random
import shutil
import threading
import urllib.parse
import urllib.request
import subprocess
import sys
import tempfile
import webbrowser
import zipfile
from tkinter import colorchooser
from datetime import datetime, timedelta
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog

APP_NAME = "CosmoStrap"
APP_VERSION = "2.3.0"
LOCAL = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData/Local"))
APP_DIR = LOCAL / APP_NAME
PROFILES_DIR = APP_DIR / "Profiles"
BACKUPS_DIR = APP_DIR / "Backups"
MODS_DIR = APP_DIR / "ModLibrary"
LOGS_DIR = APP_DIR / "Logs"
CONFIG_FILE = APP_DIR / "config.json"
for folder in (APP_DIR, PROFILES_DIR, BACKUPS_DIR, MODS_DIR, LOGS_DIR):
    folder.mkdir(parents=True, exist_ok=True)

THEMES = {
    "Cosmic Purple": {"bg":"#0b0b16","panel":"#141426","panel2":"#1c1b35","accent":"#8b5cf6","accent2":"#5b8cff","fg":"#f4f2ff","muted":"#a7a4c4"},
    "Deep Space": {"bg":"#080e18","panel":"#101b2b","panel2":"#17263a","accent":"#3988ff","accent2":"#26c6da","fg":"#eff7ff","muted":"#9aafc7"},
    "Nebula Pink": {"bg":"#160b18","panel":"#26132a","panel2":"#351a39","accent":"#e45acb","accent2":"#9867ff","fg":"#fff1fd","muted":"#c3a4c0"},
    "Emerald Orbit": {"bg":"#091510","panel":"#12241c","panel2":"#1b3328","accent":"#35bd85","accent2":"#64a7ff","fg":"#effff6","muted":"#9ebbad"},
}
DEFAULT_CONFIG = {
    "theme":"Cosmic Purple", "last_page":"Home", "roblox_path":"",
    "active_profile":"Default", "launch_args":"", "confirm_flags":True,
    "mod_notes":{}, "cleaner_days":30, "roblox_profile_url":"", "accent_override":""
}

def load_json(path, fallback):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return fallback

def save_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")

def find_roblox():
    base = LOCAL / "Roblox" / "Versions"
    if not base.exists():
        return None
    versions = []
    for p in base.glob("version-*"):
        exe = p / "RobloxPlayerBeta.exe"
        if exe.exists():
            try:
                versions.append((exe.stat().st_mtime, exe))
            except OSError:
                pass
    return max(versions, default=(0, None))[1]

def safe_name(name):
    cleaned = "".join(c for c in name if c.isalnum() or c in " _-").strip()
    return cleaned[:48] or "Profile"

class CosmoStrap(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(f"{APP_NAME} {APP_VERSION}")
        self.geometry("1120x760")
        self.minsize(920, 640)
        self.config_data = load_json(CONFIG_FILE, DEFAULT_CONFIG.copy())
        for k, v in DEFAULT_CONFIG.items():
            self.config_data.setdefault(k, v)
        self.current_page = "Home"  # Always open to the main launcher menu.
        self.roblox_exe = Path(self.config_data.get("roblox_path") or "") if self.config_data.get("roblox_path") else find_roblox()
        self.flags = {}
        self.status = tk.StringVar(value="Ready")
        self.theme = dict(THEMES.get(self.config_data.get("theme"), THEMES["Cosmic Purple"]))
        if self.config_data.get("accent_override"):
            self.theme["accent"] = self.config_data["accent_override"]
        self._style()
        self._layout()
        self.show_page(self.current_page if self.current_page in self.pages else "Home")
        self.protocol("WM_DELETE_WINDOW", self.on_close)
        # Check for updates automatically on startup in the packaged desktop app.
        if getattr(sys, "frozen", False):
            self.after(1800, lambda: self.check_for_updates(silent=True))

    def _style(self):
        self.configure(bg=self.theme["bg"])
        s = ttk.Style(self)
        s.theme_use("clam")
        s.configure("Treeview", background=self.theme["panel"], fieldbackground=self.theme["panel"], foreground=self.theme["fg"], rowheight=27, borderwidth=0)
        s.configure("Treeview.Heading", background=self.theme["panel2"], foreground=self.theme["fg"], relief="flat")
        s.map("Treeview", background=[("selected", self.theme["accent"])])
        s.configure("TCombobox", fieldbackground=self.theme["panel2"], background=self.theme["panel2"], foreground=self.theme["fg"])
        s.configure("TProgressbar", troughcolor=self.theme["panel2"], background=self.theme["accent"])

    def panel(self, parent, **kwargs):
        return tk.Frame(parent, bg=self.theme["panel"], highlightthickness=1, highlightbackground=self.theme["panel2"], **kwargs)

    def label(self, parent, text, size=11, color=None, bold=False, **kwargs):
        return tk.Label(parent, text=text, bg=kwargs.pop("bg", self.theme["panel"]), fg=color or self.theme["fg"],
                        font=("Segoe UI", size, "bold" if bold else "normal"), **kwargs)

    def button(self, parent, text, command, primary=False, **kwargs):
        return tk.Button(parent, text=text, command=command, bg=self.theme["accent"] if primary else self.theme["panel2"],
                         fg="#ffffff" if primary else self.theme["fg"], activebackground=self.theme["accent2"],
                         activeforeground="#ffffff", relief="flat", bd=0, padx=13, pady=8,
                         font=("Segoe UI", 9, "bold"), cursor="hand2", **kwargs)

    def _layout(self):
        self.shell = tk.Frame(self, bg=self.theme["bg"])
        self.shell.pack(fill="both", expand=True)
        self.sidebar = tk.Frame(self.shell, bg=self.theme["panel"], width=218)
        self.sidebar.pack(side="left", fill="y")
        self.sidebar.pack_propagate(False)
        tk.Label(self.sidebar, text="✦ COSMOSTRAP", bg=self.theme["panel"], fg=self.theme["fg"],
                 font=("Segoe UI", 16, "bold")).pack(anchor="w", padx=15, pady=(15,1))
        tk.Label(self.sidebar, text="YOUR ROBLOX. YOUR ORBIT.", bg=self.theme["panel"], fg=self.theme["muted"],
                 font=("Segoe UI", 7, "bold")).pack(anchor="w", padx=17, pady=(0,10))
        self.nav = {}
        for name, glyph in [("Home","⌂"),("Quick Join","↗"),("Roblox Profile","◎"),("FastFlags","⚑"),("Mods","▧"),("Mod Browser","▤"),("Backups","◫"),("Performance","▥"),("Activity Log","≡"),("Update History","↻"),("Global Settings","⚙"),("Launch","➤"),("Appearance","✧"),("Tools","⌘"),("Settings","⚙"),("About","ⓘ")]:
        # Backup Center is part of the desktop navigation.
            b = tk.Button(self.sidebar, text=f"  {glyph}   {name}", anchor="w", command=lambda n=name:self.show_page(n),
                          bg=self.theme["panel"], fg=self.theme["muted"], activebackground=self.theme["panel2"],
                          activeforeground=self.theme["fg"], relief="flat", bd=0, padx=11, pady=5,
                          font=("Segoe UI", 9, "bold"), cursor="hand2")
            b.pack(fill="x", padx=9, pady=2)
            self.nav[name] = b
        tk.Frame(self.sidebar, bg=self.theme["panel2"], height=1).pack(fill="x", padx=12, pady=9)
        self.label(self.sidebar, "ROBLOX INSTALLATION", 8, self.theme["muted"], True, bg=self.theme["panel"]).pack(anchor="w", padx=18)
        self.install_status = self.label(self.sidebar, "● Checking...", 9, self.theme["muted"], bg=self.theme["panel"])
        self.install_status.pack(anchor="w", padx=15, pady=5)
        self.main = tk.Frame(self.shell, bg=self.theme["bg"])
        self.main.pack(side="left", fill="both", expand=True)
        self.topbar = tk.Frame(self.main, bg=self.theme["bg"], height=58)
        self.topbar.pack(fill="x", padx=28, pady=(15,5))
        self.page_title = self.label(self.topbar, "Home", 22, self.theme["fg"], True, bg=self.theme["bg"])
        self.page_title.pack(side="left")
        self.button(self.topbar, "Launch Roblox", self.launch_roblox, primary=True).pack(side="right", padx=2)
        self.button(self.topbar, "Use browser version", self.open_browser_version).pack(side="right", padx=8)
        self.content = tk.Frame(self.main, bg=self.theme["bg"])
        self.content.pack(fill="both", expand=True, padx=28, pady=12)
        self.statusbar = tk.Label(self.main, textvariable=self.status, anchor="w", bg=self.theme["panel"], fg=self.theme["muted"], padx=15, pady=8, font=("Segoe UI",8))
        self.statusbar.pack(fill="x", side="bottom")
        self.pages = {name: getattr(self, f"page_{name.lower().replace(' ', '_')}") for name in ["Home","Quick Join","Roblox Profile","FastFlags","Mods","Mod Browser","Backups","Performance","Activity Log","Update History","Global Settings","Launch","Appearance","Tools","Settings","About"]}
        self.refresh_install_status()

    def show_page(self, name):
        self.current_page = name
        self.config_data["last_page"] = name
        for w in self.content.winfo_children():
            w.destroy()
        for n, b in self.nav.items():
            b.configure(bg=self.theme["panel2"] if n == name else self.theme["panel"],
                        fg=self.theme["fg"] if n == name else self.theme["muted"])
        self.page_title.configure(text=name)
        self.pages[name]()
        save_json(CONFIG_FILE, self.config_data)

    def refresh_install_status(self):
        self.roblox_exe = find_roblox() if not self.roblox_exe or not self.roblox_exe.exists() else self.roblox_exe
        if self.roblox_exe and self.roblox_exe.exists():
            self.install_status.configure(text="● Roblox detected", fg="#5ee0a0")
            self.config_data["roblox_path"] = str(self.roblox_exe)
        else:
            self.install_status.configure(text="● Roblox not found", fg="#ffb86b")

    def hero(self, title, subtitle):
        p = self.panel(self.content)
        p.pack(fill="x", pady=(0,15))
        self.label(p, title, 20, self.theme["fg"], True).pack(anchor="w", padx=20, pady=(18,4))
        self.label(p, subtitle, 10, self.theme["muted"]).pack(anchor="w", padx=20, pady=(0,18))
        return p

    def stat_card(self, parent, title, value, note):
        p = self.panel(parent)
        self.label(p, title.upper(), 8, self.theme["muted"], True).pack(anchor="w", padx=15, pady=(13,4))
        self.label(p, value, 22, self.theme["fg"], True).pack(anchor="w", padx=15)
        self.label(p, note, 8, self.theme["muted"]).pack(anchor="w", padx=15, pady=(2,13))
        return p

    def open_browser_version(self):
        webbrowser.open("https://ellisonnathan956-dotcom.github.io/cosmostrap-website/app.html")

    def check_for_updates(self, silent=True):
        if getattr(self, "_update_check_running", False):
            return
        self._update_check_running = True
        self.status.set("Checking for CosmoStrap updates…")

        def worker():
            try:
                request = urllib.request.Request(
                    "https://api.github.com/repos/ellisonnathan956-dotcom/cosmostrap-website/releases/latest",
                    headers={"User-Agent": "CosmoStrap-Updater", "Accept": "application/vnd.github+json"}
                )
                with urllib.request.urlopen(request, timeout=15) as response:
                    release = json.loads(response.read().decode("utf-8"))
                if release.get("draft") or release.get("prerelease"):
                    raise RuntimeError("The latest GitHub release is not a stable release.")
                release_name = release.get("name") or ""
                match = re.search(r"CosmoStrap Desktop\s+(\d+(?:\.\d+){1,2})", release_name, re.I)
                latest_version = match.group(1) if match else None
                assets = release.get("assets") or []
                installer = next((a for a in assets if a.get("name", "").lower() == "cosmostrap-setup.exe"), None)
                if not latest_version or not installer or not installer.get("browser_download_url"):
                    raise RuntimeError("The latest release does not contain a recognized Windows installer.")
                current = tuple(int(x) for x in APP_VERSION.split("."))
                latest = tuple(int(x) for x in latest_version.split("."))
                if latest > current:
                    self.after(0, lambda: self._offer_update(latest_version, installer["browser_download_url"]))
                else:
                    self.after(0, lambda: self._update_check_finished(silent, "CosmoStrap is up to date."))
            except Exception as exc:
                self.after(0, lambda error=str(exc): self._update_check_finished(silent, "Update check failed: " + error))
        threading.Thread(target=worker, daemon=True).start()

    def _update_check_finished(self, silent, message):
        self._update_check_running = False
        self.status.set(message)
        if not silent and message != "CosmoStrap is up to date.":
            messagebox.showwarning("CosmoStrap updater", message)
        elif not silent:
            messagebox.showinfo("CosmoStrap updater", message)

    def _offer_update(self, version, download_url):
        self._update_check_running = False
        if not messagebox.askyesno(
            "CosmoStrap update available",
            f"CosmoStrap {version} is available. Download and install it now? CosmoStrap will close during installation."
        ):
            self.status.set(f"Update {version} is available.")
            return
        self.status.set(f"Downloading CosmoStrap {version}…")

        def worker():
            try:
                update_dir = APP_DIR / "Updates"
                update_dir.mkdir(parents=True, exist_ok=True)
                installer = update_dir / "CosmoStrap-Setup.exe"
                request = urllib.request.Request(download_url, headers={"User-Agent": "CosmoStrap-Updater"})
                with urllib.request.urlopen(request, timeout=60) as response, installer.open("wb") as output:
                    shutil.copyfileobj(response, output)
                if installer.stat().st_size < 100000:
                    raise RuntimeError("The downloaded installer appears incomplete.")
                app_exe = Path(sys.executable).resolve()
                batch = update_dir / "install-update.bat"
                batch.write_text(
                    "@echo off\r\n"
                    "timeout /t 2 /nobreak >nul\r\n"
                    f'start /wait "" "{installer}" /VERYSILENT /SUPPRESSMSGBOXES /NORESTART\r\n'
                    f'if exist "{app_exe}" start "" "{app_exe}"\r\n'
                    'del "%~f0"\r\n',
                    encoding="utf-8"
                )
                self.after(0, lambda: self._start_update_install(batch))
            except Exception as exc:
                self.after(0, lambda error=str(exc): self._update_install_failed(error))
        threading.Thread(target=worker, daemon=True).start()

    def _update_install_failed(self, error):
        self.status.set("Update installation failed.")
        messagebox.showerror("Update failed", error)

    def _start_update_install(self, batch):
        try:
            save_json(CONFIG_FILE, self.config_data)
            subprocess.Popen(
                ["cmd.exe", "/c", "start", "", str(batch)],
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)
            )
            self.destroy()
        except Exception as exc:
            self._update_install_failed(str(exc))

    def page_home(self):
        # Main launcher menu: the first screen users see when CosmoStrap opens.
        wrap = tk.Frame(self.content, bg=self.theme["bg"])
        wrap.pack(fill="both", expand=True)
        hero = self.panel(wrap)
        hero.pack(fill="x", pady=(22, 18))
        tk.Label(hero, text="✦ COSMOSTRAP", bg=self.theme["panel"], fg=self.theme["fg"],
                 font=("Segoe UI", 26, "bold")).pack(anchor="center", pady=(28, 4))
        tk.Label(hero, text="Your Roblox setup, ready for launch.", bg=self.theme["panel"],
                 fg=self.theme["muted"], font=("Segoe UI", 11)).pack(anchor="center", pady=(0, 24))

        menu = tk.Frame(wrap, bg=self.theme["bg"])
        menu.pack(fill="x", padx=24, pady=8)
        menu.grid_columnconfigure(0, weight=1)
        menu.grid_columnconfigure(1, weight=1)
        menu.grid_columnconfigure(2, weight=1)
        menu.grid_columnconfigure(3, weight=1)

        def menu_card(column, title, subtitle, action, primary=False):
            card = self.panel(menu)
            card.grid(row=0, column=column, sticky="nsew", padx=8, ipady=18)
            tk.Label(card, text=title, bg=self.theme["panel"], fg=self.theme["fg"],
                     font=("Segoe UI", 15, "bold")).pack(pady=(18, 5))
            tk.Label(card, text=subtitle, bg=self.theme["panel"], fg=self.theme["muted"],
                     font=("Segoe UI", 9), wraplength=190, justify="center").pack(padx=12, pady=(0, 16))
            self.button(card, title, action, primary=primary, width=19).pack(pady=(0, 8))

        menu_card(0, "Launch Roblox", "Open Roblox using your saved local setup.", self.launch_roblox, True)
        menu_card(1, "Settings", "Configure CosmoStrap and your preferences.", lambda: self.show_page("Settings"))
        menu_card(2, "Browser Version", "Open the CosmoStrap website in your browser.", self.open_browser_version)
        menu_card(3, "Quick Join", "Find a Roblox experience and join a random public server.", lambda: self.show_page("Quick Join"))

        status = "Roblox detected on this PC" if self.roblox_exe and self.roblox_exe.exists() else "Roblox installation not detected"
        tk.Label(wrap, text=status, bg=self.theme["bg"],
                 fg="#5ee0a0" if "detected on" in status else "#ffb86b",
                 font=("Segoe UI", 9, "bold")).pack(pady=(18, 5))
        tk.Label(wrap, text="More tools — FastFlags, profiles, mods and diagnostics — are available from the left sidebar.",
                 bg=self.theme["bg"], fg=self.theme["muted"], font=("Segoe UI", 9),
                 wraplength=760, justify="center").pack(pady=4)

    def page_quick_join(self):
        self.hero("Quick Join", "Search for a Roblox experience, then join one randomly selected available public server.")
        panel=self.panel(self.content); panel.pack(fill="x",pady=5)
        self.label(panel,"GAME / EXPERIENCE NAME",10,self.theme["muted"],True).pack(anchor="w",padx=18,pady=(15,5))
        self.quick_join_entry=tk.Entry(panel,bg=self.theme["panel2"],fg=self.theme["fg"],insertbackground=self.theme["fg"],relief="flat",font=("Segoe UI",11))
        self.quick_join_entry.pack(fill="x",padx=18,ipady=9,pady=5)
        self.quick_join_entry.bind("<Return>",lambda _event:self.search_quick_join())
        self.quick_join_search_button=self.button(panel,"Find Game",self.search_quick_join,True)
        self.quick_join_search_button.pack(anchor="w",padx=18,pady=(5,12))
        self.label(self.content,"SEARCH RESULTS — select the exact experience you want",9,self.theme["muted"],True,bg=self.theme["bg"]).pack(anchor="w",pady=(12,5))
        holder=self.panel(self.content); holder.pack(fill="both",expand=True,pady=4)
        self.quick_join_list=tk.Listbox(holder,bg=self.theme["panel2"],fg=self.theme["fg"],selectbackground=self.theme["accent"],selectforeground="#ffffff",relief="flat",font=("Segoe UI",10),height=9,exportselection=False)
        self.quick_join_list.pack(fill="both",expand=True,padx=9,pady=9)
        row=tk.Frame(self.content,bg=self.theme["bg"]); row.pack(fill="x",pady=10)
        self.quick_join_button=self.button(row,"Join Random Server",self.join_random_server,True)
        self.quick_join_button.pack(side="left")
        self.button(row,"Save Favorite",self.save_quick_join_favorite).pack(side="left",padx=7)
        self.quick_favorites_var=tk.StringVar(value="Favorites: "+", ".join(x.get("name","") for x in self.config_data.get("quick_join_favorites",[])))
        tk.Label(self.content,textvariable=self.quick_favorites_var,bg=self.theme["bg"],fg=self.theme["muted"],font=("Segoe UI",9)).pack(anchor="w",pady=4)
        self.quick_join_status=tk.StringVar(value="Enter a game name and choose Find Game.")
        tk.Label(self.content,textvariable=self.quick_join_status,bg=self.theme["bg"],fg=self.theme["muted"],font=("Segoe UI",9),wraplength=760,justify="left").pack(anchor="w",pady=(2,8))
        self.quick_join_results=[]

    def _roblox_api_json(self, url):
        request=urllib.request.Request(url,headers={"User-Agent":"Mozilla/5.0 (compatible; CosmoStrap/2.2.3)","Accept":"application/json"})
        with urllib.request.urlopen(request,timeout=15) as response:
            return json.loads(response.read().decode("utf-8"))

    def search_quick_join(self):
        keyword=self.quick_join_entry.get().strip()
        if len(keyword)<2:
            messagebox.showinfo("Enter a game name","Type at least two characters to search Roblox experiences.")
            return
        self.quick_join_search_button.configure(state="disabled")
        self.quick_join_status.set("Searching Roblox experiences…")
        self.quick_join_list.delete(0,"end")
        self.quick_join_results=[]
        def worker():
            try:
                query=urllib.parse.urlencode({"keyword":keyword,"limit":20,"sortOrder":"Relevance"})
                payload=self._roblox_api_json("https://games.roblox.com/v1/games/search?"+query)
                results=[]
                for item in payload.get("data",[]):
                    place_id=item.get("rootPlaceId") or item.get("placeId")
                    if place_id:
                        creator=item.get("creator") or {}
                        results.append({"name":item.get("name","Untitled experience"),"place_id":int(place_id),"creator":creator.get("name","")})
                self.after(0,lambda:self._quick_join_search_done(results,None))
            except Exception as exc:
                self.after(0,lambda error=str(exc):self._quick_join_search_done([],error))
        threading.Thread(target=worker,daemon=True).start()

    def _quick_join_search_done(self, results, error):
        self.quick_join_search_button.configure(state="normal")
        if error:
            self.quick_join_status.set("Roblox search failed: "+error)
            return
        self.quick_join_results=results
        for item in results:
            suffix=f"  —  {item['creator']}" if item["creator"] else ""
            self.quick_join_list.insert("end",item["name"]+suffix)
        self.quick_join_status.set(f"Found {len(results)} experience(s). Select one, then choose Join Random Server." if results else "No matching experiences found. Try a different search.")

    def save_quick_join_favorite(self):
        selection=self.quick_join_list.curselection()
        if not selection or selection[0]>=len(self.quick_join_results):
            messagebox.showinfo("Choose a game","Select an experience from search results first."); return
        game=self.quick_join_results[selection[0]]
        favorites=self.config_data.setdefault("quick_join_favorites",[])
        if not any(int(x.get("place_id",0))==game["place_id"] for x in favorites):
            favorites.append({"name":game["name"],"place_id":game["place_id"]})
        save_json(CONFIG_FILE,self.config_data)
        self.quick_favorites_var.set("Favorites: "+", ".join(x.get("name","") for x in favorites))

    def join_random_server(self):
        selection=self.quick_join_list.curselection()
        if not selection or selection[0]>=len(self.quick_join_results):
            messagebox.showinfo("Choose a game","Search for a game and select it from the results first.")
            return
        game=self.quick_join_results[selection[0]]
        self.quick_join_button.configure(state="disabled")
        self.quick_join_status.set("Looking for an available public server…")
        def worker():
            try:
                base=f"https://games.roblox.com/v1/games/{game['place_id']}/servers/Public"
                params={"sortOrder":"Asc","limit":100}
                servers=[]
                for page in range(2):
                    url=base+"?"+urllib.parse.urlencode(params)
                    payload=self._roblox_api_json(url)
                    servers.extend(server for server in payload.get("data",[]) if server.get("id") and server.get("playing",0)<server.get("maxPlayers",0))
                    cursor=payload.get("nextPageCursor")
                    if not cursor or servers:break
                    params["cursor"]=cursor
                if not servers:
                    raise RuntimeError("No joinable public servers were returned. The experience may be private, full, or unavailable.")
                server=random.choice(servers)
                server_info={"playing":server.get("playing"),"maxPlayers":server.get("maxPlayers"),"region":server.get("region") or server.get("location")}
                join_url=f"roblox://experiences/start?placeId={game['place_id']}&gameInstanceId={urllib.parse.quote(str(server['id']))}"
                self.after(0,lambda:self._quick_join_launch_done(join_url,game["name"],None))
            except Exception as exc:
                self.after(0,lambda error=str(exc):self._quick_join_launch_done(None,game["name"],error))
        threading.Thread(target=worker,daemon=True).start()

    def _quick_join_launch_done(self, join_url, game_name, error, server_info=None):
        self.quick_join_button.configure(state="normal")
        if error:
            self.quick_join_status.set("Could not join: "+error)
            return
        try:
            os.startfile(join_url)
            info=server_info or {}
            players=str(info.get("playing","?"))+"/"+str(info.get("maxPlayers","?"))
            region=info.get("region") or "region unavailable"
            self.quick_join_status.set(f"Opening {game_name} · {players} players · {region}")
            self.status.set("Quick Join launch requested.")
        except Exception as exc:
            self.quick_join_status.set("Roblox could not be opened: "+str(exc))

    def page_roblox_profile(self):
        self.hero("Roblox Profile", "Link a public Roblox profile to CosmoStrap. This does not sign in or request account credentials.")
        p=self.panel(self.content); p.pack(fill="x",pady=5)
        self.label(p,"PUBLIC PROFILE URL OR USER ID",10,self.theme["muted"],True).pack(anchor="w",padx=18,pady=(15,5))
        self.profile_entry=tk.Entry(p,bg=self.theme["panel2"],fg=self.theme["fg"],insertbackground=self.theme["fg"],relief="flat",font=("Segoe UI",10))
        self.profile_entry.insert(0,self.config_data.get("roblox_profile_url",""))
        self.profile_entry.pack(fill="x",padx=18,ipady=9,pady=5)
        row=tk.Frame(p,bg=self.theme["panel"]); row.pack(fill="x",padx=15,pady=(8,15))
        self.button(row,"Save Profile Link",self.save_roblox_profile,True).pack(side="left",padx=3)
        self.button(row,"Open Profile",self.open_roblox_profile).pack(side="left",padx=3)
        self.button(row,"Unlink",self.unlink_roblox_profile).pack(side="left",padx=3)
        self.label(self.content,"Only a public profile URL or numeric user ID is stored. CosmoStrap never asks for your Roblox password, cookies, or login token.",9,self.theme["muted"],wraplength=760,justify="left",bg=self.theme["bg"]).pack(anchor="w",pady=10)

    def normalize_roblox_profile(self, value):
        value=value.strip()
        if value.isdigit():
            return f"https://www.roblox.com/users/{value}/profile"
        match=re.fullmatch(r"https?://(?:www\.)?roblox\.com/users/(\d+)/profile/?",value,flags=re.IGNORECASE)
        if match:
            return f"https://www.roblox.com/users/{match.group(1)}/profile"
        return None

    def save_roblox_profile(self):
        raw=self.profile_entry.get()
        normalized=self.normalize_roblox_profile(raw)
        if not normalized:
            messagebox.showerror("Invalid profile","Enter a numeric Roblox user ID or a public profile URL like https://www.roblox.com/users/123456/profile")
            return
        self.config_data["roblox_profile_url"]=normalized
        save_json(CONFIG_FILE,self.config_data)
        self.profile_entry.delete(0,"end"); self.profile_entry.insert(0,normalized)
        self.status.set("Public Roblox profile link saved on this PC.")

    def open_roblox_profile(self):
        url=self.config_data.get("roblox_profile_url","")
        if not url:
            self.save_roblox_profile(); url=self.config_data.get("roblox_profile_url","")
        if url:
            webbrowser.open(url)

    def unlink_roblox_profile(self):
        self.config_data["roblox_profile_url"]=""
        save_json(CONFIG_FILE,self.config_data)
        self.profile_entry.delete(0,"end")
        self.status.set("Roblox profile unlinked.")

    def profile_path(self, name):
        return PROFILES_DIR / (safe_name(name) + ".json")

    def active_flags(self):
        name = self.config_data.get("active_profile","Default")
        data = load_json(self.profile_path(name), {})
        return data if isinstance(data,dict) else {}

    def page_fastflags(self):
        self.hero("FastFlag Studio", "Create profiles, search values, and apply JSON settings with automatic backups.")
        presets = tk.Frame(self.content, bg=self.theme["bg"])
        presets.pack(fill="x", pady=(0, 8))
        self.label(presets, "QUICK PRESETS", 8, self.theme["muted"], True, bg=self.theme["bg"]).pack(side="left", padx=(0, 8))
        self.button(presets, "Gray Sky", lambda: self.apply_fastflag_preset("Gray Sky"), True).pack(side="left", padx=3)
        self.button(presets, "No Textures", lambda: self.apply_fastflag_preset("No Textures")).pack(side="left", padx=3)
        self.button(presets, "Low Graphics", lambda: self.apply_fastflag_preset("Low Graphics")).pack(side="left", padx=3)
        self.button(presets, "240 FPS Cap", lambda: self.apply_fastflag_preset("240 FPS Cap")).pack(side="left", padx=3)
        self.button(presets, "Reset Visual Flags", lambda: self.apply_fastflag_preset("Reset Visual Flags")).pack(side="left", padx=3)
        bar = tk.Frame(self.content,bg=self.theme["bg"]); bar.pack(fill="x",pady=(0,8))
        profiles = sorted(p.stem for p in PROFILES_DIR.glob("*.json"))
        if "Default" not in profiles:
            save_json(self.profile_path("Default"),{})
            profiles.append("Default")
        selected = tk.StringVar(value=self.config_data.get("active_profile","Default"))
        ttk.Combobox(bar,textvariable=selected,values=profiles,state="readonly",width=22).pack(side="left",padx=(0,7))
        def switch():
            self.config_data["active_profile"]=selected.get(); self.show_page("FastFlags")
        self.button(bar,"Open Profile",switch,True).pack(side="left",padx=3)
        self.button(bar,"New Profile",lambda:self.new_profile(selected)).pack(side="left",padx=3)
        self.button(bar,"Rename",lambda:self.rename_profile(selected)).pack(side="left",padx=3)
        self.button(bar,"Delete",lambda:self.delete_profile(selected)).pack(side="left",padx=3)
        self.button(bar,"Import JSON",self.import_flags).pack(side="left",padx=3)
        self.button(bar,"Export JSON",self.export_flags).pack(side="left",padx=3)
        self.button(bar,"Apply to Roblox",self.apply_flags,True).pack(side="right",padx=2)
        self.flag_filter = tk.StringVar()
        search = tk.Entry(self.content,textvariable=self.flag_filter,bg=self.theme["panel"],fg=self.theme["fg"],insertbackground=self.theme["fg"],relief="flat",font=("Segoe UI",10))
        search.pack(fill="x",ipady=9,pady=(3,8))
        search.insert(0,"Search flag names or values...")
        holder = self.panel(self.content); holder.pack(fill="both",expand=True)
        cols=("key","value")
        self.flag_tree=ttk.Treeview(holder,columns=cols,show="headings")
        self.flag_tree.heading("key",text="FLAG NAME"); self.flag_tree.heading("value",text="VALUE")
        self.flag_tree.column("key",width=520); self.flag_tree.column("value",width=300)
        self.flag_tree.pack(fill="both",expand=True,padx=8,pady=8)
        self.flags=self.active_flags()
        def populate(*_):
            self.flag_tree.delete(*self.flag_tree.get_children())
            q=self.flag_filter.get().lower()
            if q=="search flag names or values...": q=""
            for k,v in sorted(self.flags.items()):
                if q in str(k).lower() or q in str(v).lower():
                    self.flag_tree.insert("", "end", values=(k,str(v)))
        self.flag_filter.trace_add("write",populate); populate()
        controls=tk.Frame(self.content,bg=self.theme["bg"]); controls.pack(fill="x",pady=9)
        self.button(controls,"Add Flag",self.add_flag,True).pack(side="left",padx=3)
        self.button(controls,"Edit Selected",self.edit_flag).pack(side="left",padx=3)
        self.button(controls,"Remove Selected",self.remove_flag).pack(side="left",padx=3)
        self.button(controls,"Clear Profile",self.clear_flags).pack(side="left",padx=3)
        self.label(controls,"Only use flags you understand; unsupported settings may be ignored.",8,self.theme["muted"],bg=self.theme["bg"]).pack(side="right")

    def apply_fastflag_preset(self, preset):
        presets = {
            "Gray Sky": {"FFlagDebugSkyGray": True},
            # Roblox exposes a lowest texture-quality override, not a guaranteed
            # switch that removes every texture from every experience.
            "No Textures": {"DFFlagTextureQualityOverrideEnabled": True, "DFIntTextureQualityOverride": 0},
            "Low Graphics": {"DFFlagTextureQualityOverrideEnabled": True, "DFIntTextureQualityOverride": 1, "FIntDebugForceMSAASamples": 0},
            "240 FPS Cap": {"DFIntTaskSchedulerTargetFps": 240},
            "Reset Visual Flags": {},
        }
        values=presets.get(preset)
        if values is None:return
        if preset == "Reset Visual Flags":
            visual_keys = ("FFlagDebugSkyGray", "DFFlagTextureQualityOverrideEnabled", "DFIntTextureQualityOverride", "FIntDebugForceMSAASamples")
            for key in visual_keys:
                self.flags.pop(key, None)
        else:
            self.flags.update(values)
        self.save_active_flags()
        self.show_page("FastFlags")
        notes = {
            "Gray Sky": "Gray Sky added. It only affects experiences using Roblox's default skybox.",
            "No Textures": "Lowest texture-quality override added. Roblox may ignore it and some textures can remain.",
            "Low Graphics": "Low-graphics preset added. Roblox may ignore individual flags.",
            "240 FPS Cap": "240 FPS target added. Actual frame rate depends on device, display, and Roblox limits.",
            "Reset Visual Flags": "CosmoStrap's visual preset flags were removed from this profile."
        }
        self.status.set(notes.get(preset, "Preset saved. Roblox may ignore unsupported flags."))

    def save_active_flags(self):
        save_json(self.profile_path(self.config_data.get("active_profile","Default")),self.flags)
        self.status.set(f"Saved {len(self.flags)} flags to {self.config_data.get('active_profile','Default')}")

    def selected_flag(self):
        sel=self.flag_tree.selection()
        if not sel: return None
        return self.flag_tree.item(sel[0],"values")

    def add_flag(self):
        key=simpledialog.askstring("Add FastFlag","Flag name:",parent=self)
        if not key: return
        val=simpledialog.askstring("Add FastFlag","Value (text, number, or true/false):",parent=self)
        if val is None:return
        self.flags[key.strip()]=self.parse_value(val)
        self.save_active_flags(); self.show_page("FastFlags")

    def parse_value(self, value):
        v=value.strip()
        if v.lower() in ("true","false"): return v.lower()=="true"
        try: return int(v)
        except ValueError: pass
        try: return float(v)
        except ValueError: return value

    def edit_flag(self):
        item=self.selected_flag()
        if not item: messagebox.showinfo("Select a flag","Choose a flag first."); return
        oldkey,oldval=item
        key=simpledialog.askstring("Edit FastFlag","Flag name:",initialvalue=oldkey,parent=self)
        if not key:return
        val=simpledialog.askstring("Edit FastFlag","Value:",initialvalue=oldval,parent=self)
        if val is None:return
        self.flags.pop(oldkey,None); self.flags[key.strip()]=self.parse_value(val)
        self.save_active_flags(); self.show_page("FastFlags")

    def remove_flag(self):
        item=self.selected_flag()
        if not item:return
        self.flags.pop(item[0],None); self.save_active_flags(); self.show_page("FastFlags")

    def clear_flags(self):
        if messagebox.askyesno("Clear profile","Remove every flag from this profile?"):
            self.flags={}; self.save_active_flags(); self.show_page("FastFlags")

    def new_profile(self, selected):
        name=simpledialog.askstring("New profile","Profile name:",parent=self)
        if not name:return
        path=self.profile_path(name)
        if path.exists(): messagebox.showerror("Already exists","That profile already exists."); return
        save_json(path,{})
        self.config_data["active_profile"]=safe_name(name); self.show_page("FastFlags")

    def rename_profile(self, selected):
        old=selected.get()
        if old=="Default": messagebox.showinfo("Default profile","The Default profile cannot be renamed."); return
        name=simpledialog.askstring("Rename profile","New name:",initialvalue=old,parent=self)
        if not name:return
        target=self.profile_path(name)
        if target.exists(): messagebox.showerror("Already exists","A profile with that name already exists."); return
        self.profile_path(old).rename(target); self.config_data["active_profile"]=safe_name(name); self.show_page("FastFlags")

    def delete_profile(self, selected):
        name=selected.get()
        if name=="Default": messagebox.showinfo("Default profile","The Default profile cannot be deleted."); return
        if messagebox.askyesno("Delete profile",f"Delete profile '{name}'?"):
            self.profile_path(name).unlink(missing_ok=True); self.config_data["active_profile"]="Default"; self.show_page("FastFlags")

    def import_flags(self):
        path=filedialog.askopenfilename(filetypes=[("JSON files","*.json")])
        if not path:return
        try:
            data=json.loads(Path(path).read_text(encoding="utf-8"))
            if not isinstance(data,dict): raise ValueError("JSON root must be an object.")
            self.flags=data; self.save_active_flags(); self.show_page("FastFlags")
        except Exception as e: messagebox.showerror("Import failed",str(e))

    def export_flags(self):
        path=filedialog.asksaveasfilename(defaultextension=".json",filetypes=[("JSON files","*.json")])
        if path: save_json(Path(path),self.flags); self.status.set("FastFlags exported.")

    def apply_flags(self):
        if not self.roblox_exe or not self.roblox_exe.exists():
            messagebox.showerror("Roblox not found","Install Roblox or select RobloxPlayerBeta.exe in Launch settings."); return
        if self.config_data.get("confirm_flags",True) and not messagebox.askyesno("Apply FastFlags","CosmoStrap will back up the existing ClientAppSettings.json and write this profile. Roblox may ignore unsupported flags. Continue?"):
            return
        target=self.roblox_exe.parent/"ClientSettings"/"ClientAppSettings.json"
        try:
            if target.exists():
                stamp=datetime.now().strftime("%Y%m%d-%H%M%S")
                shutil.copy2(target,BACKUPS_DIR/f"ClientAppSettings-{stamp}.json")
            target.parent.mkdir(parents=True,exist_ok=True)
            save_json(target,self.flags)
            self.log_activity("Apply FastFlags",str(len(self.flags))+" flags")
            self.status.set(f"Applied {len(self.flags)} flags. Backup saved if a previous file existed.")
            messagebox.showinfo("Applied","Profile written to Roblox ClientSettings. Roblox decides which flags it accepts.")
        except Exception as e: messagebox.showerror("Apply failed",str(e))

    def page_mods(self):
        self.hero("Mod Library", "Import and organize your own files. This page does not inject or automatically install mods into Roblox.")
        cursor_panel = self.panel(self.content)
        cursor_panel.pack(fill="x", pady=(0, 10))
        self.label(cursor_panel, "MOUSE CURSOR", 10, self.theme["muted"], True).pack(anchor="w", padx=16, pady=(12, 5))
        cursor_row = tk.Frame(cursor_panel, bg=self.theme["panel"])
        cursor_row.pack(fill="x", padx=16, pady=(0, 12))
        self.label(cursor_row, "Cursor style", 9, self.theme["fg"], bg=self.theme["panel"]).pack(side="left", padx=(0, 12))
        self.mouse_cursor_var = tk.StringVar(value=self.config_data.get("mouse_cursor", "Regular"))
        cursor_dropdown = ttk.Combobox(
            cursor_row, textvariable=self.mouse_cursor_var,
            values=["Cartoony White", "Angular", "Regular"],
            state="readonly", width=22
        )
        cursor_dropdown.pack(side="left")
        cursor_dropdown.bind("<<ComboboxSelected>>", self.save_mouse_cursor)
        self.label(
            cursor_panel,
            "This saves your cursor preference in CosmoStrap. Actual Roblox cursor replacement requires compatible cursor assets; this dropdown alone does not replace game files.",
            8, self.theme["muted"], wraplength=760, justify="left"
        ).pack(anchor="w", padx=16, pady=(0, 12))
        font_panel=self.panel(self.content)
        font_panel.pack(fill="x",pady=(0,10))
        self.label(font_panel,"CUSTOM ROBLOX FONT",10,self.theme["muted"],True).pack(anchor="w",padx=16,pady=(10,4))
        font_row=tk.Frame(font_panel,bg=self.theme["panel"])
        font_row.pack(fill="x",padx=16,pady=(0,10))
        self.button(font_row,"Font",self.import_and_apply_font,True).pack(side="left",padx=(0,6))
        self.button(font_row,"Restore Original Font",self.restore_original_font).pack(side="left",padx=3)
        self.label(font_panel,"Import a .TTF or .OTF file, then choose which installed Roblox font file it should replace. CosmoStrap backs up the original first. Roblox updates may overwrite this change.",8,self.theme["muted"],wraplength=760,justify="left").pack(anchor="w",padx=16,pady=(0,10))
        row=tk.Frame(self.content,bg=self.theme["bg"]); row.pack(fill="x",pady=(0,8))
        self.button(row,"Import Files",self.import_mod_files,True).pack(side="left",padx=3)
        self.button(row,"Import ZIP",self.import_mod_zip).pack(side="left",padx=3)
        self.button(row,"Create Mod Folder",self.create_mod_folder).pack(side="left",padx=3)
        self.button(row,"Open Categories",self.open_mod_categories).pack(side="left",padx=3)
        self.button(row,"Enable Selected",lambda:self.set_mod_enabled(True)).pack(side="left",padx=3)
        self.button(row,"Disable Selected",lambda:self.set_mod_enabled(False)).pack(side="left",padx=3)
        self.button(row,"Preview Image",self.preview_mod_image).pack(side="left",padx=3)
        self.button(row,"Open Library Folder",lambda:self.open_path(MODS_DIR)).pack(side="left",padx=3)
        self.button(row,"Export List",self.export_mod_list).pack(side="left",padx=3)
        self.button(row,"Remove Selected",self.remove_mod).pack(side="right",padx=3)
        holder=self.panel(self.content); holder.pack(fill="both",expand=True)
        self.mod_tree=ttk.Treeview(holder,columns=("name","type","size","state"),show="headings")
        for c,t,w in [("name","FILE / FOLDER",350),("type","TYPE",100),("size","SIZE",100),("state","LIBRARY",110)]:
            self.mod_tree.heading(c,text=t); self.mod_tree.column(c,width=w)
        self.mod_tree.pack(fill="both",expand=True,padx=8,pady=8)
        self.refresh_mods()
        self.label(self.content,"Mods are stored in CosmoStrap's library only. Check each mod's source and compatibility before using it.",8,self.theme["muted"],bg=self.theme["bg"]).pack(anchor="w",pady=8)

    def _roblox_fonts_dir(self):
        exe=self.roblox_exe or find_roblox()
        if not exe or not exe.exists():
            return None
        candidates=[exe.parent/"content"/"fonts",exe.parent/"Content"/"Fonts"]
        return next((p for p in candidates if p.is_dir()),None)

    def import_and_apply_font(self):
        source=filedialog.askopenfilename(
            title="Choose your custom font",
            filetypes=[("Font files","*.ttf *.otf"),("TrueType fonts","*.ttf"),("OpenType fonts","*.otf")]
        )
        if not source:
            return
        source=Path(source)
        if source.suffix.lower() not in (".ttf",".otf"):
            messagebox.showerror("Unsupported font","Choose a .TTF or .OTF font file.")
            return
        fonts_dir=self._roblox_fonts_dir()
        if not fonts_dir:
            messagebox.showerror("Roblox fonts not found","CosmoStrap could not find the installed Roblox content/fonts folder. Make sure Roblox is installed and detected.")
            return
        targets=sorted(p.name for p in fonts_dir.iterdir() if p.is_file() and p.suffix.lower() in (".ttf",".otf"))
        if not targets:
            messagebox.showerror("No font files found","No replaceable .TTF or .OTF files were found in the Roblox fonts folder.")
            return
        target_name=simpledialog.askstring(
            "Choose Roblox font to replace",
            "Enter the exact filename to replace:\n\n"+"\n".join(targets[:35]),
            initialvalue=targets[0],parent=self
        )
        if not target_name:
            return
        if target_name not in targets:
            messagebox.showerror("Invalid target","Choose one of the exact filenames shown in the list.")
            return
        target=fonts_dir/target_name
        backup_dir=BACKUPS_DIR/"RobloxFonts"
        backup_dir.mkdir(parents=True,exist_ok=True)
        backup=backup_dir/(target_name+".original")
        try:
            if not backup.exists():
                shutil.copy2(target,backup)
            library_dir=MODS_DIR/"Fonts"
            library_dir.mkdir(parents=True,exist_ok=True)
            library_copy=library_dir/source.name
            if source.resolve()!=library_copy.resolve():
                shutil.copy2(source,library_copy)
            shutil.copy2(source,target)
            self.log_activity("Apply custom font",target_name)
            messagebox.showinfo("Font applied","Your font was copied to the selected Roblox font slot. The original is backed up in CosmoStrap Backups/RobloxFonts. Restart Roblox to check the result.")
            self.status.set("Custom Roblox font applied.")
            self.show_page("Mods")
        except Exception as exc:
            messagebox.showerror("Font import failed",str(exc))

    def restore_original_font(self):
        fonts_dir=self._roblox_fonts_dir()
        backup_dir=BACKUPS_DIR/"RobloxFonts"
        if not fonts_dir or not backup_dir.exists():
            messagebox.showinfo("No font backup","CosmoStrap could not find a saved Roblox font backup.")
            return
        backups=list(backup_dir.glob("*.original"))
        if not backups:
            messagebox.showinfo("No font backup","No original Roblox font files are backed up.")
            return
        names=[p.name[:-len(".original")] for p in backups]
        target_name=simpledialog.askstring("Restore Roblox font","Enter the exact filename to restore:\n\n"+"\n".join(names),initialvalue=names[0],parent=self)
        if not target_name:
            return
        backup=backup_dir/(target_name+".original")
        target=fonts_dir/target_name
        if not backup.is_file() or not target.parent.exists():
            messagebox.showerror("Restore failed","The selected backup or Roblox fonts folder is missing.")
            return
        try:
            shutil.copy2(backup,target)
            self.log_activity("Restore original font",target_name)
            self.status.set("Original Roblox font restored.")
            messagebox.showinfo("Font restored","The original Roblox font file has been restored. Restart Roblox.")
            self.show_page("Mods")
        except Exception as exc:
            messagebox.showerror("Restore failed",str(exc))

    def create_mod_folder(self):
        name = simpledialog.askstring("Create mod folder", "Folder name (for example: Cursor Pack, UI, Textures, Audio):", parent=self)
        if not name:
            return
        folder = MODS_DIR / safe_name(name)
        try:
            folder.mkdir(parents=True, exist_ok=False)
            (folder / "README.txt").write_text(
                "CosmoStrap mod library folder\\n\\n"
                "Place your own compatible mod files here. This folder is an organizer only; "
                "CosmoStrap does not inject or install files into Roblox. Check compatibility "
                "and the source of every file before using it.\\n",
                encoding="utf-8"
            )
            self.refresh_mods()
            self.status.set(f"Created mod folder: {folder.name}")
        except FileExistsError:
            messagebox.showinfo("Already exists", "A folder with that name already exists.")
        except Exception as exc:
            messagebox.showerror("Could not create folder", str(exc))

    def open_mod_categories(self):
        categories = ["Cursor Packs", "UI Themes", "Textures", "Audio", "Animations", "Icons & Images"]
        for name in categories:
            (MODS_DIR / name).mkdir(exist_ok=True)
        self.refresh_mods()
        self.status.set("Created starter folders for cursor, UI, texture, audio, animation, and image mods. Add compatible files you own.")

    def save_mouse_cursor(self, _event=None):
        choice = self.mouse_cursor_var.get()
        if choice not in ("Cartoony White", "Angular", "Regular"):
            choice = "Regular"
        self.config_data["mouse_cursor"] = choice
        save_json(CONFIG_FILE, self.config_data)
        self.status.set(f"Mouse cursor preference saved: {choice}. Compatible cursor assets are still required to change Roblox's in-game cursor.")

    def refresh_mods(self):
        if not hasattr(self,"mod_tree"):return
        self.mod_tree.delete(*self.mod_tree.get_children())
        for p in sorted(MODS_DIR.iterdir()):
            try:
                size=sum(x.stat().st_size for x in p.rglob("*") if x.is_file()) if p.is_dir() else p.stat().st_size
                enabled=str(p) in self.config_data.setdefault("enabled_mods",[])
                self.mod_tree.insert("","end",iid=str(p),values=(p.name,"Folder" if p.is_dir() else p.suffix or "File",f"{size/1024:.1f} KB","Enabled" if enabled else "Disabled"))
            except OSError: pass

    def set_mod_enabled(self, enabled):
        selected=self.mod_tree.selection()
        if not selected:return
        path=str(Path(selected[0]))
        active=self.config_data.setdefault("enabled_mods",[])
        if enabled and path not in active:active.append(path)
        if not enabled and path in active:active.remove(path)
        save_json(CONFIG_FILE,self.config_data)
        self.refresh_mods()
        self.log_activity("Mod library",("Enabled" if enabled else "Disabled")+" "+Path(path).name)
        self.status.set("Saved CosmoStrap library state; this does not install files into Roblox.")

    def preview_mod_image(self):
        selected=self.mod_tree.selection()
        if not selected:return
        path=Path(selected[0])
        if path.is_dir():
            images=[x for x in path.rglob("*") if x.is_file() and x.suffix.lower() in (".png",".jpg",".jpeg",".gif",".webp")]
            if not images:
                messagebox.showinfo("Preview","No image found in this folder.");return
            path=images[0]
        if path.suffix.lower() not in (".png",".jpg",".jpeg",".gif",".webp"):
            messagebox.showinfo("Preview","Select an image or folder containing one.");return
        os.startfile(str(path))

    def import_mod_files(self):
        paths=filedialog.askopenfilenames()
        if not paths:return
        for raw in paths:
            p=Path(raw); dest=MODS_DIR/p.name
            if dest.exists(): dest=MODS_DIR/f"{p.stem}_{datetime.now().strftime('%H%M%S')}{p.suffix}"
            try: shutil.copy2(p,dest)
            except Exception as e: messagebox.showerror("Import failed",f"{p.name}: {e}")
        self.refresh_mods(); self.log_activity("Import mods",str(len(paths))+" file(s)"); self.status.set("Files imported to the local mod library.")

    def import_mod_zip(self):
        raw=filedialog.askopenfilename(filetypes=[("ZIP archives","*.zip")])
        if not raw:return
        try:
            with zipfile.ZipFile(raw) as z:
                bad=z.testzip()
                if bad: raise ValueError(f"Archive failed integrity check: {bad}")
                folder=MODS_DIR/safe_name(Path(raw).stem)
                if folder.exists(): folder=MODS_DIR/f"{folder.name}_{datetime.now().strftime('%H%M%S')}"
                folder.mkdir()
                for info in z.infolist():
                    dest=(folder/info.filename).resolve()
                    if not str(dest).startswith(str(folder.resolve())+os.sep) and dest!=folder.resolve():
                        raise ValueError("Archive contains an unsafe path.")
                z.extractall(folder)
            self.refresh_mods(); self.status.set("ZIP imported safely into the local mod library.")
        except Exception as e: messagebox.showerror("ZIP import failed",str(e))

    def export_mod_list(self):
        entries=[]
        for item in sorted(MODS_DIR.iterdir()):
            try:
                size=sum(x.stat().st_size for x in item.rglob("*") if x.is_file()) if item.is_dir() else item.stat().st_size
                entries.append({"name":item.name,"type":"folder" if item.is_dir() else (item.suffix or "file"),"size_bytes":size})
            except OSError:
                continue
        path=filedialog.asksaveasfilename(defaultextension=".json",initialfile="CosmoStrap-Mod-Library.json",filetypes=[("JSON files","*.json")])
        if path:
            save_json(Path(path),{"exported":datetime.now().isoformat(),"items":entries})
            self.status.set("Mod library list exported.")

    def remove_mod(self):
        sel=self.mod_tree.selection()
        if not sel:return
        p=Path(sel[0])
        if messagebox.askyesno("Remove library item",f"Remove {p.name} from CosmoStrap's library?"):
            try:
                shutil.rmtree(p) if p.is_dir() else p.unlink()
                self.refresh_mods()
            except Exception as e: messagebox.showerror("Remove failed",str(e))

    def page_backups(self):
        self.hero("Backup Center","Back up settings, FastFlag profiles, and your local mod library.")
        panel=self.panel(self.content); panel.pack(fill="x",pady=5)
        row=tk.Frame(panel,bg=self.theme["panel"]); row.pack(fill="x",padx=15,pady=15)
        self.button(row,"Create Backup ZIP",self.create_backup,True).pack(side="left",padx=4)
        self.button(row,"Restore Backup ZIP",self.restore_backup).pack(side="left",padx=4)
        self.button(row,"Open Backup Folder",lambda:self.open_path(BACKUPS_DIR)).pack(side="left",padx=4)
        self.label(self.content,"A pre-restore backup is created automatically. Roblox client files are not included.",9,self.theme["muted"],bg=self.theme["bg"]).pack(anchor="w",pady=8)

    def create_backup(self):
        target=filedialog.asksaveasfilename(defaultextension=".zip",initialdir=str(BACKUPS_DIR),initialfile="CosmoStrap-Backup-"+datetime.now().strftime("%Y%m%d-%H%M%S")+".zip",filetypes=[("ZIP backup","*.zip")])
        if not target:return
        try:
            with zipfile.ZipFile(target,"w",zipfile.ZIP_DEFLATED) as archive:
                if CONFIG_FILE.exists():archive.write(CONFIG_FILE,"config.json")
                for name,folder in [("Profiles",PROFILES_DIR),("ModLibrary",MODS_DIR)]:
                    for item in folder.rglob("*"):
                        if item.is_file():archive.write(item,str(Path(name)/item.relative_to(folder)))
            self.log_activity("Backup created",target)
            messagebox.showinfo("Backup created","Saved to: "+target)
        except Exception as exc:messagebox.showerror("Backup failed",str(exc))

    def restore_backup(self):
        raw=filedialog.askopenfilename(initialdir=str(BACKUPS_DIR),filetypes=[("ZIP backup","*.zip")])
        if not raw:return
        if not messagebox.askyesno("Restore backup","Replace matching CosmoStrap settings and library data?"):return
        try:
            self._save_pre_restore_backup()
            allowed={"config.json","Profiles","ModLibrary"}
            with zipfile.ZipFile(raw) as archive:
                for info in archive.infolist():
                    rel=Path(info.filename)
                    if rel.is_absolute() or ".." in rel.parts or not rel.parts or rel.parts[0] not in allowed:raise ValueError("Unsafe backup path.")
                for info in archive.infolist():
                    rel=Path(info.filename)
                    if info.is_dir():continue
                    dest=APP_DIR/rel;dest.parent.mkdir(parents=True,exist_ok=True)
                    with archive.open(info) as source,dest.open("wb") as output:shutil.copyfileobj(source,output)
            self.config_data=load_json(CONFIG_FILE,DEFAULT_CONFIG.copy())
            self.show_page("Backups")
            messagebox.showinfo("Restore complete","Backup restored. A pre-restore backup was saved.")
        except Exception as exc:messagebox.showerror("Restore failed",str(exc))

    def _save_pre_restore_backup(self):
        target=BACKUPS_DIR/("PreRestore-"+datetime.now().strftime("%Y%m%d-%H%M%S")+".zip")
        with zipfile.ZipFile(target,"w",zipfile.ZIP_DEFLATED) as archive:
            if CONFIG_FILE.exists():archive.write(CONFIG_FILE,"config.json")
            for name,folder in [("Profiles",PROFILES_DIR),("ModLibrary",MODS_DIR)]:
                for item in folder.rglob("*"):
                    if item.is_file():archive.write(item,str(Path(name)/item.relative_to(folder)))

    def page_global_settings(self):
        self.hero('Global Settings', 'Set a custom FPS preference and graphics quality.')
        p=self.panel(self.content); p.pack(fill='x',pady=5)
        self.label(p,'FPS LIMIT',11,self.theme['fg'],True).pack(anchor='w',padx=18,pady=(15,5))
        self.fps_var=tk.StringVar(value=str(self.config_data.get('fps_limit','240')))
        tk.Entry(p,textvariable=self.fps_var,width=20,bg=self.theme['panel2'],fg=self.theme['fg'],insertbackground=self.theme['fg'],relief='flat').pack(anchor='w',padx=18,ipady=8,pady=5)
        self.label(p,'Leave blank for unlimited FPS.',9,self.theme['muted']).pack(anchor='w',padx=18,pady=(0,14))
        self.label(p,'GAME QUALITY',11,self.theme['fg'],True).pack(anchor='w',padx=18,pady=(4,5))
        self.quality_var=tk.StringVar(value=self.config_data.get('game_quality','Automatic'))
        ttk.Combobox(p,textvariable=self.quality_var,values=['Automatic','Low','Medium','High'],state='readonly',width=18).pack(anchor='w',padx=18,pady=(0,14))
        self.button(p,'Save Global Settings',self.save_global_settings,True).pack(anchor='w',padx=18,pady=(0,16))

    def save_global_settings(self):
        raw=self.fps_var.get().strip()
        if raw:
            try:
                n=int(raw)
                if n<1 or n>10000: raise ValueError
            except ValueError:
                messagebox.showerror('Invalid FPS','Enter a whole number from 1 to 10000, or leave blank for unlimited.')
                return
        self.config_data['fps_limit']=raw
        self.config_data['game_quality']=self.quality_var.get()
        save_json(CONFIG_FILE,self.config_data)
        self.status.set('Global settings saved.')

    def page_launch(self):
        self.hero("Launch Center", "Choose your Roblox client and configure simple launch behavior.")
        p=self.panel(self.content); p.pack(fill="x",pady=5)
        self.label(p,"ROBLOX PLAYER",11,self.theme["fg"],True).pack(anchor="w",padx=18,pady=(15,4))
        self.label(p,str(self.roblox_exe) if self.roblox_exe else "RobloxPlayerBeta.exe was not detected.",9,self.theme["muted"],wraplength=780,justify="left").pack(anchor="w",padx=18,pady=4)
        row=tk.Frame(p,bg=self.theme["panel"]); row.pack(fill="x",padx=15,pady=12)
        self.button(row,"Find Roblox EXE",self.choose_roblox).pack(side="left",padx=3)
        self.button(row,"Open Roblox Folder",self.open_roblox_folder).pack(side="left",padx=3)
        self.button(row,"Launch Roblox",self.launch_roblox,True).pack(side="left",padx=3)
        p2=self.panel(self.content); p2.pack(fill="x",pady=10)
        self.label(p2,"LAUNCH ARGUMENTS",10,self.theme["muted"],True).pack(anchor="w",padx=18,pady=(14,4))
        self.launch_entry=tk.Entry(p2,bg=self.theme["panel2"],fg=self.theme["fg"],insertbackground=self.theme["fg"],relief="flat")
        self.launch_entry.insert(0,self.config_data.get("launch_args",""))
        self.launch_entry.pack(fill="x",padx=18,ipady=8,pady=5)
        self.button(p2,"Save launch options",self.save_launch_args).pack(anchor="e",padx=18,pady=(5,14))
        self.label(self.content,"Launch arguments are passed only to the selected Roblox executable. Unsupported arguments may be ignored.",8,self.theme["muted"],bg=self.theme["bg"]).pack(anchor="w")

    def choose_roblox(self):
        raw=filedialog.askopenfilename(filetypes=[("Roblox Player","RobloxPlayerBeta.exe"),("Applications","*.exe")])
        if raw:
            self.roblox_exe=Path(raw); self.config_data["roblox_path"]=raw; self.refresh_install_status(); self.show_page("Launch")

    def save_launch_args(self):
        self.config_data["launch_args"]=self.launch_entry.get().strip(); save_json(CONFIG_FILE,self.config_data); self.status.set("Launch options saved.")

    def launch_roblox(self):
        try:
            exe=self.roblox_exe or find_roblox()
            if exe and exe.exists():
                args=self.config_data.get("launch_args","")
                subprocess.Popen([str(exe),*args.split()])
            else:
                os.startfile("roblox-player:")
            self.log_activity("Launch Roblox","Launch requested")
            self.status.set("Roblox launch requested.")
        except Exception as e:
            messagebox.showerror("Launch failed",f"Could not start Roblox: {e}")

    def open_roblox_folder(self):
        exe=self.roblox_exe or find_roblox()
        if exe and exe.exists(): self.open_path(exe.parent)
        else: messagebox.showinfo("Roblox not found","Select RobloxPlayerBeta.exe first.")

    def open_path(self,path):
        try:
            path=Path(path); path.mkdir(parents=True,exist_ok=True); os.startfile(str(path))
        except Exception as e: messagebox.showerror("Could not open folder",str(e))

    def page_appearance(self):
        self.hero("Appearance Lab", "Give CosmoStrap its own look. Theme changes are saved on this PC.")
        p=self.panel(self.content); p.pack(fill="x",pady=5)
        self.label(p,"BUILT-IN THEMES",11,self.theme["fg"],True).pack(anchor="w",padx=18,pady=(15,8))
        for name,colors in THEMES.items():
            row=tk.Frame(p,bg=self.theme["panel"]); row.pack(fill="x",padx=18,pady=5)
            swatch=tk.Frame(row,bg=colors["accent"],width=28,height=22); swatch.pack(side="left",padx=(0,10)); swatch.pack_propagate(False)
            self.label(row,name,10,self.theme["fg"],bg=self.theme["panel"]).pack(side="left")
            self.button(row,"Use Theme",lambda n=name:self.set_theme(n)).pack(side="right")
        self.button(p,"Choose Custom Accent Color",self.choose_custom_accent).pack(anchor="w",padx=18,pady=(4,14))
        self.label(self.content,"Custom accent applies after restarting CosmoStrap.",9,self.theme["muted"],bg=self.theme["bg"]).pack(anchor="w",pady=10)

    def choose_custom_accent(self):
        picked=colorchooser.askcolor(color=self.theme["accent"],title="Choose CosmoStrap accent")
        if picked and picked[1]:
            self.config_data["accent_override"]=picked[1]
            save_json(CONFIG_FILE,self.config_data)
            messagebox.showinfo("Accent saved","Restart CosmoStrap to apply your custom accent.")

    def set_theme(self,name):
        self.config_data["accent_override"]=""
        self.config_data["theme"]=name; save_json(CONFIG_FILE,self.config_data)
        messagebox.showinfo("Theme saved","Restart CosmoStrap to apply the selected theme everywhere.")
        self.status.set(f"Theme set to {name}. Restart to apply.")

    def page_tools(self):
        self.hero("Tools & Diagnostics", "Local maintenance tools and checks for common setup problems.")
        grid=tk.Frame(self.content,bg=self.theme["bg"]); grid.pack(fill="x")
        p=self.panel(grid); p.pack(side="left",fill="both",expand=True,padx=(0,8))
        self.label(p,"DIAGNOSTICS",11,self.theme["fg"],True).pack(anchor="w",padx=16,pady=(15,7))
        exe=self.roblox_exe or find_roblox()
        checks=[
            ("Roblox executable", "Found" if exe and exe.exists() else "Not found"),
            ("ClientSettings folder", "Exists" if exe and (exe.parent/"ClientSettings").exists() else "Not created"),
            ("Active profile", self.config_data.get("active_profile","Default")),
            ("Backup files", str(len(list(BACKUPS_DIR.glob("*.json"))))),
            ("Mod library items", str(len(list(MODS_DIR.iterdir())))),
        ]
        for k,v in checks:
            r=tk.Frame(p,bg=self.theme["panel"]); r.pack(fill="x",padx=16,pady=4)
            self.label(r,k,9,self.theme["muted"],bg=self.theme["panel"]).pack(side="left")
            self.label(r,v,9,self.theme["fg"],True,bg=self.theme["panel"]).pack(side="right")
        self.button(p,"Save diagnostic report",self.save_diagnostics).pack(anchor="w",padx=16,pady=12)
        p2=self.panel(grid); p2.pack(side="left",fill="both",expand=True,padx=(8,0))
        self.label(p2,"CLEANER",11,self.theme["fg"],True).pack(anchor="w",padx=16,pady=(15,7))
        self.label(p2,"Remove old CosmoStrap backups and app logs only. Roblox installation files are not touched.",9,self.theme["muted"],wraplength=350,justify="left").pack(anchor="w",padx=16,pady=4)
        self.button(p2,"Open Backups",lambda:self.open_path(BACKUPS_DIR)).pack(anchor="w",padx=16,pady=5)
        self.button(p2,"Clean old CosmoStrap backups",self.clean_backups).pack(anchor="w",padx=16,pady=5)
        self.button(p2,"Open App Data",lambda:self.open_path(APP_DIR)).pack(anchor="w",padx=16,pady=5)
        self.button(p2,"Reset CosmoStrap to Defaults",self.reset_cosmostrap).pack(anchor="w",padx=16,pady=5)
        self.button(p2,"Open Roblox Logs",self.open_roblox_logs).pack(anchor="w",padx=16,pady=5)

    def save_diagnostics(self):
        exe=self.roblox_exe or find_roblox()
        report={"created":datetime.now().isoformat(),"app_version":APP_VERSION,"roblox_exe":str(exe) if exe else None,
                "active_profile":self.config_data.get("active_profile","Default"),
                "backup_count":len(list(BACKUPS_DIR.glob("*.json"))),"mod_library_count":len(list(MODS_DIR.iterdir()))}
        path=filedialog.asksaveasfilename(defaultextension=".json",initialfile="CosmoStrap-Diagnostics.json",filetypes=[("JSON","*.json")])
        if path: save_json(Path(path),report); self.status.set("Diagnostic report saved.")

    def clean_backups(self):
        days=int(self.config_data.get("cleaner_days",30))
        cutoff=datetime.now()-timedelta(days=days)
        candidates=[p for p in list(BACKUPS_DIR.glob("*"))+list(LOGS_DIR.glob("*")) if p.is_file() and datetime.fromtimestamp(p.stat().st_mtime)<cutoff]
        if not candidates:
            messagebox.showinfo("Cleaner","No old CosmoStrap files need cleaning."); return
        if messagebox.askyesno("Confirm cleanup",f"Delete {len(candidates)} old CosmoStrap backup/log files older than {days} days?"):
            for p in candidates:
                try:p.unlink()
                except OSError:pass
            self.status.set(f"Removed {len(candidates)} old CosmoStrap files.")

    def open_roblox_logs(self):
        logs=LOCAL/"Roblox"/"logs"
        if logs.exists(): self.open_path(logs)
        else: messagebox.showinfo("Logs not found","The Roblox logs folder was not found.")

    def page_settings(self):
        self.hero("Settings", "Configure CosmoStrap's local behavior.")
        p=self.panel(self.content); p.pack(fill="x",pady=5)
        self.label(p,"SAFETY & CONFIRMATIONS",11,self.theme["fg"],True).pack(anchor="w",padx=18,pady=(15,8))
        self.confirm_var=tk.BooleanVar(value=self.config_data.get("confirm_flags",True))
        tk.Checkbutton(p,text="Ask before applying FastFlags",variable=self.confirm_var,command=self.save_settings,
                       bg=self.theme["panel"],fg=self.theme["fg"],selectcolor=self.theme["panel2"],activebackground=self.theme["panel"],
                       activeforeground=self.theme["fg"]).pack(anchor="w",padx=16,pady=4)
        row=tk.Frame(p,bg=self.theme["panel"]); row.pack(fill="x",padx=18,pady=10)
        self.label(row,"Clean backups older than (days)",9,self.theme["muted"],bg=self.theme["panel"]).pack(side="left")
        self.clean_var=tk.StringVar(value=str(self.config_data.get("cleaner_days",30)))
        tk.Entry(row,textvariable=self.clean_var,width=8,bg=self.theme["panel2"],fg=self.theme["fg"],insertbackground=self.theme["fg"],relief="flat").pack(side="left",padx=10,ipady=5)
        self.startup_var=tk.BooleanVar(value=bool(self.config_data.get("launch_on_startup",False)))
        tk.Checkbutton(p,text="Start CosmoStrap when I sign in to Windows",variable=self.startup_var,command=self.save_settings,bg=self.theme["panel"],fg=self.theme["fg"],selectcolor=self.theme["panel2"],activebackground=self.theme["panel"],activeforeground=self.theme["fg"]).pack(anchor="w",padx=16,pady=5)
        self.button(p,"Save Settings",self.save_settings,True).pack(anchor="e",padx=18,pady=(3,15))
        p2=self.panel(self.content); p2.pack(fill="x",pady=10)
        self.label(p2,"DATA LOCATION",10,self.theme["muted"],True).pack(anchor="w",padx=18,pady=(13,4))
        self.label(p2,str(APP_DIR),9,self.theme["fg"],wraplength=760,justify="left").pack(anchor="w",padx=18,pady=(0,8))
        self.button(p2,"Open Data Folder",lambda:self.open_path(APP_DIR)).pack(anchor="w",padx=18,pady=(0,13))

    def save_settings(self):
        self.config_data["confirm_flags"]=bool(self.confirm_var.get())
        try:self.config_data["cleaner_days"]=max(1,min(3650,int(self.clean_var.get())))
        except ValueError:self.config_data["cleaner_days"]=30
        self.config_data["launch_on_startup"]=bool(self.startup_var.get())
        try:
            import winreg
            key=winreg.OpenKey(winreg.HKEY_CURRENT_USER,r"Software\\Microsoft\\Windows\\CurrentVersion\\Run",0,winreg.KEY_SET_VALUE)
            if self.config_data["launch_on_startup"]:
                winreg.SetValueEx(key,"CosmoStrap",0,winreg.REG_SZ,chr(34)+str(Path(sys.executable).resolve())+chr(34))
            else:
                try: winreg.DeleteValue(key,"CosmoStrap")
                except FileNotFoundError: pass
            winreg.CloseKey(key)
        except Exception as exc:
            messagebox.showwarning("Startup option","Could not update Windows startup: "+str(exc))
        save_json(CONFIG_FILE,self.config_data); self.status.set("Settings saved.")


    def log_activity(self, action, details=""):
        try:
            with (LOGS_DIR/"activity.log").open("a",encoding="utf-8") as stream:
                stream.write("{} | {} | {}\n".format(datetime.now().isoformat(timespec="seconds"), action, str(details)[:200]))
        except OSError:
            pass

    def page_update_history(self):
        self.hero("Update History", "Published desktop releases and their notes.")
        p=self.panel(self.content); p.pack(fill="both",expand=True)
        box=tk.Text(p,height=24,bg=self.theme["panel2"],fg=self.theme["fg"],relief="flat",wrap="word")
        box.pack(fill="both",expand=True,padx=12,pady=12)
        box.insert("end","Loading GitHub release history…"); box.configure(state="disabled")
        def worker():
            try:
                req=urllib.request.Request("https://api.github.com/repos/ellisonnathan956-dotcom/cosmostrap-website/releases?per_page=15",headers={"User-Agent":"CosmoStrap"})
                with urllib.request.urlopen(req,timeout=15) as response: data=json.loads(response.read().decode("utf-8"))
                rows=[]
                for item in data:
                    if "desktop" in item.get("tag_name","").lower():
                        rows.append("{}\n{}\n{}\n{}\n\n".format(item.get("name") or item.get("tag_name",""),item.get("published_at") or "",item.get("body") or "No release notes.",item.get("html_url") or ""))
                result="".join(rows) or "No desktop releases found."
            except Exception as exc: result="Could not load release history: "+str(exc)
            def finish():
                if box.winfo_exists():
                    box.configure(state="normal"); box.delete("1.0","end"); box.insert("end",result); box.configure(state="disabled")
            self.after(0,finish)
        threading.Thread(target=worker,daemon=True).start()

    def page_performance(self):
        self.hero("Performance Dashboard", "Check Roblox process memory and basic network latency.")
        p=self.panel(self.content); p.pack(fill="x")
        self.perf_label=self.label(p,"Checking…",12,self.theme["fg"],bg=self.theme["panel"],justify="left")
        self.perf_label.pack(anchor="w",padx=18,pady=16)
        self.button(p,"Refresh",self.refresh_performance,True).pack(anchor="w",padx=18,pady=(0,14))
        self.label(self.content,"Roblox does not expose supported live FPS data to an external launcher. This ping is a basic sample to www.roblox.com, not in-game server ping.",9,self.theme["muted"],bg=self.theme["bg"],wraplength=760,justify="left").pack(anchor="w",pady=10)
        self.refresh_performance()

    def refresh_performance(self):
        if not hasattr(self,"perf_label") or not self.perf_label.winfo_exists(): return
        self.perf_label.configure(text="Checking…")
        def worker():
            try:
                r=subprocess.run(["tasklist","/FI","IMAGENAME eq RobloxPlayerBeta.exe","/FO","CSV","/NH"],capture_output=True,text=True,timeout=5)
                line=next((x for x in r.stdout.splitlines() if "RobloxPlayerBeta.exe" in x), "")
                cols=line.split('","')
                memory=cols[4].strip('"') if len(cols)>4 else "Not running"
            except Exception: memory="Unavailable"
            try:
                r=subprocess.run(["ping","-n","1","-w","1500","www.roblox.com"],capture_output=True,text=True,timeout=4)
                m=re.search(r"time[=<]([0-9]+)\s*ms",r.stdout,re.I)
                ping=m.group(1)+" ms" if m else "No reply"
            except Exception: ping="Unavailable"
            def finish():
                if hasattr(self,"perf_label") and self.perf_label.winfo_exists():
                    self.perf_label.configure(text="Roblox process memory: {}\nNetwork sample: {}".format(memory,ping))
            self.after(0,finish)
        threading.Thread(target=worker,daemon=True).start()

    def page_mod_browser(self):
        self.hero("Mod Browser", "Search and open items already in your local mod library.")
        self.label(self.content,"Local library browser only. It does not download unverified third-party files or install mods into Roblox.",9,self.theme["muted"],bg=self.theme["bg"]).pack(anchor="w",pady=(0,8))
        query=tk.StringVar()
        entry=tk.Entry(self.content,textvariable=query,bg=self.theme["panel"],fg=self.theme["fg"],insertbackground=self.theme["fg"],relief="flat")
        entry.pack(fill="x",pady=(0,8),ipady=8)
        p=self.panel(self.content); p.pack(fill="both",expand=True)
        tree=ttk.Treeview(p,columns=("type","size"),show="tree headings")
        tree.heading("#0",text="LIBRARY ITEM"); tree.heading("type",text="TYPE"); tree.heading("size",text="SIZE")
        tree.pack(fill="both",expand=True,padx=8,pady=8)
        def refresh(*_):
            tree.delete(*tree.get_children())
            for item in sorted(MODS_DIR.iterdir()):
                if query.get().lower() not in item.name.lower(): continue
                try:
                    size=sum(x.stat().st_size for x in item.rglob("*") if x.is_file()) if item.is_dir() else item.stat().st_size
                    tree.insert("","end",iid=str(item),text=item.name,values=("Folder" if item.is_dir() else item.suffix or "File",f"{size/1024:.1f} KB"))
                except OSError: pass
        query.trace_add("write",refresh); refresh()
        row=tk.Frame(self.content,bg=self.theme["bg"]); row.pack(fill="x",pady=8)
        self.button(row,"Import Files",self.import_mod_files,True).pack(side="left",padx=3)
        def open_selected():
            sel=tree.selection()
            if not sel:return
            path=Path(sel[0])
            if path.is_dir(): self.open_path(path)
            else:
                try: os.startfile(str(path))
                except Exception as exc: messagebox.showerror("Open failed",str(exc))
        self.button(row,"Open Selected",open_selected).pack(side="left",padx=3)
        self.button(row,"Open Library Folder",lambda:self.open_path(MODS_DIR)).pack(side="left",padx=3)

    def page_activity_log(self):
        self.hero("Activity Log", "Local history of important CosmoStrap actions.")
        p=self.panel(self.content); p.pack(fill="both",expand=True)
        box=tk.Text(p,height=24,bg=self.theme["panel2"],fg=self.theme["fg"],relief="flat",wrap="word")
        box.pack(fill="both",expand=True,padx=12,pady=12)
        path=LOGS_DIR/"activity.log"
        box.insert("end",path.read_text(encoding="utf-8") if path.exists() else "No activity recorded yet.")
        box.configure(state="disabled")
        self.button(p,"Open Log Folder",lambda:self.open_path(LOGS_DIR)).pack(anchor="w",padx=12,pady=(0,10))

    def reset_cosmostrap(self):
        if not messagebox.askyesno("Reset CosmoStrap","Create a safety backup, then reset preferences and FastFlag profiles? Your mod library and Roblox installation will be kept."): return
        try:
            backup=BACKUPS_DIR/("Pre-Reset-"+datetime.now().strftime("%Y%m%d-%H%M%S")+".zip")
            with zipfile.ZipFile(backup,"w",zipfile.ZIP_DEFLATED) as archive:
                if CONFIG_FILE.exists(): archive.write(CONFIG_FILE,"config.json")
                for item in PROFILES_DIR.rglob("*"):
                    if item.is_file(): archive.write(item,str(Path("Profiles")/item.relative_to(PROFILES_DIR)))
            for item in PROFILES_DIR.glob("*.json"):
                if item.name!="Default.json": item.unlink(missing_ok=True)
            save_json(PROFILES_DIR/"Default.json",{})
            self.config_data=DEFAULT_CONFIG.copy(); save_json(CONFIG_FILE,self.config_data)
            self.log_activity("Reset","Preferences and FastFlag profiles restored")
            messagebox.showinfo("Reset complete","Defaults restored. Safety backup saved: "+backup.name)
            self.show_page("Home")
        except Exception as exc: messagebox.showerror("Reset failed",str(exc))

    def page_about(self):
        self.hero("About CosmoStrap", "An independent community-made Roblox setup utility.")
        p=self.panel(self.content); p.pack(fill="x")
        self.label(p,f"COSMOSTRAP {APP_VERSION}",16,self.theme["fg"],True).pack(anchor="w",padx=20,pady=(18,7))
        self.label(p,"CosmoStrap is not affiliated with or endorsed by Roblox Corporation, Froststrap, Fishstrap, or Bloxstrap.",9,self.theme["muted"],wraplength=760,justify="left").pack(anchor="w",padx=20,pady=5)
        self.button(p, "Check for Updates", lambda: self.check_for_updates(silent=False)).pack(anchor="w", padx=20, pady=(8, 4))
        self.label(p,"Important limitations",11,self.theme["fg"],True).pack(anchor="w",padx=20,pady=(14,5))
        limitations=[
            "Roblox may ignore or restrict FastFlags. No flag is guaranteed to work.",
            "The mod page organizes files locally; it does not inject, patch, or install mods into Roblox.",
            "CosmoStrap does not collect Roblox passwords, cookies, or account tokens.",
            "Quick Join searches public experiences and requests a random available public server; Roblox controls the final launch.",
        ]
        for line in limitations:
            self.label(p,"• "+line,9,self.theme["muted"],wraplength=760,justify="left").pack(anchor="w",padx=22,pady=3)
        self.label(p,"Use only settings and files you trust. Back up your configuration before changing it.",9,self.theme["fg"]).pack(anchor="w",padx=20,pady=(12,18))

    def on_close(self):
        save_json(CONFIG_FILE,self.config_data)
        self.destroy()

if __name__ == "__main__":
    try:
        app=CosmoStrap()
        app.mainloop()
    except Exception as exc:
        try:
            LOGS_DIR.mkdir(parents=True,exist_ok=True)
            (LOGS_DIR/"startup-error.txt").write_text(str(exc),encoding="utf-8")
        except Exception: pass
        raise