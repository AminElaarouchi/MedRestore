"""Build the MedRestore manuscript for the 256 x 256 campaign (validation and test).

Run with the project environment, from the project root, after
tools.prepare_report_v2_evidence and
tools.prepare_report_v2_test_evidence:
  .venv/Scripts/python.exe -X utf8 -m tools.build_scientific_report_v2

No training, no inference and no test evaluation happen here; test figures come
from the saved sigma 75 archives. The 64 x 64
manuscript built by tools/build_scientific_report.py is left unchanged.
"""

from __future__ import annotations

import json
import math

from reportlab.graphics.shapes import Drawing, Line, PolyLine, Circle, String
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.platypus import CondPageBreak, KeepTogether, SimpleDocTemplate, Spacer

from tools.build_scientific_report import (
    AUTHORS, INK, NAVY, RULE, ROOT, caption, figure, fmt, h, p, setup_fonts, sha256, styles, table,
)

EVIDENCE = ROOT / "docs" / "evidence" / "v2-report"
OUT = ROOT / "output" / "pdf" / "MedRestore_Smart_Article_Scientifique_v2.pdf"
SIGMAS = (10, 15, 25, 35, 50)
SEEDS = ("17", "29", "43")
METHODS = ("noisy", "gaussian", "autoencoder", "dncnn", "unet")
MODELS = ("autoencoder", "dncnn", "unet")
LABELS = {"noisy": "Entrée bruitée", "gaussian": "Gaussien", "autoencoder": "Autoencodeur",
          "dncnn": "DnCNN-lite", "unet": "U-Net-lite"}
SERIES = {key: colors.HexColor(value) for key, value in (
    ("noisy", "#1f77b4"), ("gaussian", "#ff7f0e"), ("autoencoder", "#2ca02c"),
    ("dncnn", "#d62728"), ("unet", "#9467bd"), ("17", "#1f77b4"), ("29", "#ff7f0e"), ("43", "#2ca02c"))}
GRID = colors.HexColor("#d8e0e5")


def thousands(value: int) -> str:
    return f"{value:,}".replace(",", " ")


def text(drawing, x, y, value, *, size=6.2, anchor="start", bold=False, color=INK):
    drawing.add(String(x, y, value, fontName="Georgia-Bold" if bold else "Georgia", fontSize=size,
                       textAnchor=anchor, fillColor=color))


def panel(drawing, box, series, x_ticks, y_ticks, *, log=False, markers=False):
    """Draw one chart panel. series = [(colour, [(x, y), ...]), ...]."""
    x0, y0, width, height = box
    scale = math.log10 if log else (lambda v: v)
    xs = [x for _, points in series for x, _ in points]
    ys = [scale(y) for _, points in series for _, y in points]
    x_low, x_high = min(xs), max(xs)
    y_low, y_high = min(ys), max(ys)
    pad = (y_high - y_low) * 0.05
    y_low, y_high = y_low - pad, y_high + pad

    def px(x):
        return x0 + (x - x_low) / (x_high - x_low) * width

    def py(y):
        return y0 + (scale(y) - y_low) / (y_high - y_low) * height

    for value, label in y_ticks:
        if y_low <= scale(value) <= y_high:
            drawing.add(Line(x0, py(value), x0 + width, py(value), strokeColor=GRID, strokeWidth=0.4))
            text(drawing, x0 - 3, py(value) - 2, label, size=5.6, anchor="end")
    for value in x_ticks:
        if x_low <= value <= x_high:
            drawing.add(Line(px(value), y0, px(value), y0 - 2.5, strokeColor=INK, strokeWidth=0.4))
            text(drawing, px(value), y0 - 9, str(value), size=5.6, anchor="middle")
    for start, end in (((x0, y0), (x0 + width, y0)), ((x0, y0), (x0, y0 + height))):
        drawing.add(Line(*start, *end, strokeColor=INK, strokeWidth=0.5))
    for colour, points in series:
        flat = [coordinate for x, y in points for coordinate in (px(x), py(y))]
        drawing.add(PolyLine(flat, strokeColor=colour, strokeWidth=0.6 if not markers else 0.9))
        if markers:
            for x, y in points:
                drawing.add(Circle(px(x), py(y), 1.5, fillColor=colour, strokeColor=colour))


def legend(drawing, x, y, keys, names, step):
    for index, (key, name) in enumerate(zip(keys, names)):
        left = x + index * step
        drawing.add(Line(left, y + 2, left + 11, y + 2, strokeColor=SERIES[key], strokeWidth=1.6))
        text(drawing, left + 14, y, name)


def scientific_ticks(decades, mantissas=(1, 2, 5)):
    return [(m * 10.0 ** d, f"{m}e{d}") for d in decades for m in mantissas]


