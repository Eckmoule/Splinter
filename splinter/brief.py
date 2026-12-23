"""Résumé du dashboard pour Claude, réécrit à chaque synchro dans Data/SplinterDrive :
- cockpit.md        l'état du moment
- guide_cockpit.md  comment lire et comprendre ces chiffres (niveau, paliers, seuils)

Mêmes calculs que les pages Cockpit, Santé et Plan (splinter.api) : les chiffres sont ceux de l'écran.

Usage : python -m splinter.brief
"""

from datetime import date, datetime
from pathlib import Path

from splinter.config import EXPORT_DIR

FILE, GUIDE = "cockpit.md", "guide_cockpit.md"
DAYS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
TREND = {"up": "en hausse", "down": "en baisse", "flat": "stable"}
SENTINEL = {None: "pas de mesure récente, état inconnu", 0: "tout est stable", 1: "à surveiller", 2: "sérieux"}
LIGHT = {"ok": "normal", "watch": "à surveiller", "serious": "sérieux", "unknown": "pas assez de mesures"}
WINNER = {"toi": "mieux", "passe": "moins bien", "egal": "égal", None: "-"}
STATUS = {"done": "faite", "missed": "manquée", "skipped": "sautée", "open": "à faire", "upcoming": "à venir"}
RECOVERY_DAYS = 7
FORM_MIN_PARTS = 3       # en dessous, la forme du jour repose sur trop peu de mesures


def _n(v, digits: int = 0, signed: bool = False) -> str:
    return "-" if v is None else f"{v:{'+' if signed else ''}.{digits}f}"


def _hm(seconds) -> str:
    if seconds is None:
        return "-"
    h, m = divmod(round(abs(seconds) / 60), 60)
    return f"{'-' if seconds < 0 else ''}{h} h {m:02d}"


def _clock(minutes) -> str:
    """Heure de coucher ou de lever, en minutes depuis minuit (négatif : la veille)."""
    return "-" if minutes is None else "{} h {:02d}".format(*divmod(round(minutes) % 1440, 60))


def _day(iso: str) -> str:
    return f"{DAYS[date.fromisoformat(iso).weekday()]} {iso}"


def _measure(row: dict, v) -> str:
    """Valeur d'une constante avec son unité (les durées arrivent en secondes)."""
    if v is None:
        return "-"
    return _hm(v) if row["unit"] == "s" else f"{_n(v, row.get('digits', 0))} {row['unit']}".strip()


def _table(head: list[str], rows: list[list]) -> list[str]:
    return ["| " + " | ".join(head) + " |", "|" + "---|" * len(head), *("| " + " | ".join(map(str, r)) + " |" for r in rows)]


def _form(c: dict) -> list[str]:
    i, p, t, best = c["index"], c["phase"], c["tiers"], c["tiers"]["record"]
    out = ["## Aujourd'hui", ""]
    if i and i.get("score") is not None:
        out += [f"Forme du jour : **{i['score']}/100, {i['label']}** (mesures du {i['date']}).", "",
                *(f"- {x['label']} : {x['value']} (note {_n(x['score'])}/100)" for x in i["parts"]), ""]
        if len(i["parts"]) < FORM_MIN_PARTS:
            out += ["Attention : il manque des mesures de la nuit, cette note est peu fiable.", ""]
    else:
        out += ["Forme du jour : pas assez de mesures.", ""]
    if p:
        out += [f"Phase d'entraînement : **{p['label']}**. {p['text']}", "",
                f"- Fond {_n(p['ctl'], 1)} (il y a 4 semaines : {_n(p['ctl_28d'], 1)}), fatigue {_n(p['atl'], 1)}, fraîcheur {_n(p['tsb'], 0, True)}",
                f"- Zone de fraîcheur : {p['zone']['label']} ({p['zone']['span']}), depuis {p['zone']['days']} jours. {p['zone']['text']}", ""]
    out += ["## Niveau", "", f"Niveau **{_n(t['level'], 1)}** sur {_n(c['radar']['top'])}, palier du jour : {t['all'][t['today']]['name']}. "
            f"Record : {_n(best['level'], 1)} le {best['date']} ({t['all'][t['earned']]['name']})."]
    if t.get("climb"):
        out += [f"Prochain palier : {t['all'][t['climb']['index']]['name']} à {t['climb']['level']} (encore {_n(t['climb']['gap'], 1)})."]
    marks, axes = c["radar"]["marks"], c["radar"]["axes"]
    cols = [(name, marks.get(key)) for key, name in (("now", "aujourd'hui"), ("month", "il y a 1 mois"), ("year", "il y a 1 an"))]
    cols = [(name, m) for name, m in [*cols, ("jour du record", c["radar"]["best"])] if m]
    return [*out, "", "Moyennes de 4 à 8 semaines selon le critère, comme sur le radar :", "",
            *_table(["critère", *(name for name, _ in cols)],
                    [["niveau", *(_n(m["level"], 1) for _, m in cols)],
                     *([f"{a['label']} ({a['unit']})" if a["unit"] else a["label"], *(_n(m["values"][k], a["digits"]) for _, m in cols)]
                       for k, a in enumerate(axes))]), ""]


