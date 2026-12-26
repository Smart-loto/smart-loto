import streamlit as st

# Tags discrets pour distinguer la vraie valeur d'optimisation de l'exploration
TAG_COLORS = {
    "Optimisation réelle": "#22c55e",
    "Preuve": "#fbbf24",
    "Analyse descriptive": "#60a5fa",
}

PAGE_SUMMARIES = {
    "🎯 Générateur": {
        "tag": "Optimisation réelle",
        "summary": (
            "Crée un portefeuille de grilles structurées, diversifiées et pensées "
            "pour réduire le risque de partage en cas de gain."
        ),
        "expert_only": False,
    },
    "🧪 Backtest": {
        "tag": "Preuve",
        "summary": (
            "Teste votre grille fétiche et compare Smart-Loto face à des grilles Flash "
            "aléatoires sur les vrais tirages du régime actuel."
        ),
        "expert_only": False,
    },
    "🧮 Labo Maths": {
        "tag": "Preuve",
        "summary": (
            "6 formules exactes : partage de jackpot (Poisson), EV nette, χ² corrigé, "
            "indépendance inter-tirages, Jaccard et probabilité de lot."
        ),
        "expert_only": False,
    },
    "📊 Dashboard": {
        "tag": "Analyse descriptive",
        "summary": (
            "Vue d'ensemble de l'historique : compare les sorties récentes à la "
            "moyenne théorique du hasard."
        ),
        "expert_only": False,
    },
    "➕ Sommes": {
        "tag": "Analyse descriptive",
        "summary": (
            "Observe la répartition de la somme des 5 numéros par rapport à la "
            "courbe théorique."
        ),
        "expert_only": True,
    },
    "🧬 Anomalies": {
        "tag": "Analyse descriptive",
        "summary": (
            "Vérifie avec des tests stricts (FDR 5 %, bayésien) si un numéro "
            "s'écarte réellement de la loi uniforme."
        ),
        "expert_only": True,
    },
    "🪟 Fenêtres": {
        "tag": "Analyse descriptive",
        "summary": (
            "Compare la fréquence de sortie des numéros sur plusieurs horizons "
            "(10, 30, 60, 100 tirages…)."
        ),
        "expert_only": True,
    },
    "🔗 Clusters": {
        "tag": "Analyse descriptive",
        "summary": (
            "Analyse les paires qui sortent souvent ensemble et teste si ce sont "
            "de simples coïncidences (FDR 5 %)."
        ),
        "expert_only": True,
    },
}

TOOLTIPS = {
    "anti_partage": (
        "Mesure si la grille évite les choix populaires (dates ≤ 31, suites, motifs) "
        "pour réduire le partage en cas de gain."
    ),
    "recouvrement": (
        "Nombre maximal de numéros identiques autorisés entre deux grilles "
        "d'un même portefeuille."
    ),
    "diversifier": (
        "Répartit vos numéros sur tout le tableau au lieu de répéter les mêmes "
        "boules d'une grille à l'autre."
    ),
    "alignement_profil": (
        "Proximité de la grille avec le profil choisi (50 = neutre / moyenne du jeu). "
        "Ce n'est pas une probabilité de gain."
    ),
    "fenetre_recente": (
        "Nombre de derniers tirages observés pour calculer les fréquences récentes "
        "(ex. 30 tirages ≈ 3,5 mois à l'EuroMillions)."
    ),
    "seed": (
        "Code numérique permettant de régénérer exactement le même portefeuille "
        "à l'identique."
    ),
    "fdr": (
        "Correction statistique anti-faux positifs : un écart n'est jugé notable "
        "que si q FDR < 0,05."
    ),
    "ponderation": (
        "0 % = hasard pur (comme un Flash FDJ). "
        "100 % = suit la stratégie choisie au maximum. "
        "75 % = bon compromis entre stratégie et variété."
    ),
}


def render_page_intro(page_key: str) -> None:
    """Affiche un bandeau discret (badge + 1 phrase) pour résumer la page active."""
    info = PAGE_SUMMARIES.get(page_key)
    if not info:
        return

    tag = info["tag"]
    color = TAG_COLORS.get(tag, "#94a3b8")
    summary = info["summary"]

    st.markdown(
        f"""
        <div style="
            display:flex;
            align-items:center;
            gap:10px;
            flex-wrap:wrap;
            background:#1e293b;
            border:1px solid #334155;
            border-radius:10px;
            padding:8px 14px;
            margin-bottom:10px;
            font-size:0.86rem;
        ">
            <span style="
                color:{color};
                border:1px solid {color};
                border-radius:999px;
                padding:2px 9px;
                font-size:0.72rem;
                font-weight:700;
                white-space:nowrap;
            ">{tag}</span>
            <span style="color:#e2e8f0;">{summary}</span>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_sidebar_guide(mode_expert: bool = False) -> None:
    """Affiche le guide rapide replié dans la sidebar."""
    with st.sidebar.expander("📖 Guide des fonctionnalités"):
        for title, info in PAGE_SUMMARIES.items():
            if info["expert_only"] and not mode_expert:
                continue
            tag = info["tag"]
            color = TAG_COLORS.get(tag, "#94a3b8")
            st.markdown(
                f"**{title}** "
                f"<span style='color:{color};font-size:0.72rem;'>({tag})</span><br>"
                f"<span style='color:#cbd5e1;font-size:0.80rem;'>{info['summary']}</span>",
                unsafe_allow_html=True,
            )
