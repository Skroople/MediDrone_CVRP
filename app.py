import csv
import math
import multiprocessing as mp
import queue
import sys
import time
import tkinter as tk
import traceback
from datetime import datetime
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from tkinter import font as tkfont

CRASH_LOG = Path(__file__).resolve().parent / "app_error.log"


def log_crash(exc_type, exc, tb):
    CRASH_LOG.write_text("".join(traceback.format_exception(exc_type, exc, tb)), encoding="utf-8")
    if sys.stderr:
        sys.__excepthook__(exc_type, exc, tb)


sys.excepthook = log_crash

import matplotlib
matplotlib.use("TkAgg")
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure

from cvrp.checker import check
from cvrp.clarke_wright import route_cost
from cvrp.instance import (CROSSING_PENALTY, TEAM_SEED, bks_for, crossings, generate_team_rows, load_instance,
                           read_sol, write_sol, write_team_csv)
from cvrp.plotting import DARK, draw_convergence, draw_routes, style_axes
from cvrp.runner import solve

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
RESULTS = ROOT / "results"
RUN_LOG = RESULTS / "gui_runs.csv"
GENERATED = RESULTS / "generated"
TEAM_CSV = DATA / "team" / f"clinics_seed_{TEAM_SEED}.csv"

BG = "#0f1115"
PANEL = "#171a21"
FIELD = "#1f232c"
BORDER = "#2a2f3a"
FG = "#e6e8ee"
MUTED = "#8b93a7"
ACCENT = "#4f8cff"
ACCENT_HOVER = "#6b9dff"
GOOD = "#3ecf8e"
BAD = "#ff5c6c"

if sys.platform == "win32":
    FAMILY = "Segoe UI"
elif sys.platform == "darwin":
    FAMILY = "Helvetica Neue"
else:
    FAMILY = "DejaVu Sans"

NAMES = {"cw": "Clarke-Wright", "ts": "Tabu Search", "ga": "Genetic Algorithm", "sol": "Solution file"}
ORDER = ("cw", "ts", "ga", "sol")
SERIES_COLORS = {"ts": "#4f8cff", "ga": "#ffb547"}
MODES = {"cw": [], "ts": ["ts"], "ga": ["ga"], "both": ["ts", "ga"]}
LOG_FIELDS = ["timestamp", "instance", "algorithm", "seed", "time_limit_s", "tenure_min", "tenure_max",
              "population", "mutation_rate", "ls_rate", "cost", "routes", "K", "time_s", "iterations",
              "gap_pct", "feasible"]


def find_instances():
    found = {}
    for f in sorted((DATA / "cvrplib").glob("*.vrp")):
        found[f.stem] = f
    for f in sorted((DATA / "team").glob("*.csv")):
        found[f"{f.stem} (team instance)"] = f
    for f in sorted((DATA / "tiny").glob("*.vrp")):
        found[f"{f.stem} (tiny, exact optimum)"] = f
    return found


