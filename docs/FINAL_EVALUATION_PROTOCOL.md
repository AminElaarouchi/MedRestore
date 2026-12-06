# Évaluation finale — règles préalables

Statut : protocole documenté pendant les entraînements longs, **avant toute lecture des scores du test**. Ce fichier ne prouve pas qu'une évaluation finale a été exécutée. Le test reste fermé à ce stade.

Les neuf runs longs sont désormais terminés et vérifiés. Leur [gel final](../runs/campaign-20261203-01/final-freeze.json) fixe U-Net comme recommandation validation et la seed 29 comme checkpoint représentatif de chacun des réseaux DnCNN/U-Net. Les autres répétitions restent incluses dans la future évaluation comparative.

## Gel avant évaluation

1. Terminer et vérifier les neuf runs longs de la campagne déclarée : trois architectures, seeds 17/29/43, plafond 100 époques et arrêt anticipé déclaré. Conserver tous les runs, y compris ceux arrêtés plus tôt ou moins performants.
2. Pour chaque run, conserver le minimum exact de MSE restauration validation avant quantification; égalité : checkpoint le plus ancien. Vérifier hashes des poids, sources, manifeste, configurations, sélection de taux et splits.
3. Pour une recommandation entre les deux réseaux applicatifs imposés, DnCNN et U-Net, retenir celui dont la moyenne des trois meilleures MSE validation est la plus faible. Une égalité exacte privilégie le plus petit nombre de paramètres. Cette recommandation est écrite avant les scores test. Publier aussi les résultats de l'autoencodeur et du filtre comme comparateurs scientifiques.
4. Pour exporter un checkpoint représentatif de chacun des deux réseaux imposés, retenir sa seed médiane selon sa MSE validation; une égalité est départagée par la seed numérique la plus faible. Les trois répétitions de chaque architecture restent évaluées et publiées.
5. Écrire un manifeste de gel avec la décision, les neuf empreintes de poids et les configurations. Les taux sont ceux de `selection.json` et le filtre garde sigma=1 pixel. Aucun score test ne peut modifier ces décisions.

## Entrées et comparaisons

- Utiliser uniquement les 624 sources test conservées par le manifeste audité. Vérifier leurs hashes et les exclusions avant le calcul; aucune adaptation de partition en fonction des résultats.
- Pour chaque seed de run 17/29/43, générer une fois les bruits 15/25/50 avec le même générateur SHA-256/PCG64 et l'époque fixe 0. Enregistrer les PNG bruités et leurs hashes, puis réutiliser exactement ces pixels pour entrée non traitée, filtre, autoencodeur, DnCNN et U-Net.
- Aucun apprentissage ni recherche au bruit 50; son évaluation mesure le comportement au niveau de bruit non vu. Les trois seeds ont des bruits différents mais les cinq sorties d'un même couple seed/source/bruit partagent la même entrée.
- Exécuter les poids gelés en mode eval/inference, avec `gray64-v1`. Exporter les sorties en PNG L uint8 half-up, décoder les PNG, puis calculer `metrics-v1` : MSE, PSNR avec convention d'infini et SSIM configuré. Ne pas utiliser la perte non quantifiée comme score PNG final.

## Statistiques et figures

Publier une ligne par source/bruit/seed/algorithme, soit 28 080 lignes attendues pour cinq sorties, trois bruits et trois runs complets. Inclure identifiants, version/hash des poids, hashes d'entrée/sortie et configuration des métriques. Signaler explicitement toute exécution manquante plutôt que fabriquer une valeur.

Présenter les moyennes, médianes et dispersions entre images par bruit et algorithme. Les comptes de PSNR infinis sont séparés de la moyenne des valeurs finies. Présenter ensuite la variabilité des trois moyennes de run, distincte de la dispersion entre images. Avec trois runs, ne pas présenter l'écart type comme intervalle de confiance.

Les différences entre algorithmes sont appariées par source, bruit et seed. Les trois réalisations d'une même source ne sont pas traitées comme trois patients indépendants. Si des intervalles bootstrap sont calculés sur les différences moyennes, rééchantillonner les identifiants sources en conservant ensemble leurs trois réalisations; préciser qu'il s'agit d'une description de ce benchmark, sans indépendance patient démontrée.

Les exemples fixes sont les premières sources test conservées, aux trois bruits. Les cas difficiles supplémentaires sont sélectionnés par une règle publiée (par exemple les plus fortes MSE de l'architecture gelée), clairement distingués des exemples fixes. Montrer référence/bruitée/restaurées et erreurs absolues sur une échelle commune, sans renormalisation individuelle. Toute figure provient des PNG effectivement évalués.

## Latence et publication

Mesurer séparément forward batch 1 et pipeline complet, avec 10 passages de chauffe, 100 mesures, médiane/P95 et synchronisation CUDA. Consigner appareil, versions, threads et contexte matériel; les durées d'entraînement batch 64 ne sont pas des latences d'inférence.

Après lecture du test, publier les résultats, limites et éventuels échecs. Un nouveau réglage motivé par ces résultats constitue une nouvelle expérience et ne doit pas être présenté comme une évaluation indépendante sur le même test. Aucun gain PSNR/SSIM ne démontre une conservation des détails cliniques ou une efficacité diagnostique.
