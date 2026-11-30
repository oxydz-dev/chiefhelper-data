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

## Bot des codes cadeaux
- Toutes les 2 heures, GitHub lance `bot/fetch_codes.py` (onglet **Actions** → « Codes cadeaux »).
- Il lit les sites listés dans `bot/sources.json` et n'ajoute un code que s'il est donné comme actif
  par au moins 2 sites. Il le retire quand plus aucun site ne le donne depuis 4 jours, ou si 2 sites le disent expiré.
- Pour lancer le bot à la main : onglet **Actions** → « Codes cadeaux » → **Run workflow**.
- Pour ajouter un code toi-même et que le bot n'y touche jamais, mets dans `content.json` :
  `{ "code": "MONCODE", "reward": { "fr": "...", "en": "..." }, "expires": "", "manual": true }`
  puis monte la version de `content.json` dans `manifest.json`.
