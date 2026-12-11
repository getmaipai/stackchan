// The 3D StackChan of the virtual unit view: the rigged body model (model/stackchan.glb, built from the official structure files),
// orbit camera, clickable USB-C port and power button, two servo axes, live screen and lights.
// Units: 1 unit = 1 cm; the model is in meters and is scaled by 100. Every size, joint axis and limit comes from the model's own nodes
// (see model/README.md); nothing is measured here.
// The flat screen stays the truth source: this file only wraps /frame.png on the body. Placement: host-side development tool; no firmware change.

// Read a binary glTF file into three.js objects. The model has one embedded buffer, no textures and no extensions, so this small reader
// covers it and the page needs no second script from the network.
function readGlb(THREE, bytes) {
  const dv = new DataView(bytes);
  if (dv.getUint32(0, true) !== 0x46546C67) throw new Error('not a glb file');
  const jsonLen = dv.getUint32(12, true);
  const doc = JSON.parse(new TextDecoder().decode(new Uint8Array(bytes, 20, jsonLen)));
  const bin = bytes.slice(20 + jsonLen + 8);
  const srgb = v => Math.pow(Math.max(0, Math.min(1, v)), 1 / 2.2);   // the file stores linear color; this renderer draws colors as given
  const width = {SCALAR: 1, VEC2: 2, VEC3: 3};
  const arrays = {5126: Float32Array, 5123: Uint16Array, 5125: Uint32Array, 5120: Int8Array};
  function accessor(i) {   // also reads the web copy: 16-bit positions and 8-bit normals, each padded to four bytes
    const a = doc.accessors[i], v = doc.bufferViews[a.bufferView], T = arrays[a.componentType], n = width[a.type], per = (v.byteStride || 0) / T.BYTES_PER_ELEMENT;
    if (per && per !== n) {
      const src = new T(bin, v.byteOffset || 0, a.count * per), dst = new T(a.count * n);
      for (let k = 0; k < a.count; k++) for (let c = 0; c < n; c++) dst[k * n + c] = src[k * per + c];
      return new THREE.BufferAttribute(dst, n, !!a.normalized);
    }
    return new THREE.BufferAttribute(new T(bin, v.byteOffset || 0, a.count * n), n, !!a.normalized);
  }
  // The housings are matte molded plastic with a fine grain. The file has no pictures in it, so the grain is made here to the numbers
  // measured in the owner's close-ups: features about 0.1 mm across and a brightness spread of about 3 percent seen square on
  // (a 10 percent range, evenly spread, has that spread). It shows only when the view is close, as on the real unit.
  const GRAINY = {shell: 1, core: 1, base: 1, neck: 1, servo: 1, button: 1};
  const grain = shader => {
    shader.vertexShader = 'varying vec3 vGrain;\n' + shader.vertexShader.replace('#include <begin_vertex>', '#include <begin_vertex>\n  vGrain = position;');
    shader.fragmentShader = 'varying vec3 vGrain;\n' + shader.fragmentShader.replace('#include <color_fragment>',
      '#include <color_fragment>\n  vec3 gc = floor(vGrain * 10000.0);\n  float gn = fract(sin(dot(gc, vec3(12.9898, 78.233, 37.719))) * 43758.5453);\n  diffuseColor.rgb *= 0.95 + 0.10 * gn;');
  };
  const materials = doc.materials.map(m => {
    const c = m.pbrMetallicRoughness.baseColorFactor;
    const mat = new THREE.MeshStandardMaterial({color: new THREE.Color(srgb(c[0]), srgb(c[1]), srgb(c[2])),
      metalness: m.pbrMetallicRoughness.metallicFactor, roughness: m.pbrMetallicRoughness.roughnessFactor});
    mat.name = m.name;
    if (GRAINY[m.name]) mat.onBeforeCompile = grain;
    return mat;
  });
  const byName = {};
  const nodes = doc.nodes.map(n => {
    const g = new THREE.Group(); g.name = n.name; g.userData = n.extras || {};
    if (n.translation) g.position.fromArray(n.translation);
    if (n.mesh !== undefined) for (const p of doc.meshes[n.mesh].primitives) {
      const geo = new THREE.BufferGeometry();
      geo.setAttribute('position', accessor(p.attributes.POSITION));
      geo.setAttribute('normal', accessor(p.attributes.NORMAL));
      if (p.attributes.TEXCOORD_0 !== undefined) geo.setAttribute('uv', accessor(p.attributes.TEXCOORD_0));
      geo.setIndex(accessor(p.indices));
      const mesh = new THREE.Mesh(geo, materials[p.material]); mesh.name = n.name; g.add(mesh);
    }
    byName[n.name] = g;
    return g;
  });
  doc.nodes.forEach((n, i) => (n.children || []).forEach(c => {
    const ch = doc.nodes[c];
    if (!/\.mesh$/.test(ch.name)) { nodes[i].add(nodes[c]); return; }
    for (const mesh of [...nodes[c].children]) {   // the web copy keeps each mesh on a child that carries its scale: put the mesh on the named node itself
      mesh.position.fromArray(ch.translation || [0, 0, 0]); mesh.scale.fromArray(ch.scale || [1, 1, 1]); mesh.name = n.name; nodes[i].add(mesh);
    }
  }));
  const root = new THREE.Group();
  doc.scenes[doc.scene || 0].nodes.forEach(i => root.add(nodes[i]));
  return {root, byName};
}

