import math
from collections import Counter
from itertools import combinations

import numpy as np
import plotly.graph_objects as go
import streamlit as st

from analytics.anti_sharing import compute_anti_sharing_score
from analytics.statistics import calc_entropy, get_geometry_score


def draw_radar_compact(
    grille: list[int],
    stats_b: dict,
    jeu: dict,
    anti_score: float | None = None,
) -> go.Figure:
    """Radar compact (200 px) aligné sur le badge Anti-partage de la carte."""
    if not grille:
        return go.Figure()

    recent = float(np.clip(np.mean([stats_b[n]["momentum"] for n in grille]) / 2.0, 0, 1))
    anti = (
        float(np.clip(anti_score / 100.0, 0, 1))
        if anti_score is not None
        else (sum(1 for n in grille if n > 31) / len(grille))
    )
    max_entropy = math.log2(len(grille) + 1)
    entropy = (
        float(np.clip(calc_entropy(grille, jeu["b_max"]) / max_entropy, 0, 1))
        if max_entropy > 0
        else 0.0
    )
    geo = float(np.clip(get_geometry_score(grille) / 10.0, 0, 1))
    evens = sum(1 for n in grille if n % 2 == 0)
    parity = 1.0 if evens in (2, 3) else max(0.0, 1.0 - abs(evens - 2.5) / 2.5)

    vals = [recent, anti, entropy, geo, parity, recent]
    axes = ["MOM.", "ANTI-P.", "ENTR.", "DISP.", "PARITÉ", "MOM."]

    fig = go.Figure(
        go.Scatterpolar(
            r=vals,
            theta=axes,
            fill="toself",
            line=dict(color="#fbbf24", width=2),
            fillcolor="rgba(251,191,36,0.32)",
            hovertemplate="%{theta}: %{r:.2f}<extra></extra>",
        )
    )
    fig.update_layout(
        polar=dict(
            bgcolor="rgba(0,0,0,0)",
            radialaxis=dict(visible=False, range=[0, 1]),
        ),
        showlegend=False,
        height=200,
        margin=dict(l=28, r=28, t=18, b=18),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color="white", size=10),
    )
    return fig


def render_balls_html(balls: list[int], extras: list[int], compact: bool = True) -> str:
    size = 38 if compact else 44
    font = "0.92rem" if compact else "1rem"
    style_ball = f"width:{size}px;height:{size}px;font-size:{font};margin:2px;"

    balls_html = "".join(
        f'<div class="boule" style="{style_ball}">{int(n)}</div>' for n in balls
    )
    extras_html = "".join(
        f'<div class="etoile" style="{style_ball}">{int(e)}</div>' for e in extras
    )
    return (
        '<div style="display:flex;justify-content:center;align-items:center;'
        'flex-wrap:wrap;margin:4px 0 10px 0;">'
        f"{balls_html}"
        '<div style="width:2px;height:28px;background:#334155;margin:0 8px;"></div>'
        f"{extras_html}"
        "</div>"
    )


def render_mini_grid_html(grid_set: set[int], max_number: int) -> str:
    cells = "".join(
        '<div class="mini-cell active"></div>'
        if n in grid_set
        else '<div class="mini-cell"></div>'
        for n in range(1, max_number + 1)
    )
    return f'<div class="mini-grid">{cells}</div>'


def compute_portfolio_coverage(portfolio: list[dict], jeu: dict | None = None) -> dict:
    """Calcule la couverture réelle et le recouvrement moyen d'un portefeuille."""
    b_max = int(jeu["b_max"]) if jeu else 50
    e_max = int(jeu["e_max"]) if jeu else 12

    all_balls = [int(n) for g in portfolio for n in g.get("balls", [])]
    all_extras = [int(e) for g in portfolio for e in g.get("extras", [])]

    unique_b = len(set(all_balls))
    unique_e = len(set(all_extras))
    pct_high = (
        100.0 * sum(1 for n in all_balls if n > 31) / len(all_balls)
        if all_balls
        else 0.0
    )

    grid_sets = [set(int(n) for n in g.get("balls", [])) for g in portfolio]
    mean_overlap = (
        float(np.mean([len(a.intersection(b)) for a, b in combinations(grid_sets, 2)]))
        if len(grid_sets) >= 2
        else 0.0
    )

    return {
        "unique_b": unique_b,
        "b_max": b_max,
        "cov_b_pct": 100.0 * unique_b / b_max if b_max else 0.0,
        "unique_e": unique_e,
        "e_max": e_max,
        "cov_e_pct": 100.0 * unique_e / e_max if e_max else 0.0,
        "pct_high": pct_high,
        "mean_overlap": mean_overlap,
        "counts_b": Counter(all_balls),
        "counts_e": Counter(all_extras),
    }


