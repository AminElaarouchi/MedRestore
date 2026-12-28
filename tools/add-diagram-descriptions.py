"""Add explanatory reading notes to every figure in the conception report."""

from pathlib import Path
import re

import pymupdf


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "output/pdf/MedRestore_Conception_Style_OliveSmart.pdf"
OUTPUT = ROOT / "output/pdf/MedRestore_Conception_Style_OliveSmart_Descriptions_Detaillees.pdf"
FONT = "C:/Windows/Fonts/calibri.ttf"
BOLD = "C:/Windows/Fonts/calibrib.ttf"
GREEN = (0.094, 0.451, 0.275)

# Figure order follows the report's table of figures.
DESCRIPTIONS = [
    "Cette architecture cible place l'API Gateway devant trois services Spring Boot, chacun responsable de ses données. Les demandes longues passent par RabbitMQ vers des workers, tandis que FastAPI charge les modèles DnCNN et U-Net pour l'inférence. Les bases PostgreSQL et le volume PNG sont séparés par responsabilité.",
    "Le diagramme réunit les fonctions visibles par l'utilisateur : importer une image, sélectionner un modèle, demander une restauration et comparer les résultats. Il distingue aussi les actions de l'exploitant, qui surveille la disponibilité du système et contrôle les bundles de modèles approuvés.",
    "L'import commence par le dépôt d'un fichier et son passage dans la Gateway, qui vérifie le jeton. Le service Image contrôle ensuite le format, la taille et la clé d'idempotence, puis normalise le contenu en PNG et enregistre ses métadonnées. Une entrée invalide suit la branche de rejet.",
    "Le processus de restauration sépare l'acceptation de la demande de son exécution. Après vérification de l'image et du modèle, le service crée un job QUEUED et répond 202 ; RabbitMQ transmet le travail au worker, qui récupère le PNG et appelle l'IA. Le job se termine par SUCCEEDED ou FAILED.",
    "La comparaison commence par la sélection d'une ou deux restaurations et, si disponible, d'une image propre de référence. Le service vérifie leur propriétaire et leur compatibilité avant de créer un travail asynchrone. Avec référence, le worker calcule PSNR, SSIM, MSE et cartes d'erreur ; sans elle, l'observation reste visuelle.",
    "Ces cas d'utilisation définissent la Gateway comme point d'entrée des opérations publiques. Elle reçoit les requêtes de l'utilisateur, valide le Bearer JWT avec le fournisseur OIDC et transmet chaque appel au service propriétaire. L'exploitant peut également consulter les sondes de santé de ce point d'entrée.",
    "Le diagramme de classes détaille les éléments envisagés pour la Gateway : application, configuration de sécurité, décodage JWT et définition des routes. Les types de requête et de réponse structurent la propagation du contexte de sécurité. Le traitement des erreurs produit une réponse Problem cohérente pour les clients.",
    "Cette séquence suit une requête envoyée avec un jeton Bearer. La Gateway obtient au besoin les clés publiques OIDC, valide le jeton puis choisit la route et transmet l'appel avec un identifiant de corrélation. Si le jeton est invalide, elle renvoie une erreur ; sinon, elle relaie la réponse du service cible.",
    "La vue interne situe les filtres Spring Security et le suivi de corrélation avant le routeur Gateway MVC. Celui-ci dirige les appels vers les services privés, tandis que le mapper Problem harmonise les erreurs. Actuator expose des sondes distinctes pour l'exploitation et la supervision.",
    "Le service Image gère le cycle de vie des fichiers : import d'une source, lecture des métadonnées et du PNG, puis stockage des images dérivées. Les services Restauration et Comparaison utilisent ses opérations internes pour lire une source, conserver un résultat ou vérifier une référence. Une tâche de rétention traite les données arrivées à expiration.",
    "Les classes cibles séparent l'API de la logique métier : le contrôleur reçoit les requêtes, ImageService vérifie le propriétaire et normalise les images, puis les dépôts conservent les métadonnées. PngStore écrit les octets dans un volume privé. Les entités et la table d'idempotence empêchent les imports répétés incohérents.",
    "La séquence décrit un import avec fichier et clé UUID. ImageService vérifie la demande, produit le PNG canonique, écrit le fichier puis enregistre l'image et la clé d'idempotence avant de répondre 201. Un rejeu identique retourne la ressource existante ; un conflit ou un fichier invalide déclenche une réponse d'erreur.",
    "Cette architecture interne relie ImageController aux DTO, au service métier et au module de validation et normalisation PNG. Les dépôts JPA enregistrent les métadonnées dans image_db, alors que PngStore conserve les fichiers dans un volume privé. Cette séparation évite de stocker les images binaires directement dans la base.",
    "Le service Restauration permet de consulter les modèles disponibles, de créer une prédiction et de suivre son état ou son historique. Il vérifie la source auprès du service Image avant d'accepter un travail. Un worker traite ensuite les jobs acceptés et associe le résultat à la version exacte du modèle choisi.",
    "Les classes cibles décrivent la requête utilisateur, le DTO de prédiction, l'entité de job et la version de modèle. PredictionService vérifie les préconditions et crée le job avec un événement outbox dans une même transaction. Les dépôts gardent l'état et l'historique nécessaires à la reprise et à l'idempotence.",
    "Après la requête POST, le service valide l'image et le modèle puis enregistre le job QUEUED et l'événement outbox avant de répondre 202. L'éditeur publie l'événement dans RabbitMQ ; le worker lit la source, appelle l'IA et stocke la sortie. Selon l'issue, le job passe à SUCCEEDED ou FAILED et peut être consulté par le client.",
    "PredictionController expose les opérations publiques et transmet la logique à PredictionService. Les dépôts PostgreSQL conservent les jobs et l'outbox, tandis que l'éditeur publie les travaux dans RabbitMQ. RestorationWorker utilise des clients internes pour obtenir l'image et appeler l'inférence, puis met à jour l'état du job.",
    "Le service Comparaison reçoit une ou deux restaurations terminées et une référence propre facultative. Il permet de consulter une observation, ses métriques éventuelles et son historique. Le worker vérifie les données fournies par les autres services avant de produire le comparatif demandé.",
    "Les classes cibles représentent la demande de comparaison, l'observation persistée et les résultats calculés. ComparisonService valide le nombre de restaurations, leur propriétaire et la compatibilité avec une référence éventuelle. Les dépôts et l'outbox gardent un état traçable pour le traitement asynchrone.",
    "La séquence vérifie d'abord que les restaurations sont terminées et que la référence, si elle existe, est alignée et compatible. Le service crée une observation QUEUED, répond 202 et publie le travail via RabbitMQ. Le worker produit soit un comparatif avec métriques, soit une observation sans référence ; les erreurs conduisent à FAILED.",
    "L'API de comparaison est séparée du calcul réalisé par ComparisonWorker. La base comparison_db conserve observations et événements outbox ; RabbitMQ livre les travaux acceptés. Des clients internes consultent les prédictions du service Restauration, les images du service Image et les calculs du service IA.",
    "Le service IA fournit les modèles disponibles aux autres services, réalise une restauration avec une version précise et calcule les métriques de comparaison. Il expose aussi ses sondes de santé et charge uniquement des bundles approuvés. Ces opérations sont internes au système et ne constituent pas une API publique de diagnostic.",
    "Les classes cibles séparent les routes FastAPI des traitements numériques. ModelRegistry retrouve un bundle par identifiant, version et empreinte ; BundleLoader vérifie son manifeste avant chargement. InferenceEngine applique le prétraitement et le modèle, tandis que MetricsEngine calcule MSE, PSNR, SSIM et les cartes d'erreur.",
    "Au démarrage, le service vérifie les manifests et empreintes des bundles et indique sa disponibilité. Les services Restauration et Comparaison peuvent lister les modèles, appeler l'inférence ou demander les métriques. Une version inconnue, un format incompatible ou un moteur occupé entraîne une réponse d'erreur explicite.",
    "Les routes FastAPI vérifient les appels internes et convertissent les données avec des DTO Pydantic. Le registre en mémoire et BundleLoader fournissent aux moteurs numériques des modèles approuvés en lecture seule. Le prétraitement partagé garantit que les entrées d'inférence suivent les mêmes conventions que l'entraînement.",
]


