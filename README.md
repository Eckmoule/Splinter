# Splinter

Analyse locale de l'historique sportif et santé Garmin Connect : synchronisation, base SQLite, dashboard
animé, export lisible par Claude.

## Organisation

```
Sport/
├── Splinter/          # ce dépôt git (code uniquement)
│   ├── web/                  # interface du dashboard (Vue 3, Vite, ECharts, three.js, MapLibre)
│   ├── scripts/              # création de la tâche planifiée de synchro
│   └── splinter/
│       ├── config.py         # chemins du projet
│       ├── garmin_client.py  # connexion Garmin Connect + base locale
│       ├── activities.py     # synchro des activités et fichiers .fit
│       ├── health.py         # synchro des données santé quotidiennes
│       ├── performance.py    # scores Garmin, records, équipement, détail des dernières nuits
│       ├── intraday.py       # courbes sur 24 h (FC, stress, Body Battery)
│       ├── weather.py        # météo des sorties (relevé Garmin au départ)
│       ├── fit_analysis.py   # analyse seconde par seconde des .fit (km, dérive, charge)
│       ├── tracks.py         # tracés GPS compacts pour les cartes
│       ├── export.py         # export course à pied lisible par Claude
│       ├── sync.py           # point d'entrée de la synchro
│       ├── sync_state.py     # une seule synchro à la fois, résultat de la dernière
│       ├── nightly.py        # synchro automatique (tâche planifiée)
│       ├── dashboard.py      # lance le dashboard (compile web/ au besoin)
│       ├── server.py         # serveur local, ouvert au réseau local si le téléphone est autorisé
│       ├── windows.py        # fenêtre dédiée, icône du bureau, démarrage avec la session, pare-feu
│       └── api/              # API locale FastAPI : un module par page du dashboard
└── Data/              # données et infos sensibles, hors git
    ├── garmin.db          # base SQLite (activités + santé)
    ├── dashboard.json     # réglages du dashboard (courses, objectifs, accès du téléphone)
    ├── fit/               # fichiers .fit d'origine
    ├── logs/              # journaux de la synchro et du dashboard
    ├── SplinterDrive/     # export pour Claude, synchronisé par Google Drive
    └── garmin_tokens/     # jetons de connexion Garmin
```

Le dossier de données peut être déplacé via la variable d'environnement `SPLINTER_DATA`.

## Installation

```
py -3.12 -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
```

## Synchronisation Garmin

```
.\.venv\Scripts\python -m splinter.sync
```

La première fois, le script demande email, mot de passe et code MFA éventuel
(jamais stockés ; seuls les jetons OAuth sont conservés dans `Data/garmin_tokens`).
Les exécutions suivantes ne récupèrent que les nouveautés.

Options :
- `--full` : reparcourir toute la liste des activités
- `--no-fit` : sans télécharger les fichiers .fit
- `--no-health` : activités seulement
- `--no-export` : sans régénérer l'export pour Claude
- `--no-dashboard` : sans les données propres au dashboard (tracés, courbes 24 h, scores)
- `--since AAAA-MM-JJ` : début de l'historique santé (par défaut : première activité)

## Contenu de la base

| Table | Contenu |
|---|---|
| `activities` | une ligne par activité : type, distance, durée, FC, D+… + JSON Garmin complet |
| `daily_health` | une ligne par jour : pas, FC repos, stress, Body Battery, sommeil, HRV, disposition à l'entraînement, charge aiguë/chronique, VO2max, poids |
| `intraday` | une ligne par jour : FC, stress et Body Battery par tranches de 5 min |
| `sleep_detail` | phases, FC et HRV minute par minute des 14 dernières nuits |
| `run_km` | une ligne par kilomètre de chaque sortie course, calculée depuis les .fit |
| `run_laps` | une ligne par tour enregistré par la montre (auto au km, étape de séance, manuel), depuis les .fit |
| `run_fit_metrics` | par sortie : FC et allure par moitié, découplage, FC à allure fixe, efficacité, charge TRIMP |
| `tracks` | tracé de chaque sortie réduit pour les cartes, cases du territoire traversées, temps passé à chaque FC |
| `activity_weather` | météo au départ de chaque sortie (station la plus proche, relevé Garmin) |
| `garmin_series` | scores d'endurance et de côte, temps prédits, âge de forme, par date |
| `profile` | records personnels, chaussures, seuil, profil (dernières valeurs connues) |
| `health_raw` | réponses brutes de l'API santé (par jour et par type), source de `daily_health` |

