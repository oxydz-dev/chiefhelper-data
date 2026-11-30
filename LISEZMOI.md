# Données en ligne de Chief Helper

Ce dossier est publié sur Internet (GitHub Pages). L'appli le lit au démarrage
(au plus toutes les 6 heures) et remplace ses données intégrées si c'est plus récent.

## Mettre à jour un contenu (ex. ajouter un code cadeau)
1. Modifie le fichier (`content.json`, `events_guide.json` ou `game_data.json`).
2. Dans `manifest.json`, augmente de 1 la `version` de ce fichier.
3. Envoie les changements sur GitHub (commit + push). C'est tout.

## Règles
- Le fichier doit rester un JSON valide, sinon l'appli l'ignore (vérifie sur jsonlint.com).
- `content.json` doit garder la clé `codes`, `events_guide.json` la clé `events`,
  `game_data.json` la clé `heroes`.
- `min_app` : numéro de version minimum de l'appli (versionCode) qui sait lire le fichier.
  Utile seulement si tu changes la structure du fichier.
- Quand tu publies une nouvelle version de l'appli avec des fichiers à jour dans `assets/`,
  mets aussi à jour `app/src/main/assets/data_versions.json` avec les mêmes numéros.
