// People for a business world: seated staff, a receptionist, a customer queue and a waiting visitor.
// Rig and poses are diorama's (MIT, see people/LICENSE-diorama.txt). Everything is a pure function of time t, so any frame can be frozen.
import * as THREE from 'three';
import { buildPerson, setPose, RIG } from './people/person.js';
import { SEATED, STAND, walkPose, mixPose } from './people/poses.js';

const sm = x => x * x * (3 - 2 * x);
const clamp01 = x => Math.max(0, Math.min(1, x));

export function createPeople(scene, defs, P, hooks) {
  const M = c => new THREE.MeshStandardMaterial({ color: new THREE.Color(P[c] || c), roughness: 1 });
  const mats = {
    skinTones: ['#c98a5e', '#a9693f', '#8a5230', '#d8a074'].map(M),
    hair: ['#17120f', '#2a1c14'].map(M),
    cloth: { navy: M('ink'), charcoal: M('#2b3a3f'), coral: M('coral'), rust: M('maroon'), rose: M('#c9707a'), tealDeep: M('ink') },
    leather: M('#3a2a22'), steelDark: M('#1a2326'), ink: M('ink'), bone: M('white'), chrome: M('#d9d2c2'), paper: M('white'),
    eye: M('#15191b'), mouth: M('#7a3b32'), glass: M('#cfe6ea'), roseDeep: M('#a94a4a'), rustLight: M('accent'),
  };
  const mk = (look, at, yaw, pick) => {
    const o = { skin: mats.skinTones[look.skin ?? 0], hair: mats.hair[look.hair ?? 0], top: M(look.top), bottom: M(look.bottom || 'ink'), hairStyle: look.hairStyle || 'short', sleeve: look.sleeve || 'short', lanyard: look.lanyard ? M(look.lanyard) : undefined, glasses: !!look.glasses };
    const p = buildPerson(mats, o);
    p.group.position.set(at[0], 0, at[1]); p.group.rotation.y = yaw; scene.add(p.group);
    p.group.traverse(m => { if (m.isMesh) { m.userData.obj = pick; m.userData.noGlow = true; hooks.pick(m); } });
    return p;
  };

  const seated = [], standing = [], sofa = [], actors = [];
  for (const d of defs) {
    if (d.kind === 'seated') { const p = mk(d.look, d.at, d.yaw, d.pick); p.group.position.y = d.seatTop - RIG.hipY + 0.02; seated.push({ p, d }); }
    else if (d.kind === 'stand') { standing.push({ p: mk(d.look, d.at, d.yaw, d.pick), d }); }
    else if (d.kind === 'sofa') { const p = mk(d.look, d.at, d.yaw, d.pick); p.group.position.y = d.seatTop - RIG.hipY + 0.02; sofa.push({ p, d }); }
    else if (d.kind === 'queue') { d.looks.forEach(l => actors.push({ p: mk(l, d.slots[0], Math.PI, d.pick), d })); }
  }

  const lerp2 = (a, b, k) => [a[0] + (b[0] - a[0]) * k, a[1] + (b[1] - a[1]) * k];
  const dist = (a, b) => Math.hypot(b[0] - a[0], b[1] - a[1]);

  function update(t, reduce) {
    const m = reduce ? 0 : 1;
    for (const { p, d } of seated) {
      const busy = hooks.mode(d.desk) === 'busy', ph = t * (busy ? 9 : 1.3) + (d.phase || 0);
      const pose = mixPose(SEATED, SEATED, 0);
      pose.torso = [busy ? 0.24 : 0.04 + Math.sin(t * 0.5) * 0.02 * m, 0, 0];
      pose.head = [busy ? 0.18 : 0, Math.sin(t * 0.6 + (d.phase || 0)) * (busy ? 0.1 : 0.35) * m, 0];
      pose.shoulderL = [-0.95 + Math.sin(ph) * 0.05 * m * (busy ? 1 : 0), 0, -0.1]; pose.shoulderR = [-0.95 + Math.sin(ph + 2) * 0.05 * m * (busy ? 1 : 0), 0, 0.1];
      pose.elbowL = [-0.95 + Math.sin(ph + 1) * 0.07 * m * (busy ? 1 : 0), 0, 0]; pose.elbowR = [-0.95 + Math.sin(ph + 3) * 0.07 * m * (busy ? 1 : 0), 0, 0];
      setPose(p, pose);
    }
    for (const { p, d } of standing) {
      const pose = mixPose(STAND, STAND, 0); pose.head = [Math.sin(t * 0.7) * 0.05 * m, Math.sin(t * 0.4 + 1) * 0.25 * m, 0]; pose.torso = [0.03, Math.sin(t * 0.5) * 0.04 * m, 0];
      pose.shoulderR = [-0.5, 0, 0.1]; pose.elbowR = [-0.9 + Math.sin(t * 5) * 0.12 * m, 0, 0]; // working at the counter screen
      setPose(p, pose);
    }
    for (const { p } of sofa) {
      const pose = mixPose(SEATED, SEATED, 0); pose.head = [0.3 + Math.sin(t * 0.8) * 0.03 * m, 0, 0];
      pose.shoulderL = [-1.05, 0, -0.12]; pose.shoulderR = [-1.05, 0, 0.12]; pose.elbowL = [-1.25, 0, 0]; pose.elbowR = [-1.25, 0, 0]; // looking at a phone
      setPose(p, pose);
    }
    if (actors.length) queue(t, m);
  }

  // Queue: three customers rotate through "being served", "waiting", "off stage". One loop is T seconds.
  function queue(t, m) {
    const { slots, entry } = actors[0].d, T = 21, k = Math.floor(t / T), u = t % T, q0 = slots[0], q1 = slots[1];
    actors.forEach((a, i) => {
      const role = (((i - k) % 3) + 3) % 3;
      let at = null, to = null, p0 = 0, p1 = 0, walking = false, a0 = 0, a1 = 1;
      if (role === 0) { if (u < 12) at = q0; else if (u < 15) { walking = true; at = q0; to = entry; p0 = 12; p1 = 15; } }
      else if (role === 1) { if (u < 13.5) at = q1; else if (u < 15) { walking = true; at = q1; to = q0; p0 = 13.5; p1 = 15; } else at = q0; }
      else { if (u >= 15 && u < 18) { walking = true; at = entry; to = q1; p0 = 15; p1 = 18; } else if (u >= 18) at = q1; }
      const g = a.p.group;
      if (!at) { g.visible = false; return; }
      g.visible = true;
      if (!walking) {
        g.position.x = at[0]; g.position.z = at[1]; g.rotation.y = Math.PI; g.scale.setScalar(1);
        const pose = mixPose(STAND, STAND, 0); pose.torso = [0.03, 0, Math.sin(t * 0.7 + i) * 0.03 * m]; pose.head = [0, Math.sin(t * 0.5 + i * 2) * 0.2 * m, 0];
        setPose(a.p, pose); return;
      }
      const f = clamp01((u - p0) / (p1 - p0)), pos = lerp2(at, to, f), len = dist(at, to);
      g.position.x = pos[0]; g.position.z = pos[1];
      g.rotation.y = Math.atan2(to[0] - at[0], to[1] - at[1]);
      // arrivals and departures scale in or out at the slab edge instead of popping
      const edge = role === 2 ? sm(clamp01(f / 0.15)) : role === 0 ? 1 - sm(clamp01((f - 0.85) / 0.15)) : 1;
      g.scale.setScalar(Math.max(0.001, edge));
      setPose(a.p, walkPose(f * len * 6.1));
      if (role === 1) g.rotation.y = Math.PI; // stepping forward in line keeps facing the counter
    });
  }
  return { update };
}
