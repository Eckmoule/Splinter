// Squelette du mannequin : à partir d'une pose (bassin, buste, tête, pieds et mains visés), calcule la position
// de chaque articulation. Jambes et bras par cinématique inverse à deux segments : les longueurs ne changent jamais.
// Repère : y vers le haut, le mannequin regarde vers +z, sa gauche est du côté +x. Unités : mètres, angles en degrés.
import * as THREE from 'three'

/** Mensurations (environ 1,75 m). */
export const BODY = {
  hipW: 0.09, hipDrop: 0.03, thigh: 0.44, shin: 0.43, ankle: 0.068, heel: 0.05, ball: 0.14, toe: 0.19,
  lumbar: 0.22, thorax: 0.26, shoulderW: 0.19, shoulderDrop: 0.045, neck: 0.085, head: 0.1,
  upperArm: 0.29, forearm: 0.26, hand: 0.085,
}
const LEG = (BODY.thigh + BODY.shin) * 0.985 // jambe tendue, genou à peine fléchi
const D2R = Math.PI / 180
const X = new THREE.Vector3(1, 0, 0)
const Y = new THREE.Vector3(0, 1, 0)
const Z = new THREE.Vector3(0, 0, 1)

export const vec = (a) => (a?.isVector3 ? a.clone() : new THREE.Vector3(...(a ?? [0, 0, 0])))
/** Rotation (tangage, lacet, roulis) en degrés, dans l'ordre lacet puis tangage puis roulis. */
export const rot = (deg = [0, 0, 0]) => new THREE.Quaternion().setFromEuler(new THREE.Euler(deg[0] * D2R, deg[1] * D2R, deg[2] * D2R, 'YXZ'))
/** Axes d'un repère tourné : side (gauche), up (haut), fwd (avant). */
export const axes = (q) => ({ side: X.clone().applyQuaternion(q), up: Y.clone().applyQuaternion(q), fwd: Z.clone().applyQuaternion(q) })

/**
 * Cinématique inverse à deux segments : de `root` vers `target`, longueurs l1 et l2, l'articulation du milieu
 * part du côté de `pole`. Une cible trop loin est ramenée à portée, dans la même direction.
 */
export function ik(root, target, l1, l2, pole) {
  const d = target.clone().sub(root)
  const len = d.length() || 1e-6
  const dir = d.divideScalar(len)
  const dist = Math.min(Math.max(len, Math.abs(l1 - l2) + 1e-4), l1 + l2 - 1e-4)
  const a = (l1 * l1 - l2 * l2 + dist * dist) / (2 * dist)
  const h = Math.sqrt(Math.max(0, l1 * l1 - a * a))
  const p = pole.clone().addScaledVector(dir, -pole.dot(dir))
  if (p.lengthSq() < 1e-8) p.copy(Math.abs(dir.y) < 0.9 ? Y : Z).addScaledVector(dir, -(Math.abs(dir.y) < 0.9 ? dir.y : dir.z))
  p.normalize()
  return { mid: root.clone().addScaledVector(dir, a).addScaledVector(p, h), end: root.clone().addScaledVector(dir, dist) }
}

/**
 * Pose -> articulations. Une pose :
 *   pelvis: [x, y, z]            centre du bassin
 *   pelvisRot: [tangage, lacet, roulis]   tangage positif : bascule vers l'avant
 *   chest: [flexion, torsion, inclinaison]  buste par rapport au bassin (flexion positive : vers l'avant)
 *   head: flexion de la tête par rapport au buste (positive : regard vers le bas)
 *   anchor: { joint, at }        déplace tout le corps pour que l'articulation `joint` soit en `at`
 *                                ('ankleL' / 'ankleR' : cheville jambe tendue, dans l'axe du bassin)
 *   feet: { L, R } : { at: cheville | ball: avant-pied | straight: true, rot, knee: direction du genou }
 *   hands: { L, R } : { at: poignet | chest: [gauche, haut, avant] dans le repère du buste
 *                       | on: articulation + off | under: articulation + off (hauteur absolue) | hang, elbow, dir }
 */