def learning_curves(runs, width):
    drawing = Drawing(width, 262)
    panel_width = width / 3 - 36
    for row, (key, title, y0) in enumerate((("trainLoss", "perte d'apprentissage", 144),
                                            ("validationMse", "MSE de validation", 34))):
        for column, model in enumerate(MODELS):
            x0 = column * width / 3 + 30
            series = [(SERIES[str(run["seed"])], list(zip(range(1, 201), run[key])))
                      for run in runs if run["model"] == model]
            panel(drawing, (x0, y0, panel_width, 86), series, (1, 50, 100, 150, 200),
                  scientific_ticks(range(-5, -1)), log=True)
            text(drawing, x0 + panel_width / 2, y0 + 92, f"{LABELS[model]} : {title}",
                 size=6.4, anchor="middle", bold=True)
            if row == 1:
                text(drawing, x0 + panel_width / 2, y0 - 19, "époque", size=5.8, anchor="middle")
    legend(drawing, width / 2 - 75, 2, SEEDS, [f"seed {s}" for s in SEEDS], 55)
    return drawing


def by_noise(rows, width):
    drawing = Drawing(width, 178)
    specs = (("mse", "MSE (échelle log)", True, scientific_ticks(range(-5, -1), (1, 3))),
             ("psnrDb", "PSNR (dB)", False, [(v, str(v)) for v in range(15, 45, 5)]),
             ("ssim", "SSIM", False, [(v / 10, fmt(v / 10, 1)) for v in range(0, 11, 2)]))
    panel_width = width / 3 - 36
    for column, (metric, title, log, ticks) in enumerate(specs):
        x0 = column * width / 3 + 30
        series = [(SERIES[model], [(s, rows[200, model, s][metric]["mean"]) for s in SIGMAS]) for model in METHODS]
        panel(drawing, (x0, 40, panel_width, 118), series, SIGMAS, ticks, log=log, markers=True)
        text(drawing, x0 + panel_width / 2, 166, title, size=6.4, anchor="middle", bold=True)
        text(drawing, x0 + panel_width / 2, 21, "sigma du bruit (uint8)", size=5.8, anchor="middle")
    legend(drawing, 40, 4, METHODS, [LABELS[m] for m in METHODS], 90)
    return drawing


def footer(canvas, doc):
    canvas.saveState()
    w, height = A4
    canvas.setStrokeColor(RULE)
    if doc.page > 1:
        canvas.setLineWidth(0.35)
        canvas.line(47, height - 38, w - 47, height - 38)
        canvas.setFont("Georgia-Italic", 7.2)
        canvas.setFillColor(NAVY)
        canvas.drawString(47, height - 31, "MedRestore Smart / Manuscrit expérimental")
    canvas.setFont("Georgia", 7)
    canvas.setFillColor(INK)
    canvas.drawString(47, 30, "Projet pédagogique - test final à sigma = 75, exploratoire - aucune validation clinique")
    canvas.drawRightString(w - 47, 30, str(doc.page))
    canvas.restoreState()