Garmin archive les courbes sur 24 h après quelques mois et n'accepte qu'une trentaine de rappels par
jour : `intraday` se remplit donc peu à peu, à chaque synchro, du plus récent au plus ancien.

## Export pour Claude

À la fin de chaque synchro, `splinter.export` régénère dans `Data/SplinterDrive` des fichiers
compacts sur la course à pied : `LISEZMOI.md`, `courses.csv`, `tours.csv` (tous les tours de
l'historique), `semaines.csv`, `sante_quotidienne.csv`, et `sorties_recentes/` (un point toutes
les 10 s pour les 10 dernières sorties, les plus anciennes sont supprimées à chaque export).
Ce dossier est synchronisé par Google Drive pour ordinateur, ce qui permet d'en discuter avec
Claude depuis le téléphone. Le plan d'entraînement est déposé à la main dans
`plan_entrainement/` (non généré) ; les anciennes versions rangées dans `plan_entrainement/archives/`
sont supprimées 14 jours après y être apparues (date de première apparition suivie dans
`Data/logs/archives_plan.json`). Lancement seul :

```
.\.venv\Scripts\python -m splinter.export
```

## Dashboard

Créer une fois l'icône « Splinter » du bureau, puis l'ouvrir d'un double-clic :

```
.\.venv\Scripts\python -m splinter.dashboard --install
```