def _health(w: dict) -> list[str]:
    from splinter.api.body import DRIFTS

    se, clock = w["sentinel"], w["clock"]
    out = ["## Santé : aujourd'hui et cette semaine", "",
           "« Normale » : médiane des 60 jours qui précèdent la semaine en cours. Le stress est celui de la veille.", "",
           *_table(["compteur", "date", "valeur", "moyenne 7 jours", "normale", "tendance"],
                   [[x["label"], x["date"], _measure(x, x["value"]), _measure(x, x["week"]), _measure(x, x.get("normal")),
                     TREND.get(x.get("trend"), "-")] for x in w["counters"]]), "",
           "### Sentinelle", "", f"État du {se['date']} : **{SENTINEL[se['level']]}**.", ""]
    for a in se["alerts"]:
        seen = a.get("sensors") or [a]
        mean = " en moyenne sur 7 jours" if a["key"] in DRIFTS else ""
        facts = " ; ".join(f"dette {_hm(x['value'])} sur 7 nuits" if x["key"] == "sleep_s" else
                           f"{x['label']} {_measure(x, x['value'])}{mean}, normale {_measure(x, x['normal'])}" for x in seen)
        out.append(f"- **{a['title']}** ({SENTINEL[a['level']]}) depuis le {a['since']}, {a['days']} j. {facts}. {a['text']}")
    if not se["alerts"]:
        out += [f"- {x['label']} : {LIGHT[x['state']]}" for x in se["lights"]]
    if last := se["last"]:
        out.append(f"- Dernière alerte : du {last['from']} au {last['to']}, {SENTINEL[last['level']]} ({', '.join(last['titles'])})")
    out.append("")
    if clock:
        r, usual = clock.get("regular") or {}, clock.get("regular_before") or {}
        out += ["### Sommeil", "", f"- Dette sur 7 nuits : {_hm(clock['debt_s'])} (négatif : en avance), besoin estimé {_hm(clock['need_s'])} par nuit"]
        for key, label in (("week", "En semaine"), ("weekend", "Le week-end")):
            if x := clock.get(key):
                out.append(f"- {label} : {_clock(x['bed'])} → {_clock(x['wake'])}, {_hm(x['sleep_s'])} en moyenne")
        if r:
            out.append(f"- Régularité : coucher ± {_n(r['bed'])} min (d'habitude {_n(usual.get('bed'))}), "
                       f"lever ± {_n(r['wake'])} min (d'habitude {_n(usual.get('wake'))})")
        out.append("")
    days = [d for d in w["calendar"]["days"] if d.get("score") is not None][-RECOVERY_DAYS:]
    if days:
        out += ["### Récupération, derniers jours", "",
                *_table(["jour", "récupération", "HRV", "sommeil", "score sommeil", "stress", "sortie"],
                        [[_day(d["date"]), f"{d['score']}/100 {d['name']}", _n(d["hrv"]), _hm(d["sleep_s"]), _n(d["sleep_score"]), _n(d["stress"]),
                          f"{_n(d['run']['km'], 1)} km, {_n(d['run']['d_plus'])} m D+" if d["run"] else ""] for d in days]), ""]
    return out


