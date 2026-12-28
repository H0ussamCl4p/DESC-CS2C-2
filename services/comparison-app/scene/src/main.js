import * as THREE from "three";
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";
import { mergeGeometries } from "three/examples/jsm/utils/BufferGeometryUtils.js";
import { BUILDERS, COLORS, mesh, slab } from "./objects.js";
import { NODES, PATHS, VIEWS, ZONES } from "./nodes.js";

const ROAD = 0.12;
const SPEED = 5.2;
const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;

function element(tag, className, text = "") {
  const result = document.createElement(tag);
  result.className = className;
  result.textContent = text;
  return result;
}

function french(value, digits = 0) {
  return value.toLocaleString("fr-FR", { minimumFractionDigits: digits, maximumFractionDigits: digits });
}

function statistic(name, { mode, stats, online }) {
  const live = mode === "live";
  const state = (key) => (live ? (online[key] ? "En ligne" : "Ne répond pas") : "Non vérifié pendant le rejeu");
  const period = live ? "dans les 5 dernières minutes" : "dans cet essai";
  const values = {
    cluster: () => state("cluster"),
    dashboard: () => state("dashboard"),
    delay: () => (stats.delay === null ? "Aucune mesure" : `${french(stats.delay, 1)} s entre la demande et Wazuh`),
    alerts: () => `${french(stats.alerts)} alerte${stats.alerts > 1 ? "s" : ""} ${period}`,
    recent: () => `${french(stats.recent)} événement${stats.recent > 1 ? "s" : ""} ${period}`,
    total: () => `${french(stats.total)} événements ${live ? "enregistrés" : period}`,
    predictions: () => (stats.predictions ? `${french(stats.predictions)} prédictions reçues` : "Aucune prédiction reçue"),
    model: () => (stats.predictions ? "Des prédictions arrivent dans Wazuh" : "En attente : aucune prédiction reçue"),
  };
  return values[name]?.() ?? "";
}

function compact(root) {
  const moving = new Set([root.userData.float, ...(root.userData.spin ?? []).map(([part]) => part)]);
  const groups = new Map();
  root.updateMatrixWorld(true);
  const inverse = root.matrixWorld.clone().invert();
  const visit = (part) => {
    if (moving.has(part)) return compact(part);
    if (part.isMesh && !part.isInstancedMesh && !part.children.length && part !== root) {
      const key = `${part.material.uuid}${part.castShadow}`;
      if (!groups.has(key)) groups.set(key, []);
      groups.get(key).push(part);
    }
    [...part.children].forEach(visit);
  };
  [...root.children].forEach(visit);
  for (const parts of groups.values()) {
    if (parts.length < 2) continue;
    const pieces = parts.map((part) => {
      const flat = part.geometry.index ? part.geometry.toNonIndexed() : part.geometry.clone();
      return flat.applyMatrix4(inverse.clone().multiply(part.matrixWorld));
    });
    const merged = new THREE.Mesh(mergeGeometries(pieces), parts[0].material);
    merged.castShadow = parts[0].castShadow;
    merged.receiveShadow = true;
    parts.forEach((part) => {
      part.removeFromParent();
      part.geometry.dispose();
    });
    pieces.forEach((piece) => piece.dispose());
    root.add(merged);
  }
}

class Architecture {
  constructor(root, data) {
    this.data = data;
    this.seen = new Set();
    this.queue = [];
    this.travellers = [];
    this.pulses = new Map();
    this.selected = null;
    this.view = "all";
    this.clock = new THREE.Clock();
    this.buildPage(root);
    this.buildScene();
    this.listen();
    this.go("all", true);
    this.update(data);
    this.renderer.setAnimationLoop(() => this.frame());
  }

  buildPage(root) {
    this.root = root;
    this.stage = element("div", "stage");
    this.labels = element("div", "labels");
    this.tools = element("div", "tools");
    this.panel = element("section", "panel");
    this.panel.setAttribute("aria-live", "polite");
    this.buttons = {};
    for (const [id, view] of Object.entries(VIEWS)) {
      const button = element("button", "", view.label);
      button.type = "button";
      button.onclick = () => {
        this.select(null);
        this.go(id);
      };
      this.buttons[id] = button;
      this.tools.append(button);
    }
    root.replaceChildren(this.tools, this.stage, this.panel);
  }

