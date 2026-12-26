import math
from itertools import combinations

import numpy as np

EUROMILLIONS_TOTAL_COMBOS = 139_838_160
LOTO_TOTAL_COMBOS = 19_068_840
# Estimation indicative de l'espérance des rangs secondaires (hors jackpot / My Million)
SECONDARY_RANKS_EV_ESTIMATE = {
    "euromillions": 0.58,
    "loto": 0.62,
}


# ------------------------------------------------------------------
# Fonctions spéciales pures Python (remplace SciPy sans dépendance)
# ------------------------------------------------------------------
def _gamma_p_series(a: float, x: float, eps: float = 1e-12, max_iter: int = 200) -> float:
    """Fonction gamma incomplète régularisée P(a, x) par série entière."""
    ap = a
    total = 1.0 / a
    delta = total
    for _ in range(max_iter):
        ap += 1.0
        delta *= x / ap
        total += delta
        if abs(delta) < abs(total) * eps:
            break
    return total * math.exp(-x + a * math.log(x) - math.lgamma(a))


def _gamma_q_cf(a: float, x: float, eps: float = 1e-12, max_iter: int = 200) -> float:
    """Fonction gamma incomplète supérieure régularisée Q(a, x) par fraction continue (Lentz)."""
    fpmin = 1e-300
    b = x + 1.0 - a
    c = 1.0 / fpmin
    d = 1.0 / (b if abs(b) > fpmin else fpmin)
    h = d
    for i in range(1, max_iter + 1):
        an = -i * (i - a)
        b += 2.0
        d = an * d + b
        if abs(d) < fpmin:
            d = fpmin
        c = b + an / c
        if abs(c) < fpmin:
            c = fpmin
        d = 1.0 / d
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < eps:
            break
    return math.exp(-x + a * math.log(x) - math.lgamma(a)) * h


def chi2_survival_p(x: float, df: int) -> float:
    """p-value exacte P(Chi2(df) >= x)."""
    if x <= 0.0 or df <= 0:
        return 1.0
    a = df / 2.0
    xx = x / 2.0
    if xx < a + 1.0:
        return float(max(0.0, min(1.0, 1.0 - _gamma_p_series(a, xx))))
    return float(max(0.0, min(1.0, _gamma_q_cf(a, xx))))


def _normal_two_sided_p(z: float) -> float:
    return float(math.erfc(abs(float(z)) / math.sqrt(2.0)))


# ------------------------------------------------------------------
# PÉPITE 1 : Modèle de Poisson du partage de jackpot
# ------------------------------------------------------------------
def anti_share_score_to_lambda(score: float) -> float:
    """
    Conversion illustrative du score anti-partage [0..100] vers un multiplicateur
    de popularité relative (lambda) :
    - ~20 (dates / motifs) -> ~3.1x plus joué que le hasard moyen
    -  55 (Flash moyen)    ->  1.0x
    - ~90 (anti-partage)   -> ~0.33x
    """
    lam = math.exp((55.0 - float(score)) * 0.032)
    return float(max(0.30, min(4.0, lam)))


def poisson_expected_share(
    jackpot_millions: float,
    tickets_millions: float,
    popularity_lambda: float,
    total_combos: int = EUROMILLIONS_TOTAL_COMBOS,
) -> dict:
    """
    Si le nombre d'autres co-gagnants K ~ Poisson(mu), alors :
        E[1 / (1 + K)] = (1 - exp(-mu)) / mu
    """
    p_jackpot = 1.0 / float(total_combos)
    mu = float(tickets_millions) * 1_000_000.0 * p_jackpot * float(popularity_lambda)

    if mu <= 1e-9:
        share = 1.0
    else:
        share = (1.0 - math.exp(-mu)) / mu

    expected_kept_m = float(jackpot_millions) * share
    return {
        "mu_co_winners": mu,
        "share_kept_pct": share * 100.0,
        "expected_kept_millions": expected_kept_m,
        "expected_lost_to_sharing_millions": float(jackpot_millions) - expected_kept_m,
    }


