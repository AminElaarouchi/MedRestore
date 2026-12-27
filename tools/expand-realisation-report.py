"""Extend the OliveSmart-style realization PDF with evidence and delivery status."""

import json
from pathlib import Path

import pymupdf
from PIL import Image, ImageDraw, ImageFont


ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "output/pdf/MedRestore_Realisation_Style_OliveSmart_Maj_GitHub.pdf"
OUTPUT = ROOT / "output/pdf/MedRestore_Realisation_Style_OliveSmart_Complete.pdf"
EVIDENCE = ROOT / "backend/api-gateway/target/diagram-render/realisation-evidence"
DATA = json.loads((EVIDENCE / "evidence.json").read_text(encoding="utf-8"))
REGULAR_PATH = "C:/Windows/Fonts/calibri.ttf"
BOLD_PATH = "C:/Windows/Fonts/calibrib.ttf"
MONO_PATH = "C:/Windows/Fonts/consola.ttf"
REGULAR = pymupdf.Font(fontfile=REGULAR_PATH)
BOLD = pymupdf.Font(fontfile=BOLD_PATH)
GREEN = (0.094, 0.451, 0.275)
BLUE = (0.0, 0.0, 1.0)
DARK = (0.12, 0.15, 0.19)
GRAY = (0.38, 0.41, 0.44)
PAGE_W, PAGE_H = 595.2756, 841.8898
LEFT, RIGHT = 72, PAGE_W - 72


def fonts(page):
    page.insert_font(fontname="ReportText", fontfile=REGULAR_PATH)
    page.insert_font(fontname="ReportBold", fontfile=BOLD_PATH)


def write(page, x, y, text, size=11, bold=False, color=(0, 0, 0)):
    page.insert_text((x, y), text, fontname="ReportBold" if bold else "ReportText",
                     fontsize=size, color=color)


def wrap(text, width, size, bold=False):
    font = BOLD if bold else REGULAR
    lines = []
    for paragraph in text.split("\n"):
        line = ""
        for word in paragraph.split():
            candidate = f"{line} {word}" if line else word
            if font.text_length(candidate, fontsize=size) > width and line:
                lines.append(line)
                line = word
            else:
                line = candidate
        lines.append(line)
    return lines


def paragraph(page, text, x, top, width, size=11.2, leading=15, bold=False,
              color=(0, 0, 0)):
    for index, line in enumerate(wrap(text, width, size, bold)):
        write(page, x, top + size + index * leading, line, size, bold, color)
    return top + len(wrap(text, width, size, bold)) * leading


def section_page(doc, title, number):
    page = doc.new_page(width=PAGE_W, height=PAGE_H)
    fonts(page)
    write(page, LEFT, 82, title, 15, True)
    write(page, PAGE_W / 2 - REGULAR.text_length(str(number), fontsize=10) / 2,
          PAGE_H - 40, str(number), 10)
    return page


def table(page, headers, rows, x, top, widths, size=9.5, leading=12.2, minimum=30):
    y = top
    for row_index, row in enumerate([headers, *rows]):
        font_bold = row_index == 0
        wrapped = [wrap(str(value), width - 12, size, font_bold)
                   for value, width in zip(row, widths)]
        height = max(minimum, max(len(lines) for lines in wrapped) * leading + 12)
        page.draw_line((x, y), (x + sum(widths), y), color=GRAY, width=0.55)
        cx = x
        for lines, width in zip(wrapped, widths):
            for line_index, line in enumerate(lines):
                write(page, cx + 6, y + 10 + size + line_index * leading, line,
                      size, font_bold)
            cx += width
        y += height
    page.draw_line((x, y), (x + sum(widths), y), color=GRAY, width=0.55)
    return y


def flow_box(page, rect, title, detail, fill):
    page.draw_rect(rect, color=GREEN, fill=fill, width=0.9, radius=0.1)
    title_size = 11
    tx = (rect.x0 + rect.x1 - BOLD.text_length(title, fontsize=title_size)) / 2
    write(page, tx, rect.y0 + 19, title, title_size, True, DARK)
    lines = wrap(detail, rect.width - 16, 9.1)
    for idx, line in enumerate(lines):
        sx = (rect.x0 + rect.x1 - REGULAR.text_length(line, fontsize=9.1)) / 2
        write(page, sx, rect.y0 + 35 + idx * 12, line, 9.1, color=DARK)


