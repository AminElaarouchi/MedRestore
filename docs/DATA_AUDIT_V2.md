# Audit exécuté : PneumoniaMNIST+ 224 → 256

Exécuté le 15 décembre 2026 avec `python -m tools.audit_dataset_v2` sur l'archive officielle MedMNIST+ `pneumoniamnist_224.npz`. Ce contrôle prépare la campagne de débruitage 256 × 256 ; **aucun entraînement ni score de modèle v2 n'a encore été produit**.

- URL source : `https://zenodo.org/records/10519652/files/pneumoniamnist_224.npz?download=1`.
- MD5 publié et recalculé : `d6a3c71de1b945ea11211b03746c1fe1`.
- SHA-256 recalculé : `2a6faaca43872b4bcf4154a79625631ab29683b41e265ab7936d0513351fe591`.
- Archive : 214 278 144 octets. Source L uint8 224 × 224 ; cible du protocole L uint8 256 × 256 obtenue par Pillow 11.3.0 avec interpolation bilinéaire.
- Effectifs officiels contrôlés : train 4 708, validation 524, test 624. Après exclusion des doublons exacts inter-partitions **sur les pixels redimensionnés**, effectifs train 4 708, validation 516, test 624. Huit groupes de doublons exacts touchent plusieurs partitions ; leurs indices et empreintes sont dans `data/dataset-manifest-256-v2.json` (ignoré par Git).
- Chargement réel vérifié après audit : train 4 708 exemples à un bruit par époque, validation 2 580 paires fixes (516 × 5 niveaux), test 624 paires à sigma 75. Chaque paire a une forme `[1,256,256]`.
- [Aperçu exécuté des cinq niveaux de bruit de validation](evidence/v2-validation-noise-levels.png), sur une seule image source et seed 17. Son [manifeste de figure](evidence/v2-validation-noise-levels.json) contient l'indice source et l'empreinte du PNG. Cet aperçu ne montre aucune restauration et n'utilise aucune image test.

Le redimensionnement 224 → 256 ne crée pas de détail natif. Les doublons exacts ne permettent pas de conclure à l'indépendance par patient ; aucun identifiant patient n'a été vérifié. Les références MedMNIST restent des cibles pédagogiques, sans prétention clinique.