# ------------------------------------------------------------------
# PÉPITE 2 : Test global du Chi-Deux corrigé (hypergéométrique)
# ------------------------------------------------------------------
def chi_square_uniformity_test(
    df,
    max_val: int,
    picks_per_draw: int,
    prefix: str = "b",
) -> dict:
    """
    Test d'uniformité globale corrigé du tirage sans remise :
        Chi2_corr = ((n - 1) / (n - k)) * sum((O_i - E)^2 / E)
    avec df = n - 1 degrés de liberté.
    """
    cols = [c for c in df.columns if c.startswith(prefix)]
    total = len(df)
    n = int(max_val)
    k = int(picks_per_draw)

    if total == 0 or not cols or n <= k:
        return {}

    matrix = df[cols].to_numpy(dtype=int)
    expected = total * (k / n)
    counts = np.array([np.sum(np.any(matrix == v, axis=1)) for v in range(1, n + 1)], dtype=float)

    chi2_raw = float(np.sum((counts - expected) ** 2 / expected))
    correction = (n - 1.0) / (n - k)
    chi2_corr = chi2_raw * correction
    dof = n - 1
    p_value = chi2_survival_p(chi2_corr, dof)

    return {
        "n_draws": total,
        "expected_per_number": expected,
        "chi2_raw": chi2_raw,
        "chi2_corr": chi2_corr,
        "correction_factor": correction,
        "dof": dof,
        "p_value": p_value,
        "uniform_compatible": p_value >= 0.05,
        "counts": counts,
    }


# ------------------------------------------------------------------
# PÉPITE 3 : Indépendance inter-tirages (mémoire lag-1 + Runs Test)
# ------------------------------------------------------------------
def interdraw_repeat_test(df, jeu: dict) -> dict:
    """
    Mesure le nombre moyen de boules communes entre deux tirages consécutifs
    et compare à la loi hypergéométrique exacte :
        E = k^2 / n   ;   Var = k^2 (n - k)^2 / (n^2 (n - 1))
    """
    n = int(jeu["b_max"])
    k = int(jeu["nb_b"])
    bcols = [f"b{i}" for i in range(1, k + 1)]
    total = len(df)

    if total < 5:
        return {}

    mat = df[bcols].to_numpy(dtype=int)
    overlaps = [
        len(set(mat[i]).intersection(mat[i + 1]))
        for i in range(total - 1)
    ]
    n_pairs = len(overlaps)
    obs_mean = float(np.mean(overlaps))

    theo_mean = (k * k) / n
    theo_var = ((k * k) * ((n - k) ** 2)) / ((n * n) * (n - 1))
    theo_sigma = math.sqrt(theo_var)
    se = theo_sigma / math.sqrt(n_pairs)
    z = (obs_mean - theo_mean) / se if se > 0 else 0.0
    p_val = _normal_two_sided_p(z)

    # Distribution observée vs théorique (0, 1, 2, 3+)
    total_comb = math.comb(n, k)
    dist_rows = []
    for m in range(min(4, k + 1)):
        if m < 3:
            obs_pct = 100.0 * sum(1 for o in overlaps if o == m) / n_pairs
            theo_pct = 100.0 * (math.comb(k, m) * math.comb(n - k, k - m)) / total_comb
            label = f"{m}"
        else:
            obs_pct = 100.0 * sum(1 for o in overlaps if o >= 3) / n_pairs
            theo_pct = 100.0 * sum(
                math.comb(k, j) * math.comb(n - k, k - j) for j in range(3, k + 1)
            ) / total_comb
            label = "3+"
        dist_rows.append({"Communes": label, "Observé %": round(obs_pct, 2), "Théorie %": round(theo_pct, 2)})

    return {
        "n_pairs": n_pairs,
        "obs_mean": obs_mean,
        "theo_mean": theo_mean,
        "z": z,
        "p_value": p_val,
        "independent_compatible": p_val >= 0.05,
        "distribution": dist_rows,
    }


