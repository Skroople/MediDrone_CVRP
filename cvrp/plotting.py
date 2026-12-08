from .instance import BOSPHORUS_X

LIGHT = {"bg": "white", "fg": "black", "grid": "#dddddd", "node": "black", "line": "#667788"}
DARK = {"bg": "#171a21", "fg": "#e6e8ee", "grid": "#2a2f3a", "node": "#e6e8ee", "line": "#8b93a7"}
ROUTE_COLORS = ["#4f8cff", "#3ecf8e", "#ffb547", "#ff5c6c", "#b48cff", "#2ad4d9", "#ff8ad8",
                "#c3e86b", "#ff9f5a", "#7aa2ff", "#5be3b0", "#ffd166", "#f78fb3", "#9ad0f5",
                "#d4a5ff", "#a3e635", "#fca5a5", "#67e8f9", "#fdba74", "#86efac"]


def style_axes(ax, theme):
    ax.set_facecolor(theme["bg"])
    ax.tick_params(colors=theme["fg"], labelsize=8)
    for spine in ax.spines.values():
        spine.set_color(theme["grid"])
    ax.title.set_color(theme["fg"])
    ax.xaxis.label.set_color(theme["fg"])
    ax.yaxis.label.set_color(theme["fg"])
    ax.grid(color=theme["grid"], alpha=0.6, lw=0.5)


def draw_routes(ax, inst, routes, title, theme=LIGHT):
    style_axes(ax, theme)
    xs, ys = zip(*inst.coords)
    if inst.kind == "medidrone":
        ax.axvline(BOSPHORUS_X, color=theme["line"], ls="--", lw=1, label="Bosphorus (x = 500)")
    for k, r in enumerate(routes or []):
        path = [0] + r + [0]
        ax.plot([xs[i] for i in path], [ys[i] for i in path], "-", lw=1.3,
                color=ROUTE_COLORS[k % len(ROUTE_COLORS)])
    ax.scatter(xs[1:], ys[1:], s=12, c=theme["node"], zorder=3)
    ax.scatter([xs[0]], [ys[0]], marker="*", s=220, c="#ff5c6c", zorder=4, label="Depot")
    ax.set_title(title, fontsize=10)
    ax.set_aspect("equal", adjustable="datalim")
    leg = ax.legend(loc="upper right", fontsize=7, facecolor=theme["bg"], edgecolor=theme["grid"])
    for text in leg.get_texts():
        text.set_color(theme["fg"])


def draw_convergence(ax, series, cw_cost=None, bks=None, theme=LIGHT):
    style_axes(ax, theme)
    for label, history, color in series:
        pts = [(t, c) for t, c in history if c != float("inf")]
        if pts:
            t, c = zip(*pts)
            ax.step(t, c, where="post", color=color, lw=1.6, label=label)
    if cw_cost is not None:
        ax.axhline(cw_cost, color=theme["line"], ls=":", label="Clarke-Wright")
    if bks:
        ax.axhline(bks, color="#3ecf8e", ls="--", label=f"BKS {bks:g}")
    ax.set_xscale("symlog", linthresh=0.01)
    ax.set_xlim(left=0)
    ax.set(xlabel="time [s]", ylabel="best feasible cost", title="Convergence")
    leg = ax.legend(fontsize=8, facecolor=theme["bg"], edgecolor=theme["grid"])
    for text in leg.get_texts():
        text.set_color(theme["fg"])
