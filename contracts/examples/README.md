# Exemples de contrat

Les quatre fichiers JSON de ce dossier sont des **fixtures synthétiques** pour vérifier les formes de réponse et les invariants métier. Les identifiants, dates, durées et valeurs numériques ne proviennent d'aucun entraînement ou service exécuté.

- `prediction-succeeded.json` et `prediction-failed.json` montrent les champs présents selon l'état du traitement.
- `observation-no-reference.json` montre une comparaison visuelle réussie avec métriques indisponibles.
- `observation-identical-synthetic-images.json` montre la convention mathématique MSE=0, SSIM=1 et PSNR infini représenté par `psnrDb: null`, `psnrInfinite: true`.

Commande de contrôle structurel : `python tools/validate_contracts.py` depuis la racine `MedRestore`. Cette commande ne valide pas intégralement OpenAPI et ne lance aucun service.