def runs_test_sums(df, jeu: dict) -> dict:
    """Test de Wald-Wolfowitz sur la séquence chronologique des sommes (haut/bas)."""
    n = int(jeu["b_max"])
    k = int(jeu["nb_b"])
    mu_sum = k * (n + 1) / 2.0

    bcols = [f"b{i}" for i in range(1, k + 1)]
    if "total_sum" in df.columns:
        sums = df["total_sum"].iloc[::-1].to_numpy(dtype=float)
    else:
        sums = df[bcols].sum(axis=1).iloc[::-1].to_numpy(dtype=float)

    signs = [1 if s > mu_sum else -1 for s in sums if s != mu_sum]
    n1 = sum(1 for s in signs if s == 1)
    n2 = sum(1 for s in signs if s == -1)
    m = n1 + n2
    if m < 10 or n1 == 0 or n2 == 0:
        return {}

    runs = 1 + sum(1 for i in range(1, m) if signs[i] != signs[i - 1])
    expected = 1.0 + (2.0 * n1 * n2) / m
    var = (2.0 * n1 * n2 * (2.0 * n1 * n2 - m)) / ((m * m) * (m - 1))
    z = (runs - expected) / math.sqrt(var) if var > 0 else 0.0
    p_val = _normal_two_sided_p(z)

    return {
        "n_draws": m,
        "threshold": mu_sum,
        "runs_obs": runs,
        "runs_expected": expected,
        "z": z,
        "p_value": p_val,
        "random_compatible": p_val >= 0.05,
    }


# ------------------------------------------------------------------
# PÉPITE 4 : Couverture des paires, Jaccard & Hamming
# ------------------------------------------------------------------
def portfolio_pair_and_jaccard(portfolio: list[dict], jeu: dict) -> dict:
    """Mesure l'orthogonalité mathématique d'un portefeuille."""
    b_max = int(jeu["b_max"])
    e_max = int(jeu["e_max"])
    nb_b = int(jeu["nb_b"])
    nb_e = int(jeu["nb_e"])
    m = len(portfolio)

    if m == 0:
        return {}

    grid_sets = [set(int(x) for x in g.get("balls", [])) for g in portfolio]
    star_sets = [set(int(x) for x in g.get("extras", [])) for g in portfolio]

    unique_pairs = set()
    for gs in grid_sets:
        for pair in combinations(sorted(gs), 2):
            unique_pairs.add(pair)

    total_possible_pairs = math.comb(b_max, 2)
    max_for_m_grids = min(total_possible_pairs, m * math.comb(nb_b, 2))
    pair_eff_pct = 100.0 * len(unique_pairs) / max_for_m_grids if max_for_m_grids else 0.0

    if m >= 2:
        jaccards = [
            len(a.intersection(b)) / len(a.union(b))
            for a, b in combinations(grid_sets, 2)
        ]
        hammings = [
            2 * (nb_b - len(a.intersection(b)))
            for a, b in combinations(grid_sets, 2)
        ]
        mean_jaccard = float(np.mean(jaccards))
        max_jaccard = float(np.max(jaccards))
        mean_hamming = float(np.mean(hammings))
    else:
        mean_jaccard = 0.0
        max_jaccard = 0.0
        mean_hamming = 0.0

    unique_stars = len(set().union(*star_sets)) if star_sets else 0
    unique_star_pairs = (
        len({tuple(sorted(s)) for s in star_sets if len(s) == nb_e})
        if nb_e == 2
        else unique_stars
    )
    total_star_combos = math.comb(e_max, nb_e)
    prob_all_stars_same_grid = 100.0 * unique_star_pairs / total_star_combos if total_star_combos else 0.0

    return {
        "n_grids": m,
        "unique_pairs": len(unique_pairs),
        "max_pairs_for_portfolio": max_for_m_grids,
        "total_game_pairs": total_possible_pairs,
        "pair_efficiency_pct": pair_eff_pct,
        "mean_jaccard": mean_jaccard,
        "max_jaccard": max_jaccard,
        "mean_hamming": mean_hamming,
        "unique_stars": unique_stars,
        "all_stars_covered": unique_stars == e_max,
        "prob_all_stars_same_grid_pct": prob_all_stars_same_grid,
    }


