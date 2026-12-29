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
│       ├── brief.py          # résumé du dashboard pour Claude (cockpit.md)
│       ├── sync.py           # point d'entrée de la synchro
│       ├── sync_state.py     # une seule synchro à la fois, résultat de la dernière
│       ├── nightly.py        # synchro automatique (tâche planifiée)
│       ├── dashboard.py      # lance le dashboard (compile web/ au besoin)
│       ├── server.py         # serveur local, ouvert au réseau local si le téléphone est autorisé
│       ├── mobile.py         # copie en lecture seule publiée sur Cloudflare (consultation hors de chez soi)
│       ├── watch.py          # séances du plan envoyées sur la montre (Garmin Connect)
│       ├── windows.py        # fenêtre dédiée, icône du bureau, démarrage avec la session, pare-feu
│       └── api/              # API locale FastAPI : un module par page du dashboard
└── Data/              # données et infos sensibles, hors git
    ├── garmin.db          # base SQLite (activités + santé)
    ├── dashboard.json     # réglages du dashboard (courses, objectifs, accès du téléphone)
    ├── plan/              # plan d'entraînement et fiches de renfo (déposés à la main), suivi des séances
    ├── fit/               # fichiers .fit d'origine
    ├── logs/              # journaux de la synchro et du dashboard
    ├── mobile.json        # nom du Worker Cloudflare de la copie pour le téléphone (facultatif)
    ├── mobile/            # dernière copie fabriquée et sa configuration de publication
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
compacts sur la course à pied : `LISEZMOI.md`, `cockpit.md` (`splinter.brief` : résumé des pages Cockpit,
Santé et Plan, mêmes chiffres qu'à l'écran), `guide_cockpit.md` (explication des calculs, du niveau et des paliers), `courses.csv`, `tours.csv` (tous les tours de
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

- **Cockpit** — où j'en suis, en moyennes sur plusieurs semaines : forme du jour, radar comparé à moi-même
  (il y a un mois, il y a un an ou mon record, valeurs réelles et écarts, repliés sur téléphone), zone de
  fraîcheur, courbe du niveau sur 1 mois, 6 mois, 1 an ou depuis le début, « Toi contre toi » (mon fond face
  à celui de l'an dernier aux mêmes dates, duel de la semaine, bilan de l'année), sorties de la semaine,
  prochaines missions. Une alerte sérieuse de la sentinelle (page Santé) s'affiche en tête, et met un point
  orange sur Santé dans le menu.
- **Plan** — le plan d'entraînement en cours, semaine par semaine, qui se remplit tout seul : chaque séance
  prévue est rapprochée de la sortie Garmin correspondante (FC et D+ comparés aux seuils du plan),
  les séances manquées et les sorties hors plan sont signalées. Une séance se corrige d'un clic (faite, pas
  faite, rattachée à une autre sortie), une sortie peut rester hors plan, une séance non prévue s'ajoute.
  En tête : séances du jour, prochaine séance, feu du matin (récupération comparée aux seuils du plan) et
  volume prévu / fait par semaine ; en bas, les allures et les règles du plan.
- **Lanceur de renfo** (depuis le Plan) — la séance de renforcement de la semaine, exercice par exercice :
  explication, points d'attention, charge et séries prévues pour la semaine, et un mannequin 3D qui répète
  le mouvement au tempo de la fiche (glisser pour tourner autour, ralenti, muscles sollicités en orange).
  Séries à cocher, minuteur de récupération et de gainage (bip et vibration), écran gardé allumé ; à la fin,
  la séance est cochée dans le plan. Fonctionne aussi sur le téléphone.
- **Odyssée** — tout ce qui a été fait : chaque sortie sur une double hélice, totaux, 21 paliers de niveau
  (Mortels, Héros, Dieux, Titans puis le sommet, de Sisyphe à Ouranos, chacun avec son histoire au survol ;
  palier du jour selon le niveau actuel, record débloqué pour toujours), distance reportée sur le globe,
  années comparées, médailles, records.
- **Évolution** — la progression : radar semaine par semaine (curseur, boutons et flèches du clavier),
  insigne de chaque palier à la date où il a été atteint, avant / maintenant, FC à allure fixe, distance par battement, Fond / Fatigue / Fraîcheur, VO2max, volume,
  âge de forme, liens mesurés entre sommeil, charge et performance.
