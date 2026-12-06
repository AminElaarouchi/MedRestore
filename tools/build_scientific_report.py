"""Build the MedRestore manuscript from frozen, published evidence snapshots.

Run with Python 3.12 and ReportLab installed, from the project root:
  python tools/build_scientific_report.py

This script reads committed summaries and figures copied byte-for-byte from the
executed runs. It performs no training or inference, and refuses to publish
when the declared campaign/test is incomplete.
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    HRFlowable,
    Image,
    KeepTogether,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)


ROOT = Path(__file__).resolve().parents[1]
CAMPAIGN = ROOT / "docs" / "evidence" / "campaign"
TEST = ROOT / "docs" / "evidence" / "test"
FIGURES = ROOT / "docs" / "evidence" / "figures"
OUT = ROOT / "output" / "pdf" / "MedRestore_Smart_Article_Scientifique.pdf"
AUTHORS = "Amin EL Aarouchi; Youness Benbakka; Yassir Moulzim El Alaoui"
EXPECTED_FREEZE_SHA = "2099a251d73367035955c9c158ff306dc95c7936c9d061be6faf954fa0fa7c69"
NAVY = colors.HexColor("#21364a")
BLUE = colors.HexColor("#2b6f97")
PALE = colors.HexColor("#eaf2f6")
INK = colors.HexColor("#17212a")
RULE = colors.HexColor("#a9b8c1")


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_sources():
    status_campaign = read_json(CAMPAIGN / "status.json")
    status_test = read_json(TEST / "status.json")
    freeze_file = CAMPAIGN / "final-freeze.json"
    freeze = read_json(freeze_file)
    if not (status_campaign["complete"] and status_campaign["stage"] == "complete"):
        raise RuntimeError("The long training campaign is incomplete")
    if not (status_test["complete"] and status_test["testEvaluated"] and status_test["metricRows"] == 28080):
        raise RuntimeError("The final test report is incomplete")
    if sha256(freeze_file) != EXPECTED_FREEZE_SHA:
        raise RuntimeError("The pre-test selection freeze changed")
    runs = freeze["allNeuralCheckpoints"]
    if len(runs) != 9 or any(r["completedEpochs"] != 100 for r in runs):
        raise RuntimeError("The nine long runs are not complete")
    if freeze["recommendedArchitecture"] != "unet":
        raise RuntimeError("The selection freeze no longer recommends U-Net")
    test_rows = read_json(TEST / "test-summary.json")
    val_rows = read_json(CAMPAIGN / "validation-aggregate.json")
    paired = read_json(TEST / "paired-differences.json")
    latency = read_json(TEST / "latency.json")
    if len(test_rows) != 20 or len(val_rows) != 5:
        raise RuntimeError("Summary dimensions changed")
    for name in (
        "test-by-noise.png", "fixed-sigma50.png", "errors-sigma50.png",
    ):
        if not (FIGURES / name).is_file():
            raise RuntimeError(f"Missing evaluated figure: {name}")
    if not (FIGURES / "long-learning-curves.png").is_file():
        raise RuntimeError("Missing campaign training curves")
    return freeze, val_rows, test_rows, paired, latency


def setup_fonts():
    base = Path("C:/Windows/Fonts")
    pdfmetrics.registerFont(TTFont("Georgia", str(base / "georgia.ttf")))
    pdfmetrics.registerFont(TTFont("Georgia-Bold", str(base / "georgiab.ttf")))
    pdfmetrics.registerFont(TTFont("Georgia-Italic", str(base / "georgiai.ttf")))
    pdfmetrics.registerFontFamily("Georgia", normal="Georgia", bold="Georgia-Bold", italic="Georgia-Italic")
    pdfmetrics.registerFont(TTFont("Arial", str(base / "arial.ttf")))


def styles():
    return {
        "title": ParagraphStyle("title", fontName="Georgia-Bold", fontSize=16.5, leading=20,
                                alignment=TA_CENTER, textColor=NAVY, spaceAfter=12),
        "authors": ParagraphStyle("authors", fontName="Georgia-Bold", fontSize=9, leading=13,
                                  alignment=TA_CENTER, textColor=INK, spaceAfter=9),
        "subtitle": ParagraphStyle("subtitle", fontName="Georgia-Italic", fontSize=9,
                                   leading=12, alignment=TA_CENTER, textColor=INK, spaceAfter=9),
        "h1": ParagraphStyle("h1", fontName="Georgia-Bold", fontSize=11.2, leading=15,
                             textColor=NAVY, spaceBefore=13, spaceAfter=5, keepWithNext=True),
        "h2": ParagraphStyle("h2", fontName="Georgia-Bold", fontSize=9.5, leading=13,
                             textColor=NAVY, spaceBefore=9, spaceAfter=4, keepWithNext=True),
        "body": ParagraphStyle("body", fontName="Georgia", fontSize=8.45, leading=12.4,
                               alignment=TA_JUSTIFY, textColor=INK, spaceAfter=7),
        "small": ParagraphStyle("small", fontName="Georgia", fontSize=7.3, leading=10.4,
                                textColor=INK, spaceAfter=5),
        "caption": ParagraphStyle("caption", fontName="Georgia", fontSize=7.25, leading=10.2,
                                  textColor=INK, spaceBefore=4, spaceAfter=8),
        "th": ParagraphStyle("th", fontName="Georgia-Bold", fontSize=7.3, leading=9.5,
                             textColor=NAVY),
        "thright": ParagraphStyle("thright", fontName="Georgia-Bold", fontSize=7.3, leading=9.5,
                                  alignment=TA_RIGHT, textColor=NAVY),
        "td": ParagraphStyle("td", fontName="Georgia", fontSize=7.3, leading=9.5,
                             textColor=INK),
        "tdnum": ParagraphStyle("tdnum", fontName="Arial", fontSize=7.6, leading=9.5,
                                alignment=TA_RIGHT, textColor=INK),
        "ref": ParagraphStyle("ref", fontName="Georgia", fontSize=7.35, leading=10.6,
                              leftIndent=17, firstLineIndent=-17, textColor=INK, spaceAfter=5),
    }


def p(text: str, style, story):
    story.append(Paragraph(text, style))


def h(text: str, level: int, st, story):
    p(escape(text), st["h1" if level == 1 else "h2"], story)


def table(rows, widths, st, *, header=True, highlight_last=False, compact=False):
    body_rows = rows[1:] if header else rows
    numeric_columns = [
        sum(re.match(r"^\s*(?:\[|[+\-−])?\d", str(row[j])) is not None for row in body_rows)
        > len(body_rows) / 2
        for j in range(len(widths))
    ]
    cooked = []
    for i, row in enumerate(rows):
        cells = []
        for j, c in enumerate(row):
            value = str(c).replace(" ↓", "").replace(" ↑", "")
            if i == 0 and header:
                cell_style = st["thright" if numeric_columns[j] else "th"]
            else:
                cell_style = st["tdnum" if numeric_columns[j] else "td"]
            cells.append(Paragraph(value, cell_style))
        cooked.append(cells)
    t = Table(cooked, colWidths=widths, hAlign="LEFT", repeatRows=1 if header else 0)
    commands = [
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 2.5 if compact else 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5 if compact else 4),
        ("LINEBELOW", (0, 0), (-1, 0), 0.7, NAVY),
        ("LINEBELOW", (0, -1), (-1, -1), 0.6, NAVY),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f5f8fa")]),
        ("BACKGROUND", (0, 0), (-1, 0), PALE),
    ]
    if highlight_last:
        commands.append(("BACKGROUND", (0, -1), (-1, -1), colors.HexColor("#e7f3f7")))
    t.setStyle(TableStyle(commands))
    return t


def figure(path: Path, width: float, max_height: float):
    iw, ih = ImageReader(str(path)).getSize()
    scale = min(width / iw, max_height / ih)
    return Image(str(path), width=iw * scale, height=ih * scale, hAlign="CENTER")


def fmt(value: float, digits: int) -> str:
    return f"{value:.{digits}f}".replace(".", ",")


def measured_row(rows, model, sigma):
    return next(x for x in rows if x["model"] == model and x["sigma"] == sigma)


def metric(x, name, digits):
    return fmt(x[name]["meanAcrossRuns"], digits)


def caption(text: str, st, story):
    p(text, st["caption"], story)


def footer(canvas, doc):
    canvas.saveState()
    w, h = A4
    canvas.setStrokeColor(RULE)
    if doc.page > 1:
        canvas.setLineWidth(0.35)
        canvas.line(47, h - 38, w - 47, h - 38)
        canvas.setFont("Georgia-Italic", 7.2)
        canvas.setFillColor(NAVY)
        canvas.drawString(47, h - 31, "MedRestore Smart / Manuscrit expérimental")
    canvas.setFont("Georgia", 7)
    canvas.setFillColor(INK)
    canvas.drawString(47, 30, "Projet pédagogique - test final déjà consulté - aucune validation clinique")
    canvas.drawRightString(w - 47, 30, str(doc.page))
    canvas.restoreState()


def build():
    freeze, val, test, paired, latency = verify_sources()
    setup_fonts()
    st = styles()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(str(OUT), pagesize=A4, leftMargin=47, rightMargin=47,
                            topMargin=48, bottomMargin=49, title="MedRestore Smart : débruitage MedMNIST",
                            author=AUTHORS,
                            subject="Article expérimental fondé sur les résultats MedRestore exécutés")
    W = A4[0] - 94
    story = []

    # Front matter and motivation.
    story.append(Spacer(1, 15))
    p("MedRestore Smart : comparaison de réseaux légers pour le débruitage de radiographies MedMNIST",
      st["title"], story)
    p("Réalisé par<br/>Amin EL Aarouchi · Youness Benbakka · Yassir Moulzim El Alaoui",
      st["authors"], story)
    p("Manuscrit expérimental du 5 décembre 2026, mis à jour le 6 décembre 2026<br/>Document de projet non publié et non évalué par les pairs",
      st["subtitle"], story)
    h("Résumé", 1, st, story)
    p("Ce travail étudie le débruitage supervisé de PneumoniaMNIST 64 × 64 en niveaux de gris. Quatre méthodes "
      "sont comparées : filtre gaussien, autoencodeur sans connexions de saut, DnCNN-lite et U-Net-lite; l'entrée "
      "bruitée sert de référence supplémentaire. Après exclusion de huit doublons exacts de validation, les "
      "effectifs sont de 4 708 images d'apprentissage, 516 de validation et 624 de test. Trois seeds (17, 29, 43) "
      "entraînent chaque réseau pendant 100 époques sur GPU; le choix est figé sur validation avant le test. "
      "Sur le test, avec les bruits gaussiens σ = 15, 25 et 50 niveaux uint8, U-Net obtient respectivement "
      "33,315, 31,136 et 27,016 dB de PSNR moyen, avec SSIM 0,935, 0,900 et 0,794. Le niveau 50 n'a pas été "
      "vu pendant l'apprentissage ni la validation. Les différences PSNR appariées U-Net moins DnCNN sont "
      "0,629, 0,995 et 2,047 dB. DnCNN est plus rapide au GPU; à σ = 50, l'autoencodeur dépasse DnCNN sur "
      "les trois métriques. Les 28 080 lignes de mesures proviennent de PNG effectivement exportés et relus. "
      "Cette expérience pédagogique sur des images 64 × 64 et un bruit synthétique n'établit pas de bénéfice clinique.",
      st["body"], story)
    p("<b>Mots-clés :</b> débruitage d'images médicales; MedMNIST; DnCNN; U-Net; PSNR; SSIM; reproductibilité.",
      st["small"], story)
    h("1. Introduction", 1, st, story)
    p("La restauration d'image cherche ici à estimer une image de référence à partir d'une version corrompue "
      "par un bruit gaussien ajouté numériquement. Les radiographies PneumoniaMNIST proviennent d'un benchmark "
      "de classification [1]; leurs pixels sont utilisés comme cibles pédagogiques, sans prétendre représenter "
      "une acquisition physiquement exempte de bruit. L'objectif est de comparer la qualité, la variabilité "
      "et le coût de calcul de deux réseaux imposés par le projet, avec des références simples et un protocole "
      "traçable. Aucune donnée de segmentation ou métrique Dice/IoU n'entre dans cette étude.", st["body"], story)
    h("2. Travaux connexes", 1, st, story)
    p("MedMNIST v2 standardise des jeux d'images biomédicales légers pour la classification [1]. La variante "
      "MedMNIST+ fournit directement PneumoniaMNIST à 64 × 64, après recadrage et redimensionnement des "
      "radiographies sources [2]. DnCNN exploite l'apprentissage d'un résidu de bruit [3]. U-Net introduit "
      "des connexions entre encodeur et décodeur [4]; le modèle du présent travail est une adaptation "
      "compacte, entraînée depuis zéro pour la restauration, et ne reproduit pas l'étude de segmentation "
      "originale. La similarité structurelle SSIM complète la mesure d'erreur de pixel [5].", st["body"], story)

    # Data and measurement contract.
    h("3. Matériels et méthodes", 1, st, story)
    h("3.1. Données, audit et séparation", 2, st, story)
    p("L'archive officielle <i>pneumoniamnist_64.npz</i> a été téléchargée et vérifiée par MD5 et SHA-256 "
      "avant usage. Les partitions officielles sont conservées; huit indices de validation dont les pixels "
      "étaient exactement dupliqués dans l'apprentissage ont été exclus. Aucun doublon exact entre le test "
      "et les deux autres partitions n'a été trouvé. Les étiquettes de pneumonie ne sont jamais des cibles "
      "du modèle. Les identifiants patients n'ayant pas été contrôlés, l'audit ne démontre pas leur indépendance.",
      st["body"], story)
    story.append(table([
        ["Partition", "Archive officielle", "Conservées", "Exclusions"],
        ["Apprentissage", "4 708", "4 708", "0"],
        ["Validation", "524", "516", "8 doublons exacts"],
        ["Test", "624", "624", "0"],
    ], [W*.29, W*.21, W*.20, W*.30], st))
    caption("Tableau 1. Effectifs réellement utilisés. L'audit a recensé 27 groupes de doublons exacts, dont huit traversaient train/validation.", st, story)
    h("3.2. Bruit, pixels et métriques", 2, st, story)
    p("Chaque cible propre est une image uint8 de 64 × 64. Le bruit suit ε ~ N(0, (σ/255)²), puis "
      "y = clip(x + ε, 0, 1); l'entrée est arrondie en uint8 avant l'inférence. Les σ 15 et 25 alternent "
      "pendant l'apprentissage et sont évalués sur validation. Le test utilise 15, 25 et 50; ce dernier "
      "niveau est absent de l'apprentissage et de la validation. Les seeds et les indices source déterminent "
      "les bruits par SHA-256, ce qui rend les entrées communes aux quatre méthodes dans chaque run.",
      st["body"], story)
    p("Les sorties sont bornées à [0,1], quantifiées en PNG L 8 bits, puis relues. La MSE est la moyenne "
      "des 4 096 erreurs quadratiques sur des pixels normalisés. Le PSNR vaut 10 log10(1/MSE) pour une MSE "
      "positive; si MSE = 0, l'infini est signalé séparément. Le SSIM scalaire de scikit-image utilise "
      "data_range = 1, fenêtre 7, covariance population et poids gaussiens désactivés. Les moyennes de "
      "PSNR sont calculées par image avant agrégation; elles ne sont pas le PSNR de la MSE moyenne.",
      st["body"], story)
    h("3.3. Modèles et comparateurs", 2, st, story)
    story.append(table([
        ["Méthode", "Principe", "Paramètres entraînables"],
        ["Gaussien", "Filtre isotrope, σ spatial = 1 pixel", "0"],
        ["Autoencodeur", "Encodeur-décodeur sans connexions de saut", "106 465"],
        ["DnCNN-lite", "9 convolutions; prédiction du résidu", "65 569"],
        ["U-Net-lite", "Encodeur-décodeur avec connexions de saut", "487 009"],
    ], [W*.25, W*.54, W*.21], st))
    caption("Tableau 2. Architectures réellement exécutées. Les réseaux sont des versions légères entraînées de zéro; aucun poids pré-entraîné n'a été utilisé.", st, story)
    p("Le filtre gaussien a été choisi parmi 0,5, 1,0 et 1,5 pixel uniquement sur validation. "
      "Les trois réseaux reçoivent les mêmes paires d'images au sein d'un run et le même budget d'époques.",
      st["body"], story)

    # Training campaign and validation.
    h("4. Campagne d'apprentissage et sélection", 1, st, story)
    p("Un pilote de 20 époques par architecture, puis un essai supplémentaire à taux 3 × 10⁻⁴, ont comparé "
      "deux taux sur validation à seed 17. Le taux 10⁻³ a été retenu pour les trois réseaux avant la "
      "campagne longue. Adam, batch 64, scheduler ReduceLROnPlateau et arrêt anticipé (patience 15) ont "
      "été utilisés. Les neuf runs longs (3 modèles × 3 seeds) ont tous atteint le plafond de 100 époques "
      "sur NVIDIA RTX 2060, soit 900 époques et 9 144,2 secondes cumulées d'entraînement et validation. "
      "Aucun arrêt anticipé n'est survenu avant l'époque 100.", st["body"], story)
    labels = {"noisy":"Entrée bruitée", "gaussian":"Gaussien", "autoencoder":"Autoencodeur", "dncnn":"DnCNN-lite", "unet":"U-Net-lite"}
    order = ["noisy", "gaussian", "autoencoder", "dncnn", "unet"]
    rows = [["Méthode", "MSE ↓", "PSNR (dB) ↑", "SSIM ↑"]]
    for model in order:
        x = next(r for r in val if r["model"] == model)
        rows.append([labels[model], metric(x,"mse",6), metric(x,"psnrDb",4), metric(x,"ssim",5)])
    story.append(table(rows, [W*.30, W*.22, W*.25, W*.23], st, highlight_last=True))
    caption("Tableau 3. Validation sur 516 sources × deux bruits × trois runs. Chaque valeur est la moyenne des trois moyennes de run, mesurée sur les PNG exportés; U-Net est le meilleur sur les trois métriques.", st, story)
    h("4.1. Checkpoints retenus par run", 2, st, story)
    rows = [["Architecture", "Seed", "Époques exécutées", "Meilleure époque", "MSE validation avant PNG"]]
    for run in sorted(freeze["allNeuralCheckpoints"], key=lambda x: (x["seed"], order.index(x["model"]))):
        rows.append([labels[run["model"]], str(run["seed"]), str(run["completedEpochs"]),
                     str(run["bestEpoch"]), fmt(run["bestValidationMse"],9)])
    story.append(table(rows, [W*.25, W*.10, W*.20, W*.19, W*.26], st, compact=True))
    caption("Tableau 4. Les neuf runs longs. La MSE de sélection est calculée avant quantification; elle est distincte de la MSE des PNG du Tableau 3.", st, story)
    story.append(figure(FIGURES / "long-learning-curves.png", W, 288))
    caption("Figure 1. Courbes réellement enregistrées pendant les neuf entraînements longs; pertes train/validation. Les meilleurs checkpoints sont choisis par la MSE de validation avant quantification.", st, story)
    p("La règle fixée avant le test retient l'architecture ayant la plus faible moyenne, sur trois seeds, "
      "des meilleures MSE de validation : U-Net (0,00063355) contre DnCNN (0,00077100). Pour chaque réseau "
      "imposé, le checkpoint représentatif est la seed médiane : 29; son meilleur epoch est 100 pour U-Net "
      "et 98 pour DnCNN. Le gel des décisions a précédé toute évaluation test.", st["body"], story)

    # Final test table and chart.
    h("5. Résultats du test gelé", 1, st, story)
    p("Le test a été évalué une fois avec les neuf checkpoints gelés. Chaque niveau de bruit contient "
      "624 sources × trois réalisations; les 28 080 lignes comprennent cinq sorties (entrée bruitée, "
      "gaussien et trois réseaux) sur trois niveaux. Les trois réalisations d'une même source ne "
      "représentent pas trois patients indépendants. Le tableau donne la moyenne des trois moyennes de run.",
      st["body"], story)
    rows = [["Bruit", "Méthode", "MSE ↓", "PSNR (dB) ↑", "SSIM ↑"]]
    for sigma in (15, 25, 50):
        for model in order:
            x = measured_row(test, model, sigma)
            rows.append([str(sigma) + (" (non vu)" if sigma == 50 else ""), labels[model],
                         metric(x,"mse",6), metric(x,"psnrDb",3), metric(x,"ssim",4)])
    story.append(table(rows, [W*.17, W*.27, W*.19, W*.20, W*.17], st, compact=True))
    caption("Tableau 5. Scores sur le test, par niveau de bruit. Les meilleurs résultats de chaque bloc de bruit sont ceux de U-Net; le niveau 50 n'est pas présent pendant l'entraînement ni la validation.", st, story)
    story.append(figure(FIGURES / "test-by-noise.png", W, 188))
    caption("Figure 2. Résultats test par bruit, tracés à partir des sorties et métriques effectivement calculées. Les trois axes présentent MSE, PSNR et SSIM avec leurs unités propres.", st, story)

    # Paired results and variation.
    h("5.1. Comparaisons appariées et variabilité", 2, st, story)
    p("L'appariement garde le même indice source, la même seed et la même entrée bruitée. Un bootstrap "
      "descriptif de 1 000 rééchantillonnages tire 624 indices source en conservant ensemble leurs "
      "trois réalisations. Les bornes ci-dessous sont des percentiles 2,5 et 97,5 %, conditionnels "
      "à ce benchmark; l'indépendance entre patients n'est pas établie.", st["body"], story)
    rows = [["Bruit", "Δ PSNR U-Net - DnCNN", "Intervalle descriptif 95 %", "Δ PSNR U-Net - Gaussien"]]
    for sigma in (15,25,50):
        d = next(x for x in paired if x["difference"] == "unet-minus-dncnn" and x["sigma"] == sigma and x["metric"] == "psnrDb")
        g = next(x for x in paired if x["difference"] == "unet-minus-gaussian" and x["sigma"] == sigma and x["metric"] == "psnrDb")
        lo, hi = d["sourceClusterBootstrap95Percentiles"]
        rows.append([str(sigma), fmt(d["meanDifference"],3) + " dB",
                     "[" + fmt(lo,3) + "; " + fmt(hi,3) + "] dB",
                     fmt(g["meanDifference"],3) + " dB"])
    story.append(table(rows, [W*.12, W*.28, W*.33, W*.27], st))
    caption("Tableau 6. Différences appariées de PSNR en faveur de U-Net; les intervalles concernent seulement U-Net - DnCNN et décrivent une variabilité par source, sans portée clinique.", st, story)
    x50 = measured_row(test,"unet",50)
    p("Le PSNR moyen de U-Net au bruit non vu 50 varie davantage entre runs : "
      f"{fmt(x50['psnrDb']['meanAcrossRuns'],3)} ± {fmt(x50['psnrDb']['sampleStdAcrossRuns'],3)} dB "
      "(moyenne ± écart-type d'échantillon sur trois runs). Cette dispersion n'est ni une incertitude "
      "par patient ni un intervalle de confiance. À ce niveau, l'autoencodeur dépasse DnCNN en MSE "
      "(0,002233 contre 0,003232), PSNR (26,664 contre 24,969 dB) et SSIM "
      "(0,7759 contre 0,6681). L'ordre vu à 15 et 25 ne se conserve donc pas complètement.",
      st["body"], story)
    by_run = read_json(TEST / "test-by-run.json")
    rows = [["Seed U-Net", "PSNR σ = 15 (dB)", "PSNR σ = 25 (dB)", "PSNR σ = 50 (dB)"]]
    for seed in (17, 29, 43):
        run_values = [next(x for x in by_run if x["seed"] == seed and x["model"] == "unet" and x["sigma"] == sigma)
                      for sigma in (15, 25, 50)]
        rows.append([str(seed)] + [fmt(x["psnrDb"]["meanFinite"],3) for x in run_values])
    story.append(table(rows, [W*.22, W*.26, W*.26, W*.26], st))
    caption("Tableau 7. PSNR test du U-Net par seed, moyenne sur les mêmes 624 indices source. Les seeds modifient aussi le bruit injecté; les écarts ne sont donc pas uniquement dus aux poids.", st, story)
    p("Le classement U-Net est cohérent sur les moyennes des trois métriques à chacun des trois bruits. "
      "Au bruit 50, les trois plus fortes MSE du U-Net seed 29 concernent les sources 433, 210 et 445. "
      "Une bonne moyenne globale ne garantit toutefois pas que les détails de chaque image soient "
      "préservés pour une tâche diagnostique.", st["body"], story)

    # Visual examples, no new inference.
    h("5.2. Exemples visuels et cartes d'erreur", 2, st, story)
    p("Les deux premières sources test et la seed 29 sont des exemples fixes. Les images ci-dessous "
      "proviennent des PNG déjà évalués, relus dans les archives; aucune inférence supplémentaire "
      "n'a été exécutée pour les composer. Les cartes affichent l'erreur absolue sur une échelle "
      "identique [0,1] et ne représentent ni une incertitude du modèle ni une lésion.", st["body"], story)
    story.append(figure(FIGURES / "fixed-sigma50.png", W, 215))
    caption("Figure 3. Images de référence, entrée bruitée et quatre restaurations au bruit non vu 50; sources test 0 et 1, seed 29. Agrandissement visuel d'images initialement 64 × 64.", st, story)
    story.append(figure(FIGURES / "errors-sigma50.png", W, 205))
    caption("Figure 4. Erreurs absolues correspondant exactement à la Figure 3, avec une échelle commune de 0 à 1. Une intensité faible indique un écart pixel plus faible à la cible pédagogique.", st, story)
    p("Les exemples aux bruits 15 et 25, ainsi que les cas les plus difficiles à chaque niveau, sont "
      "conservés dans l'archive de résultats. Les figures servent à examiner des échecs et à rendre "
      "les scores interprétables; elles ne constituent pas une lecture radiologique.", st["body"], story)

    # Cost and interpretation.
    story.append(PageBreak())
    h("6. Coût de calcul et discussion", 1, st, story)
    p("Les temps suivants sont mesurés à batch 1, après dix passages de chauffe et sur 100 mesures "
      "par série, avec un seul thread PyTorch. La colonne forward mesure le modèle seul; la colonne "
      "pipeline ajoute décodage, préparation, transferts, post-traitement et encodage PNG. Les deux "
      "séries sont mesurées indépendamment. Pour comparer les réseaux, le tableau utilise la seed 29.",
      st["body"], story)
    specs = [("autoencoder", "cuda", "Autoencodeur", "GPU"),
             ("dncnn", "cuda", "DnCNN-lite", "GPU"),
             ("unet", "cuda", "U-Net-lite", "GPU"),
             ("autoencoder", "cpu", "Autoencodeur", "CPU"),
             ("dncnn", "cpu", "DnCNN-lite", "CPU"),
             ("unet", "cpu", "U-Net-lite", "CPU"),
             ("gaussian", "cpu", "Gaussien", "CPU")]
    rows = [["Méthode", "Appareil", "Forward méd. / P95 (ms)", "PNG méd. / P95 (ms)"]]
    for model, device, label, dlabel in specs:
        entry = next(x for x in latency["models"] if x["model"] == model and x["device"] == device and (model == "gaussian" or x["seed"] == 29))
        pipeline = entry.get("canonicalPngPipeline")
        if pipeline is None:
            raise RuntimeError(f"Unknown latency schema for {model}/{device}")
        rows.append([label, dlabel,
                     fmt(entry["forward"]["medianMs"],3) + " / " + fmt(entry["forward"]["p95Ms"],3),
                     fmt(pipeline["medianMs"],3) + " / " + fmt(pipeline["p95Ms"],3)])
    story.append(table(rows, [W*.25, W*.14, W*.31, W*.30], st))
    caption("Tableau 8. Latences locales réellement chronométrées sur RTX 2060 et Intel Core i5-10300H. Les P95 ne s'additionnent pas; ces valeurs ne mesurent pas un service déployé.", st, story)
    p("Dans ce poste, DnCNN a le forward GPU médian le plus court parmi les réseaux "
      "(2,123 ms contre 6,082 ms pour U-Net). Son pipeline PNG médian atteint 2,814 ms contre "
      "7,292 ms pour U-Net. Le choix de U-Net reflète la qualité de restauration fixée sur "
      "validation, tandis que DnCNN matérialise un compromis vitesse/qualité. Les mesures "
      "n'incluent ni HTTP, ni disque, ni files, ni services Java, ni calcul des métriques.",
      st["body"], story)
    h("6.1. Portée des scores", 2, st, story)
    p("Les trois métriques récompensent la proximité à une référence 64 × 64. Elles ne mesurent pas "
      "directement la conservation de signes diagnostiques ou la confiance d'un radiologue. Le "
      "bruit ajouté est gaussien et synthétique; les artefacts de capteur, variations d'acquisition "
      "et images haute résolution n'ont pas été évalués. Le niveau 50 teste une extrapolation "
      "limitée en intensité de ce même mécanisme de bruit, pas une généralisation à tout bruit réel.",
      st["body"], story)
    h("6.2. Statut applicatif", 2, st, story)
    p("Les checkpoints d'entraînement restent marqués <i>approvedForServing=false</i>. Les bundles "
      "d'inférence versionnés, model cards, notebook exécuté, API FastAPI et microservices ne sont "
      "pas encore livrés. Les temps ci-dessus ne doivent donc pas être interprétés comme la "
      "latence d'une application intégrée.", st["body"], story)

    # Reproducibility, conclusion, references.
    story.append(PageBreak())
    h("7. Traçabilité, limites et conclusion", 1, st, story)
    p("Le manifeste de données consigne l'archive officielle (SHA-256 "
      "97c5a52c65a74f6c5b77a3d8b3bb8aba58276d5a1aaa3b0340d079e54f8e9756), les exclusions et "
      "l'ordre des sources. Le gel de sélection pré-test porte l'empreinte SHA-256 "
      f"{EXPECTED_FREEZE_SHA}. Les neuf checkpoints ont été contrôlés contre leurs minima de validation. "
      "Le test conserve les PNG exacts, leurs hashes, les 28 080 mesures, les différences appariées "
      "et les 2 600 durées élémentaires de benchmark. Les métriques ont été recalculées à la "
      "relecture des archives; aucun PSNR infini n'a été observé.", st["body"], story)
    p("Les limites principales sont la résolution 64 × 64, l'utilisation de références issues d'un "
      "jeu de classification, l'absence de contrôle d'identité patient et l'évaluation sur un seul "
      "type de bruit. Trois seeds renseignent la répétabilité de cette configuration, sans suffire "
      "à établir une supériorité universelle. Les intervalles bootstrap sont descriptifs par "
      "indice source; ils ne justifient aucune revendication clinique. Une décision de réglage "
      "nouvelle, influencée par les scores test déjà vus, nécessiterait une expérience distincte "
      "et une évaluation indépendante.", st["body"], story)
    p("Sur ce protocole précis, U-Net-lite est le meilleur choix de qualité parmi les méthodes "
      "étudiées, aux trois niveaux de bruit et sur MSE, PSNR et SSIM. DnCNN-lite demeure une "
      "option plus rapide sur le GPU mesuré, mais sa dégradation au niveau 50 est plus forte. "
      "Le projet dispose désormais d'un résultat expérimental reproductible pour préparer "
      "l'export des modèles et l'intégration applicative, sans revendication clinique.", st["body"], story)
    h("7.1. Statut des étapes du projet", 2, st, story)
    story.append(table([
        ["Étape", "Statut", "Élément vérifié ou limite"],
        ["Données et doublons", "Exécuté", "Archive officielle contrôlée; 8 exclusions de validation"],
        ["Comparaison des taux", "Exécuté", "Deux taux par architecture; sélection sur validation"],
        ["Entraînement long", "Exécuté", "9 runs GPU × 100 époques; checkpoints conservés"],
        ["Test final", "Exécuté", "28 080 lignes et PNG relus; test déjà consulté"],
        ["Bundles et API", "Non réalisé", "Aucun modèle approuvé pour le service"],
        ["Validation clinique", "Non réalisée", "Aucune conclusion diagnostique possible"],
    ], [W*.29, W*.20, W*.51], st, compact=True))
    caption("Tableau 9. Statut du projet au moment de la rédaction. Les lignes non réalisées sont des limites, et non des résultats.", st, story)
    h("Références", 1, st, story)
    refs = [
        '[1] Yang et al. "MedMNIST v2 - A large-scale lightweight benchmark for 2D and 3D biomedical image classification." <i>Scientific Data</i> 10, 41 (2023). <link href="https://www.nature.com/articles/s41597-022-01721-8" color="#2b6f97">Article original</link>.',
        '[2] MedMNIST. "How we generated MedMNIST+"; description de PneumoniaMNIST 64 × 64 et des partitions. <link href="https://github.com/MedMNIST/MedMNIST/blob/main/on_medmnist_plus.md" color="#2b6f97">Documentation officielle</link>.',
        '[3] Zhang et al. "Beyond a Gaussian Denoiser: Residual Learning of Deep CNN for Image Denoising." <i>IEEE Transactions on Image Processing</i> (2017). <link href="https://arxiv.org/abs/1608.03981" color="#2b6f97">Prépublication</link>.',
        '[4] Ronneberger, Fischer et Brox. "U-Net: Convolutional Networks for Biomedical Image Segmentation." <i>MICCAI</i> (2015). <link href="https://arxiv.org/abs/1505.04597" color="#2b6f97">Prépublication</link>.',
        '[5] Wang, Bovik, Sheikh et Simoncelli. "Image Quality Assessment: From Error Visibility to Structural Similarity." <i>IEEE Transactions on Image Processing</i> 13(4), 600-612 (2004). <link href="https://ece.uwaterloo.ca/~z70wang/publications/ssim.pdf" color="#2b6f97">Article original</link>.',
    ]
    for ref in refs:
        p(ref, st["ref"], story)
    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    print(f"Wrote {OUT}")
    print(f"SHA256 {sha256(OUT)}")


if __name__ == "__main__":
    build()
