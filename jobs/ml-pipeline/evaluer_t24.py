"""T24 : compare Wazuh seul et Wazuh + ML sur le test.
Lit les fichiers du dossier courant. Ne touche ni au modèle ni aux seuils."""
import json
import pandas as pd
from sklearn.metrics import average_precision_score

lire = lambda f: pd.read_csv(f, dtype={"scenario_id": str})
pred = pd.read_json("predictions.jsonl", lines=True, dtype=False)
lab = lire("labels_test.csv")
sc = lire("scores.csv")
seuils = json.load(open("thresholds.json"))
alertes = pd.read_json("alerts.jsonl", lines=True, dtype=False)

df = pred.merge(lab, on="window_id", validate="1:1").merge(
    sc[["window_id", "score"]], on="window_id", validate="1:1", suffixes=("", "_csv"))
assert len(df) == len(pred) == len(lab) == len(sc), "fenêtres manquantes"

df["wazuh"] = df.baseline_hit.astype(str).str.lower().eq("true")
df["ml"] = df.decision.eq("alert")

print("=== Contrôles de cohérence (nombre d'écarts, 0 attendu) ===")
zone = df.score.map(lambda s: "suspicious" if s > seuils["high"] else "benign" if s < seuils["low"] else "uncertain")
decision = (zone.eq("suspicious") | (zone.eq("uncertain") & df.wazuh))
print("scores.csv != predictions :", int(((df.score - df.score_csv).abs() > 1e-9).sum()))
print("zone != seuils            :", int((zone != df.zone).sum()))
print("décision != règle prévue  :", int((decision != df.ml).sum()))
print("baseline_hit != alerts    :", int((df.window_id.isin(alertes.window_id) != df.wazuh).sum()))

def mesurer(d, col):
    y = d.label.eq(1); a = d[col]
    vp, fn, fp = int((y & a).sum()), int((y & ~a).sum()), int((~y & a).sum())
    p = vp / (vp + fp) if vp + fp else float("nan")
    r = vp / (vp + fn) if vp + fn else float("nan")
    f1 = 2 * vp / (2 * vp + fp + fn) if vp + fp + fn else float("nan")
    return {"trouvées": vp, "manquées": fn, "fausses alertes": fp,
            "précision": round(p, 3), "rappel": round(r, 3), "F1": round(f1, 3)}

ensembles = {"Tout le test": df,
             "Sans A4": df[df.scenario_id != "A4"]}
for nom, d in ensembles.items():
    t = pd.DataFrame({"Wazuh seul": mesurer(d, "wazuh"), "Wazuh + ML": mesurer(d, "ml")}, dtype=object)
    print(f"\n=== {nom} : {len(d)} fenêtres, {int(d.label.sum())} attaques ===")
    print(t.to_string())
    print("PR-AUC du score ML :", round(average_precision_score(d.label, d.score), 3))
    t.to_csv(f"resultats_{'sans_A4' if nom == 'Sans A4' else 'global'}.csv")

a4 = df[df.scenario_id == "A4"]
print(f"\n=== A4 seul : {len(a4)} fenêtres ===")
print("Wazuh seul :", int(a4.wazuh.sum()), "trouvées | Wazuh + ML :", int(a4.ml.sum()), "trouvées")

print("\n=== Alertes par scénario (L = fausses alertes, A = attaques trouvées) ===")
print(df.groupby("scenario_id")[["wazuh", "ml"]].sum().join(df.scenario_id.value_counts().rename("total")).to_string())

ben, att = df[df.label == 0], df[(df.label == 1) & (df.scenario_id != "A4")]
print("\n=== Calibration (visé : 5 %) ===")
print(f"bénignes classées suspectes : {(ben.zone == 'suspicious').mean():.1%}")
print(f"attaques classées bénignes (sans A4) : {(att.zone == 'benign').mean():.1%}")
print("cas « à revoir » :", int(df.zone.eq("uncertain").sum()))

diff = df[df.wazuh != df.ml][["window_id", "label", "scenario_id", "score", "zone", "wazuh", "ml"]]
diff.to_csv("cas_differents.csv", index=False)
print("\nDécisions différentes :", len(diff), "(voir cas_differents.csv)")
