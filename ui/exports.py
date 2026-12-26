from datetime import datetime

import pandas as pd
from fpdf import FPDF


def _latin1_safe(text: str) -> str:
    """Évite les erreurs d'encodage avec la police standard Helvetica de FPDF."""
    replacements = {
        "≤": "<=",
        "≥": ">=",
        "—": "-",
        "–": "-",
        "’": "'",
        "€": "EUR",
        "★": "*",
        "✅": "OK",
        "⚠️": "!",
    }
    out = str(text)
    for src, dst in replacements.items():
        out = out.replace(src, dst)
    return out.encode("latin-1", "ignore").decode("latin-1")


def portfolio_to_dataframe(portfolio: list[dict]) -> pd.DataFrame:
    rows = []
    for idx, item in enumerate(portfolio, start=1):
        balls = [int(n) for n in item.get("balls", [])]
        extras = [int(n) for n in item.get("extras", [])]
        evens = sum(1 for n in balls if n % 2 == 0)
        high = sum(1 for n in balls if n > 31)
        anti = item.get("anti_sharing", {})
        has_bias = bool(anti.get("has_human_bias", False))

        rows.append(
            {
                "Rang": item.get("rank", idx),
                "Numéros": " - ".join(f"{n:02d}" for n in balls),
                "Étoiles": " - ".join(f"{e:02d}" for e in extras),
                "Anti-partage": int(anti.get("score", item.get("anti_sharing_score", 0))),
                "Niveau": anti.get("label", "-"),
                "Biais": "⚠️ Détecté" if has_bias else "✅ Aucun",
                "Alignement": int(round(float(item.get("score", 0.0)))),
                "Somme": sum(balls),
                "Pair/Impair": f"{evens}/{len(balls) - evens}",
                "N° > 31": f"{high}/{len(balls)}",
            }
        )
    return pd.DataFrame(rows)


def portfolio_to_text(portfolio: list[dict], game_name: str = "Euromillions") -> str:
    lines = [
        f"Smart-Loto — Portefeuille {game_name} ({len(portfolio)} grilles)",
        f"Généré le {datetime.now().strftime('%d/%m/%Y à %H:%M')}",
        "",
    ]
    for idx, item in enumerate(portfolio, start=1):
        balls = " - ".join(f"{int(n):02d}" for n in item.get("balls", []))
        extras = " - ".join(f"{int(e):02d}" for e in item.get("extras", []))
        rank = item.get("rank", idx)
        anti_s = item.get("anti_sharing_score", "-")
        lines.append(
            f"Grille {rank:02d} : {balls}  |  ★ {extras}  (Anti-partage: {anti_s}/100)"
        )
    lines.append("")
    lines.append("Rappel : aucune grille ne garantit de gain. Jouez de façon responsable.")
    return "\n".join(lines)


def portfolio_to_pdf_bytes(
    portfolio: list[dict],
    game_name: str = "Euromillions",
    ticket_price: float = 2.50,
) -> bytes:
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.add_page()

    # En-tête sombre / or
    pdf.set_fill_color(15, 23, 42)
    pdf.rect(0, 0, 210, 28, style="F")
    pdf.set_text_color(251, 191, 36)
    pdf.set_font("Helvetica", "B", 18)
    pdf.set_xy(12, 8)
    pdf.cell(
        0,
        8,
        _latin1_safe(f"SMART-LOTO — Portefeuille {game_name}"),
        new_x="LMARGIN",
        new_y="NEXT",
    )

    pdf.set_text_color(226, 232, 240)
    pdf.set_font("Helvetica", "", 10)
    pdf.set_x(12)
    total_cost = len(portfolio) * ticket_price
    pdf.cell(
        0,
        6,
        _latin1_safe(
            f"Généré le {datetime.now().strftime('%d/%m/%Y %H:%M')}  |  "
            f"{len(portfolio)} grilles  |  Coût estimé : {total_cost:.2f} EUR"
        ),
    )

    y = 36
    row_h = 18

    for idx, item in enumerate(portfolio, start=1):
        if y > 265:
            pdf.add_page()
            y = 18

        balls = [int(n) for n in item.get("balls", [])]
        extras = [int(e) for e in item.get("extras", [])]
        rank = item.get("rank", idx)
        score = int(round(float(item.get("score", 0.0))))
        anti_s = int(item.get("anti_sharing_score", 0))

        pdf.set_fill_color(241, 245, 249)
        pdf.set_draw_color(203, 213, 225)
        pdf.rect(10, y, 190, row_h, style="DF")

        # Case à cocher "Jouée"
        pdf.set_fill_color(255, 255, 255)
        pdf.rect(14, y + 6, 5.5, 5.5, style="DF")

        pdf.set_text_color(15, 23, 42)
        pdf.set_font("Helvetica", "B", 10)
        pdf.set_xy(22, y + 5.5)
        pdf.cell(18, 7, f"G{rank:02d}")

        cx = 42
        for n in balls:
            pdf.set_fill_color(30, 64, 175)
            pdf.ellipse(cx, y + 3.5, 11, 11, style="F")
            pdf.set_text_color(255, 255, 255)
            pdf.set_font("Helvetica", "B", 9)
            pdf.set_xy(cx, y + 5.5)
            pdf.cell(11, 7, f"{n:02d}", align="C")
            cx += 13.5

        pdf.set_draw_color(148, 163, 184)
        pdf.line(cx + 1, y + 4, cx + 1, y + 14)
        cx += 5

        for e in extras:
            pdf.set_fill_color(217, 119, 6)
            pdf.ellipse(cx, y + 3.5, 11, 11, style="F")
            pdf.set_text_color(255, 255, 255)
            pdf.set_font("Helvetica", "B", 9)
            pdf.set_xy(cx, y + 5.5)
            pdf.cell(11, 7, f"{e:02d}", align="C")
            cx += 13.5

        pdf.set_text_color(51, 65, 85)
        pdf.set_font("Helvetica", "", 8.5)
        pdf.set_xy(145, y + 5.5)
        pdf.cell(
            52,
            7,
            _latin1_safe(f"Anti-p. {anti_s}/100 | Align. {score}/100"),
            align="R",
        )

        y += row_h + 4

    pdf.set_y(-18)
    pdf.set_text_color(100, 116, 139)
    pdf.set_font("Helvetica", "I", 8)
    pdf.cell(
        0,
        6,
        _latin1_safe(
            "Smart-Loto optimise la structure et l'anti-partage ; il ne prédit pas le hasard "
            "et ne garantit aucun gain. Jouer comporte des risques."
        ),
        align="C",
    )

    return bytes(pdf.output())
