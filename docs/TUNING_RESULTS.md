# Réglage du taux d'apprentissage exécuté

Le 3 décembre 2026, les trois architectures ont terminé les essais déclarés `1e-3` et `3e-4`, à seed 17 et budget identique de 20 époques. Les paires train/validation et le batch 64 sont identiques entre taux. L'essai initial est conservé dans `runs/pilot-20261203-01/`; le second est dans `runs/campaign-20261203-01/lr-3e-4-seed17/`.

Le critère choisi avant comparaison est la plus faible MSE de restauration sur validation **avant quantification** du meilleur checkpoint. Une égalité conserve l'essai initial. Aucun test ni bruit 50 n'a été évalué.

| Architecture | Meilleure MSE à 1e-3 | Meilleure MSE à 3e-4 | Taux retenu |
|---|---:|---:|---:|
| Autoencodeur | 0,001287158 | 0,001711086 | 1e-3 |
| DnCNN-lite | 0,000915691 | 0,000996278 | 1e-3 |
| U-Net-lite | 0,000799367 | 0,000994339 | 1e-3 |

Les choix sont inscrits dans [`selection.json`](../runs/campaign-20261203-01/selection.json) avant les entraînements longs. Le fichier contient les deux résultats par architecture et les empreintes des fichiers de modèles des essais. Chaque entraînement long enregistre l'empreinte de cette sélection.

Le programme vérifie la seed, le budget, le batch, le manifeste, les empreintes des primitives numériques inchangées et les checkpoints avant de choisir. Le contrôle `python -m tools.check_trainer_compatibility`, exécuté avec le `.venv` CPU, a vérifié l'égalité exacte des poids et MSE entre l'ancien entraîneur et son extension sur un cas contrôlé. Les dix tests de primitives, modèles, reprise et arrêt anticipé ont passé.

Le choix concerne ce budget de validation et ces essais déclarés; il ne prouve pas que le taux retenu serait optimal dans toutes les configurations. Les neuf entraînements longs sont désormais terminés; leur synthèse figure dans [`CAMPAIGN_RESULTS.md`](CAMPAIGN_RESULTS.md).
