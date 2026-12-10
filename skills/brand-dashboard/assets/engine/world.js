// Business-world engine: an isometric room built from a scene spec. Every object carries an id; clicking it reports that id,
// and the page maps id -> data record. Swap any object's `parts` for a loaded .glb later without touching the page.
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { createPeople } from './people.js';
import MODELS from './models.js';

export function createWorld(host, spec, cb, assets = {}) {
  const P = spec.palette;
  const col = c => new THREE.Color(P[c] || c);
  const r = new THREE.WebGLRenderer({ antialias: true, alpha: true });
  r.setPixelRatio(Math.min(devicePixelRatio, 2)); r.shadowMap.enabled = true; r.shadowMap.type = THREE.PCFSoftShadowMap;
  r.domElement.style.cssText = 'display:block;width:100%;height:100%;touch-action:none';
  host.appendChild(r.domElement);
  const scene = new THREE.Scene();
  const cam = new THREE.OrthographicCamera(-1, 1, 1, -1, 0.1, 100);
  const look = new THREE.Vector3(0, 1.0, 0.3);

  const hemi = new THREE.HemisphereLight(0xffffff, 0xb9a98f, 0.95); scene.add(hemi);
  const sun = new THREE.DirectionalLight(0xffffff, 1.35); sun.position.set(7, 13, 9); sun.castShadow = true;
  sun.shadow.mapSize.set(2048, 2048); Object.assign(sun.shadow.camera, { left: -10, right: 10, top: 10, bottom: -10, near: 1, far: 40 }); sun.shadow.bias = -0.0006;
  scene.add(sun);
  const nightLights = (spec.lights || []).map(l => { const L = new THREE.PointLight(new THREE.Color(l.color || '#ffd9a0'), 0, 8, 2); L.position.set(...l.pos); L.userData.max = l.max; scene.add(L); return L; });
  const screens = [];

  // --- room shell
  const { w, d, h } = spec.room;
  const box = (s, p, c, opts = {}) => {
    const m = new THREE.Mesh(new THREE.BoxGeometry(...s), new THREE.MeshStandardMaterial({ color: col(c), roughness: opts.rough ?? 1, metalness: 0, emissive: col(opts.emit || '#000000'), emissiveIntensity: opts.emit ? 1 : 0 }));
    m.position.set(...p); m.castShadow = opts.cast !== false; m.receiveShadow = true; return m;
  };
  scene.add(box([w, 0.2, d], [0, -0.1, 0], 'floor'));
  scene.add(box([0.2, h, d + 0.2], [-w / 2 - 0.1, h / 2, 0], 'wall'));
  scene.add(box([w + 0.2, h, 0.2], [0, h / 2, -d / 2 - 0.1], 'wall2'));
  scene.add(box([0.22, 0.28, d + 0.2], [-w / 2 + 0.01, 0.14, 0], 'primary', { cast: false }));
  scene.add(box([w + 0.2, 0.28, 0.22], [0, 0.14, -d / 2 + 0.01], 'primary', { cast: false }));

  // --- objects
  const objs = {}, status = {}, picks = [], gauges = {}, counted = [];
  const mk = pt => {
    let g;
    if (pt.t === 'c') g = new THREE.CylinderGeometry(pt.s[0], pt.s[0], pt.s[1], 28);
    else if (pt.t === 's') g = new THREE.SphereGeometry(pt.s[0], 32, 20);
    else if (pt.t === 'k') g = new THREE.ConeGeometry(pt.s[0], pt.s[1], 20);
    else if (pt.t === 'p') { // real image on a flat plane (e.g. the client's logo file), unlit so the brand colour stays true
      const tex = new THREE.TextureLoader().load(assets[pt.tex]); tex.colorSpace = THREE.SRGBColorSpace; tex.anisotropy = 8;
      const m = new THREE.Mesh(new THREE.PlaneGeometry(...pt.s), new THREE.MeshBasicMaterial({ map: tex })); m.position.set(...pt.p); return m;
    }
    else g = new THREE.BoxGeometry(...pt.s);
    if (pt.gauge) g.translate(0, pt.s[1] / 2, 0); // anchor at the base so scale.y is the fill level
    const m = new THREE.Mesh(g, new THREE.MeshStandardMaterial({ color: col(pt.c), roughness: pt.rough ?? 1, metalness: pt.metal ?? 0, emissive: col(pt.emit || '#000'), emissiveIntensity: pt.emit ? (pt.ei ?? 0.9) : 0 }));
    m.position.set(...pt.p); if (pt.r) m.rotation.set(...pt.r); m.castShadow = true; m.receiveShadow = true; m.userData.base = m.material.emissiveIntensity;
    if (pt.gauge) { gauges[pt.gauge] = m; m.scale.y = 0.02; }
    if (pt.count) { m.userData.count = pt.count; counted.push(m); m.visible = false; }
    return m;
  };
  // Kenney GLB parts: centred on x/z with the base on the floor, scaled by k, every material swapped for a flat brand colour by name.
  const gl = new GLTFLoader(), parsed = {};
  const parse = name => parsed[name] || (parsed[name] = new Promise(res => { const u = MODELS[name]; gl.parse(u.buffer.slice(u.byteOffset, u.byteOffset + u.byteLength), '', res); }));
  const regPick = m => { m.userData.base = m.material.emissiveIntensity; m.userData.emitColor = m.material.emissive.clone(); picks.push(m); };
  function modelPart(pt, g, id) {
    const holder = new THREE.Group(); holder.position.set(...pt.p); if (pt.r) holder.rotation.set(...pt.r); g.add(holder);
    parse(pt.model).then(gltf => {
      const s = gltf.scene.clone(true); s.updateMatrixWorld(true);
      const b = new THREE.Box3().setFromObject(s), inner = new THREE.Group(); inner.scale.setScalar(pt.k || 2);
      s.position.set(-(b.min.x + b.max.x) / 2, -b.min.y, -(b.min.z + b.max.z) / 2); inner.add(s); holder.add(inner);
      const map = { ...spec.modelColors, ...pt.colors };
      s.traverse(m => { if (!m.isMesh) return;
        const orig = m.material, key = orig.name, c = map[key];
        m.material = new THREE.MeshStandardMaterial({ color: c ? col(c) : orig.color, roughness: 1, metalness: 0, emissive: key === 'lamp' ? col('glow') : new THREE.Color(0), emissiveIntensity: key === 'lamp' ? 0.8 : 0 });
        m.castShadow = true; m.receiveShadow = true; m.userData.obj = id; if (pt.model === 'computerScreen' && key === 'metalDark') screens.push({ mat: m.material, id }); if (!id.startsWith('_')) regPick(m); });
      glow();
    });
  }
  for (const o of spec.objects) {
    const g = new THREE.Group(); g.position.set(o.pos[0], 0, o.pos[1]); g.rotation.y = o.rot || 0; g.userData.id = o.id;
    for (const pt of o.parts) { if (pt.t === 'm') { modelPart(pt, g, o.id); continue; } const m = mk(pt); m.userData.obj = o.id; if (pt.status) { m.userData.statusLight = true; status[o.id] = m; } g.add(m); if (!o.id.startsWith('_')) picks.push(m); }
    scene.add(g); objs[o.id] = { g, o };
  }
  const plane = objs.plane && objs.plane.g;
  const modes = {};
  const people = spec.people ? createPeople(scene, spec.people, P, { pick: m => picks.push(m), mode: id => modes[id] || 'free' }) : null;

  // --- labels (HTML overlay, positioned from the 3D object)
  const labelHost = document.createElement('div'); labelHost.style.cssText = 'position:absolute;inset:0;pointer-events:none;overflow:hidden';
  host.appendChild(labelHost);
  const labels = {};
  for (const o of spec.objects) if (o.label) { const e = document.createElement('div'); e.className = 'olabel'; e.textContent = o.label; labelHost.appendChild(e); labels[o.id] = e; }

  // --- picking, hover, selection
  const ray = new THREE.Raycaster(), ndc = new THREE.Vector2();
  let hover = null, sel = null;
  for (const m of picks) m.userData.emitColor = m.material.emissive.clone();
  const glow = () => { for (const m of picks) { if (m.userData.statusLight || m.userData.noGlow) continue; const id = m.userData.obj, k = id === sel ? 0.5 : id === hover ? 0.28 : 0;
    if (k) { m.material.emissive.set(P.accent); m.material.emissiveIntensity = k; } else { m.material.emissive.copy(m.userData.emitColor); m.material.emissiveIntensity = m.userData.base; } } };
  const pick = e => { const b = r.domElement.getBoundingClientRect(); ndc.set(((e.clientX - b.left) / b.width) * 2 - 1, -((e.clientY - b.top) / b.height) * 2 + 1); ray.setFromCamera(ndc, cam); const hit = ray.intersectObjects(picks, false)[0]; return hit ? hit.object.userData.obj : null; };

  // --- camera rig: orbit, zoom, pan, inertia, ease-to-focus
  const Y = new THREE.Vector3(0, 1, 0), clampY = v => Math.max(-0.9, Math.min(0.9, v)), clampZ = v => Math.max(0.6, Math.min(2.6, v));
  const cs = { yaw: 0, yawT: 0, yawV: 0, zoom: 1, zoomT: 1, pan: new THREE.Vector3(), panT: new THREE.Vector3() };
  const lookBase = look.clone(), ptrs = new Map(); let drag = null, moved = false, pinch0 = 0, zoom0 = 1, hh = 5.7;
  const fly = { on: false, i: 0, t: 0 };
  const d0 = r.domElement;
  function panBy(dx, dy) {
    const s = (2 * hh) / host.clientHeight / cs.zoom, right = new THREE.Vector3(1, 0, -1).normalize().applyAxisAngle(Y, cs.yaw), fwd = new THREE.Vector3(-1, 0, -1).normalize().applyAxisAngle(Y, cs.yaw);
    cs.panT.addScaledVector(right, -dx * s).addScaledVector(fwd, dy * s); cs.panT.y = 0; if (cs.panT.length() > 4) cs.panT.setLength(4);
  }
  d0.addEventListener('contextmenu', e => e.preventDefault());
  d0.addEventListener('pointerdown', e => {
    d0.setPointerCapture(e.pointerId); ptrs.set(e.pointerId, { x: e.clientX, y: e.clientY }); moved = false; fly.on = false; cs.yawV = 0;
    if (ptrs.size === 2) { const [a, b] = [...ptrs.values()]; pinch0 = Math.hypot(a.x - b.x, a.y - b.y); zoom0 = cs.zoomT; }
    drag = { x: e.clientX, y: e.clientY, btn: e.button, shift: e.shiftKey };
  });
  d0.addEventListener('pointermove', e => {
    const p = ptrs.get(e.pointerId);
    if (p) {
      if (ptrs.size === 2) { p.x = e.clientX; p.y = e.clientY; const [a, b] = [...ptrs.values()]; if (pinch0) cs.zoomT = clampZ(zoom0 * Math.hypot(a.x - b.x, a.y - b.y) / pinch0); moved = true; return; }
      const dx = e.clientX - p.x, dy = e.clientY - p.y; p.x = e.clientX; p.y = e.clientY;
      if (Math.abs(e.clientX - drag.x) + Math.abs(e.clientY - drag.y) > 4) moved = true;
      if (moved) { if (drag.btn === 2 || drag.shift) panBy(dx, dy); else { cs.yawV = dx * 0.004; cs.yawT = clampY(cs.yawT + cs.yawV); } }
      return;
    }
    const id = pick(e); if (id !== hover) { hover = id; d0.style.cursor = id ? 'pointer' : 'grab'; glow(); }
  });
  const up = e => { if (!ptrs.has(e.pointerId)) return; if (!moved && ptrs.size === 1) { const id = pick(e); if (id) api.select(id); } ptrs.delete(e.pointerId); if (ptrs.size < 2) pinch0 = 0; if (!ptrs.size) drag = null; };
  d0.addEventListener('pointerup', up); d0.addEventListener('pointercancel', up);
  d0.addEventListener('pointerleave', () => { hover = null; glow(); });
  d0.addEventListener('wheel', e => { e.preventDefault(); fly.on = false; cs.zoomT = clampZ(cs.zoomT * Math.exp(-e.deltaY * 0.0012)); }, { passive: false });
  d0.style.cursor = 'grab';

  function size() {
    const W = host.clientWidth, H = host.clientHeight; r.setPixelRatio(Math.min(devicePixelRatio, 2)); r.setSize(W, H, false); const a = W / H;
    hh = Math.max(5.7, 7.3 / a); const sx = W >= 900 ? 155 * (2 * hh / H) : 0; // keep the room clear of the floating card on wide screens
    cam.left = -hh * a + sx; cam.right = hh * a + sx; cam.top = hh; cam.bottom = -hh; cam.updateProjectionMatrix();
  }
  new ResizeObserver(size).observe(host); size();

  // --- selection ring + pin, ripples
  const ringMat = () => new THREE.MeshBasicMaterial({ color: new THREE.Color(P.accent), transparent: true, opacity: 0.95, side: THREE.DoubleSide, depthTest: false });
  const ring = new THREE.Mesh(new THREE.RingGeometry(0.9, 1, 64), ringMat()); ring.rotation.x = -Math.PI / 2; ring.visible = false; ring.renderOrder = 5; scene.add(ring);
  const pin = new THREE.Group(); const pinMat = new THREE.MeshBasicMaterial({ color: new THREE.Color(P.accent), depthTest: false });
  const cone = new THREE.Mesh(new THREE.ConeGeometry(0.16, 0.4, 20), pinMat); cone.rotation.x = Math.PI; cone.position.y = 0.2; const ball = new THREE.Mesh(new THREE.SphereGeometry(0.2, 20, 14), pinMat); ball.position.y = 0.55;
  pin.add(cone, ball); pin.visible = false; pin.traverse(m => { m.renderOrder = 6; }); scene.add(pin);
  const ripples = [], box3 = new THREE.Box3(), ctr = new THREE.Vector3(), sz = new THREE.Vector3();

  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches, tmp = new THREE.Vector3();
  const flash = {};
  let simT = 0, speed = 1, prev = performance.now(), night = 0, nightT = 0;
  const hemiDay = new THREE.Color(0xffffff), hemiNight = new THREE.Color(0x8fa4ff), sunDay = new THREE.Color(0xffffff), sunNight = new THREE.Color(0x9db3ff);
  const KEYS = [['counter', 0.35, 1.7], ['desk-1', 0.2, 1.8], ['desk-2', 0, 1.8], ['desk-3', -0.2, 1.8], ['globe', 0.1, 1.7], ['map', -0.5, 1.6], ['rack', -0.4, 1.7], ['sofa', 0.2, 1.7], ['plane', 0, 1.4]];

  function focusOn(id, z) {
    const o = objs[id]; if (!o) return; box3.setFromObject(o.g); box3.getCenter(ctr);
    cs.panT.set(ctr.x - lookBase.x, 0, ctr.z - lookBase.z); if (cs.panT.length() > 4) cs.panT.setLength(4); cs.zoomT = z || 1.6;
  }
  const home = () => { cs.panT.set(0, 0, 0); cs.zoomT = 1; cs.yawT = 0; };

  function frame(now) {
    const dt = Math.min(0.1, (now - prev) / 1000); prev = now; simT += dt * speed; const t = simT, rt = now / 1000;
    if (fly.on) {
      fly.t -= dt;
      if (fly.t <= 0) { if (fly.i >= KEYS.length) { fly.on = false; home(); cb && cb(null, 'fly-end'); } else { const [id, yw, z] = KEYS[fly.i++]; fly.t = 3.4; api.select(id, false); focusOn(id, z); cs.yawT = yw; } }
    }
    if (!ptrs.size) { cs.yawT = clampY(cs.yawT + cs.yawV); cs.yawV *= 0.92; if (Math.abs(cs.yawV) < 1e-4) cs.yawV = 0; }
    cs.yaw += (cs.yawT - cs.yaw) * 0.1; cs.zoom += (cs.zoomT - cs.zoom) * 0.1; cs.pan.lerp(cs.panT, 0.1);
    cam.zoom = cs.zoom; cam.updateProjectionMatrix();
    look.copy(lookBase).add(cs.pan);
    const dir = new THREE.Vector3(1, 0.95, 1).normalize().applyAxisAngle(Y, cs.yaw);
    cam.position.copy(look).addScaledVector(dir, 30); cam.lookAt(look);

    night += (nightT - night) * 0.05; hemi.intensity = THREE.MathUtils.lerp(0.95, 0.32, night); hemi.color.lerpColors(hemiDay, hemiNight, night);
    sun.intensity = THREE.MathUtils.lerp(1.35, 0.3, night); sun.color.lerpColors(sunDay, sunNight, night);
    for (const L of nightLights) L.intensity = night * L.userData.max;
    for (const s of screens) { const own = s.id === sel || s.id === hover; if (!own) { s.mat.emissive.set('#8fd3ff'); s.mat.emissiveIntensity = night * 0.9; } }

    if (plane && !reduce) { const a = t * 0.55, c = objs.plane.o.orbit; plane.position.set(c[0] + Math.cos(a) * c[2], c[3] + Math.sin(a * 2) * 0.12, c[1] + Math.sin(a) * c[2]); plane.rotation.y = -a; }
    if (people) people.update(t, reduce);
    for (const id in status) { const m = status[id]; const f = flash[id] ? Math.max(0, 1 - (rt - flash[id]) / 1.2) : 0; m.material.emissiveIntensity = 0.7 + f * 1.6 + (status[id].userData.mode === 'busy' && !reduce ? Math.sin(rt * 4) * 0.25 : 0); }

    if (sel && objs[sel]) {
      box3.setFromObject(objs[sel].g); box3.getCenter(ctr); box3.getSize(sz);
      const rad = Math.max(0.7, Math.min(2.2, Math.max(sz.x, sz.z) * 0.62)), pulse = reduce ? 1 : 1 + Math.sin(rt * 3) * 0.04;
      ring.visible = pin.visible = true; ring.position.set(ctr.x, 0.04, ctr.z); ring.scale.setScalar(rad * pulse);
      pin.position.set(ctr.x, box3.max.y + 0.35 + (reduce ? 0 : Math.sin(rt * 3) * 0.08), ctr.z);
    } else ring.visible = pin.visible = false;
    for (let i = ripples.length - 1; i >= 0; i--) { const rp = ripples[i], k = (rt - rp.t0) / 1.5; if (k >= 1) { scene.remove(rp.m); rp.m.geometry.dispose(); rp.m.material.dispose(); ripples.splice(i, 1); continue; } rp.m.scale.setScalar(0.5 + k * 2.4); rp.m.material.opacity = 0.9 * (1 - k); }

    r.render(scene, cam);
    const W = host.clientWidth, H = host.clientHeight;
    for (const id in labels) { const o = objs[id]; tmp.set(0, o.o.labelY || 1.9, 0).applyMatrix4(o.g.matrixWorld).project(cam); const e = labels[id]; e.style.transform = `translate(-50%,-100%) translate(${(tmp.x * 0.5 + 0.5) * W}px,${(-tmp.y * 0.5 + 0.5) * H}px)`; e.classList.toggle('on', id === sel); }
    requestAnimationFrame(frame);
  }
  requestAnimationFrame(frame);

  const api = {
    select(id, focus = true) { sel = id; glow(); if (focus && id) { focusOn(id, Math.max(cs.zoomT, 1.5)); } cb && cb(id); },
    setStatus(id, mode) { modes[id] = mode; const m = status[id]; if (!m) return; m.userData.mode = mode; const c = { free: '#46d39a', busy: '#f5a524', away: '#8892b0' }[mode] || '#46d39a'; m.material.color.set(c); m.material.emissive.set(c); m.userData.emitColor.set(c); },
    pulse(id) { flash[id] = performance.now() / 1000; },
    ripple(id) { const o = objs[id]; if (!o) return; box3.setFromObject(o.g); box3.getCenter(ctr); const m = new THREE.Mesh(new THREE.RingGeometry(0.9, 1, 48), ringMat()); m.rotation.x = -Math.PI / 2; m.position.set(ctr.x, 0.05, ctr.z); m.renderOrder = 4; scene.add(m); ripples.push({ m, t0: performance.now() / 1000 }); },
    // data-driven geometry: a gauge bar's height and colour, and how many stacked props are shown
    setGauge(key, ratio, over) { const m = gauges[key]; if (!m) return; m.scale.y = Math.max(0.02, Math.min(1, ratio)); m.material.color.set(over ? P.primary : P.accent); },
    setCount(key, n) { for (const m of counted) if (m.userData.count.key === key) m.visible = m.userData.count.idx < n; },
    setSpeed(n) { speed = n; },
    time: () => simT,
    setNight(on) { nightT = on ? 1 : 0; },
    flyThrough() { fly.on = true; fly.i = 0; fly.t = 0; },
    stopFly() { fly.on = false; },
    home,
    ids: () => Object.keys(objs),
  };
  glow();
  return api;
}
