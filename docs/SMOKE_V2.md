# Vérification GPU exécutée avant la campagne 256 × 256

Le 15 décembre 2026, l'archive officielle 224 × 224 auditée a été redimensionnée à 256 × 256 et les trois réseaux ont réellement exécuté **une époque chacun** sur le train complet, suivie de la validation aux cinq niveaux 10/15/25/35/50. Le test et le bruit 75 n'ont pas été lus pour cette vérification. Les poids sont des artefacts de vérification, **pas** des modèles candidats ni approuvés pour le service.

Environnement : RTX 2060 6 Go, PyTorch 2.6.0+cu124, CUDA 12.4, batch commun 24, seed 17, Adam 1e-3. Le calcul CUDA a été vérifié sur la carte. Un probe synthétique de forward/backward à batch 24 a observé au maximum 2,28 Go réservés pour l'autoencodeur, 4,56 Go pour DnCNN et 3,02 Go pour U-Net ; le probe ne constitue pas un score de qualité.

| Réseau | Époque exécutée | Durée train + validation | MSE validation avant quantification | Paramètres |
|:--|--:|--:|--:|--:|
| Autoencodeur | 1 | 137,3 s | 0,0010312770 | 106 465 |
| DnCNN-lite | 1 | 102,0 s | 0,0012695579 | 65 569 |
| U-Net-lite | 1 | 170,3 s | 0,0007109778 | 487 009 |

Les sorties exactes et les checkpoints SHA-256 sont dans `runs/smoke-256-v2/` (ignoré par Git). Ces valeurs contrôlent uniquement la chaîne d'entraînement. Aucune comparaison finale PSNR/SSIM/MSE ne découle d'une seule époque. Aux durées de cette vérification, 200 époques × trois seeds × trois réseaux représentent environ **68 heures d'époques train + validation**, avant les métriques PNG et les figures ; cette extrapolation n'est pas une durée mesurée de la campagne complète.