- **Missions** — chaque sortie en relief sur une carte 3D (cœur, allure, pente, altitude), lecture de la
  sortie avec tableau de bord (FC, allure, pente, distance, temps) à ×0,25, ×0,5, ×1 ou ×2, profil,
  kilomètres, zones cardiaques ; les autres sorties sur le même parcours, rejouées en parallèle et
  comparées montée par montée ; toutes les sorties avec recherche.
- **Territoire** — toutes les sorties sur une seule carte : passages, dénivelé, cœur, cases de 200 m
  explorées ; l'histoire se rejoue dans le temps.
- **Santé** — le très court terme : la dernière nuit et six compteurs (HRV, FC repos, stress, sommeil, énergie
  au réveil, fraîcheur), chacun avec sa valeur du jour, sa moyenne sur 7 jours, l'écart avec ma normale et la
  tendance ; la sentinelle, qui surveille sept constantes et ne montre que celles qui se dégradent (un simple
  signal, pas un avis médical) ; horloge du sommeil, dette de la semaine, régularité des horaires et
  14 dernières nuits ; calendrier des six dernières semaines, coloré selon la récupération, avec le détail
  heure par heure de chaque journée. En bas, la seule partie long terme : les constantes depuis le premier jour.

Dans Missions, l'étoile met une sortie en avant comme course et le crayon la renomme. Les objectifs
s'ajoutent et se modifient depuis le Cockpit. Ces réglages sont gardés dans `Data/dashboard.json`.

Le plan et les fiches de renfo sont des fichiers JSON déposés dans `Data/plan/` : `plan.json` (date de début,
semaines et séances, allures, règles, seuils des contrôles ; format décrit en tête de
`splinter/api/plan.py`) et `renfo.json` (exercices avec étapes, charges et séries par semaine, séances qui
les enchaînent). Sans eux, la page Plan l'indique simplement. Les corrections, les séances ajoutées et les séances
terminées dans le lanceur sont enregistrées dans `Data/plan/suivi.json`.

### Calculs

- **Charge** : TRIMP de Banister, depuis la FC seconde par seconde. Fond = moyenne pondérée sur 42 jours,
  Fatigue = sur 7 jours, Fraîcheur = Fond − Fatigue.
- **Radar** : 0 = mes 5 % de semaines les plus faibles, 100 = mes 5 % les meilleures (fenêtres de 4 à 8
  semaines). L'échelle est figée une fois pour toutes (clé `scale.axes` de `Data/dashboard.json`, enregistrée
  dès 26 semaines de données) : battre son record donne plus de 100, sans changer ce que valaient les jours
  passés. Supprimer `scale.axes` recalcule l'échelle sur tout l'historique.
- **Niveau** : le chemin vers un objectif long terme. Sur chaque axe, 0 = le même plus bas niveau,
  200 = la valeur visée, enregistrée dans `scale.goal` (`{"label", "axes": {"fond", "volume", "grimpe",
  "vo2", "moteur", "coeur", "hrv", "sommeil"}}`) ; sans objectif, 200 = deux fois l'écart entre mes pires et
  mes meilleures semaines. Moyenne pondérée : endurance 24 %, volume et dénivelé 22 % chacun, VO2max et
  rendement 10 %, FC repos, HRV et sommeil 4 %. Linéaire, un palier tous les 10 points. Les notes de FC repos,
  HRV et sommeil plafonnent à 200, les autres peuvent dépasser. Changer un poids recalcule tout l'historique.
- **Zones de fraîcheur** : sous −30 surcharge, −30 à −10 construction, −10 à 0 entretien, 0 à +10 prêt à
  courir, +10 à +15 repos, au-delà désentraînement.
- **Même parcours** : sorties dont le tracé, rééchantillonné, reste en moyenne à moins de 120 m de celui de
  la sortie, départ et arrivée à moins de 400 m, distance à 12 % près. Elles sont comparées par montée, ou par
  tiers du parcours quand il n'y en a pas.
- **Ma normale** (page Santé) : la médiane des 60 jours qui précèdent la semaine en cours, avec sa dispersion
  habituelle. La semaine en cours n'en fait pas partie, pour qu'une dérive ne s'y fonde pas.
