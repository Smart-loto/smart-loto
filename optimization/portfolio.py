import numpy as np

from analytics.anti_sharing import compute_anti_sharing_score
from analytics.scoring import (
    build_weights,
    strategy_score,
)


def _score_badge(anti_score: int, strat_score: float, prioritize_anti: bool) -> str:
    ref = anti_score if prioritize_anti else strat_score
    if ref >= 80:
        return "Top"
    if ref >= 65:
        return "Solide"
    return "Diversifiée"


def _pick_balanced_extras(
    rng,
    nums_e: np.ndarray,
    base_w_e: np.ndarray,
    k_e: int,
    use_counts_e: dict[int, int],
) -> list[int]:
    """
    Répartition équitable garantie des étoiles (ou numéro Chance) :
    aucune étoile n'est répétée tant que toutes les autres n'ont pas été utilisées.
    Sur 6+ grilles EuroMillions => 12/12 étoiles couvertes garanties !
    """
    chosen: list[int] = []
    w_map = {int(n): float(w) for n, w in zip(nums_e, base_w_e)}

    for _ in range(int(k_e)):
        remaining = [int(n) for n in nums_e if int(n) not in chosen]
        min_c = min(use_counts_e[n] for n in remaining)
        candidates = [n for n in remaining if use_counts_e[n] == min_c]
        w_cand = np.array([max(1e-9, w_map[n]) for n in candidates], dtype=float)
        p_cand = w_cand / w_cand.sum()
        pick = int(rng.choice(candidates, p=p_cand))
        chosen.append(pick)
        use_counts_e[pick] += 1

    return sorted(chosen)


