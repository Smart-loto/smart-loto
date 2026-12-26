import streamlit as st

from core.config import PROFILS
from optimization.portfolio import generate_portfolio
from ui.components import render_grille_card, render_kpi_bar
from ui.exports import (
    portfolio_to_dataframe,
    portfolio_to_pdf_bytes,
    portfolio_to_text,
)

# Mapping des profils Mode Simple -> clés existantes de PROFILS / scoring.py
SIMPLE_PROFILE_MAP = {
    "Anti-partage max": ("🚫 Anti-partage", "Évite les dates et motifs populaires"),
    "Équilibré": ("🧠 Ensemble adaptatif", "Bon compromis unicité et répartition"),
    "Portefeuille varié": ("🎯 Équilibré", "Limite au maximum les numéros répétés"),
}


def render_generator(
    jeu: dict,
    stats_b: dict,
    stats_e: dict,
    mode_expert: bool = False,
    simple_presets: dict | None = None,
    past_draws_sets: set[tuple[int, ...]] | None = None,
    ticket_price: float = 2.50,
):
    st.markdown(
        f"<div class='main-header'>Générateur de portefeuille — {jeu['nom']}</div>",
        unsafe_allow_html=True,
    )

    min_sum = sum(range(1, jeu["nb_b"] + 1))
    max_sum = sum(range(jeu["b_max"] - jeu["nb_b"] + 1, jeu["b_max"] + 1))
    presets = simple_presets or {}

    # ------------------------------------------------------------
    # BARRE DE PARAMÈTRES (Simple en 2 lignes vs Expert complet)
    # ------------------------------------------------------------
    with st.container(border=True):
        if not mode_expert:
            c1, c2, c3 = st.columns([1.4, 1, 1])
            with c1:
                simple_choice = st.selectbox(
                    "Objectif",
                    list(SIMPLE_PROFILE_MAP.keys()),
                    key="gen_simple_profile",
                )
                profile, caption = SIMPLE_PROFILE_MAP[simple_choice]
                st.caption(caption)
            with c2:
                nb_grids = st.slider("Nombre de grilles", 1, 12, 6, 1, key="gen_simple_n")
            with c3:
                st.write("")
                calculate = st.button(
                    "GÉNÉRER MES GRILLES",
                    type="primary",
                    use_container_width=True,
                    key="gen_run_simple",
                )

            p = presets.get(simple_choice, {})
            strength = float(p.get("poids", 75)) / 100.0
            max_overlap = int(p.get("recouvrement", 2))
            seed = int(p.get("seed", 20260917))
            diversify = True
            sum_filter = None if profile == "🚫 Anti-partage" else tuple(jeu["sum_range"])
            if profile == "🚫 Anti-partage":
                st.caption("Plage de somme libre pour ne pas pénaliser les numéros > 31.")
            parity_balanced = True
            exclusions = []

        else:
            c1, c2, c3, c4 = st.columns([1.3, 0.8, 0.9, 0.9])
            with c1:
                profile = st.selectbox("Stratégie", list(PROFILS.keys()), key="gen_exp_profile")
                st.caption(PROFILS[profile])
            with c2:
                nb_grids = st.slider("Grilles", 1, 16, 6, 1, key="gen_exp_n")
            with c3:
                strength = st.slider("Pondération %", 0, 100, 75, 5, key="gen_exp_strength") / 100.0
                diversify = st.checkbox("Diversifier", value=True, key="gen_exp_div")
            with c4:
                max_overlap = st.slider(
                    "Recouvrement max",
                    0,
                    max(0, jeu["nb_b"] - 1),
                    min(2, jeu["nb_b"] - 1),
                    disabled=not diversify,
                    key="gen_exp_overlap",
                )
                seed = st.number_input(
                    "Graine reproductible",
                    min_value=0,
                    max_value=2_147_483_647,
                    value=20_260_917,
                    step=1,
                    key="gen_exp_seed",
                )

            with st.expander("Filtres combinatoires avancés", expanded=False):
                f1, f2 = st.columns(2)
                with f1:
                   with f1:
                    use_sum_filter = st.checkbox(
                        "Appliquer le filtre de somme",
                        value=(profile != "🚫 Anti-partage"),
                        key=f"gen_exp_use_sum_{profile}",
                        help="Désactivé par défaut en Anti-partage : les grilles > 31 dépassent souvent 165.",
                    )
                    sum_filter = (
                        st.slider(
                            "Somme des numéros",
                            min_value=min_sum,
                            max_value=max_sum,
                            value=tuple(jeu["sum_range"]),
                            key="gen_exp_sum",
                        )
                        if use_sum_filter
                        else None
                    )
                    parity_balanced = st.checkbox(
                        "Parité équilibrée (2/3 ou 3/2)",
                        value=True,
                        key="gen_exp_parity",
                    )
                with f2:
                    exclusions = st.multiselect(
                        "Exclure des numéros",
                        options=list(range(1, jeu["b_max"] + 1)),
                        key="gen_exp_excl",
                    )

            calculate = st.button(
                "CALCULER LE PORTEFEUILLE",
                type="primary",
                use_container_width=True,
                key="gen_run_exp",
            )

    state_key = f"v40_portfolio_{jeu['nom']}"

    if calculate:
        try:
            with st.spinner("Optimisation du portefeuille..."):
                portfolio = generate_portfolio(
                    jeu=jeu,
                    stats_b=stats_b,
                    stats_e=stats_e,
                    profile=profile,
                    nb_grids=nb_grids,
                    strength=strength,
                    diversify=diversify,
                    sum_filter=sum_filter,
                    parity_balanced=parity_balanced,
                    exclusions=exclusions,
                    max_overlap=max_overlap,
                    seed=int(seed),
                    diversify_extras=True,
                    sort_by_score=True,
                    past_draws_sets=past_draws_sets,
                )
            st.session_state[state_key] = portfolio
        except Exception as exc:
            st.session_state.pop(state_key, None)
            st.error(f"Génération impossible : {exc}")

    portfolio = st.session_state.get(state_key)
    if not portfolio:
        st.info("Choisissez votre objectif puis cliquez sur **GÉNÉRER MES GRILLES**.")
        return

    # ------------------------------------------------------------
    # KPI + CONTRÔLES DE VUE + EXPORTS
    # ------------------------------------------------------------
    render_kpi_bar(portfolio, ticket_price=ticket_price)

    df_export = portfolio_to_dataframe(portfolio)
    txt_export = portfolio_to_text(portfolio, game_name=jeu["nom"])
    pdf_bytes = portfolio_to_pdf_bytes(portfolio, game_name=jeu["nom"], ticket_price=ticket_price)

    v_col, csv_col, pdf_col = st.columns([2, 1, 1])
    with v_col:
        vue = st.radio(
            "Vue",
            ["Cartes", "Tableau", "Copie rapide"],
            horizontal=True,
            label_visibility="collapsed",
            key=f"gen_view_{jeu['nom']}",
        )
    with csv_col:
        st.download_button(
            "⬇ Export CSV",
            data=df_export.to_csv(index=False).encode("utf-8"),
            file_name=f"smart_loto_{jeu['nom'].lower()}.csv",
            mime="text/csv",
            use_container_width=True,
        )
    with pdf_col:
        st.download_button(
            "⬇ Export PDF",
            data=pdf_bytes,
            file_name=f"smart_loto_{jeu['nom'].lower()}.pdf",
            mime="application/pdf",
            use_container_width=True,
        )

    # ------------------------------------------------------------
    # RENDU SELON LA VUE CHOISIE
    # ------------------------------------------------------------
    if vue == "Cartes":
        for i in range(0, len(portfolio), 2):
            cols = st.columns(2, gap="medium")
            for col, item in zip(cols, portfolio[i : i + 2]):
                with col:
                    render_grille_card(item, stats_b, jeu, key_prefix="gen2c")

    elif vue == "Tableau":
        st.dataframe(
            df_export,
            use_container_width=True,
            hide_index=True,
            column_config={
                "Score": st.column_config.ProgressColumn("Optimisation", min_value=0, max_value=100, format="%d/100"),
                "Anti-partage": st.column_config.ProgressColumn("Anti-partage", min_value=0, max_value=100, format="%d/100"),
            },
        )

    else:
        st.caption("Cliquez sur l'icône en haut à droite pour tout copier d'un coup :")
        st.code(txt_export, language=None)