def render_kpi_bar(
    portfolio: list[dict],
    ticket_price: float = 2.50,
    jeu: dict | None = None,
):
    if not portfolio:
        return
    avg_score = float(np.mean([float(g.get("score", 0.0)) for g in portfolio]))
    avg_anti = float(np.mean([float(g.get("anti_sharing_score", 0.0)) for g in portfolio]))
    cov = compute_portfolio_coverage(portfolio, jeu=jeu)

    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Grilles", len(portfolio))
    c2.metric("Anti-partage moy.", f"{avg_anti:.0f}/100")
    c3.metric(
        "Couverture boules",
        f"{cov['unique_b']}/{cov['b_max']}",
        delta=f"{cov['cov_b_pct']:.0f} %",
    )
    c4.metric("Numéros > 31", f"{cov['pct_high']:.0f} %")
    c5.metric("Budget estimé", f"{len(portfolio) * ticket_price:.2f} €")

    extra_lbl = jeu["extra_label"].lower() if jeu else "étoiles"
    st.caption(
        f"Couverture {extra_lbl} : **{cov['unique_e']}/{cov['e_max']}** "
        f"({cov['cov_e_pct']:.0f} %) · Recouvrement moyen : "
        f"**{cov['mean_overlap']:.2f}** boule(s)/paire · "
        f"Alignement profil moy. : {avg_score:.0f}/100 *(50 = neutre, non prédictif)*."
    )


def render_portfolio_heatmap(portfolio: list[dict], jeu: dict):
    """Carte de couverture globale : 50 numéros (10×5) + ligne des étoiles."""
    if not portfolio:
        return

    cov = compute_portfolio_coverage(portfolio, jeu=jeu)
    counts_b = cov["counts_b"]
    counts_e = cov["counts_e"]
    b_max = int(jeu["b_max"])
    e_max = int(jeu["e_max"])

    def _cell_style(count: int, is_high: bool) -> str:
        if count == 0:
            bg, fg = "#0f172a", "#64748b"
            border = "1px dashed rgba(34,197,94,0.45)" if is_high else "1px solid #1e293b"
        elif count == 1:
            bg, fg = "rgba(251,191,36,0.32)", "#fef3c7"
            border = "1px solid #fbbf24"
        elif count == 2:
            bg, fg = "rgba(251,191,36,0.68)", "#0f172a"
            border = "1px solid #fcd34d"
        else:
            bg, fg = "#f59e0b", "#0f172a"
            border = "1px solid #fde68a"
        return (
            f"background:{bg};color:{fg};border:{border};border-radius:6px;"
            "padding:5px 0;text-align:center;font-weight:800;font-size:0.78rem;"
            "line-height:1.15;"
        )

    b_cells = []
    for n in range(1, b_max + 1):
        cnt = counts_b.get(n, 0)
        badge = (
            f"<div style='font-size:0.60rem;opacity:0.85;'>×{cnt}</div>"
            if cnt > 0
            else "<div style='font-size:0.60rem;opacity:0.35;'>·</div>"
        )
        b_cells.append(f"<div style='{_cell_style(cnt, n > 31)}'>{n:02d}{badge}</div>")

    e_cells = []
    for e in range(1, e_max + 1):
        cnt = counts_e.get(e, 0)
        if cnt == 0:
            style = (
                "background:#0f172a;color:#64748b;border:1px solid #1e293b;"
                "border-radius:999px;padding:6px 0;text-align:center;"
                "font-weight:700;font-size:0.78rem;"
            )
        else:
            alpha = min(1.0, 0.35 + 0.3 * cnt)
            fg = "#0f172a" if cnt >= 2 else "#fef3c7"
            style = (
                f"background:rgba(251,191,36,{alpha:.2f});color:{fg};"
                "border:1px solid #fbbf24;border-radius:999px;padding:6px 0;"
                "text-align:center;font-weight:800;font-size:0.78rem;"
            )
        label = f"★{e:02d}" + (f" ×{cnt}" if cnt > 1 else "")
        e_cells.append(f"<div style='{style}'>{label}</div>")

    all_covered_badge = (
        " <span style='color:#22c55e;font-weight:700;font-size:0.75rem;'>"
        "· Couverture totale !</span>"
        if cov["unique_e"] == e_max
        else ""
    )

    with st.container(border=True):
        st.markdown(
            "**Carte de couverture globale du portefeuille** "
            "<span style='color:#94a3b8;font-size:0.78rem;'>"
            "— encadré vert pointillé = zone anti-partage (&gt; 31)</span>",
            unsafe_allow_html=True,
        )
        col_b, col_e = st.columns([1.85, 1], gap="large")
        with col_b:
            st.markdown(
                "<div style='display:grid;grid-template-columns:repeat(10,minmax(0,1fr));"
                "gap:4px;margin-top:4px;'>"
                + "".join(b_cells)
                + "</div>",
                unsafe_allow_html=True,
            )
        with col_e:
            st.markdown(
                f"<div style='font-size:0.80rem;color:#cbd5e1;margin-bottom:4px;'>"
                f"{jeu['extra_label']} couvertes : <b>{cov['unique_e']}/{e_max}</b>"
                f"{all_covered_badge}</div>",
                unsafe_allow_html=True,
            )
            st.markdown(
                "<div style='display:grid;grid-template-columns:repeat(4,minmax(0,1fr));"
                "gap:6px;margin-top:4px;'>"
                + "".join(e_cells)
                + "</div>",
                unsafe_allow_html=True,
            )