def arrow(page, x0, y0, x1, y1):
    page.draw_line((x0, y0), (x1, y1), color=GRAY, width=1.25)
    if y1 > y0:
        page.draw_line((x1 - 4, y1 - 5), (x1, y1), color=GRAY, width=1.25)
        page.draw_line((x1 + 4, y1 - 5), (x1, y1), color=GRAY, width=1.25)


def terminal_image(title, lines, path):
    width = 1360
    height = 72 + len(lines) * 42 + 22
    image = Image.new("RGB", (width, height), (20, 25, 32))
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 0, width, 61), fill=(45, 52, 62))
    for x, color in ((27, (245, 96, 89)), (54, (250, 190, 74)), (81, (78, 196, 106))):
        draw.ellipse((x - 8, 21, x + 8, 37), fill=color)
    title_font = ImageFont.truetype(BOLD_PATH, 26)
    mono = ImageFont.truetype(MONO_PATH, 24)
    draw.text((115, 17), title, font=title_font, fill=(240, 243, 247))
    for index, line in enumerate(lines):
        draw.text((30, 77 + index * 42), line, font=mono, fill=(225, 235, 242))
    image.save(path)
    return path


def evidence_images():
    starts = []
    for entry in DATA:
        first = entry["startup"][0].split(" : ", 1)[-1]
        second = entry["startup"][1].split(" : ", 1)[-1]
        starts.extend([f"{entry['service']:<20} {first}", f"{'':20} {second}"])
    # Each line is an excerpt from evidence.json; no status is invented.
    startup = terminal_image("Journaux de démarrage - extraits", starts, EVIDENCE / "startup-capture.png")
    checks = []
    for entry in DATA:
        port = entry["port"]
        result = entry["responses"]["health"]
        checks.append(f"GET 127.0.0.1:{port}/actuator/health  ->  {result['http']} {result['body']}")
    checks.append("GET .../actuator/health/liveness, /readiness  ->  200 UP (4 services)")
    checks.append(f"GET /api/models sans jeton (Gateway)  ->  HTTP {DATA[0]['gateway_denial']}")
    health = terminal_image("Réponses HTTP locales - capture", checks, EVIDENCE / "health-capture.png")
    return startup, health


def add_pipeline(doc):
    page = section_page(doc, "5  Pipeline de réalisation", 6)
    paragraph(page, "Le banc expérimental crée des paires image propre / image bruitée avant de comparer les deux réseaux sur les mêmes entrées. Les mesures sont calculées après export et relecture des PNG.",
              LEFT, 108, RIGHT - LEFT)
    flow_box(page, pymupdf.Rect(124, 169, 471, 226), "PneumoniaMNIST",
             "624 sources de test, images 64 × 64 en niveaux de gris", (0.91, 0.95, 0.99))
    arrow(page, PAGE_W / 2, 226, PAGE_W / 2, 248)
    flow_box(page, pymupdf.Rect(124, 251, 471, 310), "Ajout de bruit gaussien",
             "sigma 15 et 25 à l'entraînement ; 50 réservé au test", (0.96, 0.97, 0.91))
    page.draw_line((PAGE_W / 2, 310), (PAGE_W / 2, 329), color=GRAY, width=1.25)
    page.draw_line((178, 329), (417, 329), color=GRAY, width=1.25)
    arrow(page, 178, 329, 178, 344)
    arrow(page, 417, 329, 417, 344)
    flow_box(page, pymupdf.Rect(84, 347, 272, 415), "DnCNN-lite",
             "Prédit le bruit résiduel à soustraire de l'entrée", (0.91, 0.96, 0.94))
    flow_box(page, pymupdf.Rect(323, 347, 511, 415), "U-Net-lite",
             "Produit directement l'image restaurée", (0.91, 0.96, 0.94))
    page.draw_line((178, 415), (178, 438), color=GRAY, width=1.25)
    page.draw_line((417, 415), (417, 438), color=GRAY, width=1.25)
    page.draw_line((178, 438), (417, 438), color=GRAY, width=1.25)
    arrow(page, PAGE_W / 2, 438, PAGE_W / 2, 455)
    flow_box(page, pymupdf.Rect(124, 458, 471, 517), "Images restaurées",
             "PNG de sortie alignés sur la même source propre", (0.96, 0.96, 0.97))
    arrow(page, PAGE_W / 2, 517, PAGE_W / 2, 540)
    flow_box(page, pymupdf.Rect(124, 543, 471, 606), "Évaluation",
             "PSNR et SSIM à maximiser ; MSE à minimiser ; cartes d'erreur", (0.97, 0.94, 0.89))
    write(page, 143, 631, "Figure 1 : Pipeline expérimental de restauration et d'évaluation", 10)
    paragraph(page, "Protocole : trois graines (17, 29, 43), trois intensités de bruit (15, 25, 50) et mêmes images pour les deux modèles. Le niveau 50 mesure la généralisation hors intensités vues à l'entraînement.",
              LEFT, 660, RIGHT - LEFT, size=10.4, leading=14)