Le dashboard s'ouvre dans sa propre fenêtre (Chrome ou Edge), sans terminal. Son serveur reste ensuite
en arrière-plan, accessible uniquement depuis ce PC (http://localhost:8050). Au premier lancement, ou
quand les sources de `web/` ont changé, l'interface est compilée automatiquement (Node.js requis) ; si le
code Python a changé, le serveur est relancé. Journal : `Data/logs/dashboard.log`.

Options de `python -m splinter.dashboard` (sans option : serveur dans le terminal, Ctrl+C pour arrêter) :
- `--install` : créer l'icône du bureau
- `--stop` : arrêter le serveur en arrière-plan
- `--no-browser` : démarrer sans ouvrir de fenêtre
- `--no-build` : ne pas compiler l'interface
- `--local` : ne jamais écouter sur le réseau local
- `--port 8050`

En haut à droite : date de la dernière synchro réussie (détail au survol), bouton **Mettre à jour**
(lance `splinter.sync` en arrière-plan, les pages se rechargent à la fin), accès du téléphone, et bouton
pour couper les animations. Ouvrir le dashboard ne lance pas de synchro.

### Pages

- **Cockpit** — où j'en suis maintenant : forme du jour, dernière nuit, radar comparé à moi-même, phase
  d'entraînement, constantes du jour, points à travailler, dernières 48 h, prochaines missions.
- **Odyssée** — tout ce qui a été fait : chaque sortie sur une double hélice, totaux, ceintures selon les
  kilomètres, distance reportée sur le globe, énergie de chaque journée, années comparées, paliers, records.
- **Évolution** — la progression : radar semaine par semaine, avant / maintenant, FC à allure fixe, distance
  par battement, Fond / Fatigue / Fraîcheur, VO2max, volume, âge de forme, liens mesurés entre sommeil,
  charge et performance.
- **Missions** — chaque sortie en relief sur une carte 3D (cœur, allure, pente, altitude), survol du
  parcours, profil, kilomètres, zones cardiaques ; objectifs à venir ; toutes les sorties avec recherche.
- **Territoire** — toutes les sorties sur une seule carte : passages, dénivelé, cœur, cases de 200 m
  explorées ; l'histoire se rejoue dans le temps.
- **Santé** — relief des journées (FC, stress ou énergie sur 24 h), constantes depuis le premier jour,
  horloge du sommeil, dernières nuits, semaine type.

Dans Missions, l'étoile met une sortie en avant comme course et le crayon la renomme. Les objectifs
s'ajoutent et se modifient depuis Cockpit ou Missions. Ces réglages sont gardés dans `Data/dashboard.json`.

### Calculs

- **Charge** : TRIMP de Banister, depuis la FC seconde par seconde. Fond = moyenne pondérée sur 42 jours,
  Fatigue = sur 7 jours, Fraîcheur = Fond − Fatigue.
- **Radar et niveau** : 0 = ma pire période, 100 = ma meilleure, depuis le début des données (fenêtres de
  4 à 8 semaines). Aucune norme extérieure.
- **FC à allure fixe, distance par battement** : mesurées sur le plat, entre la 5e et la 60e minute ; la FC
  est ramenée à 15 °C.
- **Terrain** : selon le D+ par kilomètre (plat sous 10 m, montagne à partir de 25 m), sans tenir compte
  du type « course » ou « trail » choisi sur la montre.

### Téléphone

Sur le PC, dans la fenêtre ouverte avec l'icône : bouton téléphone, **Autoriser l'accès**, répondre « Oui »
à la demande de Windows, puis scanner le QR code. Le dashboard est alors accessible sur le même Wi-Fi quand
le PC est allumé.

- Seuls les téléphones qui ont scanné le code peuvent entrer. **Couper l'accès** les déconnecte tous.
- Rien ne passe par Internet, mais la connexion n'est pas chiffrée : à réserver à un réseau de confiance.
- Côté Windows, l'activation ajoute une règle de pare-feu « Splinter (dashboard) » (port 8050, appareils du
  réseau local seulement) et une tâche « Splinter - dashboard » qui démarre le serveur avec la session.
  Couper l'accès supprime la tâche et referme le port. La règle, alors sans effet, peut être retirée depuis
  un terminal administrateur :

```
netsh advfirewall firewall delete rule name="Splinter (dashboard)"
```

### Fonds de carte

Les cartes utilisent [OpenFreeMap](https://openfreemap.org) (données OpenStreetMap) et les altitudes de
[Terrain Tiles](https://registry.opendata.aws/terrain-tiles/) (AWS), sans compte ni clé. Ces serveurs voient
la zone affichée, jamais les tracés. Sans Internet, seul le fond de carte disparaît.

### Développement

Lancer le dashboard avec `--no-browser`, puis `npm run dev` dans `web/` (http://localhost:5173) pour le
rechargement à chaud.

## Synchro automatique

```
powershell -ExecutionPolicy Bypass -File scripts\planifier_synchro.ps1 -Heure 22:00
```

Crée une tâche Windows « Splinter - synchro Garmin » qui lance `splinter.nightly`, sans fenêtre :
- à l'ouverture de session (après un démarrage du PC) ;
- à chaque sortie de veille ;
- chaque soir à l'heure choisie, si le PC est allumé à ce moment-là.

Par défaut la tâche ne réveille pas le PC : les données sont à jour dès qu'il est utilisé. L'option
`-Reveil` fait sortir le PC de veille pour la synchro du soir.

La synchro est ignorée si la dernière réussie date de moins de 6 h (`-IntervalleMin`). Le PC
reste éveillé pendant la synchro puis 3 min pour laisser Google Drive envoyer l'export.
Journal : `Data/logs/sync.log` (source du réveil, nouvelles sorties et nuits récupérées, dates
les plus récentes exportées). Si les jetons Garmin expirent, la tâche échoue (voir le journal) :
relancer une fois `python -m splinter.sync` à la main.
