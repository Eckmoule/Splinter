// Mouvements du mannequin, un par exercice de renfo. Chaque mouvement :
//   pose(v, t)  -> pose du squelette (voir rig.js) pour la valeur v du déroulé et le temps t (s)
//   timeline    -> [valeur, durée (s), courbe, consigne] : le déroulé tourne en boucle
//   props       -> accessoires ; attach(j) place ceux qui suivent le corps (kettlebell, bande…)
//   withLoad    -> { props, attach } ajoutés quand la charge de la semaine est en kg (exercice d'abord sans charge)
//   hot         -> segments qui travaillent (surlignés), heat(v) : intensité de 0 à 1
//   view        -> cadrage : lacet et tangage de la caméra (°), point visé, taille à faire tenir [largeur, hauteur]
import { BODY, rot } from './rig.js'

const A = BODY.ankle
const D2R = Math.PI / 180
const clamp = (v, lo = 0, hi = 1) => Math.max(lo, Math.min(hi, v))
const smooth = (t) => t * t * (3 - 2 * t)
const range = (v, a, b) => smooth(clamp((v - a) / (b - a)))
const lerp = (a, b, t) => a + (b - a) * t
const mix = (a, b, t) => a.map((x, i) => lerp(x, b[i], t))
const DOWN = { x: 0, y: -1, z: 0 }
const KB_SIDE = rot([0, 90, 0]) // poignée dans l'axe avant-arrière (prise neutre)
const KB_OUT = rot([0, 0, -90]) // poignée vers +x : la cloche repose à l'extérieur de l'avant-bras droit
const ROW_STEP = { height: 0.3, x: 0.12, z: -0.28, depth: 0.95, width: 0.38 } // step long : la main et le genou dessus

/** Centre des épaules pour un bassin en P basculé de `pitch` degrés, buste fléchi de `flex` en plus (plan sagittal). */
function shoulderLine(P, pitch, flex = 0) {
  const a1 = (pitch + flex / 2) * D2R
  const a2 = (pitch + flex) * D2R
  const T = BODY.thorax - BODY.shoulderDrop
  return [P[0], P[1] + BODY.lumbar * Math.cos(a1) + T * Math.cos(a2), P[2] + BODY.lumbar * Math.sin(a1) + T * Math.sin(a2)]
}

/** Mini-bande autour des deux cuisses, à la fraction `t` de la hanche vers le genou : points de la boucle. */
function bandAround(j, t = 0.8, r = 0.066) {
  const ring = (s, from, to) => {
    const c = j[`hip${s}`].clone().lerp(j[`knee${s}`], t)
    const axis = j[`knee${s}`].clone().sub(j[`hip${s}`]).normalize()
    const side = j.frames.p.side.clone().addScaledVector(axis, -j.frames.p.side.dot(axis)).normalize()
    const front = side.clone().cross(axis).negate() // vers l'avant de la cuisse
    const pts = []
    for (let i = 0; i <= 6; i++) {
      const a = from + ((to - from) * i) / 6
      pts.push(c.clone().addScaledVector(front, r * Math.cos(a)).addScaledVector(side, r * Math.sin(a)))
    }
    return pts
  }
  return [...ring('L', 0, Math.PI), ...ring('R', Math.PI, 2 * Math.PI)] // gauche : avant, dehors, arrière ; droite : arrière, dehors, avant
}
/** Point d'appui de l'avant-pied, ramené au sol (pour poser un slider dessous). */
const forefoot = (j, s) => j[`heel${s}`].clone().lerp(j[`toe${s}`], 0.85).setY(0.006)

// Pied rigide (les orteils ne plient pas) : rayons de la semelle au talon et au bout du pied, comme les capsules de mannequin.js
const SOLE_HEEL = 0.036
const SOLE_TOE = 0.027
const TOE_DROP = BODY.ankle * 0.72
/**
 * Pied basculé de `p`° pointe vers le bas, posé au plus bas sans rien traverser : talon sur le sol (y = 0)
 * ou bout du pied sur `top` (sol, slider). `z` : position du bout du pied. Renvoie la cheville.
 */