def add_spring_evidence(doc, startup, health):
    page = section_page(doc, "6  Preuves du socle Spring Boot", 7)
    paragraph(page, "Les quatre JAR ont été exécutés sur des ports libres lors du contrôle local. Le tableau rappelle leurs ports configurés par défaut ; les captures montrent les ports temporaires effectivement utilisés.",
              LEFT, 107, RIGHT - LEFT, size=10.8, leading=14)
    table(page, ("Module", "Port par défaut", "Rôle du socle"), [
        ("api-gateway", "8080", "Routage et filtre de sécurité"),
        ("image-service", "8081", "Processus Java et Actuator"),
        ("restoration-service", "8082", "Processus Java et Actuator"),
        ("comparison-service", "8083", "Processus Java et Actuator"),
    ], LEFT, 150, [158, 103, 190], size=9.3, leading=11.4, minimum=25)
    page.insert_image(pymupdf.Rect(72, 308, 523, 475), filename=str(startup))
    write(page, 129, 490, "Figure 2 : Extraits des journaux de démarrage capturés", 9.6)
    page.insert_image(pymupdf.Rect(72, 513, 523, 653), filename=str(health))
    write(page, 132, 668, "Figure 3 : Réponses HTTP relevées pendant le contrôle local", 9.6)
    paragraph(page, "Exemple d'API fonctionnelle : GET /actuator/health renvoie HTTP 200 et un JSON contenant status = UP. Sur la Gateway, GET /api/models sans jeton renvoie HTTP 403. Ces réponses prouvent le socle et le filtre, pas encore les opérations métier.",
              LEFT, 687, RIGHT - LEFT, size=10.4, leading=13.4)


def add_tests(doc):
    page = section_page(doc, "7  Tests, résultats et limites", 8)
    paragraph(page, "Chaque contrôle ci-dessous sépare la méthode utilisée, l'observation obtenue et ce qui reste hors de sa portée.",
              LEFT, 108, RIGHT - LEFT, size=10.8, leading=14)
    rows = [
        ("Build Maven", "mvn verify avec Java 21 et Maven 3.9.12", "Succès ; quatre JAR exécutables.", "Ne couvre pas les API métier ni les dépendances externes."),
        ("Démarrage", "Lancement des quatre JAR sur ports libres.", "Les quatre applications affichent Started.", "Sans PostgreSQL, RabbitMQ ni FastAPI."),
        ("Sondes HTTP", "health, liveness et readiness sur chaque service.", "12 réponses HTTP 200 avec status UP.", "Vérifie les processus Java, pas un parcours métier complet."),
        ("Sécurité Gateway", "GET /api/models sans Bearer JWT.", "Requête refusée : HTTP 403.", "Validation OIDC réelle et autorisation métier à intégrer."),
        ("Contrats et diagrammes", "Validation du design et des contrats.", "21 opérations, 21 sources UML, 3 BPMN, 2 événements.", "Décrit la cible ; ne prouve pas son implémentation."),
        ("Évaluation ML", "624 images, 3 graines, sigma 15/25/50.", "U-Net en tête sur PSNR, SSIM, MSE.", "Banc 2D pédagogique ; inférence REST non intégrée."),
    ]
    bottom = table(page, ("Contrôle", "Méthode", "Résultat observé", "Limite"), rows,
                   LEFT, 153, [90, 124, 109, 128], size=9.0, leading=11.3, minimum=35)
    assert bottom < 690, bottom
    write(page, LEFT, bottom + 31, "Lecture des résultats", 11, True)
    paragraph(page, "Le démarrage et les sondes confirment que le socle Java est exécutable. Les métriques confirment la comparaison hors ligne des modèles. Aucun de ces contrôles ne démontre encore le scénario utilisateur import → restauration → comparaison dans les microservices.",
              LEFT, bottom + 42, RIGHT - LEFT, size=10.5, leading=14)