class App:
    def __init__(self, root):
        self.root = root
        self.instances = find_instances()
        self.inst = None
        self.inst_path = None
        self.bks = None
        self.results = {}
        self.params = {}
        self.ctx = mp.get_context("spawn")
        self.queue = self.ctx.Queue()
        self.stop_event = self.ctx.Event()
        self.process = None
        self.running = False
        self.run_started = 0.0

        root.title("MediDrone CVRP Solver")
        self.scale = max(1.0, root.winfo_fpixels("1i") / 96)
        width = min(self.px(1380), int(root.winfo_screenwidth() * 0.95))
        height = min(self.px(900), int(root.winfo_screenheight() * 0.9))
        root.geometry(f"{width}x{height}")
        root.minsize(min(self.px(1000), width), min(self.px(600), height))
        root.configure(bg=BG)
        root.protocol("WM_DELETE_WINDOW", self.on_close)

        self.setup_style()
        self.build_sidebar()
        self.build_main()

        if self.instances:
            first = next(iter(self.instances))
            self.instance_var.set(first)
            self.load(self.instances[first])
        root.after(100, self.poll)

    def px(self, value):
        return int(round(value * self.scale))

    def setup_style(self):
        s = ttk.Style(self.root)
        s.theme_use("clam")
        s.configure(".", background=BG, foreground=FG, fieldbackground=FIELD, bordercolor=BORDER,
                    lightcolor=BORDER, darkcolor=BORDER, troughcolor=FIELD, focuscolor=ACCENT,
                    selectbackground=ACCENT, selectforeground="white", font=(FAMILY, 11))
        s.configure("TFrame", background=BG)
        s.configure("Panel.TFrame", background=PANEL)
        s.configure("Panel.TLabel", background=PANEL, foreground=FG)
        s.configure("Muted.TLabel", background=PANEL, foreground=MUTED, font=(FAMILY, 10))
        s.configure("Title.TLabel", background=PANEL, foreground=FG, font=(FAMILY, 18, "bold"))
        s.configure("Section.TLabel", background=PANEL, foreground=MUTED, font=(FAMILY, 9, "bold"))
        s.configure("Status.TLabel", background=BG, foreground=MUTED, font=(FAMILY, 10))
        s.configure("Accent.TButton", background=ACCENT, foreground="white", borderwidth=0,
                    padding=(self.px(14), self.px(10)), font=(FAMILY, 12, "bold"))
        s.map("Accent.TButton", background=[("disabled", BORDER), ("active", ACCENT_HOVER)],
              foreground=[("disabled", MUTED)])
        s.configure("TButton", background=FIELD, foreground=FG, borderwidth=0, padding=(self.px(12), self.px(8)))
        s.map("TButton", background=[("disabled", PANEL), ("active", BORDER)], foreground=[("disabled", MUTED)])
        s.configure("TSpinbox", fieldbackground=FIELD, foreground=FG, arrowcolor=FG, background=FIELD,
                    insertcolor=FG, padding=self.px(5), arrowsize=self.px(12))
        s.map("TSpinbox", background=[("pressed", BORDER), ("active", BORDER)],
              arrowcolor=[("disabled", MUTED), ("pressed", "white"), ("active", "white")],
              fieldbackground=[("disabled", PANEL)], foreground=[("disabled", MUTED)],
              bordercolor=[("focus", ACCENT)], lightcolor=[("focus", FIELD)], darkcolor=[("focus", FIELD)])
        s.configure("TCombobox", fieldbackground=FIELD, foreground=FG, arrowcolor=FG, background=FIELD,
                    padding=self.px(5), arrowsize=self.px(14))
        s.map("TCombobox", fieldbackground=[("readonly", FIELD)], foreground=[("readonly", FG)],
              selectbackground=[("readonly", FIELD)], selectforeground=[("readonly", FG)],
              background=[("pressed", BORDER), ("active", BORDER), ("readonly", FIELD)],
              arrowcolor=[("disabled", MUTED), ("pressed", "white"), ("active", "white")],
              bordercolor=[("focus", ACCENT), ("active", BORDER)],
              lightcolor=[("focus", FIELD)], darkcolor=[("focus", FIELD)])
        s.configure("Panel.TRadiobutton", background=PANEL, foreground=FG, indicatorbackground=FIELD,
                    indicatorforeground="white", upperbordercolor=BORDER, lowerbordercolor=BORDER,
                    indicatorsize=self.px(12), indicatormargin=(0, 0, self.px(6), 0))
        s.map("Panel.TRadiobutton", background=[("active", PANEL)],
              indicatorbackground=[("selected", ACCENT), ("active", BORDER)],
              indicatorforeground=[("selected", "white")])
        row_height = int(tkfont.Font(family=FAMILY, size=11).metrics("linespace") * 1.8)
        s.configure("Treeview", background=PANEL, fieldbackground=PANEL, foreground=FG, rowheight=row_height,
                    borderwidth=0, font=(FAMILY, 11))
        s.configure("Treeview.Heading", background=FIELD, foreground=MUTED, relief="flat",
                    font=(FAMILY, 10, "bold"), padding=self.px(6))
        s.map("Treeview.Heading", background=[("active", BORDER)])
        s.map("Treeview", background=[("selected", BORDER)], foreground=[("selected", FG)])
        s.configure("TNotebook", background=BG, borderwidth=0)
        s.configure("TNotebook.Tab", background=PANEL, foreground=MUTED, padding=(self.px(18), self.px(8)), borderwidth=0)
        s.map("TNotebook.Tab", background=[("selected", FIELD)], foreground=[("selected", FG)])
        s.configure("Horizontal.TProgressbar", background=ACCENT, troughcolor=FIELD, borderwidth=0, thickness=self.px(6))
        s.configure("Vertical.TScrollbar", background=FIELD, troughcolor=PANEL, bordercolor=PANEL, arrowcolor=MUTED,
                    lightcolor=FIELD, darkcolor=FIELD, gripcount=0)
        s.map("Vertical.TScrollbar", background=[("active", BORDER)])
        self.root.option_add("*TCombobox*Listbox.background", FIELD)
        self.root.option_add("*TCombobox*Listbox.foreground", FG)
        self.root.option_add("*TCombobox*Listbox.selectBackground", ACCENT)
        self.root.option_add("*TCombobox*Listbox.selectForeground", "white")
        self.root.option_add("*TCombobox*Listbox.font", (FAMILY, 11))
        self.root.option_add("*TCombobox*Listbox.relief", "flat")
        self.root.option_add("*TCombobox*Listbox.borderWidth", 0)
        self.root.option_add("*TCombobox*Listbox.highlightThickness", 0)
        self.root.option_add("*TCombobox*Listbox.activeStyle", "none")

    def section(self, parent, text):
        ttk.Label(parent, text=text, style="Section.TLabel").pack(anchor="w", pady=(self.px(14), self.px(4)))

    def build_sidebar(self):
        outer = ttk.Frame(self.root, style="Panel.TFrame", padding=(self.px(22), self.px(20)))
        outer.pack(side="left", fill="y")
        buttons = ttk.Frame(outer, style="Panel.TFrame")
        buttons.pack(side="bottom", fill="x", pady=(self.px(12), 0))
        canvas = tk.Canvas(outer, bg=PANEL, highlightthickness=0, borderwidth=0)
        bar = ttk.Scrollbar(outer, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=bar.set)
        canvas.pack(side="left", fill="y", expand=True)
        side = ttk.Frame(canvas, style="Panel.TFrame")
        canvas.create_window((0, 0), window=side, anchor="nw")

        def fit(event=None):
            canvas.configure(scrollregion=(0, 0, side.winfo_reqwidth(), side.winfo_reqheight()),
                             width=side.winfo_reqwidth())
            if side.winfo_reqheight() > canvas.winfo_height() > 1:
                if not bar.winfo_ismapped():
                    bar.pack(side="left", fill="y", padx=(self.px(6), 0))
            elif bar.winfo_ismapped():
                bar.pack_forget()
                canvas.yview_moveto(0)

        def wheel(event):
            if bar.winfo_ismapped():
                step = -event.delta if sys.platform == "darwin" else -event.delta // 120
                canvas.yview_scroll(step, "units")

        side.bind("<Configure>", fit)
        canvas.bind("<Configure>", fit)
        canvas.bind("<Enter>", lambda e: self.root.bind_all("<MouseWheel>", wheel))
        canvas.bind("<Leave>", lambda e: self.root.unbind_all("<MouseWheel>"))

        ttk.Label(side, text="MediDrone CVRP", style="Title.TLabel").pack(anchor="w")
        ttk.Label(side, text="CMP3005 · Team 6 · Seed 18741", style="Muted.TLabel").pack(anchor="w", pady=(self.px(2), 0))

        self.section(side, "INSTANCE")
        self.instance_var = tk.StringVar()
        combo = self.combo = ttk.Combobox(side, textvariable=self.instance_var, values=list(self.instances),
                             state="readonly", font=(FAMILY, 11))
        combo.pack(fill="x")
        combo.bind("<<ComboboxSelected>>", lambda e: self.load(self.instances[self.instance_var.get()]))
        self.popdown = combo.tk.call("ttk::combobox::PopdownWindow", combo)
        self.root.after(40, self.track_dropdown)
        ttk.Button(side, text="Open instance file…", command=self.open_file).pack(fill="x", pady=(self.px(8), 0))
        seed_row = ttk.Frame(side, style="Panel.TFrame")
        seed_row.pack(fill="x", pady=(self.px(8), 0))
        ttk.Label(seed_row, text="Instance seed", style="Panel.TLabel").pack(side="left")
        self.gen_seed_var = tk.StringVar(value=str(TEAM_SEED))
        ttk.Button(seed_row, text="Generate", command=self.generate).pack(side="right")
        seed_entry = ttk.Entry(seed_row, textvariable=self.gen_seed_var, width=9, font=(FAMILY, 11))
        seed_entry.pack(side="right", padx=(self.px(8), self.px(6)))
        seed_entry.bind("<Return>", lambda e: self.generate())
        self.info_var = tk.StringVar()
        ttk.Label(side, textvariable=self.info_var, style="Muted.TLabel", justify="left").pack(anchor="w", pady=(self.px(10), 0))

        self.section(side, "ALGORITHM")
        self.mode_var = tk.StringVar(value="both")
        for value, text in (("cw", "Clarke-Wright only"), ("ts", "Clarke-Wright + Tabu Search"),
                            ("ga", "Clarke-Wright + Genetic Algorithm"), ("both", "Compare all three")):
            ttk.Radiobutton(side, text=text, value=value, variable=self.mode_var,
                            style="Panel.TRadiobutton", command=self.toggle_inputs).pack(anchor="w", pady=self.px(1))

        self.section(side, "SETTINGS")
        grid = ttk.Frame(side, style="Panel.TFrame")
        grid.pack(fill="x")
        self.time_var = tk.StringVar(value="10")
        self.seed_var = tk.StringVar(value="1")
        self.tmin_var = tk.StringVar(value="5")
        self.tmax_var = tk.StringVar(value="15")
        self.pop_var = tk.StringVar(value="30")
        self.mut_var = tk.StringVar(value="0.2")
        self.ls_var = tk.StringVar(value="0.2")
        self.inputs = {"common": [], "ts": [], "ga": []}
        fields = [("Time per algorithm (s)", self.time_var, 1, 600, 1, "common"),
                  ("Random seed", self.seed_var, 0, 999999, 1, "common"),
                  ("TS tenure min", self.tmin_var, 1, 100, 1, "ts"),
                  ("TS tenure max", self.tmax_var, 1, 100, 1, "ts"),
                  ("GA population", self.pop_var, 4, 500, 2, "ga"),
                  ("GA mutation rate", self.mut_var, 0, 1, 0.05, "ga"),
                  ("GA local search rate", self.ls_var, 0, 1, 0.05, "ga")]
        for row, (label, var, lo, hi, step, group) in enumerate(fields):
            ttk.Label(grid, text=label, style="Panel.TLabel").grid(row=row, column=0, sticky="w", pady=self.px(3),
                                                                   padx=(0, self.px(12)))
            spin = ttk.Spinbox(grid, from_=lo, to=hi, increment=step, textvariable=var, width=8, font=(FAMILY, 11))
            spin.grid(row=row, column=1, sticky="e", pady=self.px(3))
            self.inputs[group].append(spin)
        grid.columnconfigure(0, weight=1)

        files = ttk.Frame(buttons, style="Panel.TFrame")
        files.pack(fill="x", side="bottom")
        self.check_btn = ttk.Button(files, text="Check solution…", command=self.check_solution)
        self.check_btn.pack(side="left", fill="x", expand=True)
        self.save_btn = ttk.Button(files, text="Save results", command=self.save, state="disabled")
        self.save_btn.pack(side="left", fill="x", expand=True, padx=(self.px(8), 0))
        self.progress = ttk.Progressbar(buttons, mode="determinate", maximum=100)
        self.progress.pack(fill="x", side="bottom", pady=(0, self.px(14)))
        row = ttk.Frame(buttons, style="Panel.TFrame")
        row.pack(fill="x", side="bottom", pady=(0, self.px(10)))
        self.run_btn = ttk.Button(row, text="Run", style="Accent.TButton", command=self.run)
        self.run_btn.pack(side="left", fill="x", expand=True)
        self.stop_btn = ttk.Button(row, text="Stop", command=self.stop, state="disabled")
        self.stop_btn.pack(side="left", padx=(self.px(8), 0))

    def build_main(self):
        main = ttk.Frame(self.root, padding=(self.px(20), self.px(20), self.px(20), self.px(10)))
        main.pack(side="left", fill="both", expand=True)

        cols = ("algorithm", "cost", "routes", "time", "iterations", "gap", "checker")
        heads = ("Algorithm", "Cost", "Routes / K", "Time (s)", "Iterations", "Gap to BKS", "Checker")
        widths = (170, 120, 100, 100, 100, 110, 260)
        self.table = ttk.Treeview(main, columns=cols, show="headings", height=3, selectmode="none")
        heading_font = tkfont.Font(family=FAMILY, size=10, weight="bold")
        for c, h, w in zip(cols, heads, widths):
            w = max(self.px(w), heading_font.measure(h) + self.px(28))
            self.table.heading(c, text=h, anchor="w")
            self.table.column(c, width=w, minwidth=w if c != "checker" else self.px(120), anchor="w",
                              stretch=c == "checker")
        self.table.tag_configure("ok", foreground=GOOD)
        self.table.tag_configure("bad", foreground=BAD)
        self.table.pack(fill="x")
        self.bosphorus_var = tk.StringVar()
        ttk.Label(main, textvariable=self.bosphorus_var, style="Status.TLabel", wraplength=self.px(1000),
                  justify="left").pack(anchor="w", pady=(self.px(6), 0))

        self.tabs = ttk.Notebook(main)
        self.tabs.pack(fill="both", expand=True, pady=(self.px(16), 0))

        self.route_fig = Figure(figsize=(9, 5), facecolor=DARK["bg"])
        self.route_canvas = self.add_figure_tab(self.route_fig, "Routes")
        self.conv_fig = Figure(figsize=(9, 5), facecolor=DARK["bg"])
        self.conv_canvas = self.add_figure_tab(self.conv_fig, "Convergence")

        frame = ttk.Frame(self.tabs)
        self.details = tk.Text(frame, bg=PANEL, fg=FG, insertbackground=FG, relief="flat", wrap="word",
                               font=("Menlo" if sys.platform == "darwin" else "Consolas", 11),
                               padx=self.px(16), pady=self.px(12), highlightthickness=0, borderwidth=0)
        self.details.pack(fill="both", expand=True)
        self.tabs.add(frame, text="Route details")

        self.status_var = tk.StringVar(value="Ready.")
        ttk.Label(main, textvariable=self.status_var, style="Status.TLabel").pack(anchor="w", pady=(self.px(8), 0))

    def add_figure_tab(self, fig, title):
        frame = ttk.Frame(self.tabs)
        canvas = FigureCanvasTkAgg(fig, master=frame)
        canvas.get_tk_widget().configure(bg=DARK["bg"], highlightthickness=0)
        canvas.get_tk_widget().pack(fill="both", expand=True)
        self.tabs.add(frame, text=title)
        return canvas

    def track_dropdown(self):
        call = self.root.tk.call
        lb = self.popdown + ".f.l"
        if int(call("winfo", "exists", lb)) and int(call("winfo", "ismapped", self.popdown)):
            x = self.root.winfo_pointerx() - int(call("winfo", "rootx", lb))
            y = self.root.winfo_pointery() - int(call("winfo", "rooty", lb))
            if 0 <= x < int(call("winfo", "width", lb)) and 0 <= y < int(call("winfo", "height", lb)):
                index = int(call(lb, "nearest", y))
                if [int(i) for i in self.root.tk.splitlist(call(lb, "curselection"))] != [index]:
                    call(lb, "selection", "clear", 0, "end")
                    call(lb, "selection", "set", index)
                    call(lb, "activate", index)
        self.root.after(40, self.track_dropdown)

    def toggle_inputs(self):
        algos = MODES[self.mode_var.get()]
        for group, widgets in self.inputs.items():
            state = "normal" if group == "common" and algos or group in algos else "disabled"
            for w in widgets:
                w.configure(state=state)
        if not self.running and self.inst and not self.results:
            self.refresh()

    def generate(self):
        if self.running:
            return
        try:
            seed = int(self.gen_seed_var.get().strip())
            if seed < 0:
                raise ValueError
        except ValueError:
            messagebox.showerror("Invalid seed", "The instance seed must be a whole number of 0 or more.")
            return
        if seed == TEAM_SEED:
            name, path = next(((k, v) for k, v in self.instances.items() if v == TEAM_CSV), (None, TEAM_CSV))
        else:
            GENERATED.mkdir(parents=True, exist_ok=True)
            path = GENERATED / f"medidrone_seed_{seed}.csv"
            write_team_csv(path, generate_team_rows(seed))
            name = f"seed {seed} (generated)"
            self.instances[name] = path
            self.combo.configure(values=list(self.instances))
        if name:
            self.instance_var.set(name)
        self.load(path)
        if seed != TEAM_SEED:
            self.status_var.set(f"Generated a MediDrone instance from seed {seed} (demo only; the team instance is seed {TEAM_SEED}).")

    def open_file(self):
        path = filedialog.askopenfilename(
            title="Open CVRP instance", initialdir=DATA,
            filetypes=[("CVRP instances", "*.vrp *.csv"), ("CVRPLIB", "*.vrp"), ("Team CSV", "*.csv")])
        if not path:
            return
        name = Path(path).stem
        self.instances[name] = Path(path)
        self.combo.configure(values=list(self.instances))
        self.instance_var.set(name)
        self.load(Path(path))

    def load(self, path):
        if self.running:
            return
        try:
            inst = load_instance(path)
        except Exception as e:
            messagebox.showerror("Cannot load instance", str(e))
            return
        self.inst, self.inst_path, self.bks = inst, Path(path), bks_for(path)
        self.results = {}
        bks = f"{self.bks:g}" if self.bks else "not available"
        dist = "Euclidean, rounded (CVRPLIB)" if inst.kind == "cvrplib" else "Euclidean + 150 across Bosphorus"
        self.info_var.set(f"{inst.n} customers  ·  Q = {inst.capacity}  ·  K = {inst.vehicles}\n"
                          f"Total demand {sum(inst.demand)}\nBKS {bks}\n{dist}")
        self.save_btn.configure(state="disabled")
        self.status_var.set(f"Loaded {inst.name}.")
        self.refresh()

    def read_params(self):
        try:
            p = {"algorithms": MODES[self.mode_var.get()], "time": float(self.time_var.get()),
                 "seed": int(self.seed_var.get()), "tmin": int(self.tmin_var.get()), "tmax": int(self.tmax_var.get()),
                 "pop": int(self.pop_var.get()), "mutation": float(self.mut_var.get()), "ls": float(self.ls_var.get())}
        except ValueError:
            raise ValueError("All settings must be numbers (population, seed and tenures are whole numbers).")
        if not 0 < p["time"] <= 3600:
            raise ValueError("Time limit must be between 0 and 3600 seconds.")
        if not 1 <= p["tmin"] <= p["tmax"]:
            raise ValueError("Tenure must satisfy 1 ≤ min ≤ max.")
        if p["pop"] < 4:
            raise ValueError("GA population must be at least 4.")
        if not (0 <= p["mutation"] <= 1 and 0 <= p["ls"] <= 1):
            raise ValueError("Mutation and local search rates must be between 0 and 1.")
        return p

    def run(self):
        if self.running or not self.inst:
            return
        try:
            self.params = self.read_params()
        except ValueError as e:
            messagebox.showerror("Invalid settings", str(e))
            return
        self.results = {}
        self.refresh()
        self.stop_event.clear()
        self.running = True
        self.run_started = time.perf_counter()
        self.run_btn.configure(state="disabled")
        self.stop_btn.configure(state="normal" if self.params["algorithms"] else "disabled")
        self.save_btn.configure(state="disabled")
        self.progress["value"] = 0
        self.status_var.set("Running Clarke-Wright…")
        self.process = self.ctx.Process(target=solve, args=(self.inst, dict(self.params), self.queue, self.stop_event),
                                        daemon=True)
        self.process.start()

    def stop(self):
        self.stop_event.set()
        self.status_var.set("Stopping…")

    def poll(self):
        changed = False
        try:
            while True:
                msg = self.queue.get_nowait()
                if msg[0] == "start":
                    self.status_var.set(f"Running {NAMES[msg[1]]}…")
                elif msg[0] == "progress":
                    _, algo, t, c, it = msg
                    self.status_var.set(f"{NAMES[algo]} running: best {c:.2f} found at {t:.2f} s (iteration {it}).")
                elif msg[0] == "result":
                    self.add_result(msg[1], msg[2])
                    changed = True
                elif msg[0] == "error":
                    messagebox.showerror("Run failed", msg[1])
                elif msg[0] == "done":
                    self.finish()
        except queue.Empty:
            if self.running and self.process and not self.process.is_alive() and self.process.exitcode not in (0, None):
                messagebox.showerror("Run failed", f"Solver process exited with code {self.process.exitcode}.")
                self.finish()
        if self.running and self.params.get("algorithms"):
            elapsed = time.perf_counter() - self.run_started
            total = self.params["time"] * len(self.params["algorithms"])
            self.progress["value"] = min(100, 100 * elapsed / total)
        if changed:
            self.refresh()
        self.root.after(100, self.poll)

    def add_result(self, key, res):
        inst = self.inst
        if res["routes"]:
            ok, checked, errors = check(inst, res["routes"], res["cost"])
        else:
            ok, checked, errors = False, math.inf, ["no feasible solution found"]
        res = dict(res, feasible=ok, errors=errors)
        self.results[key] = res
        self.log_run(key, res)

    def finish(self):
        self.running = False
        self.progress["value"] = 100
        self.run_btn.configure(state="normal")
        self.stop_btn.configure(state="disabled")
        if self.results:
            self.save_btn.configure(state="normal")
            best = min(self.results.values(), key=lambda r: r["cost"])
            self.status_var.set(f"Finished. Best cost {best['cost']:.2f}. Run logged to results/gui_runs.csv.")

    def gap(self, cost):
        return 100 * (cost - self.bks) / self.bks if self.bks and cost != math.inf else None

    def refresh(self):
        self.table.delete(*self.table.get_children())
        for key in ORDER:
            r = self.results.get(key)
            if not r:
                continue
            gap = self.gap(r["cost"])
            checker = "Feasible" if r["feasible"] else "Infeasible: " + "; ".join(r["errors"])
            self.table.insert("", "end", tags=("ok" if r["feasible"] else "bad",), values=(
                NAMES[key], f"{r['cost']:.2f}", f"{len(r['routes'] or [])} / {self.inst.vehicles}",
                f"{r['time']:.3f}" if r["time"] is not None else "-",
                r["iterations"] if r["iterations"] is not None else "-",
                f"{gap:.2f} %" if gap is not None else "-", checker))
        self.bosphorus_var.set(self.bosphorus_summary())
        self.draw_routes()
        self.draw_convergence()
        self.write_details()

    def bosphorus_stats(self, routes):
        if self.inst.kind != "medidrone" or not routes:
            return None
        per_route = crossings(self.inst, routes)
        arcs = sum(per_route)
        return sum(c > 0 for c in per_route), len(routes), arcs, arcs * CROSSING_PENALTY

    def bosphorus_summary(self):
        if self.inst is None or self.inst.kind != "medidrone":
            return ""
        parts = []
        for key in ORDER:
            r = self.results.get(key)
            stats = self.bosphorus_stats(r["routes"]) if r else None
            if stats:
                crossing, total, arcs, penalty = stats
                parts.append(f"{NAMES[key]}: {crossing} of {total} routes cross, {arcs} crossings (+{penalty:g})")
        return ("Bosphorus  ·  " + "   |   ".join(parts)) if parts else "Bosphorus: run an algorithm to count strait crossings."

    def draw_routes(self):
        self.route_fig.clear()
        if "sol" in self.results:
            keys = [k for k in ORDER if k in self.results]
        else:
            keys = ["cw"] + (self.params["algorithms"] if self.results else MODES[self.mode_var.get()])
        axes = self.route_fig.subplots(1, len(keys), squeeze=False)[0]
        for ax, key in zip(axes, keys):
            r = self.results.get(key)
            title = f"{NAMES[key]}: {r['cost']:.2f}, {len(r['routes'] or [])} routes" if r else f"{NAMES[key]}: not run"
            draw_routes(ax, self.inst, r["routes"] if r else None, title, DARK)
        self.route_fig.tight_layout()
        self.route_canvas.draw_idle()

    def draw_convergence(self):
        self.conv_fig.clear()
        ax = self.conv_fig.subplots()
        cw = self.results.get("cw")
        series = [(NAMES[k], self.results[k]["history"], SERIES_COLORS[k]) for k in ("ts", "ga") if k in self.results]
        if series:
            draw_convergence(ax, series, cw["cost"] if cw else None, self.bks, DARK)
        else:
            style_axes(ax, DARK)
            ax.set_xticks([])
            ax.set_yticks([])
            ax.text(0.5, 0.5, "Run Tabu Search or the Genetic Algorithm to see convergence.", ha="center", va="center",
                    color=MUTED, transform=ax.transAxes)
        self.conv_fig.tight_layout()
        self.conv_canvas.draw_idle()

    def write_details(self):
        lines = []
        for key in ORDER:
            r = self.results.get(key)
            if not r or not r["routes"]:
                continue
            lines.append(f"{NAMES[key]}  —  cost {r['cost']:.2f}, {len(r['routes'])} routes")
            stats = self.bosphorus_stats(r["routes"])
            if stats:
                lines.append(f"  Bosphorus: {stats[0]} of {stats[1]} routes cross, {stats[2]} crossing arcs, "
                             f"penalty {stats[3]:g} of the cost")
            for k, route in enumerate(r["routes"], 1):
                load = sum(self.inst.demand[c] for c in route)
                cost = route_cost(self.inst, [route])
                lines.append(f"  Route {k:>2}  load {load:>3}/{self.inst.capacity}  cost {cost:>9.2f}  :  "
                             + " ".join(map(str, route)))
            lines.append("")
        self.details.configure(state="normal")
        self.details.delete("1.0", "end")
        self.details.insert("1.0", "\n".join(lines) or "No results yet. Choose an instance and press Run.")
        self.details.configure(state="disabled")

    def log_run(self, key, r):
        RESULTS.mkdir(exist_ok=True)
        new = not RUN_LOG.exists()
        p = self.params
        is_ts, is_ga = key == "ts", key == "ga"
        gap = self.gap(r["cost"])
        with RUN_LOG.open("a", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            if new:
                w.writerow(LOG_FIELDS)
            w.writerow([datetime.now().isoformat(timespec="seconds"), self.inst.name, NAMES[key],
                        p["seed"] if key != "cw" else "", p["time"] if key != "cw" else "",
                        p["tmin"] if is_ts else "", p["tmax"] if is_ts else "", p["pop"] if is_ga else "",
                        p["mutation"] if is_ga else "", p["ls"] if is_ga else "",
                        f"{r['cost']:.4f}", len(r["routes"] or []), self.inst.vehicles,
                        f"{r['time']:.4f}", r["iterations"] if key != "cw" else "",
                        f"{gap:.4f}" if gap is not None else "", r["feasible"]])

    def check_solution(self):
        if self.running or not self.inst:
            return
        start = RESULTS / "solutions" if (RESULTS / "solutions").exists() else DATA
        path = filedialog.askopenfilename(title=f"Check a solution for {self.inst.name}", initialdir=start,
                                          filetypes=[("CVRPLIB solution", "*.sol"), ("All files", "*")])
        if not path:
            return
        try:
            routes, claimed = read_sol(path)
        except (OSError, ValueError, IndexError) as e:
            messagebox.showerror("Cannot read solution", f"{Path(path).name} is not a valid .sol file.\n{e}")
            return
        if not routes:
            messagebox.showerror("Cannot read solution", f"{Path(path).name} contains no 'Route #' lines.")
            return
        ok, cost, errors = check(self.inst, routes, claimed)
        valid_ids = all(1 <= c <= self.inst.n for r in routes for c in r)
        self.params = {}
        self.results = {"sol": {"routes": routes if valid_ids else None, "cost": cost, "time": None,
                                "iterations": None, "history": None, "feasible": ok, "errors": errors}}
        NAMES["sol"] = f"File: {Path(path).name}"
        self.save_btn.configure(state="normal" if valid_ids else "disabled")
        self.refresh()
        claim = f", file claims {claimed:g}" if claimed is not None else ""
        verdict = "FEASIBLE" if ok else "INFEASIBLE (" + "; ".join(errors) + ")"
        self.status_var.set(f"Checked {Path(path).name} against {self.inst.name}: {verdict}, recomputed cost {cost:.2f}{claim}.")

    def save(self):
        if not self.results:
            return
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        folder = RESULTS / f"{self.inst.name}_{stamp}"
        folder.mkdir(parents=True, exist_ok=True)
        for key, r in self.results.items():
            if r["routes"]:
                write_sol(folder / f"{key}.sol", r["routes"], r["cost"])
        self.route_fig.savefig(folder / "routes.png", dpi=160, facecolor=DARK["bg"])
        if "ts" in self.results or "ga" in self.results:
            self.conv_fig.savefig(folder / "convergence.png", dpi=160, facecolor=DARK["bg"])
        self.status_var.set(f"Saved to {folder.relative_to(ROOT)}")
        messagebox.showinfo("Saved", f"Solutions and figures saved to:\n{folder}")

    def on_close(self):
        self.stop_event.set()
        if self.process and self.process.is_alive():
            self.process.terminate()
        self.root.destroy()


def main():
    mp.freeze_support()
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:
            pass
    CRASH_LOG.unlink(missing_ok=True)
    root = tk.Tk()

    def callback_error(exc_type, exc, tb):
        log_crash(exc_type, exc, tb)
        messagebox.showerror("Unexpected error", f"{exc}\n\nDetails were saved to {CRASH_LOG.name}.")

    root.report_callback_exception = callback_error
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