function initRobot(THREE, canvas, hooks) {
  const cv = canvas;
  const r = new THREE.WebGLRenderer({canvas: cv, antialias: true});
  r.setPixelRatio(Math.min(2, window.devicePixelRatio || 1));
  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0x11171c);
  const cam = new THREE.PerspectiveCamera(35, 1, 0.1, 200);
  const hemi = new THREE.HemisphereLight(0xffffff, 0x50565e, 0.5); scene.add(hemi);
  const key = new THREE.DirectionalLight(0xffffff, 0.4); key.position.set(8, 14, 12); scene.add(key);
  const rim = new THREE.DirectionalLight(0xdde6ff, 0.35); rim.position.set(-9, 6, -10); scene.add(rim);
  const fill = new THREE.DirectionalLight(0xffffff, 0.25); fill.position.set(-10, 4, 9); scene.add(fill);
  const back = new THREE.DirectionalLight(0xffffff, 0.25); back.position.set(10, 5, -9); scene.add(back);
  const below = new THREE.DirectionalLight(0xffffff, 0.3); below.position.set(2, -10, 6); scene.add(below);   // so the underside reads when the view looks up at it
  const ROOM_GAIN = 1.15;   // set so the shell's measured gray draws as bright as it photographs in daylight (see MATCH.md)
  const ROOM = [[hemi, 0.5], [key, 0.4], [rim, 0.35], [fill, 0.25], [back, 0.25], [below, 0.3]];   // the room's own light; "Dim room" turns it down so the unit's lights carry the picture
  // one soft round glow, drawn once and reused: a lit light gets it as an additive halo (no second script from the network)
  const glowTex = (() => { const c = document.createElement('canvas'); c.width = c.height = 64; const g = c.getContext && c.getContext('2d'); if (!g) return null;
    const grad = g.createRadialGradient(32, 32, 0, 32, 32, 32); grad.addColorStop(0, 'rgba(255,255,255,1)'); grad.addColorStop(0.25, 'rgba(255,255,255,0.55)'); grad.addColorStop(0.6, 'rgba(255,255,255,0.12)'); grad.addColorStop(1, 'rgba(255,255,255,0)');
    g.fillStyle = grad; g.fillRect(0, 0, 64, 64); const t = new THREE.CanvasTexture(c); return t; })();
  const halo = (parent, size) => { const sp = new THREE.Sprite(new THREE.SpriteMaterial({map: glowTex, color: 0x000000, blending: THREE.AdditiveBlending, depthWrite: false, transparent: true}));
    sp.scale.setScalar(size); sp.visible = false; sp.renderOrder = 4; parent.add(sp); return sp; };

  const robot = new THREE.Group(); scene.add(robot);
  const BASE_MID = new THREE.Vector3(0, 0.56, 0);
  // table
  const table = new THREE.Mesh(new THREE.CircleGeometry(16, 64), new THREE.MeshStandardMaterial({color: 0x1b2027, roughness: 1}));
  table.rotation.x = -Math.PI / 2; scene.add(table);
  const grid = new THREE.GridHelper(32, 32, 0x34434b, 0x252f36); grid.position.y = 0.012; scene.add(grid);
  const shadowCanvas=document.createElement('canvas');shadowCanvas.width=shadowCanvas.height=128;const shadowCtx=shadowCanvas.getContext('2d');
  const shadowGrad=shadowCtx.createRadialGradient(64,64,3,64,64,62);shadowGrad.addColorStop(0,'rgba(0,0,0,0.30)');shadowGrad.addColorStop(0.45,'rgba(0,0,0,0.16)');shadowGrad.addColorStop(1,'rgba(0,0,0,0)');shadowCtx.fillStyle=shadowGrad;shadowCtx.fillRect(0,0,128,128);
  const contactShadow=new THREE.Mesh(new THREE.PlaneGeometry(4.2,3.2),new THREE.MeshBasicMaterial({map:new THREE.CanvasTexture(shadowCanvas),transparent:true,depthWrite:false}));contactShadow.rotation.x=-Math.PI/2;contactShadow.position.set(0,0.02,0);scene.add(contactShadow);

  // ---- the body: filled in when the model file arrives
  const tex = new THREE.Texture(); tex.minFilter = THREE.LinearFilter; tex.flipY = false;   // the model's screen UV has 0,0 at the top left
  const M = {ready: false, yaw: null, pitch: null, screen: null, headMeshes: [], leds: [], button: null, portHit: null, btnHit: null,
             parts: [], hits: [], solid: [], aux: new Set(), hover: null, yawCmd: [-128, 128], pitchCmd: [3, 87], lookKey: '', labels: [], demoAt: 0,
             yawAxis: new THREE.Vector3(0, -1, 0), pitchAxis: new THREE.Vector3(-1, 0, 0), yawLim: [-128, 128], pitchLim: [0, 90], pitchY: 4.35, topY: 7.05, baseTopY: 1.13};
  const cable = new THREE.Group(); cable.visible = false; robot.add(cable);
  const axes = new THREE.Group(); robot.add(axes);
  const yawGizmo = new THREE.Group(), pitchGizmo = new THREE.Group(); axes.add(yawGizmo); axes.add(pitchGizmo);

  function install(model) {
    const N = model.byName; M.nodes = N;
    for (const name of ['base', 'yaw_joint', 'pitch_joint', 'head', 'screen_plane', 'usb_c_port', 'power_button', 'ring_light_0', 'ring_light_11'])
      if (!N[name]) throw new Error('the model has no node named ' + name);
    model.root.scale.setScalar(100); robot.add(model.root); robot.updateMatrixWorld(true);
    M.yaw = N.yaw_joint; M.pitch = N.pitch_joint;
    const yj = M.yaw.userData.joint, pj = M.pitch.userData.joint;
    M.yawAxis.fromArray(yj.axis); M.pitchAxis.fromArray(pj.axis);
    M.yawLim = yj.limit_deg; M.pitchLim = pj.geometry_free_deg || [0, 90]; M.yawCmd = yj.limit_deg; M.pitchCmd = pj.limit_deg;   // the head moves freely between these; the firmware range sits inside
    const wp = o => o.getWorldPosition(new THREE.Vector3());
    M.pitchY = wp(M.pitch).y; M.topY = M.pitchY + 2.7;
    M.baseTopY = new THREE.Box3().setFromObject(N.base.children.find(c => c.isMesh)).max.y;
    // the screen: the live frame on the model's quad
    M.screen = N.screen_plane.children.find(c => c.isMesh);
    M.screen.material = new THREE.MeshBasicMaterial({map: tex});
    N.head.traverse(o => { if (o.isMesh) M.headMeshes.push(o); });
    // the 12 lights, each with its own plain material
    for (let i = 0; i < 12; i++) {
      const m = N['ring_light_' + i].children.find(c => c.isMesh);
      m.material = new THREE.MeshBasicMaterial({color: 0x222222}); M.leds.push(m);
    }
    // The lights as light: each bar is a frosted guide lit along its length by its six lights; each lit light has a halo; the small lights on
    // the ring board are bright points; four spot lights at the ring board color what is near them, so the glow shows inside the open back.
    M.bars = [];
    for (const name of ['light_bar_left', 'light_bar_right']) {
      const node = N[name], mesh = node && node.children.find(c => c.isMesh); if (!mesh) continue;
      const pos = mesh.geometry.attributes.position; let z0 = -1e9, z1 = 1e9;
      for (let i = 0; i < pos.count; i++) { z0 = Math.max(z0, pos.getZ(i)); z1 = Math.min(z1, pos.getZ(i)); }
      const along = new Float32Array(pos.count);   // where each corner sits along the bar: 0 at the front light, 5 at the back one
      for (let i = 0; i < pos.count; i++) along[i] = (z0 - pos.getZ(i)) / (z0 - z1) * 5;
      mesh.geometry.setAttribute('color', new THREE.BufferAttribute(new Float32Array(pos.count * 3), 3));
      mesh.material = new THREE.MeshBasicMaterial({vertexColors: true}); M.leds.push(mesh);
      M.bars.push({mesh, along, lights: node.userData.lights || [0, 1, 2, 3, 4, 5]});
    }
    M.ringLeds = []; M.halos = []; M.ledHalos = [];
    for (let i = 0; i < 12; i++) {
      const node = N['ring_led_' + i], m = node && node.children.find(c => c.isMesh);
      if (m) { m.material = new THREE.MeshBasicMaterial({color: 0x8a8a84}); M.leds.push(m); M.ringLeds[i] = m; M.ledHalos[i] = halo(node, 0.007); }
      M.halos[i] = halo(N['ring_light_' + i], 0.009);   // small, so the glow stays on the bar and does not spill onto the controller
    }
    M.gaps = ['top_gap_left', 'top_gap_right'].map(name => { const node = N[name], m = node && node.children.find(c => c.isMesh); if (!m) return null;
      m.material = new THREE.MeshBasicMaterial({color: 0x050505}); M.leds.push(m); return {m, sp: halo(node, 0.008), px: node.userData.lights || []}; }).filter(Boolean);   // the unsealed slits behind the top connectors
    // The ribbon cable is one cable: its C rides on the head, its flat run on the holder, and the stretch between them bends as the head
    // nods. The model stores that stretch for a level head; here it is redrawn for the head's angle so the cable never looks like two.
    const br = N.ribbon_bridge && N.ribbon_bridge.userData.bridge;
    if (br) {
      const still = N.ribbon_bridge.children.find(c => c.isMesh), SEG = 12, SIDES = 12, W = br.wires;   // the same round section as the rest of the ribbon
      const geo = new THREE.BufferGeometry(), pos = new Float32Array(W * (SEG + 1) * SIDES * 3), idx = [];
      for (let w = 0; w < W; w++) for (let k = 0; k < SEG; k++) for (let q = 0; q < SIDES; q++) {
        const a = (w * (SEG + 1) + k) * SIDES + q, b = (w * (SEG + 1) + k) * SIDES + (q + 1) % SIDES, c = a + SIDES, d = b + SIDES;
        idx.push(a, d, b, a, c, d);   // wound so the faces point outward
      }
      geo.setAttribute('position', new THREE.BufferAttribute(pos, 3)); geo.setIndex(idx);
      const bm = still.material.clone(); bm.side = THREE.DoubleSide;   // lit from both sides, so the stretch never shows as a dark gap
      const mesh = new THREE.Mesh(geo, bm); mesh.frustumCulled = false; M.yaw.add(mesh); still.visible = false;
      M.bridge = {mesh, pos, SEG, SIDES, W, br, key: null, from: new THREE.Vector3().fromArray(br.from.point_m), to: new THREE.Vector3().fromArray(br.to.point_m),
                  d0: new THREE.Vector3().fromArray(br.from.direction), d1: new THREE.Vector3().fromArray(br.to.direction)};
    }
    M.glowLights = [[0, 1, 2], [3, 4, 5], [6, 7, 8], [9, 10, 11]].map(px => {
      // a spot aimed down, inward and a little to the back: it colors the inside of the shell and the holder, and nothing ahead of the
      // ring board, so no light falls on the controller or its screen (the real unit leaks none there)
      const l = new THREE.SpotLight(0x000000, 0, 7, 1.2, 0.5, 2), at = new THREE.Vector3();
      for (const i of px) at.add((N['ring_led_' + i] || N['ring_light_' + i]).position); at.multiplyScalar(1 / px.length); at.y -= 0.002;
      l.position.copy(at); l.target.position.set(at.x * 0.5, at.y - 0.02, at.z - 0.008); N.head.add(l); N.head.add(l.target); return {l, px};
    });
    // click targets: the port on the back of the base and the power button on the head, each with a bigger unseen target (sizes in meters)
    const unseen = new THREE.MeshBasicMaterial({visible: false});
    // each switch has a generous unseen target and a yellow glow that shows while the pointer is over it
    const glow = new THREE.MeshBasicMaterial({color: 0xffd34d, transparent: true, opacity: 0.5, depthTest: false});
    const onHead = node => { for (let o = node; o; o = o.parent) if (o === N.head) return true; return false; };
    const addSwitch = (node, geo, label, act) => {
      const mesh = new THREE.Mesh(geo, unseen), hl = new THREE.Mesh(geo, glow); hl.visible = false; hl.renderOrder = 6; hl.scale.setScalar(0.75);
      node.add(mesh); node.add(hl); M.aux.add(mesh); M.aux.add(hl); M.hits.push({mesh, hl, label, act, name: node.name, onHead: onHead(node)}); return mesh;
    };
    // the unit has two USB-C sockets on one USB path: the back one on the base and the side one on the controller
    M.portHit = addSwitch(N.usb_c_port, new THREE.BoxGeometry(0.028, 0.016, 0.018), 'Back USB-C socket (on the base): click to plug or unplug its cable. Same USB path as the side socket: power and data', () => hooks.togglePort('back'));
    if (N.usb_c_otg) {
      M.sideHit = addSwitch(N.usb_c_otg, new THREE.BoxGeometry(0.012, 0.018, 0.012), 'Side USB-C socket (on the controller): click to plug or unplug its cable. Same USB path as the back socket: power and data', () => hooks.togglePort('side'));
      // its cable rides on the head: a small plug straight out of the side, then the lead drooping down (sizes in meters, the node's own frame)
      const side = new THREE.Group(); side.visible = false; N.usb_c_otg.add(side); M.sideCable = side;
      const metal = new THREE.MeshStandardMaterial({color: 0xb7bcc4, metalness: 0.5, roughness: 0.35}), dark = new THREE.MeshStandardMaterial({color: 0x30353d, roughness: 0.6});
      const tip2 = new THREE.Mesh(new THREE.BoxGeometry(0.006, 0.008, 0.0024), metal); tip2.position.set(-0.0005, 0, 0);
      const grip = new THREE.Mesh(new THREE.BoxGeometry(0.007, 0.0088, 0.0036), dark); grip.position.set(-0.007, 0, 0);
      const lead = new THREE.CatmullRomCurve3([new THREE.Vector3(-0.0105, 0, 0), new THREE.Vector3(-0.02, -0.001, 0), new THREE.Vector3(-0.03, -0.012, -0.004), new THREE.Vector3(-0.034, -0.035, -0.012), new THREE.Vector3(-0.036, -0.06, -0.03)]);
      for (const m of [tip2, grip, new THREE.Mesh(new THREE.TubeGeometry(lead, 30, 0.0011, 8, false), new THREE.MeshStandardMaterial({color: 0x2a2f36, roughness: 0.7}))]) { side.add(m); M.aux.add(m); }
    }
    M.btnHit = addSwitch(N.power_button, new THREE.SphereGeometry(0.008, 10, 10), 'Power button: click to turn the unit off or on', () => hooks.togglePower());
    if (N.reset_button) addSwitch(N.reset_button, new THREE.SphereGeometry(0.006, 10, 10), 'Reset button: a click restarts the unit (on the real one, a 3 second hold enters download mode)', () => hooks.reset && hooks.reset());
    for (let i = 0; i < 3; i++) if (N['touch_back_' + i])
      addSwitch(N['touch_back_' + i], new THREE.BoxGeometry(0.016, 0.004, 0.008), 'Head touch pad ' + (i + 1) + ' of 3 (' + ['front', 'middle', 'back'][i] + '): a click is a touch on the head', () => { flash('touch_back_' + i); if (hooks.headTouch) hooks.headTouch(i); });
    // the cable into the port, and the charge light beside it
    const p = wp(N.usb_c_port), pz = p.z - 0.1;
    // a USB-C plug is small: a metal tip 8.3 x 2.5 mm that goes into the socket and a short grip barely wider, so it hides little of the base
    const tip = new THREE.Mesh(new THREE.BoxGeometry(0.8, 0.24, 0.6), new THREE.MeshStandardMaterial({color: 0xb7bcc4, metalness: 0.5, roughness: 0.35}));
    tip.position.set(0, p.y, pz + 0.05); cable.add(tip);
    const plug = new THREE.Mesh(new THREE.BoxGeometry(0.95, 0.42, 0.9), new THREE.MeshStandardMaterial({color: 0x30353d, roughness: 0.6}));
    plug.position.set(0, p.y, pz - 0.6); cable.add(plug); M.plug = plug;
    const curve = new THREE.CatmullRomCurve3([new THREE.Vector3(0, p.y, pz - 1.05), new THREE.Vector3(0, p.y, pz - 2.2), new THREE.Vector3(0.8, 0.25, pz - 4.5), new THREE.Vector3(2.5, 0.2, pz - 8), new THREE.Vector3(4, 0.2, pz - 12)]);
    cable.add(new THREE.Mesh(new THREE.TubeGeometry(curve, 40, 0.11, 10, false), new THREE.MeshStandardMaterial({color: 0x2a2f36, roughness: 0.7})));
    // the two small lights: the red one in the holder back and the one under the screen edge
    const lamp = (node, label) => { if (!node) return null; const m = node.children.find(c => c.isMesh); m.material = new THREE.MeshBasicMaterial({color: 0x000000}); addSwitch(node, new THREE.SphereGeometry(0.003, 6, 6), label, () => {}); return m; };
    M.chargeLed = lamp(N.back_charge_led, 'Power light at the back: lit while the unit has USB power (observed on the real unit, 2026-11-18)');
    M.bottomLed = lamp(N.screen_bottom_led, 'Power light under the screen: lit with USB power, the same as the one at the back (observed on the real unit, 2026-11-18): red');
    M.powerGlow = [N.back_charge_led, N.screen_bottom_led].map((node, k) => { if (!node) return null;
      const l = new THREE.PointLight(0xff3b30, 0, 3, 2); node.add(l); return {l, sp: halo(node, k ? 0.006 : 0.009), color: 0xff3b30}; });   // both are red on the real unit
    if (N.sd_slot) addSwitch(N.sd_slot, new THREE.BoxGeometry(0.016, 0.005, 0.005), 'Card slot (microSD)', () => {});
    // the axes gizmo sits on the model's own joints
    yawGizmo.position.set(0, M.baseTopY + 0.05, 0); pitchGizmo.position.set(0, M.pitchY, 0);
    const yawLine = new THREE.Mesh(new THREE.CylinderGeometry(0.03, 0.03, M.topY + 2.4, 8), new THREE.MeshBasicMaterial({color: 0x3ddc84}));
    yawLine.position.set(0, (M.topY + 2.4) / 2, 0); axes.add(yawLine);
    const pitchLine = new THREE.Mesh(new THREE.CylinderGeometry(0.03, 0.03, 8.2, 8), new THREE.MeshBasicMaterial({color: 0xff6b6b}));
    pitchLine.rotation.z = Math.PI / 2; pitchLine.position.set(0, M.pitchY, 0); axes.add(pitchLine);
    // every drawn part remembers its own material and which link it rides on, for the Show inside and Show motion looks
    const SHELL = {shell: 1, core: 1, glass: 1, neck: 1, servo: 1, base: 1, sticker: 1, sticker_ink: 1, sticker_dark: 1, sticker_gray: 1, sticker_orange: 1, print: 1, button: 1};   // the touch pads stay solid so they show in Show inside
    const tag = (node, link) => node.traverse(o => { if (o.isMesh && o !== M.screen && !M.leds.includes(o) && !M.aux.has(o) && !o.userData.link) o.userData = {link, mat: o.material, shell: !!SHELL[o.material.name]}; });
    tag(N.pitch_joint, 'pitch'); tag(N.yaw_joint, 'yaw'); tag(N.base, 'base');
    model.root.traverse(o => { if (o.isMesh && o.userData.link) M.parts.push(o); });
    model.root.traverse(o => { if (o.isMesh && !M.aux.has(o)) M.solid.push(o); });
    const stage = cv.parentElement;
    for (const [text, color, node, dy] of [['turns with the pan servo (yaw)', '#3ddc84', N.neck, -0.004], ['tilts with the tilt servo (pitch)', '#ff6b6b', N.head, 0.034]]) {
      const el = document.createElement('div'); el.textContent = text;
      el.style.cssText = 'position:absolute;pointer-events:none;display:none;background:#000a;color:' + color + ';border:1px solid ' + color + ';border-radius:6px;padding:2px 7px;font-size:12px;white-space:nowrap;transform:translate(-50%,-50%)';
      stage.appendChild(el); M.labels.push({el, node, dy});
    }
    BASE_MID.y = M.baseTopY / 2;   // the physics model's base body origin: the middle of the base's height
    targetHome.y = target.y = M.topY / 2;
    M.ready = true;
  }
  const modelFile = typeof location !== 'undefined' && /[?&]model=web\b/.test(location.search || '') ? '/model/stackchan.web.glb' : '/model/stackchan.glb';   // ?model=web loads the small copy
  fetch(modelFile).then(res => { if (!res.ok) throw new Error('HTTP ' + res.status); return res.arrayBuffer(); })
    .then(buf => install(readGlb(THREE, buf)))
    .catch(err => { if (hooks.status) hooks.status('The robot model did not load (' + err.message + '). Run python3 scripts/virtual-unit/model/make_body.py and reload; the flat screen is at /frame.png.'); });

  // axes gizmo: the yaw arc (green, flat above the base) and the pitch arc (red, in the side plane), each with its limits and a live pointer
  function arc(pts, color, width) {
    const g = new THREE.BufferGeometry().setFromPoints(pts);
    return new THREE.Line(g, new THREE.LineBasicMaterial({color, linewidth: width || 1}));
  }
  const yawArcR = 4.6, pitchArcR = 4.6;
  function yawPoint(deg, rad) { const a = -deg * Math.PI / 180; return new THREE.Vector3(Math.sin(a) * rad, 0, Math.cos(a) * rad); }
  let yawPointer = null, pitchPointer = null, rangeKey = '';
  function buildRanges(yr, pr, ps) {
    const k = [yr, pr, ps].join();
    if (k === rangeKey) return; rangeKey = k;
    yawGizmo.clear(); pitchGizmo.clear();
    const yp = []; for (let d = yr[0]; d <= yr[1]; d += 4) yp.push(yawPoint(d, yawArcR));
    yawGizmo.add(arc(yp, 0x3ddc84));
    for (const d of yr) yawGizmo.add(arc([new THREE.Vector3(), yawPoint(d, yawArcR + 0.4)], 0x3ddc84));
    yawGizmo.add(arc([new THREE.Vector3(), yawPoint(0, yawArcR + 0.3)], 0x2a6d4a));
    yawPointer = new THREE.Mesh(new THREE.SphereGeometry(0.22, 14, 14), new THREE.MeshBasicMaterial({color: 0x3ddc84})); yawGizmo.add(yawPointer);
    // pitch: angle 0 faces forward (+z), positive looks up; the arc is drawn beside the head
    const pp = (deg, rad) => new THREE.Vector3(3.2, Math.sin(deg * Math.PI / 180) * rad, Math.cos(deg * Math.PI / 180) * rad);
    const full = []; for (let d = pr[0]; d <= pr[1]; d += 3) full.push(pp(d, pitchArcR));
    pitchGizmo.add(arc(full, 0x7a3a3a));
    const safe = []; for (let d = ps[0]; d <= ps[1]; d += 3) safe.push(pp(d, pitchArcR));
    pitchGizmo.add(arc(safe, 0xff6b6b));
    for (const d of pr) pitchGizmo.add(arc([new THREE.Vector3(3.2, 0, 0), pp(d, pitchArcR + 0.4)], 0xff6b6b));
    pitchPointer = new THREE.Mesh(new THREE.SphereGeometry(0.2, 14, 14), new THREE.MeshBasicMaterial({color: 0xff6b6b})); pitchGizmo.add(pitchPointer);
    pitchPointer.userData.pp = pp;
  }

  // ---- the orbit camera: drag turns it, shift-drag or right-drag slides it, the wheel or a pinch zooms, a double click puts it back
  const target = new THREE.Vector3(0, 3.5, 0), targetHome = new THREE.Vector3(0, 3.5, 0);
  const view = {az: 0.55, el: 0.35, dist: 17};
  const HOME = {az: 0.55, el: 0.35, dist: 17};
  const EL = [-1.35, 1.5], DIST = [5, 48];   // low enough to look under the head at the reset button
  function placeCam() {
    const ce = Math.cos(view.el);
    cam.position.set(target.x + view.dist * ce * Math.sin(view.az), target.y + view.dist * Math.sin(view.el), target.z + view.dist * ce * Math.cos(view.az));
    cam.lookAt(target);
  }
  const clampView = () => { view.el = Math.max(EL[0], Math.min(EL[1], view.el)); view.dist = Math.max(DIST[0], Math.min(DIST[1], view.dist)); };
  const preset = (az, el, dist) => { Object.assign(view, {az, el, dist: dist || HOME.dist}); target.copy(targetHome); };
  const nudge = (daz, del, zoom) => { view.az += daz; view.el += del; view.dist *= zoom || 1; clampView(); };
  function pan(dx, dy) {   // slide the point the camera looks at, along the screen's right and up directions
    placeCam(); cam.updateMatrixWorld();
    const k = view.dist * 0.0016;
    target.add(new THREE.Vector3().setFromMatrixColumn(cam.matrixWorld, 0).multiplyScalar(-dx * k)).add(new THREE.Vector3().setFromMatrixColumn(cam.matrixWorld, 1).multiplyScalar(dy * k));
  }
  hooks.presets = {reset: () => preset(HOME.az, HOME.el, HOME.dist), front: () => preset(0, 0.05, 16), side: () => preset(Math.PI / 2, 0.05, 16), back: () => preset(Math.PI - 0.5, 0.25, 16), top: () => preset(0, 1.5, 19),
    under: () => preset(0.35, -0.75, 15), left: () => nudge(-0.35, 0), right: () => nudge(0.35, 0), up: () => nudge(0, 0.25), down: () => nudge(0, -0.25), zoomIn: () => nudge(0, 0, 0.8), zoomOut: () => nudge(0, 0, 1.25)};
  function size() {
    const w = cv.clientWidth || 1, h = cv.clientHeight || 1; r.setSize(w, h, false); cam.aspect = w / h;
    cam.fov = w / h < 0.9 ? 52 : 47; cam.updateProjectionMatrix();
  }
  addEventListener('resize', size); size();

  // ---- picking: the screen is touch; the port, the buttons and the head pads are switches; everything else turns the camera
  const ray = new THREE.Raycaster(), v2 = new THREE.Vector2();
  function pick(ev, list) {
    list = list.filter(Boolean); if (!list.length) return null;
    const b = cv.getBoundingClientRect();
    v2.set(((ev.clientX - b.left) / b.width) * 2 - 1, -((ev.clientY - b.top) / b.height) * 2 + 1);
    placeCam(); cam.updateMatrixWorld();
    ray.setFromCamera(v2, cam);
    return ray.intersectObjects(list, false)[0] || null;
  }
  function panelXY(ev) {   // the nearest thing under the pointer must be the screen itself, not the back of the head
    const hit = pick(ev, M.headMeshes);
    return hit && hit.object === M.screen && hit.uv ? {x: Math.round(hit.uv.x * 319), y: Math.round(hit.uv.y * 239)} : null;
  }
  function switchAt(ev) {   // a switch counts only when no part of the body is in front of it
    const hit = pick(ev, M.hits.map(h => h.mesh)); if (!hit) return null;
    const body = pick(ev, M.solid);
    return !body || hit.distance <= body.distance + 1.2 ? M.hits.find(h => h.mesh === hit.object) : null;
  }
  const tip = document.createElement('div');
  tip.style.cssText = 'position:absolute;pointer-events:none;display:none;background:#000c;color:#e8ecf1;border:1px solid #556;border-radius:6px;padding:3px 8px;font-size:12px;max-width:260px;z-index:5';
  cv.parentElement.appendChild(tip);
  const pointers = new Map(); let drag = null, pinch0 = 0, hoverAt = 0;
  cv.addEventListener('contextmenu', e => e.preventDefault());
  cv.addEventListener('pointerdown', e => {
    try { cv.setPointerCapture(e.pointerId); } catch (err) { /* a scripted pointer has nothing to capture */ }
    pointers.set(e.pointerId, {x: e.clientX, y: e.clientY}); tip.style.display = 'none';
    if (pointers.size === 2) { const [a, b] = [...pointers.values()]; pinch0 = Math.hypot(a.x - b.x, a.y - b.y); drag = {mode: 'pinch', d0: view.dist}; return; }
    if (e.shiftKey && hooks.physicsOn() && pick(e, M.headMeshes)) { drag = {mode: 'push', sx: e.clientX, sy: e.clientY}; return; }
    if (e.button === 2 || e.button === 1 || e.shiftKey) { drag = {mode: 'pan', lx: e.clientX, ly: e.clientY}; return; }
    const p = e.altKey ? null : panelXY(e), sw = p ? null : switchAt(e);   // hold Alt to turn the camera from a drag that starts on the screen
    if (p && hooks.on()) drag = {mode: 'touch', p, cx: e.clientX, cy: e.clientY, t: performance.now()};
    else if (sw) drag = {mode: 'switch', sw, cx: e.clientX, cy: e.clientY, lx: e.clientX, ly: e.clientY};
    else if (!e.altKey && headDrag() && pick(e, M.headMeshes)) drag = grabHead(e);   // a drag that starts on the head moves the head; anywhere else it turns the view
    else drag = {mode: 'orbit', lx: e.clientX, ly: e.clientY};
  });
  cv.addEventListener('pointermove', e => {
    if (pointers.has(e.pointerId)) pointers.set(e.pointerId, {x: e.clientX, y: e.clientY});
    if (drag && drag.mode === 'pinch' && pointers.size === 2) { const [a, b] = [...pointers.values()]; view.dist = drag.d0 * pinch0 / Math.max(1, Math.hypot(a.x - b.x, a.y - b.y)); clampView(); return; }
    if (drag && drag.mode === 'push') {   // a force on the head along the drag, in the camera's right and up directions (newtons, at most 1.2)
      const dx = e.clientX - drag.sx, dy = e.clientY - drag.sy, k = 0.012;
      const right = new THREE.Vector3().setFromMatrixColumn(cam.matrixWorld, 0), up = new THREE.Vector3().setFromMatrixColumn(cam.matrixWorld, 1);
      const f = right.multiplyScalar(dx * k).add(up.multiplyScalar(-dy * k)); if (f.length() > 1.2) f.setLength(1.2);
      hooks.push([f.z, f.x, f.y]);   // view axes to the physics frame: x forward is view z, y left is view x, z up is view y
      return;
    }
    if (drag && drag.mode === 'switch' && Math.hypot(e.clientX - drag.cx, e.clientY - drag.cy) > 8) drag = drag.sw.onHead && headDrag() ? grabHead(e) : {mode: 'orbit', lx: e.clientX, ly: e.clientY};   // a drag that starts on a switch is a drag, not a click
    if (drag && drag.mode === 'head') {   // like taking the head in your hand: across turns it (yaw), up and down nods it (pitch), inside the firmware limits
      drag.yaw = clamp(drag.yaw0 + drag.sign * (e.clientX - drag.sx) * 0.6, M.yawCmd[0], M.yawCmd[1]);
      drag.pitch = clamp(drag.pitch0 - (e.clientY - drag.sy) * 0.45, M.pitchCmd[0], M.pitchCmd[1]);
      if (performance.now() - drag.at > 500) { drag.at = performance.now(); hooks.aimHead(drag.yaw, drag.pitch, false); }   // the drawn head follows the hand at once; the unit is asked twice a second, so a long drag does not use up the limiter's move budget
      return;
    }
    if (drag && drag.mode === 'pan') { pan(e.clientX - drag.lx, e.clientY - drag.ly); drag.lx = e.clientX; drag.ly = e.clientY; return; }
    if (drag && drag.mode === 'orbit') {
      view.az -= (e.clientX - drag.lx) * 0.008; view.el += (e.clientY - drag.ly) * 0.006; clampView(); drag.lx = e.clientX; drag.ly = e.clientY; return;
    }
    if (!drag && M.ready && performance.now() - hoverAt > 50) {   // hover: a pointer over a switch names it
      hoverAt = performance.now();
      const p = panelXY(e), sw = p ? null : switchAt(e), b = cv.getBoundingClientRect();
      cv.style.cursor = (sw || (p && hooks.on())) ? 'pointer' : 'grab';
      if (M.hover !== sw) { if (M.hover) M.hover.hl.visible = false; if (sw) sw.hl.visible = true; M.hover = sw; }
      tip.style.display = sw ? 'block' : 'none';
      if (sw) { tip.textContent = sw.label; tip.style.left = (e.clientX - b.left + 14) + 'px'; tip.style.top = (e.clientY - b.top + 14) + 'px'; }
    }
  });
  function end(e) {
    pointers.delete(e.pointerId);
    const d = drag; if (pointers.size === 0) drag = null; if (!d) return;
    if (d.mode === 'push') { hooks.push(null); return; }
    if (d.mode === 'head') { cv.style.cursor = 'grab'; if (d.yaw !== undefined) hooks.aimHead(d.yaw, d.pitch, true); return; }
    const moved = d.cx === undefined ? 99 : Math.hypot(e.clientX - d.cx, e.clientY - d.cy);
    if (d.mode === 'touch') {
      const up = panelXY(e) || d.p;
      hooks.touch(moved > 12 ? {kind: 'swipe', x: d.p.x, y: d.p.y, x2: up.x, y2: up.y, ms: Math.max(120, Math.min(900, performance.now() - d.t))} : {kind: 'tap', x: d.p.x, y: d.p.y});
    } else if (d.mode === 'switch' && moved < 8) d.sw.act();
  }
  cv.addEventListener('pointerup', end); cv.addEventListener('pointercancel', end);
  cv.addEventListener('pointerleave', () => { tip.style.display = 'none'; if (M.hover) { M.hover.hl.visible = false; M.hover = null; } });
  function flash(name) {   // a touched pad glows for a moment
    const h = M.hits.find(x => x.name === name); if (!h) return;
    h.hl.visible = true; setTimeout(() => { if (M.hover !== h) h.hl.visible = false; }, 700);
  }
  // moving the head by hand: the same tool call the model would make, so the unit's limiter decides
  const headDrag = () => !!(hooks.dragHead && hooks.dragHead() && hooks.aimHead && hooks.on() && api.st);
  const turnSign = () => Math.cos(view.az) >= 0 ? -1 : 1;   // seen from the front, a drag to the right turns the head to the viewer's right
  function grabHead(e) { cv.style.cursor = 'grabbing'; return {mode: 'head', sx: e.clientX, sy: e.clientY, yaw0: api.st.head.yaw, pitch0: api.st.head.pitch, sign: turnSign(), at: 0}; }
  cv.tabIndex = 0;
  addEventListener('keydown', e => {   // the arrow keys nudge the head 5 degrees, unless a field or a slider has the keyboard
    const k = {ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, 1], ArrowDown: [0, -1]}[e.key];
    if (!k || e.metaKey || e.ctrlKey || /^(INPUT|TEXTAREA|SELECT)$/.test((e.target && e.target.tagName) || '') || !headDrag()) return;
    e.preventDefault();
    hooks.aimHead(clamp(api.st.head.yaw + turnSign() * k[0] * 5, M.yawCmd[0], M.yawCmd[1]), clamp(api.st.head.pitch + k[1] * 5, M.pitchCmd[0], M.pitchCmd[1]), true);
  });
  cv.addEventListener('wheel', e => { e.preventDefault(); view.dist *= Math.exp(e.deltaY * (e.ctrlKey ? 0.01 : 0.0012)); clampView(); }, {passive: false});   // a trackpad pinch arrives as a wheel with ctrl
  cv.addEventListener('dblclick', e => { if (!panelXY(e) && !switchAt(e)) hooks.presets.reset(); });   // two quick clicks on a button are two presses, not a view reset
  cv.style.touchAction = 'none'; cv.style.cursor = 'grab';

  let framePending = false, screenSource = null, sourceSerial = 0;   // the screen follows the unit unless a kit picture is selected
  function loadScreen(url) {
    framePending = true; const token = ++sourceSerial, img = new Image();
    return new Promise(resolve => {
      img.onload = () => { if (token !== sourceSerial) return resolve(false); framePending = false; tex.image = img; tex.needsUpdate = true; if (typeof window.onScreenTextureUpdate === 'function') window.onScreenTextureUpdate(performance.now()); resolve(true); };
      img.onerror = () => { if (token !== sourceSerial) return resolve(false); framePending = false; resolve(false); if (screenSource) { screenSource = null; loadScreen('/frame.png'); } };
      img.src = url + (url.includes('?') ? '&' : '?') + 'v=' + Date.now() + '-' + token;
    });
  }
  window.setScreenCanvas = function(canvas) { screenSource = 'canvas'; sourceSerial++; framePending = false; tex.image = canvas; tex.needsUpdate = true; if (typeof window.onScreenTextureUpdate === 'function') window.onScreenTextureUpdate(performance.now()); };   // a canvas drawn by the layer animation (face_v2.js)
  window.setScreenSource = function(url) { screenSource = url || null; return loadScreen(screenSource || '/frame.png'); };
  if (Object.prototype.hasOwnProperty.call(window, '__pendingScreenSource')) { const pending = window.__pendingScreenSource; delete window.__pendingScreenSource; window.setScreenSource(pending); }
  setInterval(() => { if (framePending || screenSource) return; loadScreen('/frame.png'); }, 50);

  const clamp = (x, a, b) => Math.max(a, Math.min(b, x));
  const LINK_TINT = {yaw: new THREE.Color(0x3ddc84), pitch: new THREE.Color(0xff6b6b)};
  function applyLook(inside, motion) {   // inside: the shells turn to glass so the servos, battery and boards show; motion: each moving link takes its axis color
    const key = (inside ? 'i' : '') + (motion ? 'm' : '');
    if (key === M.lookKey) return; M.lookKey = key;
    for (const o of M.parts) {
      const u = o.userData;
      if (!inside && !motion) { o.material = u.mat; o.renderOrder = 0; continue; }
      const m = u.mat.clone();
      if (motion && LINK_TINT[u.link]) m.color.lerp(LINK_TINT[u.link], 0.6);
      if (inside && u.shell) { m.transparent = true; m.opacity = u.link === 'base' ? 0.45 : 0.16; m.depthWrite = false; o.renderOrder = 2; } else o.renderOrder = 0;
      o.material = m;
    }
    M.screen.material.transparent = inside; M.screen.material.opacity = inside ? 0.35 : 1; M.screen.renderOrder = inside ? 3 : 0;
  }
  function drawBridge() {   // a smooth curve, in the holder's frame, from the foot of the C on the head to the flat run on the holder
    const B = M.bridge, key = M.pitch.quaternion.x.toFixed(4) + M.pitch.quaternion.w.toFixed(4); if (key === B.key) return; B.key = key;
    const p0 = B.from.clone().applyQuaternion(M.pitch.quaternion).add(M.pitch.position), t0 = B.d0.clone().applyQuaternion(M.pitch.quaternion);
    const p3 = B.to, len = Math.max(0.0015, p0.distanceTo(p3) * 0.4);
    const p1 = p0.clone().addScaledVector(t0, len), p2 = p3.clone().addScaledVector(B.d1, -len);
    const pt = new THREE.Vector3(), tan = new THREE.Vector3(), r = B.br.radius_m; B.ends = [p0.clone(), p3.clone()];
    for (let k = 0; k <= B.SEG; k++) {
      const u = k / B.SEG, v = 1 - u;
      pt.set(0, 0, 0).addScaledVector(p0, v * v * v).addScaledVector(p1, 3 * v * v * u).addScaledVector(p2, 3 * v * u * u).addScaledVector(p3, u * u * u);
      tan.set(0, 0, 0).addScaledVector(p0, -3 * v * v).addScaledVector(p1, 3 * v * v - 6 * v * u).addScaledVector(p2, 6 * v * u - 3 * u * u).addScaledVector(p3, 3 * u * u).normalize();
      const ny = -tan.z, nz = tan.y;   // across the wire, in the plane it bends in (the head nods about the x axis)
      for (let w = 0; w < B.W; w++) {
        const wx = B.br.center_x_m + (B.W - 1) / 2 * B.br.pitch_m - w * B.br.pitch_m;
        for (let q = 0; q < B.SIDES; q++) {
          const a = 2 * Math.PI * q / B.SIDES, o = ((w * (B.SEG + 1) + k) * B.SIDES + q) * 3;
          B.pos[o] = wx + r * Math.cos(a); B.pos[o + 1] = pt.y + r * Math.sin(a) * ny; B.pos[o + 2] = pt.z + r * Math.sin(a) * nz;
        }
      }
    }
    B.mesh.geometry.attributes.position.needsUpdate = true; B.mesh.geometry.computeVertexNormals();
  }
  const v3 = new THREE.Vector3();
  function placeLabels(show) {
    const w = cv.clientWidth, h = cv.clientHeight;
    for (const l of M.labels) {
      if (!show) { l.el.style.display = 'none'; continue; }
      l.node.getWorldPosition(v3); v3.y += l.dy * 100; v3.project(cam);
      l.el.style.display = v3.z < 1 ? 'block' : 'none';
      l.el.style.left = ((v3.x + 1) / 2 * w) + 'px'; l.el.style.top = ((1 - v3.y) / 2 * h) + 'px';
    }
  }
  // the demo sweep: the drawn head pans left and right, then nods up and down, slowly; the unit itself is not commanded
  function demoPose(t) {
    if (t < 8) return {yaw: 90 * Math.sin(2 * Math.PI * t / 8), pitch: 10, note: 'Demo: the pan servo turns everything above the base (yaw).'};
    if (t < 16) return {yaw: 0, pitch: 10 + 75 * Math.pow(Math.sin(Math.PI * (t - 8) / 8), 2), note: 'Demo: the tilt servo nods the head about the side axis (pitch).'};
    return null;
  }
  let cy = 0, cp = 0;
  const api = {
    update(st) {
      this.st = st;
    },
    frame() {
      const st = this.st; if (!st || !M.ready) return;
      axes.visible = !!hooks.axesVisible();
      buildRanges(st.yaw_range, st.pitch_range, st.pitch_safe);
      const ph = this.phys && performance.now() - this.phys.at < 400 ? this.phys.pose : null;
      const demo = !ph && M.demoAt ? demoPose((performance.now() - M.demoAt) / 1000) : null;
      if (M.demoAt && !demo) { M.demoAt = 0; if (hooks.demoDone) hooks.demoDone(); }
      if (demo && hooks.status && demo.note !== M.demoNote) { M.demoNote = demo.note; hooks.status(demo.note); }
      if (ph) { cy = ph.yaw; cp = ph.pitch; } else if (demo) { cy = demo.yaw; cp = demo.pitch; } else if (drag && drag.mode === 'head' && drag.yaw !== undefined) { cy += (drag.yaw - cy) * 0.5; cp += (drag.pitch - cp) * 0.5; } else { cy += (st.head.yaw - cy) * 0.35; cp += (st.head.pitch - cp) * 0.35; }
      const motion = !!(hooks.motionOn && hooks.motionOn()) || !!demo;
      applyLook(!!(hooks.insideOn && hooks.insideOn()), motion);
      this.labelsOn = motion;
      if (ph) {   // the model's base: where it slid, tipped or was lifted (physics frame: x forward, y left, z up; view: z forward, x right, y up)
        const q = new THREE.Quaternion(ph.quat[2], ph.quat[3], ph.quat[1], ph.quat[0]);
        robot.quaternion.copy(q);
        robot.position.set(ph.pos[1] * 100, ph.pos[2] * 100, ph.pos[0] * 100).sub(BASE_MID.clone().applyQuaternion(q));
      } else { robot.quaternion.identity(); robot.position.set(0, 0, 0); }
      // the joints turn about the axes stored in the model, held inside the range where its parts do not touch
      M.yaw.quaternion.setFromAxisAngle(M.yawAxis, clamp(cy, M.yawLim[0], M.yawLim[1]) * Math.PI / 180);   // positive yaw turns the head toward the robot's right (unverified against the unit)
      M.pitch.quaternion.setFromAxisAngle(M.pitchAxis, clamp(cp, M.pitchLim[0], M.pitchLim[1]) * Math.PI / 180);   // positive pitch looks up
      if (M.bridge) drawBridge();
      if (yawPointer) yawPointer.position.copy(yawPoint(cy, yawArcR));
      if (pitchPointer) { const p = pitchPointer.userData.pp(cp, pitchArcR); pitchPointer.position.copy(p); }
      const on = st.hw.on, leds = st.leds || [];
      const rich = !hooks.richLights || hooks.richLights(), dim = !!(hooks.dimRoom && hooks.dimRoom());
      const lightKey = (on ? leds.join(';') : 'off') + rich + dim;
      if (lightKey !== M.lightKey) {   // only when a light changed: the dances change them many times a second
        M.lightKey = lightKey;
        const px = []; for (let i = 0; i < 12; i++) { const c = on && leds[i] ? leds[i] : [0, 0, 0]; px.push([c[0] / 255, c[1] / 255, c[2] / 255, Math.max(c[0], c[1], c[2]) / 255]); }
        for (const [l, level] of ROOM) l.intensity = level * (dim ? 0.22 : ROOM_GAIN);
        scene.background.set(dim ? 0x07090c : 0x15181d);
        const off = dim ? [0.07, 0.10, 0.10] : [0.20, 0.30, 0.31];   // an unlit bar is plain frosted plastic: no light of its own
        for (let i = 0; i < 12; i++) {
          const [r0, g0, b0, lv] = px[i], plate = M.leds[i];
          plate.visible = lv > 0.02; plate.material.color.setRGB(Math.min(1, r0 * 1.15 + 0.25 * lv), Math.min(1, g0 * 1.15 + 0.25 * lv), Math.min(1, b0 * 1.15 + 0.25 * lv));   // the core burns toward white
          if (M.ringLeds[i]) M.ringLeds[i].material.color.setRGB(lv > 0.02 ? Math.min(1, r0 + 0.5) : 0.42, lv > 0.02 ? Math.min(1, g0 + 0.5) : 0.42, lv > 0.02 ? Math.min(1, b0 + 0.5) : 0.40);
          for (const [sp, gain] of [[M.halos[i], 0.6], [M.ledHalos[i], 1]]) if (sp) { sp.visible = rich && lv > 0.02; sp.material.color.setRGB(r0 * gain, g0 * gain, b0 * gain); }
        }
        for (const bar of M.bars) {   // the light spreads along the guide: each corner takes the blend of the two lights it sits between
          const col = bar.mesh.geometry.attributes.color, a = bar.along;
          for (let v = 0; v < a.length; v++) {
            const k = Math.min(4, Math.floor(a[v])), f = a[v] - k, p = px[bar.lights[k]], q = px[bar.lights[k + 1]];
            const lv = p[3] * (1 - f) + q[3] * f, keep = 1 - 0.85 * lv;
            col.setXYZ(v, Math.min(1, off[0] * keep + (p[0] * (1 - f) + q[0] * f) * 0.95 + 0.12 * lv), Math.min(1, off[1] * keep + (p[1] * (1 - f) + q[1] * f) * 0.95 + 0.12 * lv), Math.min(1, off[2] * keep + (p[2] * (1 - f) + q[2] * f) * 0.95 + 0.12 * lv));
          }
          col.needsUpdate = true;
        }
        for (const gap of M.gaps) {   // the only place the ring's light escapes on top: dim, in the color of the two lights nearest it
          let r1 = 0, g1 = 0, b1 = 0; for (const i of gap.px) { r1 += px[i][0]; g1 += px[i][1]; b1 += px[i][2]; }
          const k = 0.9 / Math.max(1, gap.px.length); gap.m.material.color.setRGB(0.02 + r1 * k, 0.02 + g1 * k, 0.02 + b1 * k);
          gap.sp.visible = false;   // the window is lit flat, with no halo: the light stays inside its rectangle
          // gap.sp.material.color.setRGB(r1 * k * 0.5, g1 * k * 0.5, b1 * k * 0.5);
        }
        for (const g of M.glowLights) {   // what the lights throw on the parts near them, inside and out
          let r1 = 0, g1 = 0, b1 = 0; for (const i of g.px) { r1 += px[i][0]; g1 += px[i][1]; b1 += px[i][2]; }
          const lv = Math.max(r1, g1, b1) / 3; g.l.intensity = rich ? 2.2 * lv : 0; if (lv > 0) g.l.color.setRGB(r1 / 3 / lv, g1 / 3 / lv, b1 / 3 / lv);
        }
      }
      const ports = st.hw.ports || {back: {plugged: st.hw.usb}, side: {plugged: false}};
      cable.visible = ports.back.plugged; if (M.sideCable) M.sideCable.visible = ports.side.plugged;
      const powered = st.hw.vbus !== undefined ? st.hw.vbus : (st.hw.usb || st.hw.charging);   // both small lights come on with USB power (observed on the real unit)
      if (M.chargeLed) M.chargeLed.material.color.set(powered ? 0xff5a48 : 0x180403);
      if (M.bottomLed) M.bottomLed.material.color.set(powered ? 0xff5a48 : 0x180403);
      for (const g of M.powerGlow || []) if (g) { g.l.intensity = powered && rich ? 0.9 : 0; g.sp.visible = powered && rich; g.sp.material.color.set(g.color); }
      M.screen.material.color.set(on ? 0xffffff : 0x000000);
    },
    setPhysicsPose(pose) { this.phys = {pose, at: performance.now()}; },
    render() { const t0 = performance.now(); placeCam(); table.visible = grid.visible = cam.position.y > 0; r.render(scene, cam); this.perf.ms += (performance.now() - t0 - this.perf.ms) * 0.1; this.perf.frames++; if (M.ready) placeLabels(!!this.labelsOn); },   // from below, the table would hide the underside
    demo() { M.demoNote = ''; M.demoAt = M.demoAt ? 0 : performance.now(); return !!M.demoAt; },
    get screen() { return M.screen; },
    model: M, view, target, modelFile, perf: {ms: 0, frames: 0},   // perf.ms: how long drawing one picture takes, smoothed
    pointOf(name) {   // where a switch, or any named part of the model, is on the page right now, for scripted checks
      const h = M.hits.find(x => x.name === name), o = h ? h.mesh : (M.nodes && M.nodes[name]); if (!o) return null;
      placeCam(); cam.updateMatrixWorld(); const p = o.getWorldPosition(new THREE.Vector3()).project(cam), b = cv.getBoundingClientRect();
      return {x: b.left + (p.x + 1) / 2 * b.width, y: b.top + (1 - p.y) / 2 * b.height};
    },
  };
  return api;
}