def _running(c: dict) -> list[str]:
    k, u, m, last = c["week"], c["week"]["usual"], c["mirror"], c["last_run"]
    out = ["## Course", "", f"- Semaine du {k['start']} : {k['runs']} sortie(s), {_n(k['km'], 1)} km, {_n(k['d_plus'])} m D+ "
           f"(semaine habituelle : {_n(u['km'], 1)} km, {_n(u['d_plus'])} m D+)"]
    if last:
        out.append(f"- Dernière sortie : {last['name']}, {_day(last['date'])}, {_n(last['km'], 1)} km en {_n(last['minutes'])} min, "
                   f"FC {_n(last['avg_hr'])}, {_n(last['d_plus'])} m D+")
    if m:
        s = m["season"]
        out += [f"- Fond comparé à l'an dernier à la même date : {_n(m['ctl_now'], 1)} contre {_n(m['ctl_then'], 1)}",
                f"- Semaines de {s['year']} contre celles de l'année d'avant : {s['win']} gagnées, {s['draw']} nulles, {s['loss']} perdues", "",
                "Cette semaine contre la même il y a un an :", "",
                *_table(["critère", "maintenant", "il y a un an", "résultat"],
                        [[f"{r['label']} ({r['unit']})", _n(r["now"], r["digits"]), _n(r["then"], r["digits"]), WINNER[r["winner"]]] for r in m["week"]["rows"]])]
    out.append("")
    if c["missions"]:
        out += ["### Prochains objectifs", ""]
        for g in c["missions"]:
            line = f"- **{g['name']}**{' (objectif principal)' if g.get('main') else ''}, {_day(g['date'])}, dans {g['days_left']} jours : {_n(g['distance_km'], 1)} km"
            if g.get("d_plus_m"):
                line += f", {_n(g['d_plus_m'])} m D+"
            if x := g.get("ghost"):
                line += (f". Au même moment avant {g['ref']['name']} : fond {_n(x['then']['ctl'], 1)} (aujourd'hui {_n(x['now']['ctl'], 1)}), "
                         f"{_n(x['then']['km'], 1)} km/sem (aujourd'hui {_n(x['now']['km'], 1)})")
            out.append(line)
        out.append("")
    return out


def _plan(p: dict) -> list[str]:
    if p.get("missing"):
        return []
    t = p["totals"]
    out = ["## Plan d'entraînement", "", f"{p['title']}, du {p['start']} au {p['end']}. Séances faites : {t['done']} sur {t['sessions']}, manquées ou sautées : {t['missed']}."]
    if p["days_to_start"]:
        out.append(f"Le plan commence dans {p['days_to_start']} jours.")
    out.append("")
    if (r := p["readiness"]) and r["ok"] is not None:
        out += [f"Feu vert du matin pour une séance dure ({r['date']}) : **{'oui' if r['ok'] else 'non'}**.",
                *(f"- {x['label']} : {x['value'] if x['value'] is not None else '-'} (règle : {x['rule']})" for x in r["checks"]),
                "", "Ce feu vert ne connaît que ces mesures : douleur, maladie et règles de report sont dans `plan_entrainement/`.", ""]
    first = p["current"] or (1 if p["days_to_start"] else None)
    for w in p["weeks"]:
        if first is None or w["n"] not in (first, first + 1):
            continue
        out += [f"### Semaine {w['n']} ({w['label'] or 'normale'}), du {w['start']} au {w['end']}", ""]
        for x in w["sessions"]:
            when = _day(x["date"]) if x["window"][0] == x["window"][1] else f"du {x['window'][0]} au {x['window'][1]}"
            notes = "".join(f" ({n})" for n in [*x["notes"], *([x["moved"]] if x["moved"] else [])])
            out.append(f"- {when}, {x['label']}, **{STATUS[x['status']]}** : {x['text']}{notes}")
        out.append("")
    return out