- **Sentinelle** : deux niveaux, « à surveiller » et « sérieux ». HRV, FC repos et stress sont jugés sur leur
  moyenne de 7 jours (HRV −4,5 puis −7 ms, FC repos +2,5 puis +4 bpm, stress +5 puis +8, ou 0,8 puis 1,3 fois
  la dispersion si c'est plus) ; le sommeil sur la dette des 7 dernières nuits (5 h puis 7 h) ; la nuit sur ses
  capteurs (température +0,6 °C, respiration +1/min, SpO2 −2 points, FC repos +4 bpm, HRV −15 %, ou 2,5 fois la
  dispersion si c'est plus). Une dérive légère doit durer deux jours. Deux capteurs écartés la même nuit donnent
  une alerte ; trois la rendent sérieuse, tout comme trois alertes en même temps.
- **Besoin et dette de sommeil** : besoin = durée médiane des nuits notées 80 et plus sur 90 jours, entre 7 et
  9 h ; dette = ce qui manque sur les 7 dernières nuits.
- **Récupération** (calendrier) : note de 0 à 100, HRV de la nuit 40 %, score de sommeil 35 %, calme de la
  journée 25 %. Pour la HRV et le stress, 60 = ma normale, et 20 points par dispersion.
- **FC à allure fixe, distance par battement** : mesurées sur le plat, entre la 5e et la 60e minute ; la FC
  est ramenée à 15 °C.
- **Terrain** : selon le D+ par kilomètre (plat sous 10 m, montagne à partir de 25 m), sans tenir compte
  du type « course » ou « trail » choisi sur la montre.
- **Rapprochement des séances** : semaine par semaine, chaque sortie va au plus à une séance prévue (et chaque
  séance à une sortie), au meilleur total : décalage d'au plus deux jours, durée entre 0,45 et 2,2 fois la
  durée prévue. Une séance de renfo est faite quand elle est terminée dans le lanceur ou qu'une activité de
  renforcement est enregistrée dans la semaine. Une correction faite à la main passe toujours avant.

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

### Hors de chez soi (copie en ligne)

Après chaque synchro réussie, `splinter.mobile` fabrique une copie en lecture seule du dashboard (l'interface
plus toutes les réponses de l'API figées en fichiers JSON) et la publie sur un Worker Cloudflare (fichiers
statiques, offre gratuite ; seuls les fichiers modifiés sont renvoyés). Sur la copie, l'en-tête affiche sa
date et les modifications (plan, courses) sont refusées.

La copie contient toutes les données : **le Worker doit être protégé par Cloudflare Access** avant la
première publication (Worker → Domains → Cloudflare Access, portée *All traffic*, accès limité au compte).
Mise en place, une fois :

1. Node.js 22.19 ou plus, puis `npx wrangler@4 login` (dans un dossier sans `package.json`, sinon wrangler
   propose de configurer le projet).
2. Créer le Worker et activer Access sur toute son adresse `*.workers.dev`.
3. Écrire son nom dans `Data/mobile.json` : `{"project": "<nom du Worker>"}`. Sans ce fichier, rien n'est publié.
4. `python -m splinter.mobile` publie tout de suite ; ensuite, chaque synchro republie
   (`python -m splinter.sync --no-mobile` pour s'en passer, `python -m splinter.mobile --no-deploy` pour
   seulement fabriquer la copie dans `Data/mobile/site`).

Sur le téléphone, la copie s'installe comme une application (icône, plein écran) : menu ⋮ puis « Ajouter à
l'écran d'accueil » dans Chrome, Partager puis « Sur l'écran d'accueil » dans Safari.

### Fonds de carte

Les cartes utilisent [OpenFreeMap](https://openfreemap.org) (données OpenStreetMap) et les altitudes de
[Terrain Tiles](https://registry.opendata.aws/terrain-tiles/) (AWS), sans compte ni clé. Ces serveurs voient
la zone affichée, jamais les tracés. Sans Internet, seul le fond de carte disparaît.

### Développement

Lancer le dashboard avec `--no-browser`, puis `npm run dev` dans `web/` (http://localhost:5173) pour le
rechargement à chaud.

## Séances sur la montre

`splinter.watch` envoie une séance du plan dans Garmin Connect, avec ses répétitions, et la pose au calendrier à sa
date ; la montre la reçoit à sa prochaine synchro. C'est la seule partie de Splinter qui écrit dans Garmin
Connect, et seulement à la demande. Le découpage des séances est dans `Data/plan/montre.json` (format en tête
de `splinter/watch.py`).

```
.\.venv\Scripts\python -m splinter.watch s2-mer          # affiche le découpage, n'envoie rien
.\.venv\Scripts\python -m splinter.watch s2-mer --send   # crée ou met à jour la séance
```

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