def _sample_grid_with_constraints(
    rng,
    nums: np.ndarray,
    weights: np.ndarray,
    k: int,
    b_max: int,
    pinned: list[int],
    exclusions: set[int],
    sum_filter=None,
    parity_balanced: bool = False,
    previous_grids=None,
    max_overlap=None,
    avoid_human_bias: bool = True,
    past_draws_sets=None,
    attempts: int = 4000,
) -> tuple[list[int], bool]:
    """
    Tire une grille en respectant :
    - numéros fétiches imposés (`pinned`),
    - exclusions, somme, parité, recouvrement max,
    - filtrage actif anti-biais humain (avec fallback propre après 65 % des essais
      si des contraintes strictes ou des numéros fétiches <= 31 rendent 0 biais impossible).
    """
    previous_grids = previous_grids or []
    pinned_set = set(pinned)
    k_free = k - len(pinned)

    w = np.array(weights, dtype=float).copy()
    for i, n in enumerate(nums):
        nv = int(n)
        if nv in pinned_set or nv in exclusions:
            w[i] = 0.0

    if np.count_nonzero(w > 0) < k_free:
        raise ValueError(
            "Trop de numéros exclus par rapport aux numéros disponibles. "
            "Retirez quelques exclusions."
        )

    p = w / np.sum(w)
    strict_limit = max(300, int(attempts * 0.65)) if avoid_human_bias else 0

    for attempt in range(int(attempts)):
        drawn = (
            rng.choice(nums, k_free, replace=False, p=p).astype(int).tolist()
            if k_free > 0
            else []
        )
        g = sorted(pinned + drawn)

        if sum_filter and not (sum_filter[0] <= sum(g) <= sum_filter[1]):
            continue

        if parity_balanced:
            evens = sum(1 for n in g if n % 2 == 0)
            if evens not in (2, 3):
                continue

        if max_overlap is not None and previous_grids:
            if any(len(set(g).intersection(prev)) > max_overlap for prev in previous_grids):
                continue

        if avoid_human_bias and attempt < strict_limit:
            anti_check = compute_anti_sharing_score(
                balls=g,
                extras=None,
                b_max=b_max,
                past_draws_sets=past_draws_sets,
            )
            if anti_check["has_human_bias"]:
                continue

        relaxed = avoid_human_bias and attempt >= strict_limit
        return g, relaxed

    hints = []
    if max_overlap is not None and max_overlap <= 1:
        hints.append("augmentez le recouvrement max à 2")
    if sum_filter is not None:
        hints.append("élargissez ou désactivez le filtre de somme")
    if parity_balanced:
        hints.append("décochez la parité équilibrée")
    if pinned:
        hints.append("retirez un numéro imposé")
    if exclusions:
        hints.append("retirez quelques numéros exclus")
    hints.append("réduisez le nombre de grilles")

    raise ValueError(
        "Aucune grille ne satisfait toutes les contraintes simultanément. "
        "Suggestions : " + ", ".join(hints[:3]) + "."
    )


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
    balance_extras=True,
    sort_by_score=True,
    past_draws_sets=None,
    pinned_balls=None,
    avoid_human_bias=True,
    sort_by="auto",
):
    rng = np.random.default_rng(int(seed))
    k_b = int(jeu["nb_b"])
    k_e = int(jeu["nb_e"])
    b_max = int(jeu["b_max"])

    pinned = sorted(
        {int(x) for x in (pinned_balls or []) if 1 <= int(x) <= b_max}
    )
    if len(pinned) >= k_b:
        raise ValueError(
            f"Vous ne pouvez imposer qu'au maximum {k_b - 1} numéro(s) "
            f"pour laisser de la marge à l'optimisation."
        )

    effective_exclusions = {int(x) for x in (exclusions or [])} - set(pinned)

    effective_overlap = None
    if diversify and max_overlap is not None:
        effective_overlap = max(int(max_overlap), len(pinned))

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
        raise ValueError("Statistiques insuffisantes pour générer un portefeuille.")

    results = []
    previous = []
    use_counts_b = {int(n): 0 for n in nums_b}
    use_counts_e = {int(n): 0 for n in nums_e}

    force_parity = profile == "⚖️ Paritaire"
    prioritize_anti = (
        sort_by == "anti_sharing"
        or (sort_by == "auto" and profile == "🚫 Anti-partage")
    )

    for _ in range(int(nb_grids)):
        w_b = base_w_b.copy()
        if diversify:
            for i, n in enumerate(nums_b):
                count = use_counts_b[int(n)]
                if count > 0:
                    w_b[i] *= 0.18 ** count

        g, bias_relaxed = _sample_grid_with_constraints(
            rng=rng,
            nums=nums_b,
            weights=w_b,
            k=k_b,
            b_max=b_max,
            pinned=pinned,
            exclusions=effective_exclusions,
            sum_filter=sum_filter,
            parity_balanced=(parity_balanced or force_parity),
            previous_grids=previous,
            max_overlap=effective_overlap,
            avoid_human_bias=avoid_human_bias,
            past_draws_sets=past_draws_sets,
        )

        for n in g:
            use_counts_b[int(n)] += 1
        previous.append(set(g))

        # Étoiles : répartition équitable garantie (12/12 dès 6 grilles) ou pondérée
        if balance_extras:
            e = _pick_balanced_extras(
                rng=rng,
                nums_e=nums_e,
                base_w_e=base_w_e,
                k_e=k_e,
                use_counts_e=use_counts_e,
            )
        else:
            w_e = base_w_e.copy()
            if diversify and diversify_extras:
                for i, n in enumerate(nums_e):
                    count = use_counts_e[int(n)]
                    if count > 0:
                        w_e[i] *= 0.45 ** count
            e = sorted(
                rng.choice(
                    nums_e,
                    k_e,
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
            b_max=b_max,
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
                "badge": _score_badge(anti_info["score"], strat_s, prioritize_anti),
                "pinned_used": pinned,
                "bias_filter_relaxed": bias_relaxed,
            }
        )

    if sort_by_score:
        if prioritize_anti:
            results.sort(
                key=lambda r: (r["anti_sharing_score"], r["score"]),
                reverse=True,
            )
        else:
            results.sort(
                key=lambda r: (r["score"], r["anti_sharing_score"]),
                reverse=True,
            )

    for rank, item in enumerate(results, start=1):
        item["rank"] = rank

    return results