function tiptoe(x, z, p, top = 0) {
  const s = Math.sin(p * D2R)
  const c = Math.cos(p * D2R)
  const heel = SOLE_HEEL + (BODY.ankle - SOLE_HEEL) * c - BODY.heel * s
  const toe = top + SOLE_TOE + (TOE_DROP - SOLE_TOE) * c + BODY.toe * s
  return [x, Math.max(heel, toe), z - BODY.toe * c + TOE_DROP * s]
}
/** Avant-pied au bord d'une marche de hauteur `top` (z : avant-pied) ; talon dans le vide, sur la pointe quand `p` > 0. */
function onEdge(x, z, p, top) {
  const s = Math.sin(p * D2R)
  const c = Math.cos(p * D2R)
  const ball = BODY.ball * s + BODY.ankle * c
  const toe = SOLE_TOE + (TOE_DROP - SOLE_TOE) * c + BODY.toe * s
  return [x, top + Math.max(ball, toe), z - BODY.ball * c + BODY.ankle * s]
}

/** Sur le dos, haut du dos au sol en z : bassin levé de façon que le buste fasse `L`° avec le sol. */
const supine = (L, z) => ({
  anchor: { joint: 'chest', at: [0, 0.13, z] },
  pelvisRot: [-(90 + L), 0, 0],
  chest: [0.3 * L, 0, 0],
  head: 0.7 * L - 10,
})
/** Bras posés au sol le long du corps, pour un haut du dos en z. */
const armsDown = (z) => ({
  L: { at: [0.27, 0.035, z + 0.56], elbow: [0.3, 1, 0], dir: [0, 0, 1] },
  R: { at: [-0.27, 0.035, z + 0.56], elbow: [-0.3, 1, 0], dir: [0, 0, 1] },
})

// --- planche latérale : corps posé sur l'avant-bras gauche, tête vers +x, pieds empilés -----------
// Cheville du dessous au sol ; épaule du dessous à la hauteur du bras (coude sous l'épaule).
const SIDE_ANKLE = [-0.86, 0.045, 0]
const SIDE_BEND = 45 // inclinaison du buste au départ, bassin posé

