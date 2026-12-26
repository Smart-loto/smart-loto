import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from analytics.advanced_math import (
    EUROMILLIONS_TOTAL_COMBOS,
    LOTO_TOTAL_COMBOS,
    anti_share_score_to_lambda,
    chi_square_uniformity_test,
    estimate_portfolio_win_prob,
    interdraw_repeat_test,
    poisson_expected_share,
    portfolio_pair_and_jaccard,
    runs_test_sums,
    ticket_ev_simulation,
)


def render_math_lab(df, df_regime, jid: str, jeu: dict, ticket_price: float = 2.50):
    st.markdown(
        f"<div class='main-header'>Labo Mathématique — {jeu['nom']}</div>",
        unsafe_allow_html=True,
    )

    tab_ev, tab_machine, tab_pf = st.tabs(
        [
            "💰 Partage & EV du Jackpot",
            "🎲 Audit Uniformité (χ² & Mémoire)",
            "🧩 Combinatoire Portefeuille",
        ]
    )

    total_combos = EUROMILLIONS_TOTAL_COMBOS if jid == "euromillions" else LOTO_TOTAL_COMBOS

    # ==============================================================
    # ONGLET 1 : POISSON DU PARTAGE + EV NETTE
    # ==============================================================
    with tab_ev:
        st.subheader("Combien gardez-vous réellement si vous gagnez le jackpot ?")
        st.caption(
            "Modèle exact de Poisson : E[1 / (1 + K)] = (1 − e⁻ᵘ) / μ, "
            "avec μ = tickets joués × (1 / combinaisons) × popularité relative (λ)."
        )

        c1, c2 = st.columns(2)
        with c1:
            jackpot_m = st.slider(
                "Jackpot actuel (M€)",
                min_value=2 if jid == "loto" else 17,
                max_value=30 if jid == "loto" else 250,
                value=10 if jid == "loto" else 150,
                step=1,
            )
        with c2:
            tickets_m = st.slider(
                "Affluence estimée du tirage (millions de grilles jouées)",
                min_value=5,
                max_value=120,
                value=8 if jid == "loto" else 65,
                step=5,
            )

        scenarios = [
            ("Dates / motifs (λ=3,2)", 3.2, "#ef4444"),
            ("Flash moyen (λ=1,0)", 1.0, "#64748b"),
            ("Anti-partage (λ=0,35)", 0.35, "#fbbf24"),
        ]

        cols = st.columns(3)
        kept_vals = []
        ev_vals = []
        labels = []

        for col, (label, lam, _color) in zip(cols, scenarios):
            ev = ticket_ev_simulation(
                jackpot_millions=jackpot_m,
                tickets_millions=tickets_m,
                popularity_lambda=lam,
                jid=jid,
                ticket_price=ticket_price,
            )
            labels.append(label)
            kept_vals.append(ev["expected_kept_millions"])
            ev_vals.append(ev["net_ev"])

            with col:
                with st.container(border=True):
                    st.markdown(f"**{label}**")
                    st.metric(
                        "Jackpot net espéré",
                        f"{ev['expected_kept_millions']:.1f} M€",
                        delta=f"{ev['share_kept_pct']:.1f} % gardés",
                    )
                    st.caption(
                        f"Co-gagnants moy. (μ) : **{ev['mu_co_winners']:.2f}**  \n"
                        f"EV brute/ticket : **{ev['gross_ev']:.2f} €** "
                        f"(retour {ev['return_rate_pct']:.0f} %)"
                    )

        fig = go.Figure(
            go.Bar(
                x=labels,
                y=kept_vals,
                marker_color=[s[2] for s in scenarios],
                text=[f"{v:.1f} M€" for v in kept_vals],
                textposition="outside",
            )
        )
        fig.update_layout(
            height=340,
            yaxis_title="Part espérée du jackpot (M€)",
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            font=dict(color="white"),
            margin=dict(l=10, r=10, t=30, b=10),
        )
        st.plotly_chart(fig, use_container_width=True)

        gain_vs_bday = kept_vals[2] - kept_vals[0]
        st.info(
            f"Sur un jackpot de **{jackpot_m} M€** ({tickets_m} M grilles jouées), "
            f"une grille anti-partage conserve en moyenne **+{gain_vs_bday:.1f} M€** "
            "de plus qu'une grille basée sur des dates d'anniversaire. "
            "*(Modèle pédagogique illustratif ; λ n'est pas une donnée officielle FDJ.)*"
        )

    # ==============================================================
    # ONGLET 2 : AUDIT GLOBAL DE LA MACHINE (Chi2 + Mémoire + Runs)
    # ==============================================================
    with tab_machine:
        st.subheader("La machine respecte-t-elle vraiment le pur hasard ?")

        chi_b = chi_square_uniformity_test(df, jeu["b_max"], jeu["nb_b"], prefix="b")
        chi_e = chi_square_uniformity_test(df_regime, jeu["e_max"], jeu["nb_e"], prefix="e")
        rep = interdraw_repeat_test(df, jeu)
        runs = runs_test_sums(df, jeu)

        c1, c2, c3, c4 = st.columns(4)
        if chi_b:
            c1.metric(
                "χ² Boules (corrigé)",
                f"{chi_b['chi2_corr']:.2f} (df={chi_b['dof']})",
                delta=f"p = {chi_b['p_value']:.3f} · {'OK' if chi_b['uniform_compatible'] else 'Écart'}",
            )
        if chi_e:
            c2.metric(
                f"χ² {jeu['extra_label']} (corrigé)",
                f"{chi_e['chi2_corr']:.2f} (df={chi_e['dof']})",
                delta=f"p = {chi_e['p_value']:.3f} · {'OK' if chi_e['uniform_compatible'] else 'Écart'}",
            )
        if rep:
            c3.metric(
                "Répétition inter-tirages",
                f"{rep['obs_mean']:.3f} boule",
                delta=f"théorie {rep['theo_mean']:.2f} (p={rep['p_value']:.3f})",
            )
        if runs:
            c4.metric(
                "Runs Test (sommes)",
                f"{runs['runs_obs']} séries",
                delta=f"attendu {runs['runs_expected']:.1f} (p={runs['p_value']:.3f})",
            )

        if rep and rep.get("distribution"):
            st.subheader("Boules répétées d'un tirage au suivant (Observé vs Théorie exacte)")
            dist_df = pd.DataFrame(rep["distribution"])
            fig_rep = go.Figure()
            fig_rep.add_trace(
                go.Bar(
                    x=dist_df["Communes"],
                    y=dist_df["Observé %"],
                    name="Observé (archive)",
                    marker_color="#fbbf24",
                )
            )
            fig_rep.add_trace(
                go.Bar(
                    x=dist_df["Communes"],
                    y=dist_df["Théorie %"],
                    name="Théorie hypergéométrique",
                    marker_color="#64748b",
                )
            )
            fig_rep.update_layout(
                barmode="group",
                height=340,
                xaxis_title="Nombre de boules identiques entre deux tirages consécutifs",
                yaxis_title="% des transitions",
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
                font=dict(color="white"),
            )
            st.plotly_chart(fig_rep, use_container_width=True)

        st.caption(
            "Le test χ² applique la correction hypergéométrique exacte (n−1)/(n−k) liée au tirage "
            "sans remise. Une p-value ≥ 0,05 indique que les données sont pleinement compatibles "
            "avec un tirage uniforme indépendant."
        )

    # ==============================================================
    # ONGLET 3 : COMBINATOIRE DE TON PORTEFEUILLE ACTUEL
    # ==============================================================
    with tab_pf:
        portfolio = st.session_state.get(f"v40_portfolio_{jeu['nom']}")
        if not portfolio:
            st.info(
                "Générez d'abord un portefeuille dans l'onglet **🎯 Générateur** "
                "pour analyser sa couverture de paires, son indice de Jaccard et sa probabilité de lot."
            )
            return

        pj = portfolio_pair_and_jaccard(portfolio, jeu)
        wp = estimate_portfolio_win_prob(portfolio, jeu, n_sim=5000, seed=42)

        avg_anti = sum(float(g.get("anti_sharing_score", 55)) for g in portfolio) / len(portfolio)
        lam_pf = anti_share_score_to_lambda(avg_anti)
        share_pf = poisson_expected_share(
            jackpot_millions=150,
            tickets_millions=65,
            popularity_lambda=lam_pf,
            total_combos=total_combos,
        )

        m1, m2, m3, m4 = st.columns(4)
        m1.metric(
            "Paires uniques couvertes",
            f"{pj['unique_pairs']}/{pj['max_pairs_for_portfolio']}",
            delta=f"{pj['pair_efficiency_pct']:.1f} % efficacité",
        )
        m2.metric(
            "Similarité Jaccard moy.",
            f"{pj['mean_jaccard']:.3f}",
            delta=f"max {pj['max_jaccard']:.3f}",
            delta_color="inverse",
        )
        m3.metric(
            "Distance Hamming moy.",
            f"{pj['mean_hamming']:.2f}",
            delta=f"max possible {2 * jeu['nb_b']}",
        )
        m4.metric(
            "Prob. ≥ 1 lot (portefeuille)",
            f"{wp['prob_any_win_pct']:.1f} %",
            delta=f"1 grille : {wp['single_grid_win_pct']:.1f} %",
        )

        st.divider()
        e1, e2, e3 = st.columns(3)
        e1.metric(
            f"{jeu['extra_label']} couvertes",
            f"{pj['unique_stars']}/{jeu['e_max']}",
            delta="Couverture totale !" if pj["all_stars_covered"] else "Couverture partielle",
        )
        e2.metric(
            "Prob. ≥ 2 lots simultanés",
            f"{wp['prob_multi_win_pct']:.1f} %",
        )
        e3.metric(
            "Part jackpot estimée (150 M€)",
            f"{share_pf['share_kept_pct']:.1f} %",
            delta=f"λ ≈ {lam_pf:.2f}",
        )

        st.caption(
            f"Simulation Monte-Carlo vectorisée sur {wp['n_sim']} tirages aléatoires. "
            f"Probabilité qu'au moins une grille touche ≥ 3 boules : "
            f"**{wp['best_ball_hits_ge3_pct']:.2f} %**."
        )
