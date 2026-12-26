import plotly.graph_objects as go
import streamlit as st

from core.data import filter_current_regime
from ui.components import render_grid_checker
from ui.laboratory import render_backtest as render_walk_forward_lab
from validation.backtest_compare import run_flash_vs_smart


@st.cache_data(show_spinner=False)
def _cached_compare(
    df_regime,
    jeu_dict,
    profile,
    portfolio_size,
    n_test_draws,
    strength,
    max_overlap,
    seed,
):
    return run_flash_vs_smart(
        df_current_regime=df_regime,
        jeu=jeu_dict,
        profile=profile,
        portfolio_size=portfolio_size,
        n_test_draws=n_test_draws,
        strength=strength,
        max_overlap=max_overlap,
        seed=seed,
    )


def render_backtest_page(
    df,
    jid: str,
    jeu: dict,
    recent_window: int,
    mode_expert: bool = False,
    past_draws_sets: set[tuple[int, ...]] | None = None,
):
    st.markdown(
        "<div class='main-header'>Preuves & Backtest</div>",
        unsafe_allow_html=True,
    )

    # Mini-outil interactif en haut (meilleur levier d'engagement)
    render_grid_checker(jeu, past_draws_sets=past_draws_sets)
    st.write("")

    if mode_expert:
        tab_cmp, tab_wf = st.tabs(["Flash FDJ vs Smart-Loto", "Walk-Forward (Laboratoire)"])
    else:
        tab_cmp = st.container()
        tab_wf = None

    with tab_cmp:
        df_regime = filter_current_regime(df, jid)
        if len(df_regime) < 60:
            st.warning("Archive trop courte pour lancer un comparatif fiable (minimum 60 tirages).")
            return

        c1, c2, c3 = st.columns([1.2, 1, 1])
        with c1:
            n_draws = st.slider("Tirages testés", 40, min(200, len(df_regime) // 2), min(100, len(df_regime) // 2), 10)
        with c2:
            pf_size = st.slider("Grilles par tirage", 4, 12, 6, 1)
        with c3:
            profile_cmp = st.selectbox(
                "Profil comparé",
                ["🚫 Anti-partage", "🧠 Ensemble adaptatif", "🎯 Équilibré"],
                key="bt_cmp_profile",
            )

        with st.spinner("Simulation comparative (Flash aléatoire vs Smart-Loto)…"):
            res = _cached_compare(
                df_regime=df_regime,
                jeu_dict=jeu,
                profile=profile_cmp,
                portfolio_size=pf_size,
                n_test_draws=n_draws,
                strength=0.75,
                max_overlap=2,
                seed=42,
            )

        # ---- BLOC A : HONNÊTETÉ MATHÉMATIQUE ----
        st.subheader("1. Ce que les mathématiques disent vraiment")
        a1, a2, a3 = st.columns(3)
        a1.metric("Moy. boules — Flash FDJ", f"{res['flash']['mean_ball_hits']:.3f}")
        a2.metric("Moy. boules — Smart-Loto", f"{res['smart']['mean_ball_hits']:.3f}")
        a3.metric("Moyenne théorique", f"{res['theoretical_mean_ball_hits']:.3f}")
        st.info(
            "Aucun algorithme ne peut prédire le hasard : sur le nombre moyen de numéros trouvés, "
            "Smart-Loto reste proche de la loi uniforme. **La vraie valeur est juste en dessous.**"
        )

        # ---- BLOC B : VALEUR PROUVÉE (ANTI-PARTAGE & PORTEFEUILLE) ----
        st.subheader("2. Là où Smart-Loto écrase le Flash aléatoire")
        b1, b2, b3, b4 = st.columns(4)
        b1.metric(
            "Score anti-partage médian",
            f"{res['smart']['anti_score_median']:.0f}/100",
            delta=f"{res['smart']['anti_score_median'] - res['flash']['anti_score_median']:+.0f} vs Flash",
        )
        b2.metric(
            "Part numéros > 31",
            f"{res['smart']['pct_high_mean']:.0f} %",
            delta=f"{res['smart']['pct_high_mean'] - res['flash']['pct_high_mean']:+.0f} pts",
        )
        b3.metric(
            "Grilles avec biais humain",
            f"{res['smart']['bias_rate_pct']:.1f} %",
            delta=f"{res['smart']['bias_rate_pct'] - res['flash']['bias_rate_pct']:+.1f} pts",
            delta_color="inverse",
        )
        b4.metric(
            "Recouvrement moyen",
            f"{res['smart']['mean_overlap']:.2f}",
            delta=f"Flash : {res['flash']['mean_overlap']:.2f}",
            delta_color="inverse",
        )

        # Graphique signature : Gris (Flash) vs Or (Smart-Loto)
        fig = go.Figure()
        fig.add_trace(
            go.Histogram(
                x=res["flash"]["anti_scores"],
                name="Flash FDJ (aléatoire)",
                opacity=0.55,
                marker_color="#64748b",
                nbinsx=20,
            )
        )
        fig.add_trace(
            go.Histogram(
                x=res["smart"]["anti_scores"],
                name="Smart-Loto",
                opacity=0.78,
                marker_color="#fbbf24",
                nbinsx=20,
            )
        )
        fig.update_layout(
            barmode="overlay",
            height=360,
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            font=dict(color="white"),
            xaxis_title="Score anti-partage (/100) — plus à droite = moins de partage en cas de gain",
            yaxis_title="Nombre de grilles simulées",
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        )
        st.plotly_chart(fig, use_container_width=True)
        st.caption(
            f"Test réalisé sur les {res['n_test_draws']} derniers tirages du régime actuel "
            f"(entraînement sur {res['n_train_draws']} tirages antérieurs, sans fuite de données)."
        )

    if tab_wf is not None:
        with tab_wf:
            render_walk_forward_lab(df, jid, jeu, recent_window)