export const MOVES = {
  'goblet-squat': {
    view: { yaw: 52, pitch: 7, target: [0, 0.8, -0.2], size: [1.5, 1.9] },
    props: ['chair', 'kettlebell'],
    hot: ['thighL', 'thighR', 'pelvis'],
    heat: (v) => 0.25 + 0.75 * v,
    timeline: [
      [0, 0.8, null, 'Kettlebell contre la poitrine, pieds largeur d\'épaules'],
      [1, 3, 'inOut', 'Descends le bassin vers l\'arrière, en 3 secondes'],
      [1, 0.45, null, 'Effleure l\'assise, sans t\'asseoir'],
      [0, 1.25, 'inOut', 'Remonte en poussant dans les talons'],
    ],
    pose(v) {
      const back = 1 - (1 - v) ** 1.6
      const lean = 3 + 29 * v
      return {
        pelvis: [0, 0.96 - 0.392 * v ** 1.2, -0.02 - 0.34 * back],
        pelvisRot: [lean, 0, 0],
        chest: [4 + 4 * v, 0, 0],
        head: -(lean + 4 + 4 * v) * 0.7,
        feet: { L: { at: [0.17, A, 0], rot: [0, 16, 0] }, R: { at: [-0.17, A, 0], rot: [0, -16, 0] } },
        hands: {
          L: { chest: [0.05, -0.16, 0.22], elbow: [-0.25, -1, 0.2] },
          R: { chest: [-0.05, -0.16, 0.22], elbow: [0.25, -1, 0.2] },
        },
      }
    },
    attach: (j) => ({ kettlebell: { at: j.wristL.clone().add(j.wristR).multiplyScalar(0.5).addScaledVector(j.frames.c.up, -0.075), q: j.frames.chest } }),
    chair: { seat: 0.45, z: -0.53 },
  },

  'step-up': {
    view: { yaw: -62, pitch: 8, target: [0, 0.86, 0.1], size: [1.4, 2.05] },
    props: ['step'],
    hot: ['thighR', 'pelvis'],
    heat: (v) => 0.3 + 0.7 * Math.sin(Math.PI * clamp(v * 0.9 + 0.1)),
    timeline: [
      [0, 0.5, null, 'Pied droit entier sur la marche'],
      [1, 1.4, 'inOut', 'Monte en poussant dans le talon, sans t\'aider de l\'autre jambe'],
      [1, 0.5, null, 'Reste droit'],
      [0, 2.6, 'inOut', 'Redescends en 2 à 3 secondes, en contrôlant'],
      [0, 0.3],
    ],
    pose(v) {
      const lift = range(v, 0, 0.45)
      const ahead = range(v, 0.3, 1)
      return {
        pelvis: [-0.01 - 0.03 * v, 0.885 + 0.27 * smooth(v), 0.24 * (1 - (1 - v) ** 1.8)],
        pelvisRot: [2 + 13 * (1 - v), 0, 0],
        chest: [3, 0, 0],
        head: -9 * (1 - v),
        feet: {
          R: { at: [-0.09, 0.2 + A, 0.24], rot: [0, -4, 0] },
          L: {
            at: [0.1 - 0.02 * ahead, A + 0.232 * lift + 0.06 * Math.sin(Math.PI * v), -0.12 + 0.32 * ahead],
            rot: [22 * Math.sin(Math.PI * Math.min(1, v * 1.2)), 4, 0],
          },
        },
        hands: { L: { hang: true }, R: { hang: true } },
      }
    },
    step: { height: 0.2, z: 0.3, depth: 0.36, width: 0.5 },
  },

  'planche-laterale': {
    view: { yaw: 36, pitch: 18, target: [-0.12, 0.3, 0], size: [1.7, 0.95] },
    props: ['mat'],
    hot: ['pelvis', 'abdomen'],
    heat: (v) => 0.2 + 0.8 * v,
    timeline: [
      [0, 0.9, null, 'Sur le côté, coude sous l\'épaule'],
      [1, 1.3, 'inOut', 'Monte le bassin : tête, bassin et pieds alignés'],
      [1, 3.6, null, 'Tiens la position en respirant'],
      [0, 1.3, 'inOut', 'Redescends doucement'],
    ],
    pose(v, t) {
      const breath = 0.35 * Math.sin((t * 2 * Math.PI) / 3.2) * v
      const roll = -86.4 + 13 * v + breath
      return {
        anchor: { joint: 'ankleL', at: [SIDE_ANKLE[0] - 0.033 * (1 - v), SIDE_ANKLE[1], SIDE_ANKLE[2]] }, // pieds et coude glissent à peine
        pelvisRot: [0, 0, roll],
        chest: [0, 0, SIDE_BEND * (1 - v)],
        head: 0,
        feet: { L: { straight: true, rot: [0, 0, roll] }, R: { straight: true, rot: [0, 0, roll] } },
        hands: {
          L: { under: 'shoulderL', off: [0.02, 0.035, 0.25], elbow: [0, -1, -0.2], dir: [0, 0, 1] },
          R: { on: 'hipR', off: [0.02, 0.05, 0.03], elbow: [0, 1, -0.6] },
        },
      }
    },
    mat: { x: -0.15, length: 2, width: 0.62 },
  },

  'souleve-roumain': {
    view: { yaw: -78, pitch: 6, target: [0, 0.8, -0.08], size: [1.5, 1.95] },
    props: ['kettlebell'],
    hot: ['thighL', 'thighR', 'pelvis'],
    heat: (v) => 0.25 + 0.75 * v,
    timeline: [
      [0, 0.7, null, 'Kettlebell à deux mains devant les cuisses, genoux souples'],
      [1, 2.2, 'inOut', 'Pousse les fesses vers l\'arrière, la kettlebell glisse le long des jambes'],
      [1, 0.4, null, 'Jusqu\'à mi-tibia, dos plat'],
      [0, 1.5, 'inOut', 'Remonte en serrant les fessiers, hanches vers l\'avant'],
    ],
    pose(v) {
      const pitch = 4 + 78 * v
      const P = [0, 0.94 - 0.085 * v, -0.02 - 0.29 * v]
      const S = shoulderLine(P, pitch, 4)
      const hand = (s) => [s * 0.05, S[1] - 0.5, Math.max(S[2] + 0.02, 0.11)]
      return {
        pelvis: P,
        pelvisRot: [pitch, 0, 0],
        chest: [4, 0, 0],
        head: -20 * v,
        feet: { L: { at: [0.1, A, 0], rot: [0, 5, 0] }, R: { at: [-0.1, A, 0], rot: [0, -5, 0] } },
        hands: { L: { at: hand(1), elbow: [0.4, 0, -1] }, R: { at: hand(-1), elbow: [-0.4, 0, -1] } },
      }
    },
    attach: (j) => ({ kettlebell: { at: j.wristL.clone().add(j.wristR).multiplyScalar(0.5).addScaledVector(DOWN, 0.16) } }),
  },

  'marche-laterale': {
    view: { yaw: 10, pitch: 9, target: [0.2, 0.62, 0], size: [1.75, 1.75] },
    props: ['band'],
    hot: ['pelvis', 'thighL', 'thighR'],
    heat: () => 0.75,
    timeline: [
      [0, 0.5, null, 'Mini-bande au-dessus des genoux, genoux fléchis'],
      [0.5, 0.6, 'inOut', 'Pas de côté, la bande reste tendue'],
      [1, 0.6, 'inOut', 'Ramène l\'autre pied, sans le traîner'],
      [1.5, 0.6, 'inOut', 'Pieds parallèles, genoux vers l\'extérieur'],
      [2, 0.6, 'inOut'],
      [2, 0.4, null, '10 à 12 pas, puis reviens'],
      [2.5, 0.6, 'inOut'],
      [3, 0.6, 'inOut'],
      [3.5, 0.6, 'inOut'],
      [4, 0.6, 'inOut'],
    ],
    pose(v) {
      // vers la gauche (+x) : pied gauche puis pied droit, deux fois ; retour : pied droit puis pied gauche
      const W = 0.12
      const S = 0.2
      const half = (a) => clamp((v - a) / 0.5)
      const lift = (a) => 0.045 * Math.sin(Math.PI * half(a))
      const xL = W + S * (half(0) + half(1) - half(2.5) - half(3.5))
      const xR = -W + S * (half(0.5) + half(1.5) - half(2) - half(3))
      const yL = A + lift(0) + lift(1) + lift(2.5) + lift(3.5)
      const yR = A + lift(0.5) + lift(1.5) + lift(2) + lift(3)
      return {
        pelvis: [(xL + xR) / 2, 0.915 - 0.012 * Math.abs(Math.sin(2 * Math.PI * v)), -0.06],
        pelvisRot: [14, 0, 0],
        chest: [6, 0, 0],
        head: -14,
        feet: {
          L: { at: [xL, yL, 0], rot: [0, 3, 0], knee: [0.45, 0, 1] },
          R: { at: [xR, yR, 0], rot: [0, -3, 0], knee: [-0.45, 0, 1] },
        },
        hands: {
          L: { on: 'hipL', off: [0.07, 0.05, 0.02], elbow: [1, -0.2, -0.6] },
          R: { on: 'hipR', off: [-0.07, 0.05, 0.02], elbow: [-1, -0.2, -0.6] },
        },
      }
    },
    attach: (j) => ({ band: { points: bandAround(j) } }),
  },

  'mollet-unipodal': {
    view: { yaw: -132, pitch: 6, target: [0.05, 1.0, 0.1], size: [1.35, 2.25] },
    props: ['step', 'wall'],
    hot: ['shinR'],
    heat: (v) => 0.3 + 0.7 * v,
    timeline: [
      [0, 0.6, null, 'Avant du pied au bord de la marche, une main au mur'],
      [1, 1.0, 'inOut', 'Monte sur la pointe, le plus haut possible'],
      [1, 0.4],
      [0, 3.0, 'inOut', 'Redescends en 3 secondes, talon sous la marche'],
    ],
    pose(v) {
      const p = -20 + 56 * v // pied : talon sous la marche, puis sur la pointe
      const ankle = onEdge(-0.1, 0.19, p, 0.2)
      const P = [ankle[0] + 0.065, ankle[1] + 0.89, ankle[2] - 0.02]
      return {
        pelvis: P,
        pelvisRot: [2, 0, 2],
        chest: [2, 0, -2],
        head: 0,
        feet: {
          R: { at: ankle, rot: [p, 0, 0] },
          L: { at: [P[0] + 0.1, P[1] - 0.6, P[2] - 0.3], rot: [45, 0, 0], knee: [0, -0.3, 1] },
        },
        hands: {
          L: { at: [0.475, P[1] + 0.36, P[2] + 0.16], elbow: [0.3, -1, -0.4], dir: [0.15, 1, 0.1] },
          R: { on: 'hipR', off: [-0.07, 0.05, 0.02], elbow: [-1, -0.2, -0.6] },
        },
      }
    },
    step: { height: 0.2, z: 0.33, depth: 0.36, width: 0.5 },
    wall: { x: 0.5, z: 0.15, length: 1.1, height: 2.1 },
  },

  'fente-glissee': {
    view: { yaw: -80, pitch: 8, target: [0.05, 0.72, -0.36], size: [1.85, 1.95] },
    props: ['chair', 'sliderL'],
    hot: ['thighR', 'pelvis'],
    heat: (v) => 0.25 + 0.75 * v,
    timeline: [
      [0, 0.6, null, 'Slider sous le pied arrière, une main sur la chaise'],
      [1, 3.0, 'inOut', 'Glisse le pied vers l\'arrière en 3 secondes, genou avant à 90°'],
      [1, 0.4, null, 'Genou avant au-dessus de la cheville, torse droit'],
      [0, 1.4, 'inOut', 'Remonte en poussant dans le talon avant'],
    ],
    pose(v) {
      const p = 50 * range(v, 0.03, 0.5)
      return {
        pelvis: [0.01, lerp(0.955, 0.585, v), lerp(0, -0.43, v)],
        pelvisRot: [lerp(2, 8, v), 0, 0],
        chest: [lerp(2, -4, v), 0, 0],
        head: 0,
        feet: {
          R: { at: [-0.1, A, 0], rot: [0, -3, 0] },
          L: { at: tiptoe(0.1, lerp(BODY.toe, -0.8, v), p, 0.012), rot: [p, 0, 0], knee: [0, -1, 0.4] },
        },
        hands: {
          L: { at: [0.35, 0.91, -0.06], elbow: [1, -0.2, -1] },
          R: { on: 'hipR', off: [-0.07, 0.05, 0.02], elbow: [-1, -0.2, -0.6] },
        },
      }
    },
    attach: (j) => ({ sliderL: { at: forefoot(j, 'L') } }),
    chair: { seat: 0.45, x: 0.56, z: 0, yaw: 90 },
  },

  'souleve-unipodal': {
    view: { yaw: -86, pitch: 6, target: [0, 0.72, -0.25], size: [2.1, 1.95] },
    props: [],
    hot: ['thighR', 'pelvis'],
    heat: (v) => 0.3 + 0.7 * v,
    timeline: [
      [0, 0.6, null, 'Debout sur une jambe, genou légèrement fléchi'],
      [1, 2.2, 'inOut', 'Penche le torse, l\'autre jambe se tend derrière toi'],
      [1, 0.5, null, 'Dos plat, bassin horizontal'],
      [0, 1.6, 'inOut', 'Remonte en serrant le fessier'],
    ],
    pose(v) {
      const pitch = 3 + 77 * v
      const leg = (pitch + 4 + 12 * (1 - v)) * D2R
      return {
        pelvis: [-0.05, 0.945 - 0.045 * v, -0.06 * v],
        pelvisRot: [pitch, 0, 0],
        chest: [3, 0, 0],
        head: -16 * v,
        feet: {
          R: { at: [-0.1, A, 0], rot: [0, -4, 0] },
          L: { dir: [0, -Math.cos(leg), -Math.sin(leg)], rot: [lerp(8, 92, v), 0, 0] },
        },
        hands: { L: { hang: true }, R: { hang: true } },
      }
    },
    withLoad: { props: ['kettlebell'], attach: (j) => ({ kettlebell: { at: j.wristL.clone().addScaledVector(DOWN, 0.16), q: KB_SIDE } }) }, // main opposée
  },

  'curl-ischio': {
    view: { yaw: 78, pitch: 20, target: [0, 0.2, 0.08], size: [2.0, 0.85] },
    props: ['mat', 'sliderL', 'sliderR'],
    hot: ['thighL', 'thighR', 'pelvis'],
    heat: (v) => 0.45 + 0.55 * v,
    timeline: [
      [0, 0.8, null, 'Sur le dos, talons sur les sliders, bassin levé'],
      [1, 1.8, 'inOut', 'Fais glisser les talons, jambes tendues, bassin haut'],
      [1, 0.3],
      [0, 2.6, 'inOut', 'Ramène les talons lentement, sans laisser retomber le bassin'],
    ],
    pose(v) {
      const heel = lerp(0.45, 0.81, v)
      return {
        ...supine(lerp(27, 11, v), -0.55),
        feet: {
          L: { at: [0.11, 0.104, heel], rot: [-78, 0, 0], knee: [0, 1, 0] },
          R: { at: [-0.11, 0.104, heel], rot: [-78, 0, 0], knee: [0, 1, 0] },
        },
        hands: armsDown(-0.55),
      }
    },
    attach: (j) => ({ sliderL: { at: j.heelL.clone().setY(0.006) }, sliderR: { at: j.heelR.clone().setY(0.006) } }),
    mat: { x: 0, z: 0, length: 2, width: 0.62, yaw: 90 },
  },

  'pont-unipodal': {
    view: { yaw: -76, pitch: 20, target: [0, 0.27, 0.02], size: [1.9, 1.0] },
    props: ['mat'],
    hot: ['pelvis', 'thighR'],
    heat: (v) => 0.2 + 0.8 * v,
    timeline: [
      [0, 0.7, null, 'Un pied à plat près des fesses, l\'autre jambe tendue'],
      [1, 1.2, 'inOut', 'Pousse dans le talon et monte le bassin'],
      [1, 2.0, null, 'Marque 2 secondes en serrant le fessier'],
      [0, 1.6, 'inOut', 'Redescends doucement, sans poser les fesses'],
    ],
    pose(v) {
      const L = lerp(2, 28, v)
      const g = lerp(50, 26, v)
      return {
        ...supine(L, -0.5),
        feet: {
          R: { at: [-0.11, A, 0.5], rot: [0, -2, 0], knee: [0, 1, 0.3] },
          L: { dir: [0.02, Math.sin(g * D2R), Math.cos(g * D2R)], rot: [-(90 + g) + 30, 0, 0] },
        },
        hands: armsDown(-0.5),
      }
    },
    mat: { x: 0, z: 0, length: 2, width: 0.62, yaw: 90 },
  },

  'mollets-assis': {
    view: { yaw: -52, pitch: 12, target: [0, 0.55, 0], size: [1.25, 1.55] },
    props: ['chair', 'kettlebell'],
    hot: ['shinL', 'shinR'],
    heat: (v) => 0.3 + 0.7 * v,
    timeline: [
      [0, 0.6, null, 'Assis, pieds à plat, kettlebell sur le genou'],
      [1, 0.9, 'inOut', 'Monte les talons le plus haut possible'],
      [1, 1.0, null, 'Marque 1 seconde en haut'],
      [0, 3.0, 'inOut', 'Redescends en 3 secondes'],
    ],
    pose(v) {
      const p = 34 * v
      return {
        pelvis: [0, 0.555, -0.24],
        pelvisRot: [-4, 0, 0],
        chest: [6, 0, 0],
        head: 8,
        feet: {
          L: { at: tiptoe(0.12, 0.38, p), rot: [p, 4, 0], knee: [0, 0.3, 1] },
          R: { at: tiptoe(-0.12, 0.38, p), rot: [p, -4, 0], knee: [0, 0.3, 1] },
        },
        hands: {
          R: { on: 'kneeR', off: [0, 0.3, -0.16], elbow: [-1, -0.3, -0.6], dir: [0, -0.25, 1] },
          L: { on: 'kneeL', off: [0, 0.075, -0.13], elbow: [1, -0.3, -0.6], dir: [0, -0.3, 1] },
        },
      }
    },
    attach: (j) => ({ kettlebell: { at: j.kneeR.clone().add({ x: 0, y: 0.14, z: -0.08 }) } }),
    chair: { seat: 0.45, z: -0.32 },
  },

  planche: {
    view: { yaw: 62, pitch: 16, target: [0, 0.22, -0.6], size: [1.95, 0.8] },
    props: ['mat'],
    hot: ['abdomen', 'pelvis'],
    heat: (v) => 0.2 + 0.8 * v,
    timeline: [
      [0, 0.9, null, 'Sur le ventre, avant-bras au sol, coudes sous les épaules'],
      [1, 1.2, 'inOut', 'Décolle le bassin : tête, dos et jambes alignés'],
      [1, 4.0, null, 'Fessiers serrés, respire normalement'],
      [0, 1.2, 'inOut', 'Repose le bassin'],
    ],
    pose(v, t) {
      const p = lerp(90, 70, v) // orteils au même endroit, le pied s'incline quand le corps se tend
      const breath = 0.3 * Math.sin((t * 2 * Math.PI) / 3.2) * v
      return {
        anchor: { joint: 'shoulderL', at: [0.19, 0.325, 0] },
        pelvisRot: [lerp(62.5, 85.1, v) + breath, 0, 0],
        chest: [0, 0, 0],
        head: lerp(-14, -8, v),
        feet: {
          L: { at: tiptoe(0.1, -1.31, p), rot: [p, 0, 0], knee: [0, -1, 0] },
          R: { at: tiptoe(-0.1, -1.31, p), rot: [p, 0, 0], knee: [0, -1, 0] },
        },
        hands: {
          L: { under: 'shoulderL', off: [-0.06, 0.03, 0.26], elbow: [0.2, -1, -0.4], dir: [0, 0, 1] },
          R: { under: 'shoulderR', off: [0.06, 0.03, 0.26], elbow: [-0.2, -1, -0.4], dir: [0, 0, 1] },
        },
      }
    },
    mat: { x: 0, z: -0.55, length: 2, width: 0.62, yaw: 90 },
  },

  pompes: {
    view: { yaw: 58, pitch: 15, target: [0, 0.3, -0.42], size: [1.95, 0.95] },
    props: ['mat'],
    hot: ['chest', 'armL', 'armR'],
    heat: (v) => 0.3 + 0.7 * v,
    timeline: [
      [0, 0.5, null, 'Mains sous les épaules, corps aligné, abdos serrés'],
      [1, 1.4, 'inOut', 'Descends la poitrine, coudes à 45° du corps'],
      [1, 0.2],
      [0, 1.0, 'inOut', 'Remonte sans cambrer'],
    ],
    pose(v) {
      const incl = lerp(15.6, 4, v)
      const p = 80 - incl // pied presque perpendiculaire à la jambe, orteils fixes
      return {
        anchor: { joint: 'ankleL', at: tiptoe(0.1, -1.05, p) },
        pelvisRot: [90 - incl, 0, 0],
        chest: [0, 0, 0],
        head: -6,
        feet: { L: { straight: true, rot: [p, 0, 0] }, R: { straight: true, rot: [p, 0, 0] } },
        hands: {
          L: { at: [0.3, 0.03, 0.16], elbow: [0.7, 0.35, -0.6], dir: [0, 0, 1] },
          R: { at: [-0.3, 0.03, 0.16], elbow: [-0.7, 0.35, -0.6], dir: [0, 0, 1] },
        },
      }
    },
    mat: { x: 0, z: -0.45, length: 2, width: 0.62, yaw: 90 },
  },

  rowing: {
    view: { yaw: -84, pitch: 12, target: [0, 0.5, -0.18], size: [1.65, 1.3] },
    props: ['step', 'kettlebell'],
    hot: ['armR', 'chest'],
    heat: (v) => 0.3 + 0.7 * v,
    timeline: [
      [0, 0.6, null, 'Main et genou gauches sur le step, dos plat, bras tendu'],
      [1, 1.1, 'inOut', 'Tire le coude vers la hanche'],
      [1, 1.0, null, 'Marque 1 seconde en haut'],
      [0, 3.0, 'inOut', 'Redescends en 3 secondes'],
    ],
    pose(v) {
      const H = ROW_STEP.height
      return {
        pelvis: [0, H + 0.49, -0.3],
        pelvisRot: [84, 0, 0],
        chest: [2, 0, 0],
        head: -22,
        feet: {
          L: { at: [0.11, H + 0.05, -0.72], rot: [175, 0, 0], knee: [0, -1, 0] },
          R: { at: [-0.3, A, -0.32], rot: [0, -15, 0], knee: [-0.4, 0, 1] },
        },
        hands: {
          L: { at: [0.2, H + 0.035, 0.14], elbow: [0.3, 0, -1], dir: [0, -0.2, 1] },
          R: { at: mix([-0.2, H - 0.025, 0.12], [-0.21, H + 0.38, -0.12], v), elbow: [-0.2, 1, -0.6] },
        },
      }
    },
    attach: (j) => ({ kettlebell: { at: j.wristR.clone().addScaledVector(DOWN, 0.16), q: KB_SIDE } }),
    step: ROW_STEP,
  },

  'developpe-sol': {
    view: { yaw: -62, pitch: 30, target: [-0.08, 0.26, 0.18], size: [1.9, 1.2] },
    props: ['mat', 'kettlebell'],
    hot: ['chest', 'armR'],
    heat: (v) => 0.3 + 0.7 * v,
    timeline: [
      [0, 0.6, null, 'Sur le dos, genoux fléchis, coude au sol'],
      [1, 1.0, 'inOut', 'Pousse vers le plafond en tendant le bras'],
      [1, 0.4, null, 'Poignet droit, avant-bras vertical'],
      [0, 2.4, 'inOut', 'Redescends lentement jusqu\'au coude au sol'],
    ],
    pose(v) {
      return {
        ...supine(-3, -0.28),
        feet: { L: { at: [0.13, A, 0.82], knee: [0, 1, 0] }, R: { at: [-0.13, A, 0.82], knee: [0, 1, 0] } },
        hands: {
          R: { at: mix([-0.39, 0.3, -0.04], [-0.19, 0.665, -0.24], v), elbow: [-0.6, -1, 0.3], dir: [0, 1, 0] },
          L: armsDown(-0.28).L,
        },
      }
    },
    attach: (j) => ({ kettlebell: { at: j.wristR.clone().add({ x: -0.1, y: 0.06, z: 0 }), q: KB_OUT } }),
    mat: { x: 0, z: 0.15, length: 2, width: 0.62, yaw: 90 },
  },
}

/** Mouvement d'un exercice (null : pas encore animé). */
export const moveFor = (id) => MOVES[id] ?? null
