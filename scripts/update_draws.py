import io
import os
import urllib.request
import zipfile
from pathlib import Path

import pandas as pd

OUT_PATH = Path("data/euromillions.csv")
COLUMN_ALIASES = {
    "date": ["date_de_tirage", "draw_date", "date_tirage", "date"],
    "b1": ["boule_1", "b1", "numero_1"],
    "b2": ["boule_2", "b2", "numero_2"],
    "b3": ["boule_3", "b3", "numero_3"],
    "b4": ["boule_4", "b4", "numero_4"],
    "b5": ["boule_5", "b5", "numero_5"],
    "e1": ["etoile_1", "e1", "star_1"],
    "e2": ["etoile_2", "e2", "star_2"],
}


def _find_col(cols: list[str], candidates: list[str]) -> str | None:
    lower_map = {c.strip().lower(): c for c in cols}
    for cand in candidates:
        if cand in lower_map:
            return lower_map[cand]
    return None


def _normalize_df(df: pd.DataFrame) -> pd.DataFrame:
    mapping = {}
    for target, aliases in COLUMN_ALIASES.items():
        found = _find_col(list(df.columns), aliases)
        if not found:
            raise ValueError(f"Colonne introuvable pour '{target}' dans {list(df.columns)}")
        mapping[found] = target

    out = df[list(mapping.keys())].rename(columns=mapping).copy()
    out["date"] = pd.to_datetime(out["date"], errors="coerce", dayfirst=True)
    for col in ["b1", "b2", "b3", "b4", "b5", "e1", "e2"]:
        out[col] = pd.to_numeric(out[col], errors="coerce")

    out = out.dropna().copy()
    for col in ["b1", "b2", "b3", "b4", "b5", "e1", "e2"]:
        out[col] = out[col].astype(int)
    out["date_tirage"] = out["date"].dt.strftime("%d/%m/%Y")
    return out[["date_tirage", "date", "b1", "b2", "b3", "b4", "b5", "e1", "e2"]]


def main():
    urls_raw = os.environ.get("EUROMILLIONS_ZIP_URLS", "").strip()
    if not urls_raw:
        print("EUROMILLIONS_ZIP_URLS non définie : aucune mise à jour distante.")
        return

    frames = []
    if OUT_PATH.exists() and OUT_PATH.stat().st_size > 20:
        existing = pd.read_csv(OUT_PATH, sep=None, engine="python", encoding="utf-8-sig")
        frames.append(_normalize_df(existing))

    for url in [u.strip() for u in urls_raw.split(",") if u.strip()]:
        print(f"Téléchargement : {url}")
        req = urllib.request.Request(
            url,
            headers={"User-Agent": "Mozilla/5.0 (compatible; smart-loto-updater/1.0)"},
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            blob = resp.read()
        with zipfile.ZipFile(io.BytesIO(blob)) as zf:
            csv_names = [n for n in zf.namelist() if n.lower().endswith(".csv")]
            for name in csv_names:
                with zf.open(name) as f:
                    raw = pd.read_csv(
                        f, sep=None, engine="python", encoding="latin-1", on_bad_lines="skip"
                    )
                    frames.append(_normalize_df(raw))

    merged = (
        pd.concat(frames, ignore_index=True)
        .drop_duplicates(subset=["date_tirage"], keep="last")
        .sort_values("date", ascending=False)
    )
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    merged[["date_tirage", "b1", "b2", "b3", "b4", "b5", "e1", "e2"]].to_csv(
        OUT_PATH, sep=";", index=False, encoding="utf-8"
    )
    print(f"OK — {len(merged)} tirages enregistrés dans {OUT_PATH}")


if __name__ == "__main__":
    main()