# ------------------------------------------------------------------
# PÉPITE 5 : Probabilité exacte / Monte-Carlo vectorisé d'au moins 1 lot
# ------------------------------------------------------------------
def estimate_portfolio_win_prob(
    portfolio: list[dict],
    jeu: dict,
    n_sim: int = 5000,
    seed: int = 42,
) -> dict:
    """
    Simulation Monte-Carlo vectorisée (ultra-rapide, ~5 ms) évaluant
    la probabilité qu'au moins 1 grille du portefeuille remporte un lot.
    """
    m = len(portfolio)
    if m == 0:
        return {}

    b_max = int(jeu["b_max"])
    e_max = int(jeu["e_max"])
    nb_b = int(jeu["nb_b"])
    nb_e = int(jeu["nb_e"])
    is_euromillions = e_max == 12 and nb_e == 2

    pf_b = np.zeros((m, b_max), dtype=np.int16)
    pf_e = np.zeros((m, e_max), dtype=np.int16)
    for i, g in enumerate(portfolio):
        for n in g.get("balls", []):
            pf_b[i, int(n) - 1] = 1
        for e in g.get("extras", []):
            pf_e[i, int(e) - 1] = 1

    rng = np.random.default_rng(int(seed))
    row_idx = np.arange(n_sim)[:, None]

    # Tirages uniformes sans remise vectorisés via argpartition
    scores_b = rng.random((n_sim, b_max))
    idx_b = np.argpartition(scores_b, -nb_b, axis=1)[:, -nb_b:]
    draws_b = np.zeros((n_sim, b_max), dtype=np.int16)
    draws_b[row_idx, idx_b] = 1

    scores_e = rng.random((n_sim, e_max))
    idx_e = np.argpartition(scores_e, -nb_e, axis=1)[:, -nb_e:]
    draws_e = np.zeros((n_sim, e_max), dtype=np.int16)
    draws_e[row_idx, idx_e] = 1

    b_hits = draws_b @ pf_b.T
    e_hits = draws_e @ pf_e.T

    if is_euromillions:
        is_win = (b_hits >= 2) | ((b_hits == 1) & (e_hits == 2))
        single_win_pct = 100.0 * (10_778_691 / EUROMILLIONS_TOTAL_COMBOS)
    else:
        is_win = (b_hits >= 2) | (e_hits >= 1)
        single_win_pct = 16.7

    wins_per_draw = is_win.sum(axis=1)
    return {
        "n_sim": n_sim,
        "prob_any_win_pct": float(100.0 * np.mean(wins_per_draw >= 1)),
        "prob_multi_win_pct": float(100.0 * np.mean(wins_per_draw >= 2)),
        "expected_wins_per_draw": float(np.mean(wins_per_draw)),
        "single_grid_win_pct": single_win_pct,
        "best_ball_hits_ge3_pct": float(100.0 * np.mean(np.max(b_hits, axis=1) >= 3)),
    }


# ------------------------------------------------------------------
# PÉPITE 6 : Espérance de valeur (EV) nette d'un ticket selon le Jackpot
# ------------------------------------------------------------------
def ticket_ev_simulation(
    jackpot_millions: float,
    tickets_millions: float,
    popularity_lambda: float,
    jid: str = "euromillions",
    ticket_price: float = 2.50,
) -> dict:
    """
    EV nette estimée par ticket :
        EV = EV_rangs_secondaires + (Jackpot * E[part] / combos) - prix_ticket
    Note : modèle pédagogique indicatif (avant fiscalité / partage rangs secondaires).
    """
    total_combos = (
        EUROMILLIONS_TOTAL_COMBOS if jid == "euromillions" else LOTO_TOTAL_COMBOS
    )
    sec_ev = SECONDARY_RANKS_EV_ESTIMATE.get(jid, 0.58)
    share_info = poisson_expected_share(
        jackpot_millions=jackpot_millions,
        tickets_millions=tickets_millions,
        popularity_lambda=popularity_lambda,
        total_combos=total_combos,
    )
    jackpot_ev = (share_info["expected_kept_millions"] * 1_000_000.0) / float(total_combos)
    gross_ev = sec_ev + jackpot_ev
    net_ev = gross_ev - float(ticket_price)

    return {
        **share_info,
        "secondary_ev": sec_ev,
        "jackpot_ev": jackpot_ev,
        "gross_ev": gross_ev,
        "net_ev": net_ev,
        "return_rate_pct": (100.0 * gross_ev / ticket_price) if ticket_price > 0 else 0.0,
    }