  buildScene() {
    this.renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, powerPreference: "low-power" });
    this.renderer.setPixelRatio(Math.min(devicePixelRatio, 1.5));
    this.renderer.shadowMap.enabled = true;
    this.renderer.shadowMap.autoUpdate = false;
    this.renderer.shadowMap.type = THREE.PCFShadowMap;
    this.renderer.toneMapping = THREE.NoToneMapping;
    this.renderer.domElement.setAttribute("role", "img");
    this.renderer.domElement.setAttribute("aria-label", "Architecture du projet en 3D. Les boutons donnent les mêmes informations en texte.");
    this.stage.append(this.renderer.domElement, this.labels);

    this.scene = new THREE.Scene();
    this.camera = new THREE.PerspectiveCamera(26, 1, 1, 200);
    this.scene.add(new THREE.HemisphereLight(0xffffff, 0xd9d5cc, 1.9));
    const sun = new THREE.DirectionalLight(0xfffaf0, 2.1);
    sun.position.set(-12, 22, 14);
    sun.castShadow = true;
    sun.shadow.mapSize.set(2048, 2048);
    sun.shadow.radius = 5;
    sun.shadow.normalBias = 0.03;
    Object.assign(sun.shadow.camera, { left: -24, right: 24, top: 26, bottom: -22, near: 1, far: 80 });
    this.scene.add(sun);

    this.scene.add(
      slab(-16, 16, -18, 7.1, -0.9, 0.4, 0xdfe5ec),
      slab(-14.6, 14.6, -14.4, 6.8, -0.6, 0.3, 0xe9edf2),
      slab(-13.4, 13.4, -10.9, 6.4, -0.3, 0.3, 0xe2e0da),
      slab(-12.4, 12.4, -7.6, 5.9, 0, 0.3, COLORS.slab),
      slab(-11.5, -2.4, -6.3, 1.6, 0.05, 0.12, COLORS.pale),
      slab(-1.5, 11.5, -6.3, 1.6, 0.05, 0.12, COLORS.sun),
      slab(-12.4, 12.4, 8.1, 13.6, 0, 0.5, 0xe3f1e8),
    );
    this.road("remote", "local", "secret", "journal", "wazuh", "view", "disk", "rules", "data", "prediction", "results");

    this.controls = new OrbitControls(this.camera, this.renderer.domElement);
    Object.assign(this.controls, {
      enableDamping: true, enableZoom: false, enablePan: false, rotateSpeed: 0.6,
      minPolarAngle: 0.5, maxPolarAngle: 1.25, minAzimuthAngle: -0.9, maxAzimuthAngle: 0.9,
    });
    this.renderer.domElement.style.touchAction = "pan-y";

    this.objects = new Map();
    for (const node of NODES) {
      const object = BUILDERS[node.id]();
      compact(object);
      object.position.set(...node.at);
      object.position.y += 0.05;
      object.traverse((part) => (part.userData.node = node.id));
      this.scene.add(object);
      const button = element("button", "node", node.label);
      button.type = "button";
      button.onclick = () => this.select(node.id);
      this.labels.append(button);
      const height = new THREE.Box3().setFromObject(object).max.y;
      this.objects.set(node.id, { node, object, button, anchor: new THREE.Vector3(node.at[0], height + 0.35, node.at[2]) });
    }
    this.zones = ZONES.map((zone) => {
      const label = element(zone.view ? "button" : "span", "zone", zone.label);
      if (zone.view) {
        label.type = "button";
        label.onclick = () => this.go(zone.view);
      }
      this.labels.append(label);
      return { label, wide: zone.wide, anchor: new THREE.Vector3(...zone.at) };
    });
  }

  road(...names) {
    const drawn = new Set();
    for (const name of names) {
      const planned = name === "data" || name === "prediction" || name === "results";
      for (let index = 1; index < PATHS[name].length; index++) {
        const [from, to] = [PATHS[name][index - 1], PATHS[name][index]];
        const key = [from, to].map(String).sort().join("|");
        if (drawn.has(key)) continue;
        drawn.add(key);
        const length = Math.hypot(to[0] - from[0], to[1] - from[1]);
        const pieces = planned ? Math.max(1, Math.round(length / 0.7)) : 1;
        for (let piece = 0; piece < pieces; piece++) {
          const middle = (piece + 0.5) / pieces;
          const strip = mesh(new THREE.BoxGeometry(planned ? 0.38 : length + 0.12, 0.03, 0.12), planned ? 0xa9a79f : 0x8b8a84, [
            from[0] + (to[0] - from[0]) * middle, 0.075, from[1] + (to[1] - from[1]) * middle,
          ]);
          strip.castShadow = false;
          strip.rotation.y = -Math.atan2(to[1] - from[1], to[0] - from[0]);
          this.scene.add(strip);
        }
      }
    }
  }

  listen() {
    const ray = new THREE.Raycaster();
    const canvas = this.renderer.domElement;
    let pressed = null;
    const find = (event) => {
      const area = canvas.getBoundingClientRect();
      ray.setFromCamera(new THREE.Vector2(((event.clientX - area.left) / area.width) * 2 - 1, 1 - ((event.clientY - area.top) / area.height) * 2), this.camera);
      return ray.intersectObjects([...this.objects.values()].map((item) => item.object), true)[0]?.object.userData.node;
    };
    canvas.addEventListener("pointerdown", (event) => (pressed = [event.clientX, event.clientY]));
    canvas.addEventListener("pointerup", (event) => {
      if (!pressed || Math.hypot(event.clientX - pressed[0], event.clientY - pressed[1]) > 6) return;
      const id = find(event);
      if (id) this.select(id);
    });
    canvas.addEventListener("pointermove", (event) => {
      if (event.pointerType !== "mouse") return;
      this.hovered = event.buttons ? null : find(event);
      canvas.style.cursor = this.hovered ? "pointer" : "grab";
    });
    canvas.addEventListener("pointerleave", () => (this.hovered = null));
    this.controls.addEventListener("start", () => (this.flight = null));
    this.sizes = new ResizeObserver(() => this.resize());
    this.sizes.observe(this.stage);
    this.visible = true;
    this.watcher = new IntersectionObserver(([entry]) => (this.visible = entry.isIntersecting));
    this.watcher.observe(this.stage);
  }

  resize() {
    const { clientWidth: width, clientHeight: height } = this.stage;
    if (!width || !height) return;
    this.size = { width, height };
    this.renderer.setSize(width, height);
    this.renderer.shadowMap.needsUpdate = true;
    this.camera.aspect = width / height;
    this.camera.updateProjectionMatrix();
    this.go(this.view, true, this.selected);
  }

  go(view, instant = false, focus = null) {
    this.view = view;
    const { target, size } = VIEWS[view];
    const item = focus && this.objects.get(focus);
    const center = item ? new THREE.Vector3(item.node.at[0], 0.9, item.node.at[2]) : new THREE.Vector3(...target);
    const [width, depth] = item ? [6.5, 5] : size;
    const half = Math.tan(THREE.MathUtils.degToRad(this.camera.fov / 2));
    const distance = Math.max(width / (2 * half * this.camera.aspect), (depth * 0.86) / (2 * half)) * 1.08;
    const direction = new THREE.Vector3(0.2, 0.92, 1).normalize();
    this.flight = { from: this.camera.position.clone(), look: this.controls.target.clone(), to: center.clone().addScaledVector(direction, distance), center, progress: instant || calm ? 1 : 0 };
    for (const [id, button] of Object.entries(this.buttons)) button.setAttribute("aria-pressed", String(id === view && !focus));
    this.showPanel();
  }

  select(id) {
    this.selected = id;
    if (id) this.go(this.objects.get(id).node.view, false, id);
    else this.showPanel();
  }

  showPanel() {
    const index = NODES.findIndex((node) => node.id === this.selected);
    if (index < 0) {
      const start = element("button", "main", "Visiter pas à pas");
      start.type = "button";
      start.onclick = () => this.select(NODES[0].id);
      const text = element("p", "", "Chaque point est une vraie demande faite au cluster. Il devient orange quand une règle Wazuh se déclenche. Touchez un objet pour comprendre son rôle.");
      this.panel.replaceChildren(text, start);
      return;
    }
    const node = NODES[index];
    const move = (label, step) => {
      const button = element("button", "", label);
      button.type = "button";
      button.disabled = !NODES[index + step];
      button.onclick = () => this.select(NODES[index + step].id);
      return button;
    };
    const close = element("button", "", "Fermer");
    close.type = "button";
    close.onclick = () => {
      this.select(null);
      this.go("all");
    };
    const actions = element("div", "actions");
    actions.append(move("Précédent", -1), move("Suivant", 1), close);
    const parts = [element("small", "", `Étape ${index + 1} sur ${NODES.length}`), element("h2", "", node.label), element("p", "", node.plain)];
    const value = statistic(node.stat, this.data);
    if (value) parts.push(element("p", "value", value));
    parts.push(element("small", "", node.tech), actions);
    this.panel.replaceChildren(...parts);
  }

  update(data) {
    const changed = data.mode !== this.data.mode;
    this.data = data;
    if (changed) {
      this.seen.clear();
      this.queue = [];
      this.travellers.splice(0).forEach((item) => this.scene.remove(item.dot));
    }
    const fresh = data.events.filter((event) => !this.seen.has(event.id));
    fresh.forEach((event) => this.seen.add(event.id));
    if (data.mode === "replay") {
      if (fresh.length) this.startReplay();
    } else {
      const limit = Date.now() - 60000;
      this.schedule(fresh.filter((event) => Date.parse(event.time) > limit));
    }
    const focused = this.panel.contains(this.root.getRootNode().activeElement);
    if (!focused) this.showPanel();
    for (const [id, { button, node }] of this.objects) {
      button.classList.toggle("down", data.mode === "live" && data.online[node.stat] === false);
    }
  }

  startReplay() {
    this.schedule(this.data.events);
    this.restart = this.clock.elapsedTime + this.data.events.length * 0.55 + 14;
  }

  schedule(events) {
    const now = this.clock.elapsedTime;
    let next = Math.max(now + 0.6, this.queue.at(-1)?.at ?? 0);
    for (const event of events) {
      this.queue.push({ event, at: next });
      next += events.length > 40 ? 0.3 : 0.55;
    }
  }

  launch(event) {
    const route = event.kind === "prediction"
      ? [...PATHS.prediction, ...PATHS.wazuh.slice(1)]
      : [...(event.remote ? PATHS.remote : PATHS.local), ...PATHS.journal.slice(1), ...PATHS.wazuh.slice(1)];
    const lengths = route.slice(1).map((point, index) => Math.hypot(point[0] - route[index][0], point[1] - route[index][1]));
    const color = event.kind === "prediction" ? COLORS.sky : COLORS.ink;
    const dot = mesh(new THREE.SphereGeometry(0.17, 20, 16), color, [route[0][0], ROAD + 0.2, route[0][1]]);
    dot.castShadow = false;
    this.scene.add(dot);
    this.travellers.push({ event, route, lengths, dot, travelled: 0, reached: new Set() });
  }

  touch(traveller, id) {
    if (traveller.reached.has(id)) return;
    traveller.reached.add(id);
    const { event, dot } = traveller;
    const alert = event.alert && id === "analysis";
    if (alert) {
      dot.material = mesh(new THREE.BufferGeometry(), COLORS.alert, [0, 0, 0], { emissive: COLORS.alert, emissiveIntensity: 0.35 }).material;
      dot.scale.setScalar(1.6);
      traveller.tag = element("span", "tag", event.rule);
      this.labels.append(traveller.tag);
    }
    this.pulses.set(id, 1);
    if (id === "api" && event.secret) this.pulses.set("secrets", 1);
    if (id === "indexer") this.pulses.set("disk", 1);
    if (id === "analysis") this.pulses.set("rules", 1);
  }

  moveTravellers(delta) {
    this.travellers = this.travellers.filter((traveller) => {
      traveller.travelled += delta * SPEED;
      let rest = traveller.travelled;
      let index = 0;
      while (index < traveller.lengths.length && rest > traveller.lengths[index]) rest -= traveller.lengths[index++];
      if (index >= traveller.lengths.length) {
        this.touch(traveller, "dashboard");
        this.scene.remove(traveller.dot);
        traveller.dot.geometry.dispose();
        traveller.tag?.remove();
        return false;
      }
      const [from, to] = [traveller.route[index], traveller.route[index + 1]];
      const share = rest / traveller.lengths[index];
      const x = from[0] + (to[0] - from[0]) * share;
      const z = from[1] + (to[1] - from[1]) * share;
      traveller.dot.position.set(x, ROAD + 0.2, z);
      for (const [id, { node }] of this.objects) {
        if (Math.hypot(node.at[0] - x, node.at[2] - z) < 0.5) this.touch(traveller, id);
      }
      if (traveller.tag) this.place(traveller.tag, new THREE.Vector3(x, 2.5, z), true);
      return true;
    });
  }

  place(label, anchor, shown) {
    const point = anchor.clone().project(this.camera);
    const { width, height } = this.size;
    const [x, y] = [((point.x + 1) / 2) * width, ((1 - point.y) / 2) * height];
    const inside = shown && x > 0 && x < width && y > 14 && y < height - 8;
    label.style.visibility = inside ? "visible" : "hidden";
    const half = (label.halfWidth ??= label.offsetWidth / 2) + 6;
    const left = Math.min(Math.max(x, half), width - half);
    label.style.transform = `translate(-50%, -100%) translate(${left.toFixed(1)}px, ${y.toFixed(1)}px)`;
  }

  frame() {
    const delta = Math.min(this.clock.getDelta(), 0.25);
    if (!this.visible || document.hidden || !this.size) return;
    const now = this.clock.elapsedTime;
    while (this.queue.length && this.queue[0].at <= now) this.launch(this.queue.shift().event);
    if (this.data.mode === "replay" && this.restart && now > this.restart) this.startReplay();
    this.moveTravellers(delta);

    if (this.flight) {
      const flight = this.flight;
      flight.progress = Math.min(1, flight.progress + delta / 0.9);
      const eased = 1 - (1 - flight.progress) ** 3;
      this.camera.position.lerpVectors(flight.from, flight.to, eased);
      this.controls.target.lerpVectors(flight.look, flight.center, eased);
      if (flight.progress === 1) this.flight = null;
    }
    this.controls.update();

    for (const [id, { object }] of this.objects) {
      const pulse = Math.max(0, (this.pulses.get(id) ?? 0) - delta * 1.6);
      this.pulses.set(id, pulse);
      object.scale.setScalar(1 + Math.sin(pulse * Math.PI) * 0.07 + (id === this.selected ? 0.04 : 0));
      if (pulse > 0 && !calm) object.userData.spin?.forEach(([part, speed]) => part.rotateZ(delta * speed * 2.4));
      if (!calm && object.userData.float) object.userData.float.position.y += Math.sin(now * 1.6) * 0.0016;
    }

    for (const [id, { node, button, anchor }] of this.objects) {
      const near = this.selected ? id === this.selected : id === this.hovered || (this.view !== "all" && node.view === this.view);
      this.place(button, anchor, near);
    }
    for (const { label, wide, anchor } of this.zones) {
      this.place(label, anchor, this.view === "all" && !this.selected && (!wide || this.size.width > 560));
    }
    this.renderer.render(this.scene, this.camera);
  }

  dispose() {
    this.renderer.setAnimationLoop(null);
    this.sizes.disconnect();
    this.watcher.disconnect();
    this.controls.dispose();
    this.scene.traverse((part) => part.geometry?.dispose());
    this.renderer.dispose();
    this.root.replaceChildren();
  }
}

export function mount(root, data) {
  return new Architecture(root, data);
}
