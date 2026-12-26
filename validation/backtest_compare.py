from itertools import combinations

import numpy as np

from analytics.anti_sharing import (
    build_past_draws_set,
    compute_anti_sharing_score,
)
from analytics.statistics import get_full_stats
from optimization.portfolio import generate_portfolio


def _mean_pair_overlap(grids: list[list[int]]) -> float:
    if len(grids) < 2:
        return 0.0
    overlaps = [
        len(set(a).intersection(b))
        for a, b in combinations(grids, 2)
    ]
    return float(np.mean(overlaps))


def _evaluate_portfolio_metrics(
    portfolios: list[list[dict]],
    b_max: int,
    past_draws_sets: set[tuple[int, ...]] | None = None,
) -> dict:
    anti_scores = []
    pct_high_list = []
    bias_flags = []
    overlaps = []

    for pf in portfolios:
        grid_balls = [g["balls"] for g in pf]
        overlaps.append(_mean_pair_overlap(grid_balls))
        for g in pf:
            info = compute_anti_sharing_score(
                balls=g["balls"],
                extras=g.get("extras"),
                b_max=b_max,
                past_draws_sets=past_draws_sets,
            )
            anti_scores.append(info["score"])
            pct_high_list.append(info["pct_high"])
            bias_flags.append(1.0 if info["has_human_bias"] else 0.0)

    return {
        "anti_scores": anti_scores,
        "anti_score_mean": float(np.mean(anti_scores)) if anti_scores else 0.0,
        "anti_score_median": float(np.median(anti_scores)) if anti_scores else 0.0,
        "pct_high_mean": float(np.mean(pct_high_list)) if pct_high_list else 0.0,
        "bias_rate_pct": float(np.mean(bias_flags) * 100.0) if bias_flags else 0.0,
        "mean_overlap": float(np.mean(overlaps)) if overlaps else 0.0,
    }


def run_flash_vs_smart(
    df_current_regime,
    jeu: dict,
    profile: str = "🚫 Anti-partage",
    portfolio_size: int = 12,
    n_test_draws: int = 120,
    strength: float = 0.75,
    max_overlap: int = 2,
    seed: int = 42,
) -> dict:
    """
    Backtest honnête sur les `n_test_draws` derniers tirages (index 0 = plus récent),
    entraîné strictement sur les tirages antérieurs (zéro fuite de données).
    """
    total = len(df_current_regime)
    n_test = max(20, min(int(n_test_draws), total // 2))

    # Index 0 = plus récent
    df_test = df_current_regime.iloc[:n_test].reset_index(drop=True)
    df_train = df_current_regime.iloc[n_test:].reset_index(drop=True)

    bcols = [f"b{i}" for i in range(1, jeu["nb_b"] + 1)]
    ecols = [f"e{i}" for i in range(1, jeu["nb_e"] + 1)]

    stats_b = get_full_stats(df_train, jeu["b_max"], jeu["nb_b"], prefix="b", recent_window=min(100, len(df_train)))
    stats_e = get_full_stats(df_train, jeu["e_max"], jeu["nb_e"], prefix="e", recent_window=min(100, len(df_train)))
    past_sets = build_past_draws_set(df_train, nb_b=jeu["nb_b"])

    rng = np.random.default_rng(seed)

    smart_portfolios = []
    flash_portfolios = []
    smart_ball_hits = []
    flash_ball_hits = []
    smart_star_hits = []
    flash_star_hits = []

    for idx in range(n_test):
        actual_b = set(int(x) for x in df_test.loc[idx, bcols].tolist())
        actual_e = set(int(x) for x in df_test.loc[idx, ecols].tolist())

        # 1. Portefeuille Smart-Loto
        smart_pf = generate_portfolio(
            jeu=jeu,
            stats_b=stats_b,
            stats_e=stats_e,
            profile=profile,
            nb_grids=portfolio_size,
            strength=strength,
            diversify=True,
            sum_filter=jeu["sum_range"],
            parity_balanced=False,
            exclusions=[],
            max_overlap=max_overlap,
            seed=seed + idx,
            diversify_extras=True,
            sort_by_score=True,
            past_draws_sets=past_sets,
        )

        # 2. Portefeuille Flash aléatoire uniforme
        flash_pf = []
        for _ in range(portfolio_size):
            b = sorted(rng.choice(np.arange(1, jeu["b_max"] + 1), jeu["nb_b"], replace=False).astype(int).tolist())
            e = sorted(rng.choice(np.arange(1, jeu["e_max"] + 1), jeu["nb_e"], replace=False).astype(int).tolist())
            flash_pf.append({"balls": b, "extras": e})

        smart_portfolios.append(smart_pf)
        flash_portfolios.append(flash_pf)

        for g in smart_pf:
            smart_ball_hits.append(len(actual_b.intersection(g["balls"])))
            smart_star_hits.append(len(actual_e.intersection(g["extras"])))

        for g in flash_pf:
            flash_ball_hits.append(len(actual_b.intersection(g["balls"])))
            flash_star_hits.append(len(actual_e.intersection(g["extras"])))

    smart_metrics = _evaluate_portfolio_metrics(smart_portfolios, jeu["b_max"], past_sets)
    flash_metrics = _evaluate_portfolio_metrics(flash_portfolios, jeu["b_max"], past_sets)

    return {
        "n_test_draws": n_test,
        "n_train_draws": len(df_train),
        "portfolio_size": portfolio_size,
        "profile": profile,
        "theoretical_mean_ball_hits": jeu["nb_b"] * (jeu["nb_b"] / jeu["b_max"]),
        "smart": {
            **smart_metrics,
            "mean_ball_hits": float(np.mean(smart_ball_hits)),
            "mean_star_hits": float(np.mean(smart_star_hits)),
        },
        "flash": {
            **flash_metrics,
            "mean_ball_hits": float(np.mean(flash_ball_hits)),
            "mean_star_hits": float(np.mean(flash_star_hits)),
        },
    }
