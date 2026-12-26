from collections import Counter


def build_past_draws_set(df, nb_b: int = 5) -> set[tuple[int, ...]]:
    """Construit l'ensemble des combinaisons principales déjà sorties."""
    bcols = [f"b{i}" for i in range(1, nb_b + 1)]
    if df is None or df.empty or not all(c in df.columns for c in bcols):
        return set()

    return {
        tuple(sorted(int(x) for x in row))
        for row in df[bcols].to_numpy(dtype=int)
    }


def compute_anti_sharing_score(
    balls: list[int],
    extras: list[int] | None = None,
    b_max: int = 50,
    threshold: int = 31,
    past_draws_sets: set[tuple[int, ...]] | None = None,
) -> dict:
    """
    Évalue à quel point une grille évite les biais humains courants
    (dates <= 31, suites, motifs visuels, multiples populaires, recopie).
    Ne mesure PAS une probabilité de gain, mais la réduction du risque
    de partage en cas de gain.
    """
    g = sorted(int(x) for x in balls)
    n = len(g)
    if n == 0:
        return {
            "score": 0,
            "label": "Invalide",
            "has_human_bias": True,
            "pct_high": 0.0,
            "n_high": 0,
            "reasons": ["Grille vide"],
        }

    score = 100
    reasons: list[str] = []
    has_bias = False

    # 1. Zone dates d'anniversaire (<= 31)
    n_high = sum(1 for x in g if x > threshold)
    pct_high = round(100.0 * n_high / n, 1)
    low_penalties = {0: 45, 1: 30, 2: 16, 3: 6, 4: 0, 5: 0}
    pen_low = low_penalties.get(n_high, 0)
    if pen_low > 0:
        score -= pen_low
        n_low = n - n_high
        reasons.append(f"{n_low}/{n} numéros ≤ {threshold} (zone dates)")
        if n_high <= 1:
            has_bias = True

    # 2. Très petits numéros (<= 12 : mois de l'année)
    n_months = sum(1 for x in g if x <= 12)
    if n_months >= 3:
        score -= min(15, (n_months - 2) * 5)
        reasons.append(f"{n_months} numéros ≤ 12 (zone mois)")

    # 3. Suites consécutives (ex: 12-13 ou 12-13-14)
    diffs = [g[i] - g[i - 1] for i in range(1, n)]
    consec_pairs = sum(1 for d in diffs if d == 1)
    if consec_pairs >= 2:
        score -= 22
        has_bias = True
        reasons.append("Suite de numéros consécutifs")
    elif consec_pairs == 1:
        score -= 8
        reasons.append("Une paire consécutive")

    # 4. Progression arithmétique régulière (ex: 5-10-15-20 ou 4-8-12-16)
    if len(set(diffs)) == 1 and n >= 4:
        score -= 25
        has_bias = True
        reasons.append(f"Suite régulière (pas de +{diffs[0]})")
    elif max(Counter(diffs).values(), default=0) >= 3:
        score -= 12
        has_bias = True
        reasons.append("Écarts répétés (motif régulier)")

    # 5. Multiples populaires (5 et 7)
    mult7 = sum(1 for x in g if x % 7 == 0)
    mult5 = sum(1 for x in g if x % 5 == 0)
    if mult7 >= 3:
        score -= 12
        has_bias = True
        reasons.append(f"{mult7} multiples de 7")
    if mult5 >= 4:
        score -= 12
        has_bias = True
        reasons.append(f"{mult5} multiples de 5")

    # 6. Alignement visuel sur le ticket (10 colonnes)
    rows = [(x - 1) // 10 for x in g]
    cols = [(x - 1) % 10 for x in g]
    max_row = max(Counter(rows).values(), default=0)
    max_col = max(Counter(cols).values(), default=0)
    if max_row >= 4 or max_col >= 4:
        score -= 15
        has_bias = True
        reasons.append("Alignement visuel fort sur le ticket")
    elif max_row == 3 or max_col == 3:
        score -= 6
        reasons.append("3 numéros sur la même ligne/colonne")

    # 7. Étoiles (biais léger si paires très populaires)
    if extras:
        es = sorted(int(x) for x in extras)
        if len(es) == 2:
            if es[1] - es[0] == 1 and es[1] <= 7:
                score -= 5
                reasons.append("Étoiles consécutives populaires")
            elif set(es) == {3, 7}:
                score -= 6
                reasons.append("Paire d'étoiles porte-bonheur très jouée")

    # 8. Recopie exacte d'un tirage passé
    if past_draws_sets and tuple(g) in past_draws_sets:
        score -= 25
        has_bias = True
        reasons.append("Combinaison déjà sortie (souvent recopiée)")

    score = int(max(0, min(100, round(score))))

    if score >= 80:
        label = "Excellent"
    elif score >= 65:
        label = "Bon"
    elif score >= 45:
        label = "Moyen"
    else:
        label = "À éviter"

    if not reasons:
        reasons.append("Aucun biais humain majeur détecté")

    return {
        "score": score,
        "label": label,
        "has_human_bias": has_bias,
        "pct_high": pct_high,
        "n_high": n_high,
        "reasons": reasons,
    }