def text(s) -> str:
    from splinter.api import cockpit, wellness
    from splinter.api import plan as training

    try:
        plan = _plan(training.build(s))
    except training.PlanError as e:
        plan = ["## Plan d'entraînement", "", f"Illisible : {e}", ""]
    head = ["# Splinter — l'état du moment", "", f"Mise à jour : {datetime.now():%Y-%m-%d %H:%M}, pour la journée du {_day(s.today.isoformat())}.",
            "Résumé automatique du dashboard : mêmes chiffres qu'à l'écran. Données de santé personnelles : ne pas partager.", "",
            "À l'attention de Claude : commence par ce fichier pour toute question sur la forme, la récupération, le niveau ou la prochaine "
            "séance ; les CSV du même dossier servent au détail et à l'historique (voir `LISEZMOI.md`), et `guide_cockpit.md` explique les calculs, le niveau et les paliers. Si la mise à jour n'est pas "
            "d'aujourd'hui, dis-le avant de répondre. Ce sont des mesures de montre, pas un avis médical.", ""]
    c = cockpit.build(s)
    return "\n".join([*head, *_form(c), *_health(wellness.build(s)), *_running(c), *plan]).rstrip() + "\n"


def _join(words: list[str]) -> str:
    return " et ".join([", ".join(words[:-1]), words[-1]]) if len(words) > 1 else "".join(words)