def add_status(doc):
    page = section_page(doc, "8  Réalisé et restant à développer", 9)
    paragraph(page, "Le bilan suivant distingue les artefacts et comportements vérifiés des composants nécessaires à la démonstration complète.",
              LEFT, 108, RIGHT - LEFT, size=10.8, leading=14)
    rows = [
        ("Socle Java", "Quatre modules Maven compilés ; applications démarrées ; Actuator UP.",
         "Contrôleurs et services métier pour importer, restaurer et comparer."),
        ("Images", "PneumoniaMNIST préparé pour l'expérimentation ; paires propres/bruitées produites.",
         "API d'import, validation, propriété, PostgreSQL et stockage PNG privé."),
        ("Modèles IA", "DnCNN-lite et U-Net-lite entraînés et évalués ; résultats et figures archivés.",
         "Bundles approuvés, registre de versions et service FastAPI d'inférence."),
        ("Comparaison", "PSNR, SSIM, MSE, latence et cartes d'erreur calculés hors ligne.",
         "Jobs, historique et comparaison avec ou sans référence via API REST."),
        ("Distribution", "Routes Gateway configurées ; requête sans jeton refusée ; contrats documentés.",
         "OIDC opérationnel, RabbitMQ/workers, interface et Docker Compose."),
        ("Validation", "mvn verify, contrôle de démarrage et validation de la conception réussis.",
         "Tests REST de bout en bout avec bases, broker, IA et interface intégrés."),
    ]
    bottom = table(page, ("Volet", "Déjà réalisé", "À terminer"), rows,
                   LEFT, 153, [91, 177, 183], size=9.45, leading=12.2, minimum=61)
    assert bottom < 695, bottom
    write(page, LEFT, bottom + 33, "Prochain jalon", 11, True)
    paragraph(page, "Livrer puis tester le parcours complet : import d'une image, lancement d'une restauration versionnée et comparaison de sa sortie avec une référence compatible. Ce jalon dépend des API métier, du stockage, de RabbitMQ et du service IA.",
              LEFT, bottom + 44, RIGHT - LEFT, size=10.5, leading=14)


def extend_contents(doc):
    page = doc[1]
    fonts(page)
    entries = [
        ("5  Pipeline de réalisation", "6", 6),
        ("6  Preuves du socle Spring Boot", "7", 7),
        ("7  Tests, résultats et limites", "8", 8),
        ("8  Réalisé et restant à développer", "9", 9),
    ]
    for idx, (label, number, target) in enumerate(entries):
        y = 282 + idx * 18
        write(page, LEFT, y, label, 11, color=BLUE)
        write(page, RIGHT - REGULAR.text_length(number, fontsize=11), y, number, 11)
        start = LEFT + REGULAR.text_length(label, fontsize=11) + 6
        page.draw_line((start, y - 2), (RIGHT - 16, y - 2), color=GRAY,
                       dashes="[1 3] 0", width=0.4)
        page.insert_link({"kind": pymupdf.LINK_GOTO,
                          "from": pymupdf.Rect(LEFT, y - 13, RIGHT, y + 3), "page": target})


def main():
    assert len(DATA) == 4
    assert all(all(entry["responses"][key]["http"] == 200 and
                   json.loads(entry["responses"][key]["body"])["status"] == "UP"
                   for key in ("health", "liveness", "readiness")) for entry in DATA)
    assert DATA[0]["gateway_denial"] == 403
    startup, health = evidence_images()
    doc = pymupdf.open(BASE)
    assert len(doc) == 6
    add_pipeline(doc)
    add_spring_evidence(doc, startup, health)
    add_tests(doc)
    add_status(doc)
    extend_contents(doc)
    doc.set_metadata({**doc.metadata, "title": "MedRestore Smart - Rapport de réalisation complet"})
    temporary = OUTPUT.with_name(OUTPUT.stem + "-staged.pdf")
    doc.save(temporary, garbage=4, deflate=True)
    temporary.replace(OUTPUT)
    print(OUTPUT.resolve())


if __name__ == "__main__":
    main()
