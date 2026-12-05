"""Graphical launcher for the offline Linux installer."""
from pathlib import Path
from queue import Empty, Queue
import subprocess
import sys
from threading import Thread
import tkinter as tk
from tkinter import filedialog, messagebox, ttk


HERE = Path(__file__).resolve().parent
SUCCESS = 'Installed HylianSurvivors. You can start your game/launcher (e.g. Longshot).'


class Setup(ttk.Frame):
    def __init__(self, window):
        super().__init__(window, padding=16)
        self.window = window
        self.output = Queue()
        self.controls = []
        self.running = False
        self.paths = {
            'romfs': tk.StringVar(window),
            'mods': tk.StringVar(window),
        }
        self.pack(fill='both', expand=True)
        self.columnconfigure(0, weight=1)
        self.rowconfigure(5, weight=1)
        window.protocol('WM_DELETE_WINDOW', self.close)

        for row, key, label in (
            (0, 'romfs', 'romfs folder (e.g. LongshotLauncher-data/builds/rc/romfs)'),
            (2, 'mods', 'mods folder (e.g. LongshotLauncher-data/builds/rc/mods)'),
        ):
            ttk.Label(self, text=label).grid(row=row, column=0, columnspan=2, sticky='w')
            entry = ttk.Entry(self, textvariable=self.paths[key], width=64)
            entry.grid(row=row + 1, column=0, sticky='ew', pady=(4, 12))
            button = ttk.Button(self, text='Browse…', command=lambda path=key: self.browse(path))
            button.grid(row=row + 1, column=1, padx=(8, 0), pady=(4, 12))
            self.controls.extend((entry, button))

        self.status = tk.StringVar(window, 'Choose your folders. Setup can create the mods folder.')
        ttk.Label(self, textvariable=self.status, wraplength=530).grid(
            row=4, column=0, columnspan=2, sticky='w', pady=(0, 8))
        self.log = tk.Text(self, height=10, width=55, wrap='char', state='disabled')
        self.log.grid(row=5, column=0, columnspan=2, sticky='nsew')
        scrollbar = ttk.Scrollbar(self, command=self.log.yview)
        scrollbar.grid(row=5, column=2, sticky='ns')
        self.log.config(yscrollcommand=scrollbar.set)
        install = ttk.Button(self, text='Install', command=self.start)
        install.grid(row=6, column=1, sticky='e', pady=(12, 0))
        self.controls.append(install)
        ttk.Button(self, text='Close', command=self.close).grid(row=6, column=0, sticky='e', padx=(0, 8), pady=(12, 0))
        self.controls[0].focus_set()

    def browse(self, key):
        current = self.paths[key].get()
        if key == 'mods' and not current and self.paths['romfs'].get():
            current = str(Path(self.paths['romfs'].get()).parent)
        selected = filedialog.askdirectory(
            parent=self.window, title=f'Choose the {key} folder',
            initialdir=current or None, mustexist=key == 'romfs')
        if selected:
            self.paths[key].set(selected)

    def start(self):
        if self.running:
            return
        romfs = self.paths['romfs'].get()
        mods = self.paths['mods'].get()
        if not romfs or not mods:
            messagebox.showerror('Choose folders', 'Select both the romfs and mods folders.', parent=self.window)
            return
        self.running = True
        for control in self.controls:
            control.state(['disabled'])
        self.status.set('Building and installing HylianSurvivors…')
        self.log.config(state='normal')
        self.log.delete('1.0', 'end')
        self.log.config(state='disabled')
        command = [
            sys.executable, '-I', '-B', '-u', '-X', 'utf8', str(HERE / 'install.py'),
            '--romfs', romfs, '--mods', mods, '--create-mods',
        ]
        Thread(target=self.run_install, args=(command,), daemon=True).start()
        self.after(100, self.show_output)

    def run_install(self, command):
        try:
            with subprocess.Popen(
                command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                encoding='utf-8', errors='replace',
            ) as process:
                for line in process.stdout:
                    self.output.put(line)
                code = process.wait()
        except OSError as error:
            self.output.put(f'Installation failed. {error}\n')
            code = 1
        self.output.put(code)

    def show_output(self):
        self.log.config(state='normal')
        try:
            while True:
                item = self.output.get_nowait()
                if isinstance(item, int):
                    self.running = False
                    for control in self.controls:
                        control.state(['!disabled'])
                    self.status.set(SUCCESS if item == 0 else 'Installation failed. See the details below.')
                    break
                self.log.insert('end', item)
        except Empty:
            pass
        self.log.config(state='disabled')
        self.log.see('end')
        if self.running:
            self.after(100, self.show_output)

    def close(self):
        if self.running:
            self.status.set('Installation is in progress. Wait for it to finish before closing setup.')
        else:
            self.window.destroy()


def main():
    try:
        window = tk.Tk()
    except tk.TclError as error:
        print(f'Could not open setup. {error}\nPass --romfs and --mods to install from Terminal.', file=sys.stderr)
        return 1
    window.title('Hylian Survivors Setup')
    icon = tk.PhotoImage(file=HERE / 'hylian-survivors-setup.png')
    window.iconphoto(True, icon)
    Setup(window)
    window.mainloop()
    return 0


if __name__ == '__main__':
    sys.exit(main())
