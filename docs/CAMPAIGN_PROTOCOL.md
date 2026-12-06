# Recherche de taux et répétitions longues

Campagne : `runs/campaign-20261203-01/`, déclarée le 3 décembre 2026 avant l'exécution des nouveaux essais. Le test et le bruit 50 restent exclus de toute sélection.

## Plan déclaré

1. Comparer `1e-3` et `3e-4` à seed 17, 20 époques, batch 64, sur les trois réseaux. L'essai `1e-3` terminé dans `runs/pilot-20261203-01/` est conservé, avec copie de ses sources initiales. Les architectures, primitives de données et métriques doivent avoir les mêmes empreintes; seuls le taux et les ajouts de configuration/reprise du programme d'entraînement diffèrent. Le programme vérifie ces invariants et le nombre d'époques de chaque essai.
2. Retenir pour chaque architecture le taux dont le meilleur checkpoint a la plus faible MSE de restauration validation avant quantification. Une égalité conserve l'essai initial `1e-3`. Les deux essais et leurs résultats restent publiés, sans sélection par le test.
3. Écrire `selection.json` et son empreinte avant de commencer les entraînements longs. Le filtre gaussien conserve sigma=1 pixel, réglé sur la validation du pilote.
4. Repartir de zéro pour chaque réseau aux seeds 17, 29 et 43, avec un maximum de 100 époques. Optimiseur, scheduler, batch, clipping et prétraitement restent ceux du protocole. L'arrêt anticipé utilise patience 15 et amélioration minimale de MSE de `1e-6`. Le meilleur checkpoint d'inférence est néanmoins le minimum exact de MSE validation, une égalité conservant le plus ancien.
5. Produire des métriques de validation après export PNG sur chaque seed et une synthèse de variabilité entre les trois runs, avant toute évaluation finale sur test.

Chaque seed contrôle initialisation, shuffle et bruit synthétique. Les modèles d'un même run reçoivent les mêmes paires et le même ordre. Les trois runs ont des réalisations de bruit différentes; leur variabilité combine donc initialisation, ordre et bruit, et n'est pas une étude isolée de l'initialisation.

## Arrêt anticipé et reprise

L'ancre d'arrêt anticipé est le dernier score ayant amélioré l'ancre d'au moins `1e-6`. De petites améliorations successives peuvent ainsi s'accumuler pour réinitialiser la patience. Le minimum exact utilisé pour choisir les poids reste distinct. L'ancre, le compteur et tous les états RNG sont sauvegardés à chaque époque; relancer un run déjà arrêté ne relance pas son entraînement.

Les dix tests ont passé avant lancement, notamment une interruption/reprise exacte sur CPU et un cas synthétique vérifiant le cumul des petites améliorations, l'arrêt après 15 époques de stagnation et la persistance de l'arrêt.

## Exécution

Depuis `MedRestore/` sous PowerShell :

```powershell
..\medvision\.venv-seg\Scripts\python.exe -u -c "import sys,pathlib,runpy; sys.path.insert(0,str(pathlib.Path('.venv/Lib/site-packages').resolve())); sys.argv=['campaign','--output','runs/campaign-20261203-01']; runpy.run_module('ai.training.campaign',run_name='__main__')"
```

Une reprise utilise la même commande et les mêmes sources. Un changement de déclaration/configuration/source refuse la reprise dans le même dossier. Les fichiers sous `source-snapshot/` conservent les sources utilisées. Le runtime CUDA réutilise l'environnement existant et les paquets numériques locaux, avec chemins et versions consignés; il n'est pas totalement isolé. Les modèles de segmentation ne sont pas utilisés.

Les checkpoints restent non approuvés. Les résultats et courbes ne doivent être annoncés comme terminés qu'après l'exécution et la vérification des neuf runs longs.