def guide(s) -> str:
    """Mode d'emploi du dashboard. Seuils, poids et paliers viennent du code : le guide suit s'ils changent."""
    from splinter.api import body, form

    h = form.history(s)
    t, now = form.tiers(h), h["marks"]["now"]
    families = {"mortels": "Mortels", "heros": "Héros", "dieux": "Dieux", "titans": "Titans", "sommet": "Sommet"}
    drift = {k: (low, high) for k, (_, low, high) in body.DRIFTS.items()}
    night = body.SENSORS
    pct = lambda v: f"{100 * v:.0f} %"  # noqa: E731
    share = body.RECOVERY_WEIGHTS

    out = ["# Splinter — comprendre le cockpit", "",
           "Comment sont calculés les chiffres de `cockpit.md`. Tout compare le coureur à lui-même, jamais à d'autres.", "",
           "## Le niveau (0 à 200)", "",
           f"Il mesure le chemin vers l'objectif long terme{' : ' + h['goal_label'] if h.get('goal_label') else ''}.", "",
           f"- Huit critères. Sur chacun, 0 = le plus bas niveau de l'historique (5 % des semaines les plus faibles), {h['top']} = la valeur visée.",
           "- Le calcul est linéaire entre les deux et jamais négatif. Une note peut dépasser le maximum, sauf "
           f"{_join([a['label'] for a in h['axes'] if a.get('capped')])}, plafonnés à {h['top']} : ils disent l'état du moment et ne remplacent pas l'entraînement.",
           f"- Niveau = moyenne pondérée des huit notes. L'entraînement (endurance, volume, dénivelé) compte pour {pct(sum(a['weight'] for a in h['axes'][:3]))}.",
           "- L'échelle est figée : un même niveau garde la même valeur dans le temps.",
           "- Il bouge lentement (moyennes de 4 à 8 semaines) et redescend pendant une coupure : c'est normal, surtout après une course.", "",
           "Le calcul du jour :", "",
           *_table(["critère", "ce que c'est", "vaut 0", f"vaut {h['top']}", "aujourd'hui", "note", "poids", "points"],
                   [[f"{a['label']} ({a['unit']})" if a["unit"] else a["label"], a["help"], _n(a["zero"], a["digits"]), _n(a["goal"], a["digits"]),
                     _n(now["values"][k], a["digits"]), _n(now["goal_scores"][k]), pct(a["weight"]), _n(a["weight"] * now["goal_scores"][k], 1)]
                    for k, a in enumerate(h["axes"])]), "",
           f"Total : {_n(now['level'], 1)}. Pour savoir quoi travailler, regarder la note basse d'un critère qui pèse lourd.", "",
           "Le **radar** utilise les mêmes critères avec une autre échelle : 100 = le niveau des 5 % de meilleures semaines. "
           "Dépasser 100 y veut dire « mieux que tes meilleures semaines ». Ne pas confondre avec le niveau.", "",
           "## Les paliers", "",
           "Un personnage de la mythologie grecque tous les 10 points. Le **palier du jour** suit le niveau actuel, il peut redescendre. "
           "Le **palier du record** est celui du meilleur niveau jamais atteint, il n'est jamais perdu, sauf si la règle de calcul change : tout l'historique est alors recalculé.", "",
           *_table(["niveau", "palier", "famille", "devise", "qui est-ce", "atteint le"],
                   [[x["level"], x["name"] + (" (aujourd'hui)" if k == t["today"] else ""), families[x["group"]], x["text"], x["who"],
                     x.get("reached") or "pas encore"] for k, x in enumerate(t["all"])]), "",
           "## Fond, fatigue, fraîcheur", "",
           "- Charge d'une séance : effort calculé depuis la FC (TRIMP de Banister).",
           "- **Fond** : moyenne pondérée de la charge sur 42 jours. **Fatigue** : la même sur 7 jours.",
           "- **Fraîcheur** : fond moins fatigue, **tels qu'ils étaient avant la séance du jour**. Les jours de sortie, elle ne "
           "correspond donc pas à la soustraction du fond et de la fatigue affichés, qui comptent déjà la séance.", "",
           *_table(["fraîcheur", "zone", "ce que ça veut dire"], [[span, label, words] for label, span, words in form.ZONES.values()]), "",
           "Phases d'entraînement possibles : " + ", ".join(label for label, _ in form.PHASES.values()) + ". "
           f"Après une course, « Récupération » s'affiche jusqu'à {form.RECOVERY_DAYS} jours ; « Pause » après {form.PAUSE_DAYS} jours sans sortie.", "",
           "## La forme du jour (0 à 100)", "",
           "L'état du matin, à ne pas confondre avec le niveau : on peut avoir un petit niveau et une très bonne forme du jour. "
           "Poids : HRV 25, sommeil 25, FC repos 20, énergie au réveil 15, fraîcheur 15. Pour la HRV et la FC repos, 50 = la moyenne des 60 derniers jours. "
           "80 et plus : au top ; 65 : en forme ; 50 : correct ; 35 : à ménager ; en dessous : au repos. "
           "Les mesures absentes sont ignorées, la note est alors moins fiable.", "",
           "## La sentinelle", "",
           "Elle compare à la normale : la médiane des 60 jours qui précèdent la semaine en cours.", "",
           *_table(["constante, moyenne 7 jours", "à surveiller", "sérieux"],
                   [["HRV, baisse (ms)", drift["hrv_night"][0][0], drift["hrv_night"][1][0]], ["FC repos, hausse (bpm)", drift["rhr"][0][0], drift["rhr"][1][0]],
                    ["Stress, hausse", drift["stress_avg"][0][0], drift["stress_avg"][1][0]],
                    ["Dette de sommeil, 7 nuits", _hm(body.DEBT_S[0]), _hm(body.DEBT_S[1])]]), "",
           "Ces écarts sont des minimums : ils s'élargissent si la mesure varie beaucoup d'habitude. Une dérive légère doit durer deux jours.", "",
           f"Sur une seule nuit, elle regarde aussi : température de peau (+{night['skin_temp_dev_c'][1]} °C), respiration (+{night['respiration'][1]} /min), "
           f"oxygène (−{night['spo2'][1]} points), FC repos (+{night['rhr'][1]} bpm) et HRV (−{pct(body.HRV_DROP)}). Deux signaux la même nuit : à surveiller ; "
           f"trois : sérieux. {body.TOGETHER} alertes en même temps : sérieux aussi.", "",
           "## Sommeil et récupération", "",
           f"- Besoin de sommeil : durée médiane des nuits notées {body.GOOD_NIGHT} et plus sur {body.NEED_DAYS} jours, entre 7 et 9 h.",
           "- Dette : ce qui manque par rapport à ce besoin sur les 7 dernières nuits.",
           f"- Récupération (0 à 100) : HRV de la nuit {pct(share['hrv'])}, score de sommeil {pct(share['sleep'])}, calme de la journée {pct(share['calm'])}. "
           + ", ".join(f"{low} et plus : {name}" for low, _, name in body.RECOVERY_LEVELS[:-1]) + f", en dessous : {body.RECOVERY_LEVELS[-1][2]}.", ""]
    return "\n".join(out).rstrip() + "\n"


def write(out_dir: Path = EXPORT_DIR) -> Path:
    from splinter.api import store

    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / FILE
    s = store.get()
    path.write_text(text(s), encoding="utf-8")
    (out_dir / GUIDE).write_text(guide(s), encoding="utf-8")
    print(f"Résumé du dashboard : {path}")
    return path


if __name__ == "__main__":
    write()
