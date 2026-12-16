"""Tactical drawings and event density. Never infer tracking from a formation."""

import re
from html import escape

import numpy as np
import plotly.graph_objects as go
from scipy.ndimage import gaussian_filter


def tactical_rows(roster: dict) -> list:
    shape = roster["shape"]
    if not re.fullmatch(r"[1-5](?:-[1-5]){1,4}", shape):
        return []
    counts = [1, *map(int, shape.split("-"))]
    players = [p for p in roster["players"] if p["starter"]]
    if sum(counts) != len(players) or len(players) != 11:
        return []

    def rank(p):
        role = p["role"].split("-")[0]
        for i, group in enumerate(
            [
                {"G", "GK"},
                {"LB", "RB", "CD", "CB", "D"},
                {"LWB", "RWB", "DM", "CDM"},
                {"M", "LM", "RM", "CM"},
                {"AM", "CAM"},
                {"LW", "RW", "LF", "RF", "CF", "F", "ST"},
            ]
        ):
            if role in group:
                return i
        return 3

    def lateral(p):
        r = p["role"]
        if r in ("LB", "LWB", "LM", "LW", "LF"):
            return -2
        if r in ("RB", "RWB", "RM", "RW", "RF"):
            return 2
        if r.endswith("-L"):
            return -1
        if r.endswith("-R"):
            return 1
        return 0

    players.sort(key=rank)
    if rank(players[0]) != 0:
        return []
    lines = []
    for n in counts:
        lines.append(sorted(players[:n], key=lateral))
        players = players[n:]
    return lines


PITCH = """<style>
.board{isolation:isolate;position:relative;min-height:410px;aspect-ratio:1.04;width:100%;border-radius:14px;overflow:hidden;background:repeating-linear-gradient(0deg,#133e39 0%,#133e39 10%,#15453e 10%,#15453e 20%);border:1px solid #397065}
.board .mark{inset:4%;position:absolute;border:1px solid #8fbdb258;pointer-events:none}
.board .mark:before,.board .mark:after{position:absolute;content:'';height:15%;width:56%;left:22%;border:1px solid #8fbdb258}
.board .mark:before{top:-1px}.board .mark:after{bottom:-1px}
.board .half{position:absolute;left:4%;top:50%;width:92%;border-top:1px solid #8fbdb258}
.board .ring{position:absolute;border:1px solid #8fbdb258;width:25%;aspect-ratio:1;border-radius:50%;left:50%;top:50%;transform:translate(-50%,-50%)}
.board .unit{position:absolute;display:flex;flex-direction:column;align-items:center;gap:3px;transform:translate(-50%,50%)}
.board .unit b{display:grid;place-items:center;border-radius:50%;width:33px;height:33px;background:var(--kit);color:#09202b;font:800 14px sans-serif;box-shadow:0 2px 6px #001a19aa;border:2px solid #ffffff66}
.board .unit span{border-radius:5px;background:#061e21eb;color:#f2fbff;font:600 clamp(10px,1vw,12px) sans-serif;max-width:100%;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;padding:3px 5px}
</style>"""


def formation_html(roster: dict, home: bool) -> str:
    lines = tactical_rows(roster)
    if not lines:
        return ""
    out = (
        PITCH
        + '<div class="board"><div class="mark"></div><div class="half"></div><div class="ring"></div>'
    )
    for i, row in enumerate(lines):
        for j, p in enumerate(row):
            color = "#ffcd75" if i == 0 else "#66e1c0" if home else "#a9c4ff"
            name = escape(p["name"])
            label = escape(p["short"].split(". ")[-1])
            num = escape(str(p["num"] or p["role"]))
            out += f'<div class="unit" title="{name}" style="bottom:{13 + 74 * i / (len(lines) - 1)}%;left:{100 * (j + 0.5) / len(row)}%;width:{98 / len(row)}%;--kit:{color}"><b>{num}</b><span>{label}</span></div>'
    return out + "</div>"


def density(points: list) -> np.ndarray:
    """60 by 40 pitch grid, normalized per selected player."""
    y = [p[3] for p in points]
    x = [p[2] for p in points]
    bins = np.histogram2d(y, x, bins=(40, 60), range=((0, 100), (0, 100)))[0]
    z = gaussian_filter(bins, 1.65, mode="constant")
    return z / z.max() if z.max() else z


def heatmap(points: list, show: bool) -> go.Figure:
    z = density(points)
    fig = go.Figure(
        go.Heatmap(
            z=z,
            x0=1,
            dx=2,
            y0=1,
            dy=2,
            zmin=0,
            zmax=1,
            zsmooth="best",
            hoverinfo="skip",
            showscale=False,
            colorscale=[
                [0, "#102f34"],
                [0.08, "#135252"],
                [0.27, "#11887a"],
                [0.51, "#43cc8f"],
                [0.73, "#f9dc68"],
                [1, "#ff663e"],
            ],
        )
    )
    line = dict(color="rgba(222,255,246,.58)", width=1.2)

    def mark(x, y, w, h, kind="rect"):
        fig.add_shape(type=kind, x0=x, y0=y, x1=x + w, y1=y + h, line=line)

    mark(0, 0, 120, 80)
    mark(60, 0, 0, 80, "line")
    mark(50, 30, 20, 20, "circle")
    for flip in (False, True):
        mark(102 if flip else 0, 18, 18, 44)
        mark(114 if flip else 0, 30, 6, 20)
        mark(107.5 if flip else 11.5, 39.5, 1, 1, "circle")
        mark(120 if flip else -2, 36, 2, 8)
    if show:
        fig.add_scatter(
            mode="markers",
            x=[p[2] * 1.2 for p in points],
            y=[p[3] * 0.8 for p in points],
            text=[f"{escape(p[1])} · Period {p[4]}" for p in points],
            hovertemplate="%{text}<extra></extra>",
            marker=dict(size=6, color="#f8fafb", opacity=0.78, line=dict(color="#153044", width=1)),
        )
    fig.update_xaxes(visible=False, range=[-3, 123], fixedrange=True, constrain="domain")
    fig.update_yaxes(
        visible=False,
        range=[82, -2],
        fixedrange=True,
        scaleanchor="x",
        scaleratio=1,
        constrain="domain",
    )
    fig.update_layout(
        height=440,
        margin=dict(l=0, r=0, t=0, b=0),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        showlegend=False,
    )
    return fig