def main() -> None:
    doc = pymupdf.open(SOURCE)
    assert len(doc) == 34 and len(DESCRIPTIONS) == 25
    pages = [5, *range(10, 34)]
    for number, (page_index, description) in enumerate(zip(pages, DESCRIPTIONS), 1):
        page = doc[page_index]
        matches = [block for block in page.get_text("blocks")
                   if re.search(rf"Figure\s*{number}\s*:", block[4])]
        assert len(matches) == 1, (page_index + 1, number, len(matches))
        caption_bottom = matches[0][3]
        x0, x1 = 72, page.rect.width - 72
        y0 = caption_bottom + 17
        assert y0 + 90 < page.rect.height - 48, (number, y0)
        page.insert_font(fontname="CalibriDesc", fontfile=FONT)
        page.insert_font(fontname="CalibriDescBold", fontfile=BOLD)
        page.draw_line((x0, y0 - 6), (x1, y0 - 6), color=GREEN, width=0.8)
        page.insert_text((x0, y0 + 6), "Lecture du diagramme", fontname="CalibriDescBold",
                         fontsize=10, color=GREEN)
        rect = pymupdf.Rect(x0, y0 + 15, x1, min(y0 + 96, page.rect.height - 62))
        remaining = page.insert_textbox(rect, description, fontname="CalibriDesc",
                                        fontsize=10.1, lineheight=1.23, color=(0.12, 0.12, 0.12))
        assert remaining >= 0, (number, remaining, description)
    doc.set_metadata({**doc.metadata, "title": "MedRestore Smart - Rapport de conception avec descriptions"})
    doc.save(OUTPUT, garbage=4, deflate=True)
    print(OUTPUT.resolve())


if __name__ == "__main__":
    main()
