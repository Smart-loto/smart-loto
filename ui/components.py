import math
import numpy as np
import plotly.graph_objects as go
import streamlit as st

from analytics.anti_sharing import compute_anti_sharing_score
from analytics.statistics import calc_entropy, get_geometry_score


def draw_radar_compact(grille: list[int], stats_b: dict, jeu: dict) -> go.Figure:
    """Radar compact (200 px) adapté à un affichage en 2 colonnes."""
    if not grille:
        return go.Figure()

    recent = float(np.clip(np.mean([stats_b[n]["momentum"] for n in grille]) / 2.0, 0, 1))
    anti = sum(1 for n in grille if n > 31) / len(grille)
    max_entropy = math.log2(len(grille) + 1)
    entropy = float(np.clip(calc_entropy(grille, jeu["b_max"]) / max_entropy, 0, 1)) if max_entropy > 0 else 0.0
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
        '<div class="mini-cell active"></div>' if n in grid_set else '<div class="mini-cell"></div>'
        for n in range(1, max_number + 1)
    )
    return f'<div class="mini-grid">{cells}</div>'


def render_kpi_bar(portfolio: list[dict], ticket_price: float = 2.50):
    if not portfolio:
        return
    avg_score = np.mean([float(g.get("score", 0.0)) for g in portfolio])
    avg_anti = np.mean([float(g.get("anti_sharing_score", 0.0)) for g in portfolio])
    all_balls = [n for g in portfolio for n in g.get("balls", [])]
    pct_high = (100.0 * sum(1 for n in all_balls if n > 31) / len(all_balls)) if all_balls else 0.0

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Grilles", len(portfolio))
    c2.metric("Anti-partage moy.", f"{avg_anti:.0f}/100")
    c3.metric("Numéros > 31", f"{pct_high:.0f} %")
    c4.metric("Budget estimé", f"{len(portfolio) * ticket_price:.2f} €")
    st.caption(f"Score d’optimisation moyen : {avg_score:.0f}/100 — indicatif, non prédictif.")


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
        # Ligne titre + badge anti-partage
        h1, h2 = st.columns([1.4, 1])
        h1.markdown(f"**Grille {rank}** · `{item.get('badge', '')}`")
        h2.markdown(
            f"<div style='text-align:right;font-size:0.78rem;font-weight:700;"
            f"color:{color_badge};'>Anti-partage {anti_score}/100 · {anti_label}</div>",
            unsafe_allow_html=True,
        )

        # Boules & étoiles
        st.markdown(render_balls_html(g, extras, compact=True), unsafe_allow_html=True)

        # Radar compact + métriques côte à côte
        left, right = st.columns([1.05, 1])
        with left:
            st.plotly_chart(
                draw_radar_compact(g, stats_b, jeu),
                use_container_width=True,
                key=f"{key_prefix}_radar_{jeu['nom']}_{rank}",
            )
        with right:
            evens = sum(1 for n in g if n % 2 == 0)
            above_31 = sum(1 for n in g if n > 31)
            st.markdown(
                f"<div style='line-height:1.7;font-size:0.86rem;margin-top:4px;'>"
                f"<span style='color:#94a3b8;'>Optimisation :</span> <b>{score:.0f}/100</b><br>"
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

        reasons = anti.get("reasons", [])
        if reasons:
            st.caption(" · ".join(reasons[:2]))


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
                key=f"checker_b_{jeu['nom']}",
            )
        with c2:
            stars = st.multiselect(
                f"{jeu['nb_e']} {jeu['extra_label'].lower()} (1–{jeu['e_max']})",
                options=list(range(1, jeu["e_max"] + 1)),
                default=list(range(1, jeu["nb_e"] + 1)),
                max_selections=jeu["nb_e"],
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
