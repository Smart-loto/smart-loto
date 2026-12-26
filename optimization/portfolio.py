import numpy as np

from analytics.anti_sharing import compute_anti_sharing_score
from analytics.scoring import (
    build_weights,
    sample_grid,
    strategy_score,
)


def _score_badge(score: float) -> str:
    if score >= 75:
        return "Top"
    if score >= 55:
        return "Solide"
    return "Diversifiée"


def generate_portfolio(
    jeu,
    stats_b,
    stats_e,
    profile,
    nb_grids,
    strength,
    diversify,
    sum_filter,
    parity_balanced,
    exclusions,
    max_overlap,
    seed,
    diversify_extras=True,
    sort_by_score=True,
    past_draws_sets=None,
):
    rng = np.random.default_rng(int(seed))

    nums_b, base_w_b = build_weights(
        stats_b,
        profile,
        strength=strength,
        allow_anti_share=True,
    )

    nums_e, base_w_e = build_weights(
        stats_e,
        profile,
        strength=strength,
        allow_anti_share=False,
    )

    if len(nums_b) == 0 or len(nums_e) == 0:
        raise ValueError(
            "Statistiques insuffisantes pour générer un portefeuille."
        )

    results = []
    previous = []

    use_counts_b = {int(n): 0 for n in nums_b}
    use_counts_e = {int(n): 0 for n in nums_e}

    force_parity = profile == "⚖️ Paritaire"

    for _ in range(int(nb_grids)):
        w_b = base_w_b.copy()

        if diversify:
            for i, n in enumerate(nums_b):
                count = use_counts_b[int(n)]
                if count > 0:
                    w_b[i] *= 0.18 ** count

        g = sample_grid(
            rng=rng,
            nums=nums_b,
            weights=w_b,
            k=jeu["nb_b"],
            sum_filter=sum_filter,
            parity_balanced=(parity_balanced or force_parity),
            exclusions=exclusions,
            previous_grids=previous,
            max_overlap=(max_overlap if diversify else None),
        )

        for n in g:
            use_counts_b[int(n)] += 1

        previous.append(set(g))

        # Diversification douce des étoiles
        w_e = base_w_e.copy()
        if diversify and diversify_extras:
            for i, n in enumerate(nums_e):
                count = use_counts_e[int(n)]
                if count > 0:
                    w_e[i] *= 0.45 ** count

        e = sorted(
            rng.choice(
                nums_e,
                jeu["nb_e"],
                replace=False,
                p=(w_e / w_e.sum()),
            )
            .astype(int)
            .tolist()
        )

        for x in e:
            use_counts_e[int(x)] += 1

        strat_s = strategy_score(g, nums_b, base_w_b)
        extra_s = strategy_score(e, nums_e, base_w_e)
        anti_info = compute_anti_sharing_score(
            balls=g,
            extras=e,
            b_max=jeu["b_max"],
            past_draws_sets=past_draws_sets,
        )

        results.append(
            {
                "balls": g,
                "extras": e,
                "score": strat_s,
                "extra_score": extra_s,
                "anti_sharing": anti_info,
                "anti_sharing_score": anti_info["score"],
                "badge": _score_badge(strat_s),
            }
        )

    if sort_by_score:
        results.sort(
            key=lambda r: (r["score"], r["anti_sharing_score"]),
            reverse=True,
        )

    for rank, item in enumerate(results, start=1):
        item["rank"] = rank

    return results