def render_grille_card(item: dict, stats_b: dict, jeu: dict, key_prefix: str = "card"):
    g = [int(n) for n in item.get("balls", [])]
    extras = [int(e) for e in item.get("extras", [])]
    rank = item.get("rank", 1)
    score = float(item.get("score", 0.0))
    anti = item.get("anti_sharing", {})
    anti_score = int(anti.get("score", item.get("anti_sharing_score", 0)))
    anti_label = anti.get("label", "")

    color_badge = "#22c55e" if anti_score >= 80 else "#fbbf24" if anti_score >= 65 else "#f87171"

    with st.container(border=True):
        h1, h2 = st.columns([1.3, 1.1])
        h1.markdown(f"**Grille {rank}** · `{item.get('badge', '')}`")
        h2.markdown(
            f"<div style='text-align:right;font-size:0.78rem;font-weight:700;"
            f"color:{color_badge};'>Anti-partage {anti_score}/100 · {anti_label}</div>",
            unsafe_allow_html=True,
        )

        st.markdown(render_balls_html(g, extras, compact=True), unsafe_allow_html=True)

        left, right = st.columns([1.05, 1])
        with left:
            st.plotly_chart(
                draw_radar_compact(g, stats_b, jeu, anti_score=anti_score),
                use_container_width=True,
                key=f"{key_prefix}_radar_{jeu['nom']}_{rank}",
            )
        with right:
            evens = sum(1 for n in g if n % 2 == 0)
            above_31 = sum(1 for n in g if n > 31)
            st.markdown(
                f"<div style='line-height:1.7;font-size:0.86rem;margin-top:4px;'>"
                f"<span style='color:#94a3b8;'>Alignement :</span> <b>{score:.0f}/100</b><br>"
                f"<span style='color:#94a3b8;'>Somme :</span> <b>{sum(g)}</b><br>"
                f"<span style='color:#94a3b8;'>Pair / Impair :</span> <b>{evens}/{len(g) - evens}</b><br>"
                f"<span style='color:#94a3b8;'>N° &gt; 31 :</span> <b>{above_31}/{len(g)}</b>"
                f"</div>",
                unsafe_allow_html=True,
            )
            st.markdown(
                "<div style='margin-top:8px;'>"
                + render_mini_grid_html(set(g), jeu["b_max"])
                + "</div>",
                unsafe_allow_html=True,
            )

        # Affiche TOUTES les raisons (transparence totale sur le score anti-partage)
        reasons = anti.get("reasons", [])
        if reasons:
            st.caption(" · ".join(reasons))


def render_grid_checker(jeu: dict, past_draws_sets: set[tuple[int, ...]] | None = None):
    """Mini-outil engageant : diagnostic instantané d'une grille fétiche."""
    with st.container(border=True):
        st.subheader("Testez votre grille fétiche")
        st.caption(
            "Entrez vos numéros habituels (anniversaires, suite…) pour mesurer "
            "leur risque de partage en cas de gain."
        )

        c1, c2 = st.columns([2, 1])
        with c1:
            nums = st.multiselect(
                f"Choisissez {jeu['nb_b']} numéros (1–{jeu['b_max']})",
                options=list(range(1, jeu["b_max"] + 1)),
                default=[3, 7, 12, 18, 25][: jeu["nb_b"]],
                max_selections=jeu["nb_b"],
                placeholder="Choisir des numéros…",
                key=f"checker_b_{jeu['nom']}",
            )
        with c2:
            stars = st.multiselect(
                f"{jeu['nb_e']} {jeu['extra_label'].lower()} (1–{jeu['e_max']})",
                options=list(range(1, jeu["e_max"] + 1)),
                default=list(range(1, jeu["nb_e"] + 1)),
                max_selections=jeu["nb_e"],
                placeholder="Choisir…",
                key=f"checker_e_{jeu['nom']}",
            )

        if len(nums) != jeu["nb_b"]:
            st.info(f"Sélectionnez exactement {jeu['nb_b']} numéros pour lancer le diagnostic.")
            return

        res = compute_anti_sharing_score(
            balls=nums,
            extras=stars if len(stars) == jeu["nb_e"] else None,
            b_max=jeu["b_max"],
            past_draws_sets=past_draws_sets,
        )

        m1, m2, m3 = st.columns(3)
        m1.metric("Score anti-partage", f"{res['score']}/100", delta=res["label"])
        m2.metric("Numéros > 31", f"{res['n_high']}/{jeu['nb_b']}")
        m3.metric("Biais humain", "Oui" if res["has_human_bias"] else "Non")

        for r in res["reasons"]:
            st.write(f"• {r}")