def build():
    data = json.loads((EVIDENCE / "results.json").read_text(encoding="utf-8"))
    timing = json.loads((EVIDENCE / "latency.json").read_text(encoding="utf-8"))
    test = json.loads((EVIDENCE / "test.json").read_text(encoding="utf-8"))
    if test["freezeSha256"] != data["freezeSha256"] or not test["exploratory"]:
        raise RuntimeError("Test evidence does not match the validation freeze")
    for name, expected in test["figuresSha256"].items():
        if sha256(EVIDENCE / name) != expected:
            raise RuntimeError(f"Figure changed since it was recorded: {name}")
    scores = {x["model"]: x for x in test["results"]}
    test_paired = {x["difference"]: x for x in test["paired"]}

    def score(key, metric):
        return scores[key]["meanAcrossSeeds"][metric]

    ranking = sorted((f"{m}-200" for m in MODELS), key=lambda k: score(k, "psnrDb"), reverse=True)
    if ranking != ["unet-200", "autoencoder-200", "dncnn-200"]:
        raise RuntimeError("The text assumes the validation ranking holds on the test")
    test_gain = max(abs(score(f"{m}-200", "psnrDb") - score(f"{m}-150", "psnrDb")) for m in MODELS)
    rows = {(x["stage"], x["model"], x["sigma"]): x for x in data["summary"]}
    runs = data["runs"]
    seed = data["medianSeed"]
    paired = {(x["difference"], x["sigma"]): x for x in data["paired"]}

    def mean(model, metric, sigma="all", stage=200):
        return rows[stage, model, sigma][metric]["mean"]

    def timed(model, device, series="forward", statistic="medianMs"):
        entry = next(x for x in timing["models"] if x["model"] == model and x["device"] == device
                     and (model == "gaussian" or x["seed"] == seed))
        return fmt(entry[series][statistic], 3)

    best = all(min(METHODS, key=lambda m: mean(m, "mse", s)) == "unet"
               and max(METHODS, key=lambda m: mean(m, "psnrDb", s)) == "unet"
               and max(METHODS, key=lambda m: mean(m, "ssim", s)) == "unet" for s in SIGMAS)
    if not best:
        raise RuntimeError("The text assumes U-Net leads on the three metrics at every noise level")
    gains = {m: 100 * (1 - mean(m, "mse") / mean(m, "mse", stage=150)) for m in MODELS}
    if not all(0 <= value < 1 for value in gains.values()):
        raise RuntimeError("The text assumes a gain below 1 % from 150 to 200 epochs")
    hours = sum(x["seconds"] for x in runs) / 3600
    extra_hours = sum(x["secondsLast50"] for x in runs) / 3600
    validation_rows = 2 * 3 * data["validationSources"] * len(SIGMAS) * len(METHODS)
    samples = 200 * len(timing["models"])

    setup_fonts()
    st = styles()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(str(OUT), pagesize=A4, leftMargin=47, rightMargin=47, topMargin=48, bottomMargin=49,
                            title="MedRestore Smart : débruitage MedMNIST", author=AUTHORS,
                            subject="Article expérimental - campagne 256 x 256, validation et test")
    W = A4[0] - 94
    story = []

    def body(value):
        p(value, st["body"], story)

    story.append(Spacer(1, 15))
    p("MedRestore Smart : comparaison de réseaux légers pour le débruitage de radiographies MedMNIST", st["title"], story)
    p("Réalisé par<br/>Amin EL Aarouchi · Youness Benbakka · Yassir Moulzim El Alaoui", st["authors"], story)
    p("Manuscrit expérimental du 5 décembre 2026, mis à jour le 30 décembre 2026 (campagne 256 × 256)<br/>"
      "Document de projet non publié et non évalué par les pairs", st["subtitle"], story)
    h("Résumé", 1, st, story)
    body("Ce travail étudie le débruitage supervisé de PneumoniaMNIST en niveaux de gris, à partir des images "
         "224 × 224 agrandies à 256 × 256. Quatre méthodes sont comparées : filtre gaussien, autoencodeur sans "
         "connexions de saut, DnCNN-lite et U-Net-lite; l'entrée bruitée sert de référence supplémentaire. Après "
         "exclusion de huit doublons exacts de validation, les effectifs sont de 4 708 images d'apprentissage et "
         "516 de validation. Trois seeds (17, 29, 43) entraînent chaque réseau pendant 200 époques sur GPU avec "
         "des bruits gaussiens σ = 10, 15, 25, 35 et 50 niveaux uint8; le modèle est gelé sur validation. "
         f"Sur la validation, U-Net obtient {fmt(mean('unet', 'psnrDb'), 2)} dB de PSNR moyen et un SSIM de "
         f"{fmt(mean('unet', 'ssim'), 3)}, devant l'autoencodeur ({fmt(mean('autoencoder', 'psnrDb'), 2)} dB), "
         f"DnCNN ({fmt(mean('dncnn', 'psnrDb'), 2)} dB) et le filtre gaussien "
         f"({fmt(mean('gaussian', 'psnrDb'), 2)} dB), contre {fmt(mean('noisy', 'psnrDb'), 2)} dB pour l'entrée "
         "bruitée. U-Net est en tête aux cinq niveaux de bruit. Passer de 150 à 200 époques réduit la MSE de "
         "moins de 1 %. Après le gel, le test a été évalué sur 624 images au bruit σ = 75, jamais vu : U-Net obtient "
         f"{fmt(score('unet-200', 'psnrDb'), 2)} dB et un SSIM de {fmt(score('unet-200', 'ssim'), 3)}, devant "
         f"l'autoencodeur ({fmt(score('autoencoder-200', 'psnrDb'), 2)} dB), DnCNN "
         f"({fmt(score('dncnn-200', 'psnrDb'), 2)} dB) et le filtre gaussien ({fmt(score('gaussian', 'psnrDb'), 2)} dB). "
         "L'autoencodeur est le réseau le plus rapide sur le poste mesuré. La partition de test ayant déjà été "
         "consultée dans une campagne antérieure, cette évaluation est exploratoire et n'établit aucun bénéfice clinique.")
    p("<b>Mots-clés :</b> débruitage d'images médicales; MedMNIST; DnCNN; U-Net; PSNR; SSIM; reproductibilité.",
      st["small"], story)
    h("1. Introduction", 1, st, story)
    body("La restauration d'image cherche ici à estimer une image de référence à partir d'une version corrompue "
         "par un bruit gaussien ajouté numériquement. Les radiographies PneumoniaMNIST proviennent d'un benchmark "
         "de classification [1]; leurs pixels sont utilisés comme cibles pédagogiques, sans prétendre représenter "
         "une acquisition physiquement exempte de bruit. L'objectif est de comparer la qualité, la variabilité "
         "et le coût de calcul de deux réseaux imposés par le projet, avec des références simples et un protocole "
         "traçable. Cette version rapporte une seconde campagne, à 256 × 256, distincte de la campagne 64 × 64 "
         "antérieure; les scores des deux résolutions ne se comparent pas. Aucune donnée de segmentation ou "
         "métrique Dice/IoU n'entre dans cette étude.")
    h("2. Travaux connexes", 1, st, story)
    body("MedMNIST v2 standardise des jeux d'images biomédicales légers pour la classification [1]. La variante "
         "MedMNIST+ fournit PneumoniaMNIST jusqu'à 224 × 224, après recadrage et redimensionnement des "
         "radiographies sources [2]. DnCNN exploite l'apprentissage d'un résidu de bruit [3]. U-Net introduit "
         "des connexions entre encodeur et décodeur [4]; le modèle du présent travail est une adaptation "
         "compacte, entraînée depuis zéro pour la restauration, et ne reproduit pas l'étude de segmentation "
         "originale. La similarité structurelle SSIM complète la mesure d'erreur de pixel [5].")

    h("3. Matériels et méthodes", 1, st, story)
    h("3.1. Données, audit et séparation", 2, st, story)
    body("L'archive officielle <i>pneumoniamnist_224.npz</i> a été téléchargée et vérifiée par MD5 et SHA-256 "
         "avant usage. Chaque image est agrandie une seule fois de 224 × 224 à 256 × 256 par interpolation "
         "bilinéaire (Pillow), ce qui n'ajoute aucun détail natif. Les partitions officielles sont conservées; "
         "huit indices de validation dont les pixels redimensionnés étaient exactement dupliqués dans "
         "l'apprentissage ont été exclus. Les étiquettes de pneumonie ne sont jamais des cibles du modèle. Les "
         "identifiants patients n'ayant pas été contrôlés, l'audit ne démontre pas leur indépendance.")
    story.append(KeepTogether([table([
        ["Partition", "Archive officielle", "Conservées", "Usage dans ce document"],
        ["Apprentissage", "4 708", "4 708", "entraînement"],
        ["Validation", "524", "516", "sélection et scores"],
        ["Test", "624", "624", "évaluation finale à σ = 75"],
    ], [W*.25, W*.23, W*.20, W*.32], st)]))
    caption(f"Tableau 1. Effectifs. L'audit a recensé {data['dataset']['exactDuplicateGroups']} groupes de doublons "
            f"exacts, dont {data['dataset']['crossSplitDuplicateGroups']} traversaient plusieurs partitions.", st, story)
    h("3.2. Bruit, pixels et métriques", 2, st, story)
    body("Chaque cible propre est une image uint8 de 256 × 256. Le bruit suit ε ~ N(0, (σ/255)²), puis "
         "y = clip(x + ε, 0, 1); l'entrée est arrondie en uint8 avant l'inférence. Pendant l'apprentissage, "
         "chaque source voit chacun des niveaux σ = 10, 15, 25, 35 et 50 une fois par cycle de cinq époques; la "
         "validation contient les cinq versions fixes de chaque source. Le niveau σ = 75, absent des deux, est "
         "réservé au test. Les seeds et les indices source déterminent les bruits par SHA-256, ce qui rend les "
         "entrées communes aux quatre méthodes dans chaque run.")
    body("Les sorties sont bornées à [0,1], quantifiées en PNG L 8 bits avant mesure. La MSE est la moyenne des "
         "65 536 erreurs quadratiques sur des pixels normalisés. Le PSNR vaut 10 log10(1/MSE). Le SSIM scalaire "
         "de scikit-image utilise data_range = 1, fenêtre 7, covariance population et poids gaussiens désactivés. "
         "Les moyennes de PSNR sont calculées par image avant agrégation; elles ne sont pas le PSNR de la MSE moyenne.")
    h("3.3. Modèles et comparateurs", 2, st, story)
    story.append(KeepTogether([table([
        ["Méthode", "Principe", "Paramètres entraînables"],
        ["Gaussien", f"Filtre isotrope, σ spatial = {fmt(data['gaussianSigma'], 1)} pixel", "0"],
        ["Autoencodeur", "Encodeur-décodeur sans connexions de saut", "106 465"],
        ["DnCNN-lite", "9 convolutions; prédiction du résidu", "65 569"],
        ["U-Net-lite", "Encodeur-décodeur avec connexions de saut", "487 009"],
    ], [W*.25, W*.54, W*.21], st)]))
    caption("Tableau 2. Architectures réellement exécutées. Les réseaux sont des versions légères entraînées de zéro; aucun poids pré-entraîné n'a été utilisé.", st, story)
    body("Le filtre gaussien a été choisi parmi 0,5, 1,0 et 1,5 pixel sur la validation de la seed 17 à 150 époques. "
         "La valeur retenue, 1,5, est la plus grande testée : une valeur supérieure pourrait faire mieux. Les trois "
         "réseaux reçoivent les mêmes paires d'images au sein d'un run et le même budget d'époques.")

    h("4. Campagne d'apprentissage et sélection", 1, st, story)
    body("Les réseaux sont entraînés avec Adam (taux initial 10<super>-3</super>, repris du pilote 64 × 64 sans "
         "nouvelle comparaison), batch 24 et scheduler ReduceLROnPlateau (facteur 0,5, patience 5, minimum "
         "10<super>-6</super>), sans arrêt anticipé. Les neuf runs (3 modèles × 3 seeds) ont atteint 200 époques, "
         f"avec un jalon enregistré à 150, soit 1 800 époques et {fmt(hours, 1)} heures cumulées d'entraînement et "
         "validation. Les 150 premières époques de l'autoencodeur seed 17 et les 10 premières de DnCNN seed 17 ont "
         "été exécutées sur NVIDIA RTX 2060 (PyTorch 2.6.0), tout le reste sur Tesla T4 via Kaggle "
         "(PyTorch 2.11.0).")
    table_rows = [["Méthode", "MSE", "PSNR (dB)", "SSIM"]]
    for model in METHODS:
        table_rows.append([LABELS[model], fmt(mean(model, "mse"), 6), fmt(mean(model, "psnrDb"), 4), fmt(mean(model, "ssim"), 5)])
    story.append(KeepTogether([table(table_rows, [W*.30, W*.22, W*.25, W*.23], st, highlight_last=True)]))
    caption("Tableau 3. Validation à 200 époques sur 516 sources × cinq bruits × trois runs. Chaque valeur est la moyenne "
            "des trois moyennes de run, mesurée sur les images quantifiées en 8 bits; U-Net est le meilleur sur les trois métriques.", st, story)

    h("4.1. Checkpoints retenus par run", 2, st, story)
    table_rows = [["Architecture", "Seed", "Époques exécutées", "Meilleure époque", "MSE validation avant PNG"]]
    for run in sorted(runs, key=lambda x: (x["seed"], MODELS.index(x["model"]))):
        table_rows.append([LABELS[run["model"]], str(run["seed"]), str(run["completedEpochs"]), str(run["bestEpoch"]),
                           fmt(run["bestValidationMse"], 9)])
    story.append(KeepTogether([table(table_rows, [W*.25, W*.10, W*.20, W*.19, W*.26], st, compact=True)]))
    caption("Tableau 4. Les neuf runs à 200 époques. La MSE de sélection est calculée avant quantification; elle est distincte de la MSE du Tableau 3.", st, story)
    story.append(KeepTogether([learning_curves(runs, W)]))
    caption("Figure 1. Courbes enregistrées pendant les neuf entraînements (échelle logarithmique). La perte de DnCNN porte sur le résidu de bruit.", st, story)

    h("4.2. Étapes 150 et 200 et règle de choix", 2, st, story)
    table_rows = [["Modèle", "MSE à 150", "MSE à 200", "Baisse de MSE", "Heures des 50 dernières époques"]]
    for model in MODELS:
        added = sum(x["secondsLast50"] for x in runs if x["model"] == model) / 3600
        table_rows.append([LABELS[model], fmt(mean(model, "mse", stage=150), 7), fmt(mean(model, "mse"), 7),
                           fmt(gains[model], 2) + " %", fmt(added, 1)])
    story.append(KeepTogether([table(table_rows, [W*.22, W*.18, W*.18, W*.17, W*.25], st)]))
    caption("Tableau 5. MSE de validation sur les images quantifiées, moyenne des trois seeds. Les heures sont cumulées sur les trois seeds.", st, story)
    body(f"Les 50 dernières époques représentent {fmt(extra_hours, 1)} des {fmt(hours, 1)} heures pour un gain "
         "inférieur à 1 %. La règle déclarée retient le couple modèle/étape ayant la plus faible moyenne, sur trois "
         f"seeds, des MSE de validation quantifiées : U-Net à 200 époques ({fmt(mean('unet', 'mse'), 8)}), devant "
         f"U-Net à 150 ({fmt(mean('unet', 'mse', stage=150), 8)}). La seed médiane du U-Net, {seed}, sert aux "
         "exemples et aux latences. Le gel a été enregistré avant toute évaluation du test.")

    h("4.3. Validation par niveau de bruit", 2, st, story)
    body("Chaque niveau contient 516 sources × trois réalisations, qui ne représentent pas trois patients "
         "indépendants. Le classement U-Net, autoencodeur, DnCNN, gaussien est le même en PSNR moyen aux cinq niveaux.")
    table_rows = [["Bruit", "Méthode", "MSE", "PSNR (dB)", "SSIM"]]
    for sigma in SIGMAS:
        for model in METHODS:
            table_rows.append([str(sigma), LABELS[model], fmt(mean(model, "mse", sigma), 6),
                               fmt(mean(model, "psnrDb", sigma), 3), fmt(mean(model, "ssim", sigma), 4)])
    story.append(table(table_rows, [W*.17, W*.27, W*.19, W*.20, W*.17], st, compact=True))
    caption("Tableau 6. Scores de validation à 200 époques, par niveau de bruit. U-Net est le meilleur de chaque bloc.", st, story)
    story.append(KeepTogether([by_noise(rows, W)]))
    caption("Figure 2. Résultats de validation par bruit (moyennes de trois runs). Les cinq niveaux sont tous présents pendant l'apprentissage.", st, story)

    story.append(CondPageBreak(260))
    h("5. Résultats du test gelé (σ = 75)", 1, st, story)
    body("Après le gel, le test a été évalué une fois, le 30 décembre 2026, avec les 18 checkpoints gelés et le filtre "
         "gaussien. Les 624 sources reçoivent un bruit σ = 75 absent de l'apprentissage et de la validation, avec trois "
         f"réalisations par source, soit {thousands(test['rows'])} lignes de mesures issues des PNG exportés et relus. "
         "La partition officielle avait déjà été consultée dans la campagne 64 × 64 : ce test est exploratoire.")
    table_rows = [["Méthode", "Époques", "MSE", "PSNR (dB)", "Écart-type entre seeds", "SSIM"]]
    for key in ("noisy", "gaussian", *[f"{m}-{stage}" for m in MODELS for stage in (150, 200)]):
        name, _, stage = key.partition("-")
        table_rows.append([LABELS[name], stage or "-", fmt(score(key, "mse"), 6), fmt(score(key, "psnrDb"), 3),
                           fmt(scores[key]["sampleStdAcrossSeeds"]["psnrDb"], 3), fmt(score(key, "ssim"), 4)])
    story.append(KeepTogether([table(table_rows, [W*.23, W*.10, W*.17, W*.15, W*.21, W*.14], st)]))
    caption("Tableau 7. Scores sur le test à σ = 75, moyenne des trois seeds. U-Net à 200 époques, retenu au gel, obtient les meilleurs scores.", st, story)
    body("Le classement des réseaux est le même que sur la validation. Entre 150 et 200 époques, le PSNR de test varie "
         f"d'au plus {fmt(test_gain, 3)} dB. Les scores sont plus bas qu'en validation parce que σ = 75 dépasse la plage "
         "apprise (10 à 50) : les deux séries ne mesurent pas la même difficulté.")

    h("5.1. Comparaisons appariées et variabilité", 2, st, story)
    body("L'appariement garde le même indice source, la même seed et la même entrée bruitée. Un bootstrap descriptif "
         "de 1 000 rééchantillonnages tire 624 indices source en conservant ensemble leurs trois réalisations. Les "
         "bornes sont des percentiles 2,5 et 97,5 %, conditionnels à ce benchmark.")
    table_rows = [["Comparaison (200 époques)", "Δ PSNR (dB)", "Intervalle descriptif 95 %", "Sources où U-Net est supérieur"]]
    for other, label in (("dncnn-200", "U-Net - DnCNN"), ("autoencoder-200", "U-Net - Autoencodeur"), ("gaussian", "U-Net - Gaussien")):
        x = test_paired[f"unet-200-minus-{other}"]
        low, high = x["percentiles95"]
        table_rows.append([label, fmt(x["meanDifference"], 3), f"[{fmt(low, 3)}; {fmt(high, 3)}]",
                           f"{x['sourcesWhereUnetIsHigher']} / {test['sources']}"])
    story.append(KeepTogether([table(table_rows, [W*.31, W*.18, W*.27, W*.24], st)]))
    caption("Tableau 8. Différences appariées de PSNR sur le test, moyennées sur les trois seeds par source; sans portée clinique.", st, story)
    table_rows = [["Seed", "Autoencodeur (dB)", "DnCNN-lite (dB)", "U-Net-lite (dB)"]]
    for run_seed in SEEDS:
        table_rows.append([run_seed] + [fmt(scores[f"{m}-200"]["seeds"][run_seed]["psnrDb"], 3) for m in MODELS])
    story.append(KeepTogether([table(table_rows, [W*.22, W*.26, W*.26, W*.26], st)]))
    caption("Tableau 9. PSNR de test par seed à 200 époques. Les seeds modifient aussi le bruit injecté; les écarts ne sont donc pas uniquement dus aux poids.", st, story)

    story.append(CondPageBreak(330))
    h("5.2. Exemples visuels et cartes d'erreur", 2, st, story)
    body(f"Les deux premières sources de test et la seed {test['figureSeed']} sont des exemples fixés par règle. Les "
         "images proviennent des PNG déjà évalués, relus dans les archives; aucune inférence supplémentaire n'a été "
         "exécutée pour les composer. Les cartes affichent l'erreur absolue sur une échelle identique [0,1].")
    story.append(figure(EVIDENCE / "test-examples-sigma75.png", W, 230))
    caption("Figure 3. Référence, entrée bruitée et quatre restaurations à σ = 75; sources test 0 et 1, 256 × 256.", st, story)
    story.append(figure(EVIDENCE / "test-errors-sigma75.png", W, 230))
    caption("Figure 4. Erreurs absolues correspondant à la Figure 3, échelle commune de 0 à 1.", st, story)
    story.append(KeepTogether([figure(EVIDENCE / "test-noise-levels.png", W, 300)]))
    caption("Figure 5. Source test 0 restaurée par U-Net à 200 époques pour σ = 10, 15, 25, 35, 50 et 75. Illustration sans score pour les niveaux 10 à 50.", st, story)
    body("Les fins tracés de tubes ou de fils visibles dans la référence de la source 0 sont déjà atténués à σ = 10, "
         "presque effacés à partir de σ = 25 et absents à σ = 75. Les réseaux peuvent donc supprimer un élément utile à "
         "la lecture d'une radiographie, même avec de bonnes moyennes globales.")

    story.append(CondPageBreak(300))
    h("6. Coût de calcul et discussion", 1, st, story)
    body("Les temps sont mesurés à batch 1 et 256 × 256, après dix passages de chauffe et sur 100 mesures par série, "
         "avec un seul thread PyTorch. La colonne forward mesure le modèle seul; la colonne PNG ajoute décodage, "
         "préparation, transferts, post-traitement et encodage. Les deux séries sont mesurées indépendamment. Le "
         f"tableau utilise la seed {seed} et une image de validation.")
    table_rows = [["Méthode", "Appareil", "Forward méd. / P95 (ms)", "PNG méd. / P95 (ms)"]]
    for model, device, device_label in [(m, d, l) for d, l in (("cuda", "GPU"), ("cpu", "CPU")) for m in MODELS] + [("gaussian", "cpu", "CPU")]:
        table_rows.append([LABELS[model], device_label,
                           timed(model, device) + " / " + timed(model, device, statistic="p95Ms"),
                           timed(model, device, "canonicalPngPipeline") + " / " + timed(model, device, "canonicalPngPipeline", "p95Ms")])
    story.append(KeepTogether([table(table_rows, [W*.25, W*.14, W*.31, W*.30], st)]))
    caption(f"Tableau 10. Latences locales chronométrées le {timing['measuredOn'][8:]}/{timing['measuredOn'][5:7]}/{timing['measuredOn'][:4]} "
            "sur RTX 2060 et Intel Core i5-10300H. Les P95 ne s'additionnent pas; ces valeurs ne mesurent pas un service déployé.", st, story)
    body(f"Sur ce poste, l'autoencodeur a le forward GPU médian le plus court ({timed('autoencoder', 'cuda')} ms, contre "
         f"{timed('unet', 'cuda')} ms pour U-Net et {timed('dncnn', 'cuda')} ms pour DnCNN). Avec le traitement PNG, "
         f"les trois réseaux sont proches ({timed('autoencoder', 'cuda', 'canonicalPngPipeline')} à "
         f"{timed('dncnn', 'cuda', 'canonicalPngPipeline')} ms). Sur CPU, l'autoencodeur est aussi le plus rapide. Contrairement "
         "à la campagne 64 × 64, DnCNN n'est plus le réseau le plus rapide au GPU. Les mesures n'incluent ni HTTP, ni disque, ni files, ni services Java, ni calcul des métriques.")
    h("6.1. Portée des scores", 2, st, story)
    body("Les trois métriques récompensent la proximité à une référence 256 × 256 obtenue par agrandissement. Elles ne "
         "mesurent pas directement la conservation de signes diagnostiques ou la confiance d'un radiologue. Le bruit "
         "ajouté est gaussien et synthétique; les artefacts de capteur et les variations d'acquisition n'ont pas été "
         "évalués. Le niveau σ = 75 teste une extrapolation en intensité du même mécanisme de bruit, pas une "
         "généralisation à un bruit réel.")
    h("6.2. Statut applicatif", 2, st, story)
    body("Les checkpoints restent marqués <i>approvedForServing=false</i>. Un socle Spring Boot de quatre services "
         "existe, limité aux sondes de santé et au filtrage d'accès. Les bundles d'inférence versionnés, model cards, "
         "service FastAPI et traitements métier ne sont pas livrés. Les temps ci-dessus ne sont donc pas la latence "
         "d'une application intégrée.")

    story.append(CondPageBreak(330))
    h("7. Traçabilité, limites et conclusion", 1, st, story)
    body(f"L'archive officielle a l'empreinte SHA-256 {data['archiveSha256']} et le manifeste de données "
         f"{data['manifestSha256']}. Le gel de sélection porte l'empreinte {data['freezeSha256']} et couvre 18 "
         "checkpoints (9 à 150 époques et 9 à 200), dont les empreintes ont été revérifiées pour ce document. La "
         "campagne a été terminée par la version 27 du notebook Kaggle. Le résumé du test porte l'empreinte "
         f"{test['summarySha256']}. Les scores proviennent de {thousands(test['rows'])} lignes de test et des "
         f"{thousands(validation_rows)} lignes de mesures de validation enregistrées; les latences de "
         f"{thousands(samples)} durées élémentaires.")
    body("Les limites principales sont un test exploratoire sur une partition déjà consultée et à un seul niveau de "
         "bruit, l'agrandissement depuis 224 × 224, l'utilisation de références issues d'un jeu de classification, "
         "l'absence de contrôle d'identité patient, un seul type de bruit, un filtre gaussien réglé en bord de grille "
         "et un matériel d'entraînement mixte pour la seed 17. Toute modification décidée après lecture de ces scores "
         "de test demanderait une nouvelle évaluation indépendante.")
    body("Sur ce protocole, U-Net-lite est le meilleur choix de qualité parmi les méthodes étudiées, sur la validation "
         "aux cinq niveaux de bruit comme sur le test à σ = 75. L'autoencodeur est plus rapide et se classe second. "
         "La perte de détails fins observée interdit toute revendication clinique.")
    h("7.1. Statut des étapes du projet", 2, st, story)
    story.append(KeepTogether([table([
        ["Étape", "Statut", "Élément vérifié ou limite"],
        ["Données et doublons", "Exécuté", "Archive officielle contrôlée; 8 exclusions de validation"],
        ["Comparaison des taux à 256", "Non réalisé", "Taux repris du pilote 64 × 64"],
        ["Entraînement long", "Exécuté", "9 runs × 200 époques; checkpoints 150 et 200"],
        ["Gel sur validation", "Exécuté", "U-Net à 200 époques"],
        ["Test final (σ = 75)", "Exécuté", "Exploratoire : partition déjà consultée à 64 × 64"],
        ["Bundles et API", "Non réalisé", "Aucun modèle approuvé pour le service"],
        ["Validation clinique", "Non réalisée", "Aucune conclusion diagnostique possible"],
    ], [W*.29, W*.20, W*.51], st, compact=True)]))
    caption("Tableau 11. Statut du projet au moment de la rédaction. Les lignes non réalisées sont des limites, et non des résultats.", st, story)
    h("Références", 1, st, story)
    for ref in (
        '[1] Yang et al. "MedMNIST v2 - A large-scale lightweight benchmark for 2D and 3D biomedical image classification." <i>Scientific Data</i> 10, 41 (2023). <link href="https://www.nature.com/articles/s41597-022-01721-8" color="#2b6f97">Article original</link>.',
        '[2] MedMNIST. "How we generated MedMNIST+"; description de PneumoniaMNIST 224 × 224 et des partitions. <link href="https://github.com/MedMNIST/MedMNIST/blob/main/on_medmnist_plus.md" color="#2b6f97">Documentation officielle</link>.',
        '[3] Zhang et al. "Beyond a Gaussian Denoiser: Residual Learning of Deep CNN for Image Denoising." <i>IEEE Transactions on Image Processing</i> (2017). <link href="https://arxiv.org/abs/1608.03981" color="#2b6f97">Prépublication</link>.',
        '[4] Ronneberger, Fischer et Brox. "U-Net: Convolutional Networks for Biomedical Image Segmentation." <i>MICCAI</i> (2015). <link href="https://arxiv.org/abs/1505.04597" color="#2b6f97">Prépublication</link>.',
        '[5] Wang, Bovik, Sheikh et Simoncelli. "Image Quality Assessment: From Error Visibility to Structural Similarity." <i>IEEE Transactions on Image Processing</i> 13(4), 600-612 (2004). <link href="https://ece.uwaterloo.ca/~z70wang/publications/ssim.pdf" color="#2b6f97">Article original</link>.',
    ):
        p(ref, st["ref"], story)
    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    print(f"Wrote {OUT}")
    print(f"SHA256 {sha256(OUT)}")


if __name__ == "__main__":
    build()