export function solve(pose) {
  const B = BODY
  const qp = rot(pose.pelvisRot)
  const qc = qp.clone().multiply(rot(pose.chest))
  const qm = qp.clone().slerp(qc, 0.5)
  const qh = qc.clone().multiply(rot([pose.head ?? 0, pose.headTurn ?? 0, 0]))
  const p = axes(qp)
  const c = axes(qc)
  const m = axes(qm)
  const h = axes(qh)
  const P = vec(pose.pelvis)
  const j = {}
  j.pelvis = P.clone()
  j.hipL = P.clone().addScaledVector(p.side, B.hipW).addScaledVector(p.up, -B.hipDrop)
  j.hipR = P.clone().addScaledVector(p.side, -B.hipW).addScaledVector(p.up, -B.hipDrop)
  j.spine = P.clone().addScaledVector(m.up, B.lumbar)
  j.chest = j.spine.clone().addScaledVector(c.up, B.thorax)
  j.sternum = j.chest.clone().addScaledVector(c.up, -0.085) // haut de la cage thoracique, sous la ligne des épaules
  j.shoulderL = j.chest.clone().addScaledVector(c.side, B.shoulderW).addScaledVector(c.up, -B.shoulderDrop)
  j.shoulderR = j.chest.clone().addScaledVector(c.side, -B.shoulderW).addScaledVector(c.up, -B.shoulderDrop)
  j.neck = j.chest.clone().addScaledVector(h.up, B.neck)
  j.head = j.neck.clone().addScaledVector(h.up, B.head * 0.92).addScaledVector(h.fwd, 0.012)
  const trunk = Object.keys(j)

  if (pose.anchor) {
    const { joint, at } = pose.anchor
    const from = joint === 'ankleL' || joint === 'ankleR' ? j[`hip${joint.slice(-1)}`].clone().addScaledVector(p.up, -LEG) : j[joint]
    const shift = vec(at).sub(from)
    trunk.forEach((k) => j[k].add(shift))
  }

  for (const s of ['L', 'R']) {
    const spec = pose.feet?.[s] ?? {}
    const f = axes(rot(spec.rot))
    const hip = j[`hip${s}`]
    let ankle
    if (spec.at) ankle = vec(spec.at)
    else if (spec.ball) ankle = vec(spec.ball).addScaledVector(f.fwd, -B.ball).addScaledVector(f.up, B.ankle)
    else ankle = hip.clone().addScaledVector(spec.dir ? vec(spec.dir).normalize() : p.up.clone().negate(), LEG)
    const pole = spec.knee ? vec(spec.knee) : f.fwd.clone().addScaledVector(p.fwd, 0.6).addScaledVector(f.up, 0.15)
    const leg = ik(hip, ankle, B.thigh, B.shin, pole)
    j[`knee${s}`] = leg.mid
    j[`ankle${s}`] = leg.end
    j[`heel${s}`] = leg.end.clone().addScaledVector(f.fwd, -B.heel).addScaledVector(f.up, -B.ankle)
    j[`toe${s}`] = leg.end.clone().addScaledVector(f.fwd, B.toe).addScaledVector(f.up, -B.ankle * 0.72)
    j[`footUp${s}`] = f.up
  }

  for (const s of ['L', 'R']) {
    const spec = pose.hands?.[s] ?? { hang: true }
    const sign = s === 'L' ? 1 : -1
    const shoulder = j[`shoulder${s}`]
    let wrist
    if (spec.at) wrist = vec(spec.at)
    else if (spec.chest) wrist = j.chest.clone().addScaledVector(c.side, spec.chest[0]).addScaledVector(c.up, spec.chest[1]).addScaledVector(c.fwd, spec.chest[2])
    else if (spec.on) wrist = j[spec.on].clone().add(vec(spec.off))
    else if (spec.under) { const o = vec(spec.off); wrist = new THREE.Vector3(j[spec.under].x + o.x, o.y, j[spec.under].z + o.z) }
    else wrist = shoulder.clone().add(new THREE.Vector3(0, -(B.upperArm + B.forearm) * 0.96, 0)).addScaledVector(c.fwd, 0.05).addScaledVector(c.side, sign * 0.05)
    const pole = spec.elbow ? vec(spec.elbow) : c.up.clone().negate().addScaledVector(c.fwd, -0.7).addScaledVector(c.side, sign * 0.4)
    const arm = ik(shoulder, wrist, B.upperArm, B.forearm, pole)
    j[`elbow${s}`] = arm.mid
    j[`wrist${s}`] = arm.end
    const dir = spec.dir ? vec(spec.dir).normalize() : arm.end.clone().sub(arm.mid).normalize()
    j[`hand${s}`] = arm.end.clone().addScaledVector(dir, B.hand)
  }
  j.frames = { pelvis: qp, chest: qc, head: qh, p, c, h }
  return j
}
