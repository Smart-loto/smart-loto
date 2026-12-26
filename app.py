from pathlib import Path

import streamlit as st

st.set_page_config(
    page_title="Smart-Loto",
    page_icon="🧬",
    layout="wide",
)

from analytics.anti_sharing import build_past_draws_set
from analytics.statistics import get_full_stats
from core.config import APP_CSS, JEUX, SIMPLE_PRESETS
from core.data import (
    demo_archive,
    filter_current_regime,
    get_active_regime,
    guess_mapping,
    prepare_archive,
    read_raw_csv,
)
from ui.backtest import render_backtest_page
from ui.dashboard import (
    render_anomalies,
    render_clusters,
    render_dashboard,
    render_sums,
    render_windows,
)
from ui.generator import render_generator
from ui.help_texts import (
    TOOLTIPS,
    render_page_intro,
    render_sidebar_guide,
)
from ui.math_lab import render_math_lab


def load_archive_from_sidebar(jid: str, jeu: dict, mode_expert: bool):
    recent_window = 30
    file = None

    if mode_expert:
        file = st.sidebar.file_uploader("📥 Archive CSV personnalisée", type="csv")
        recent_window = st.sidebar.slider(
            "Fenêtre récente",
            10,
            100,
            30,
            5,
            help=TOOLTIPS["fenetre_recente"],
        )

    source_label = None
    raw = None

    if file is not None:
        raw = read_raw_csv(file.getvalue())
        source_label = f"Upload : {file.name}"
    else:
        data_path = Path(jeu["data_file"])
        if data_path.exists() and data_path.stat().st_size > 20:
            raw = read_raw_csv(data_path.read_bytes())
            source_label = f"Base auto : {data_path.name}"

    if raw is None:
        df = demo_archive(jid)
        st.sidebar.warning(
            "MODE DÉMO — `data/euromillions.csv` est vide. "
            "Activez le Mode Laboratoire pour importer un CSV."
        )
        return df, recent_window

    guessed_b, guessed_e, guessed_date = guess_mapping(raw, jeu)
    ball_cols, extra_cols, date_col, row_order = (
        guessed_b,
        guessed_e,
        guessed_date,
        "Plus récent en premier",
    )

    if mode_expert:
        with st.sidebar.expander("🧭 Mapping CSV", expanded=False):
            ball_cols = st.multiselect(
                f"Colonnes boules ({jeu['nb_b']})",
                list(raw.columns),
                default=guessed_b,
                max_selections=jeu["nb_b"],
            )
            extra_options = [c for c in raw.columns if c not in ball_cols]
            extra_cols = st.multiselect(
                f"Colonnes {jeu['extra_label'].lower()} ({jeu['nb_e']})",
                extra_options,
                default=[c for c in guessed_e if c in extra_options],
                max_selections=jeu["nb_e"],
            )
            date_options = ["— aucune —"] + list(raw.columns)
            default_idx = date_options.index(guessed_date) if guessed_date in date_options else 0
            date_col_choice = st.selectbox("Colonne date", date_options, index=default_idx)
            date_col = None if date_col_choice == "— aucune —" else date_col_choice
            row_order = st.radio(
                "Si aucune date exploitable",
                ["Plus récent en premier", "Plus ancien en premier"],
            )

    df, import_info = prepare_archive(
        raw=raw,
        jeu=jeu,
        ball_cols=ball_cols,
        extra_cols=extra_cols,
        date_col=date_col,
        row_order=row_order,
    )

    st.sidebar.success(f"{source_label} — {import_info['rows_clean']} tirages")
    if mode_expert and import_info["dropped"]:
        st.sidebar.warning(f"{import_info['dropped']} ligne(s) rejetée(s)")

    return df, recent_window


def main():
    st.markdown(APP_CSS, unsafe_allow_html=True)

    st.sidebar.markdown(
        "<h1 style='color:#fbbf24;text-align:center;margin-bottom:0;'>🧬 SMART-LOTO</h1>",
        unsafe_allow_html=True,
    )
    st.sidebar.caption("Portefeuilles optimisés & anti-partage")

    jid = st.sidebar.selectbox(
        "JEU",
        list(JEUX.keys()),
        format_func=lambda x: JEUX[x]["nom"],
    )
    jeu = JEUX[jid]
    regime = get_active_regime(jid)

    mode_expert = st.sidebar.toggle("🔬 Mode Laboratoire (Expert)", value=False)

    try:
        df, recent_window = load_archive_from_sidebar(jid, jeu, mode_expert=mode_expert)
    except Exception as exc:
        st.error(f"Import impossible : {exc}")
        st.stop()

    bcols = [f"b{i}" for i in range(1, jeu["nb_b"] + 1)]
    df = df.copy()
    df["total_sum"] = df[bcols].sum(axis=1)

    # Boules : archive complète (2004->2026) ; Étoiles : régime actuel (12 étoiles depuis 2016)
    df_regime = filter_current_regime(df, jid)
    past_draws_sets = build_past_draws_set(df, nb_b=jeu["nb_b"])

    stats_b = get_full_stats(df, jeu["b_max"], jeu["nb_b"], "b", recent_window)
    stats_e = get_full_stats(df_regime, jeu["e_max"], jeu["nb_e"], "e", recent_window)

    nav_items = ["🎯 Générateur", "🧪 Backtest", "🧮 Labo Maths", "📊 Dashboard"]
    if mode_expert:
        nav_items += ["➕ Sommes", "🧬 Anomalies", "🪟 Fenêtres", "🔗 Clusters"]

    menu = st.sidebar.radio("NAVIGATION", nav_items)

    render_page_intro(menu)

    if menu == "🎯 Générateur":
        render_generator(
            jeu=jeu,
            stats_b=stats_b,
            stats_e=stats_e,
            mode_expert=mode_expert,
            simple_presets=SIMPLE_PRESETS,
            past_draws_sets=past_draws_sets,
            ticket_price=float(regime.get("ticket_price", 2.50)),
        )
    elif menu == "🧪 Backtest":
        render_backtest_page(
            df=df,
            jid=jid,
            jeu=jeu,
            recent_window=recent_window,
            mode_expert=mode_expert,
            past_draws_sets=past_draws_sets,
        )
    elif menu == "🧮 Labo Maths":
        render_math_lab(
            df=df,
            df_regime=df_regime,
            jid=jid,
            jeu=jeu,
            ticket_price=float(regime.get("ticket_price", 2.50)),
        )
    elif menu == "📊 Dashboard":
        render_dashboard(df, jeu, stats_b, stats_e)
    elif menu == "➕ Sommes":
        render_sums(df, jeu)
    elif menu == "🧬 Anomalies":
        render_anomalies(df, stats_b, stats_e, jeu, df_extras=df_regime)
    elif menu == "🪟 Fenêtres":
        render_windows(df, jeu, df_extras=df_regime)
    elif menu == "🔗 Clusters":
        render_clusters(df, jeu)

    render_sidebar_guide(mode_expert=mode_expert)

    with st.sidebar.expander("ℹ️ Méthodologie & transparence"):
        st.write(
            "Les tirages sont indépendants et équiprobables. Smart-Loto ne prédit pas "
            "les numéros gagnants : il optimise la diversification de vos grilles et "
            "réduit le risque de partage en cas de gain."
        )
        if jid == "euromillions":
            st.caption(
                f"Étoiles analysées sur le régime actuel ({len(df_regime)} tirages depuis "
                f"{regime['start']})."
            )


if __name__ == "__main__":
    main()
