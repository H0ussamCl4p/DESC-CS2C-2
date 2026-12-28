import * as THREE from "three";
import { RoundedBoxGeometry } from "three/examples/jsm/geometries/RoundedBoxGeometry.js";

export const COLORS = {
  ink: 0x1b1b1a, soft: 0xdcdad3, white: 0xffffff, slab: 0xf1f0ec, tone: 0xe4e2dc, glass: 0xc9d8e8,
  blue: 0x326ce5, pale: 0xdce6fa, sun: 0xfff1cc, gold: 0xe0a526, rust: 0xb4532a, brick: 0xc9775a,
  green: 0x2f9e6e, alert: 0xd9480f, sky: 0x3a7bd5,
};

const materials = new Map();

export function paint(color, extra = {}) {
  const key = `${color}${JSON.stringify(extra)}`;
  if (!materials.has(key)) {
    materials.set(key, new THREE.MeshStandardMaterial({ color, roughness: 0.62, metalness: 0.04, ...extra }));
  }
  return materials.get(key);
}

export function mesh(geometry, color, position = [0, 0, 0], extra) {
  const result = new THREE.Mesh(geometry, paint(color, extra));
  result.position.set(...position);
  result.castShadow = true;
  result.receiveShadow = true;
  return result;
}

export function box(width, height, depth, color, position, radius = 0.08) {
  const limit = Math.min(width, height, depth) / 2.01;
  return mesh(new RoundedBoxGeometry(width, height, depth, 3, Math.min(radius, limit)), color, position);
}

function cylinder(top, bottom, height, color, position, sides = 40) {
  return mesh(new THREE.CylinderGeometry(top, bottom, height, sides), color, position);
}

function group(...children) {
  const result = new THREE.Group();
  if (children.length) result.add(...children);
  return result;
}

export function slab(x1, x2, z1, z2, y, height, color) {
  const plate = box(x2 - x1, height, z2 - z1, color, [(x1 + x2) / 2, y - height / 2, (z1 + z2) / 2], 0.3);
  plate.castShadow = false;
  return plate;
}

function gear(radius, teeth, thickness, color) {
  const shape = new THREE.Shape();
  const steps = teeth * 4;
  for (let index = 0; index <= steps; index++) {
    const reach = index % 4 < 2 ? radius : radius * 0.8;
    const angle = ((index + (index % 2 ? -0.18 : 0.18)) / steps) * Math.PI * 2;
    shape[index ? "lineTo" : "moveTo"](Math.cos(angle) * reach, Math.sin(angle) * reach);
  }
  const hole = new THREE.Path();
  hole.absarc(0, 0, radius * 0.3, 0, Math.PI * 2, true);
  shape.holes.push(hole);
  const geometry = new THREE.ExtrudeGeometry(shape, { depth: thickness, bevelEnabled: true, bevelSize: 0.02, bevelThickness: 0.02 });
  geometry.center();
  return mesh(geometry, color);
}

function monitor(width, height, bars) {
  const screen = group(box(width, height, 0.12, COLORS.ink), box(width - 0.16, height - 0.16, 0.04, COLORS.white, [0, 0, 0.06], 0.02));
  bars.forEach(([tall, color], index) => {
    const step = (width - 0.4) / bars.length;
    screen.add(box(step * 0.62, tall, 0.05, color, [-(width - 0.4) / 2 + step * (index + 0.5), -height / 2 + 0.2 + tall / 2, 0.1], 0.02));
  });
  screen.position.y = height / 2 + 0.5;
  return group(screen, box(0.16, 0.5, 0.12, COLORS.ink, [0, 0.3, -0.04]), box(width * 0.5, 0.08, 0.6, COLORS.ink, [0, 0.05, 0]));
}

function laptop() {
  const lid = group(box(0.9, 0.6, 0.05, COLORS.ink), box(0.8, 0.5, 0.02, COLORS.glass, [0, 0, 0.03], 0.01));
  lid.position.set(0, 0.36, -0.36);
  lid.rotation.x = -0.28;
  return group(box(0.9, 0.06, 0.64, COLORS.soft, [0, 0.05, 0], 0.03), box(0.74, 0.01, 0.34, COLORS.ink, [0, 0.085, -0.08], 0.004), lid);
}

function sheet(width, height, y, turn) {
  const page = box(width, 0.05, height, COLORS.white, [0, y, 0], 0.02);
  page.rotation.y = turn;
  return page;
}

function padlock(scale, color) {
  const shackle = mesh(new THREE.TorusGeometry(0.2, 0.055, 14, 30, Math.PI), COLORS.ink, [0, 0.24, 0]);
  const lock = group(shackle, box(0.6, 0.5, 0.24, color, [0, 0, 0], 0.08), cylinder(0.06, 0.06, 0.03, COLORS.ink, [0, 0.02, 0.13]));
  lock.children[2].rotation.x = Math.PI / 2;
  lock.scale.setScalar(scale);
  return lock;
}

function building(width, height, depth, [x, y, z]) {
  const parts = [box(width, height, depth, COLORS.white, [x, y + height / 2, z], 0.05)];
  for (let level = 0; level < Math.floor(height / 0.34); level++) {
    parts.push(box(width * 0.78, 0.12, 0.03, COLORS.sky, [x, y + 0.24 + level * 0.34, z + depth / 2], 0.01));
  }
  parts.push(box(width * 0.35, 0.14, depth * 0.4, COLORS.soft, [x, y + height + 0.05, z], 0.03));
  return parts;
}

export const BUILDERS = {
  laptops() {
    const result = group();
    [[-1.1, -0.5], [0, -0.5], [1.1, -0.5], [-0.55, 0.6], [0.55, 0.6]].forEach(([x, z]) => {
      const item = laptop();
      item.position.set(x, 0, z);
      result.add(item);
    });
    return result;
  },

  firewall() {
    const result = group();
    const sizes = [];
    for (const side of [-1, 1]) {
      for (let row = 0; row < 4; row++) {
        for (let column = 0; column < 7; column++) {
          sizes.push([side * (1.3 + column * 0.84 + (row % 2) * 0.42), 0.19 + row * 0.36]);
        }
      }
    }
    const bricks = new THREE.InstancedMesh(new RoundedBoxGeometry(0.8, 0.32, 0.36, 2, 0.04), paint(COLORS.brick), sizes.length);
    const place = new THREE.Matrix4();
    sizes.forEach(([x, y], index) => bricks.setMatrixAt(index, place.makeTranslation(x, y, 0)));
    bricks.castShadow = bricks.receiveShadow = true;
    const shape = new THREE.Shape();
    shape.moveTo(0, 0.6);
    shape.quadraticCurveTo(0.3, 0.5, 0.52, 0.42);
    shape.quadraticCurveTo(0.54, -0.25, 0, -0.62);
    shape.quadraticCurveTo(-0.54, -0.25, -0.52, 0.42);
    shape.quadraticCurveTo(-0.3, 0.5, 0, 0.6);
    const shield = mesh(new THREE.ExtrudeGeometry(shape, { depth: 0.12, bevelSize: 0.04, bevelThickness: 0.04 }), COLORS.green, [0, 2.15, -0.06]);
    result.add(bricks, box(0.24, 1.6, 0.5, COLORS.ink, [-0.75, 0.8, 0]), box(0.24, 1.6, 0.5, COLORS.ink, [0.75, 0.8, 0]), box(1.9, 0.2, 0.5, COLORS.ink, [0, 1.5, 0]), shield);
    return result;
  },

  region() {
    const globe = group(mesh(new THREE.SphereGeometry(0.85, 40, 30), COLORS.sky, [0, 0.95, 0]));
    for (const tilt of [0, Math.PI / 3, -Math.PI / 3]) {
      const line = mesh(new THREE.TorusGeometry(0.86, 0.018, 8, 60), COLORS.white, [0, 0.95, 0]);
      line.rotation.y = tilt;
      globe.add(line);
    }
    const equator = mesh(new THREE.TorusGeometry(0.86, 0.018, 8, 60), COLORS.white, [0, 0.95, 0]);
    equator.rotation.x = Math.PI / 2;
    const pin = group(cylinder(0.13, 0, 0.4, COLORS.alert, [0, 0, 0], 20), mesh(new THREE.SphereGeometry(0.16, 20, 16), COLORS.alert, [0, 0.24, 0]));
    pin.position.set(-0.2, 1.95, 0.32);
    globe.add(equator, pin, cylinder(0.5, 0.6, 0.12, COLORS.ink, [0, 0.06, 0]));
    return globe;
  },

  zones() {
    const result = group();
    for (const x of [-2.4, 2.4]) {
      result.add(box(4, 0.14, 1.9, 0xe9edf2, [x, 0.05, 0], 0.06));
      result.add(...building(1.1, 0.7, 0.9, [x - 0.9, 0.12, 0]), ...building(0.9, 1, 0.9, [x + 0.6, 0.12, 0]));
    }
    return result;
  },

  zone() {
    const tower = cylinder(0.05, 0.05, 1.5, COLORS.ink, [2.1, 0.75, 0], 10);
    const arms = [1.05, 1.35].map((y) => box(0.8, 0.06, 0.06, COLORS.ink, [2.1, y, 0], 0.02));
    return group(...building(1.2, 0.8, 1, [-1.2, 0, 0]), ...building(1, 1.15, 1, [0.1, 0, 0]), box(0.7, 0.5, 0.7, COLORS.gold, [1.25, 0.25, 0]), tower, ...arms);
  },

  datacenter() {
    const result = group(box(8.4, 0.1, 1.7, COLORS.white, [0, 0.05, 0]));
    for (let index = 0; index < 9; index++) {
      const x = -3.6 + index * 0.9;
      result.add(box(0.6, 1.05, 0.9, COLORS.ink, [x, 0.6, 0], 0.04));
      for (let row = 0; row < 3; row++) result.add(box(0.44, 0.05, 0.02, COLORS.green, [x, 0.36 + row * 0.28, 0.46], 0.008));
    }
    return result;
  },

  disk() {
    const result = group(box(1.7, 0.4, 1.3, COLORS.ink, [0, 0.2, 0]), cylinder(0.56, 0.56, 0.08, COLORS.soft, [-0.15, 0.44, 0]), cylinder(0.14, 0.14, 0.1, COLORS.ink, [-0.15, 0.48, 0]));
    const arm = box(0.75, 0.05, 0.1, COLORS.alert, [0.3, 0.52, 0.28], 0.02);
    arm.rotation.y = 0.6;
    const lock = padlock(0.6, COLORS.green);
    lock.position.set(0.55, 0.62, -0.4);
    result.add(arm, lock);
    return result;
  },

  rack() {
    const result = group(box(1.5, 2.9, 1.2, COLORS.ink, [0, 1.45, 0], 0.06));
    result.userData.lights = [];
    for (let row = 0; row < 6; row++) {
      const y = 0.38 + row * 0.44;
      result.add(box(1.3, 0.34, 0.06, 0x3a3a38, [0, y, 0.6], 0.03));
      const light = mesh(new THREE.SphereGeometry(0.045, 12, 12), COLORS.green, [0.5, y, 0.65], { emissive: COLORS.green, emissiveIntensity: 0.9 });
      result.userData.lights.push(light);
      result.add(light, box(0.6, 0.04, 0.02, 0x777771, [-0.2, y, 0.64], 0.01));
    }
    const cloud = group();
    [[-0.5, 0, 0.36], [0, 0.18, 0.5], [0.5, 0, 0.38], [0.02, -0.06, 0.4]].forEach(([x, y, radius]) => {
      cloud.add(mesh(new THREE.SphereGeometry(radius, 28, 20), COLORS.white, [x, y, 0]));
    });
    cloud.position.y = 3.75;
    result.userData.float = cloud;
    result.add(cloud);
    return result;
  },

  caddy() {
    const arch = mesh(new THREE.TorusGeometry(0.72, 0.17, 18, 40, Math.PI), COLORS.white, [0, 0.95, 0]);
    const lock = padlock(0.95, COLORS.green);
    lock.position.set(0, 2.05, 0);
    return group(cylinder(0.17, 0.17, 0.95, COLORS.white, [-0.72, 0.475, 0]), cylinder(0.17, 0.17, 0.95, COLORS.white, [0.72, 0.475, 0]), arch, lock, box(2, 0.1, 0.8, COLORS.soft, [0, 0.05, 0]));
  },

  pods() {
    const result = group();
    [[-1.1, 0], [0, 0], [1.1, 0]].forEach(([x, z], index) => {
      const shell = mesh(new RoundedBoxGeometry(0.84, 0.84, 0.84, 3, 0.12), COLORS.blue, [x, 0.5, z], { transparent: true, opacity: 0.28, roughness: 0.2 });
      shell.castShadow = false;
      const color = index === 2 ? COLORS.alert : COLORS.blue;
      result.add(shell, cylinder(0, 0.2, 0.34, color, [x, 0.35, z]), mesh(new THREE.SphereGeometry(0.13, 20, 16), color, [x, 0.62, z]));
    });
    return result;
  },

  api() {
    const wheel = group(mesh(new THREE.TorusGeometry(0.52, 0.07, 14, 42), COLORS.white));
    for (let index = 0; index < 7; index++) {
      const angle = (index / 7) * Math.PI * 2;
      const spoke = cylinder(0.035, 0.035, 0.72, COLORS.white, [Math.sin(angle) * 0.36, Math.cos(angle) * 0.36, 0], 10);
      spoke.rotation.z = -angle;
      wheel.add(spoke);
    }
    wheel.add(mesh(new THREE.SphereGeometry(0.13, 18, 14), COLORS.white));
    wheel.rotation.x = -Math.PI / 2;
    wheel.position.y = 1.08;
    const result = group(cylinder(1.02, 1.1, 1, COLORS.blue, [0, 0.5, 0], 7), wheel);
    result.userData.spin = [[wheel, 1]];
    return result;
  },

  secrets() {
    const dial = group(mesh(new THREE.TorusGeometry(0.22, 0.045, 12, 30), COLORS.ink));
    for (let index = 0; index < 3; index++) {
      const bar = cylinder(0.03, 0.03, 0.5, COLORS.ink, [0, 0, 0], 10);
      bar.rotation.z = (index / 3) * Math.PI;
      dial.add(bar);
    }
    dial.position.set(0.08, 0.85, 0.72);
    const result = group(box(1.4, 1.4, 1.2, COLORS.gold, [0, 0.82, 0], 0.1), box(1.1, 1.1, 0.1, 0xf0c04f, [0, 0.82, 0.6], 0.05), dial, box(0.08, 0.34, 0.08, COLORS.ink, [-0.4, 0.82, 0.7]));
    for (const x of [-0.5, 0.5]) result.add(box(0.2, 0.14, 0.9, COLORS.ink, [x, 0.07, 0]));
    result.userData.spin = [[dial, 1]];
    return result;
  },

  audit() {
    const result = group();
    for (let index = 0; index < 7; index++) result.add(sheet(1.05, 1.35, 0.06 + index * 0.075, Math.sin(index * 2.1) * 0.09));
    for (let line = 0; line < 5; line++) result.add(box(line % 2 ? 0.5 : 0.72, 0.02, 0.06, line === 2 ? COLORS.alert : COLORS.ink, [line % 2 ? -0.11 : 0, 0.55, -0.42 + line * 0.21], 0.008));
    return result;
  },

  collector() {
    const cone = mesh(new THREE.CylinderGeometry(0.78, 0.16, 0.75, 40, 1, true), COLORS.sky, [0, 1.05, 0], { side: THREE.DoubleSide });
    const rim = mesh(new THREE.TorusGeometry(0.78, 0.055, 12, 44), COLORS.ink, [0, 1.42, 0]);
    rim.rotation.x = Math.PI / 2;
    return group(cone, rim, cylinder(0.16, 0.16, 0.5, COLORS.sky, [0, 0.45, 0]), cylinder(0.5, 0.55, 0.2, COLORS.ink, [0, 0.1, 0]));
  },

  analysis() {
    const large = gear(0.72, 12, 0.24, COLORS.ink);
    const small = gear(0.45, 8, 0.24, COLORS.gold);
    large.position.set(-0.22, 1, 0);
    small.position.set(0.78, 1.42, 0);
    const result = group(box(1.9, 0.22, 0.9, COLORS.soft, [0.1, 0.11, 0]), large, small);
    result.userData.spin = [[large, 1], [small, -1.5]];
    return result;
  },

  rules() {
    const result = group();
    const colors = [COLORS.sky, COLORS.green, COLORS.gold, COLORS.alert];
    colors.forEach((color, index) => {
      const x = -0.63 + index * 0.42;
      result.add(box(0.34, 1.25, 0.95, color, [x, 0.72, 0], 0.05), box(0.2, 0.18, 0.02, COLORS.white, [x, 1, 0.48], 0.008));
    });
    result.add(box(1.9, 0.1, 1.1, COLORS.ink, [0, 0.05, 0]));
    return result;
  },

  files() {
    const result = group(box(1.2, 1.7, 1, COLORS.soft, [0, 0.85, 0], 0.06));
    [COLORS.white, COLORS.white, 0xffd8c7].forEach((color, index) => {
      const y = 1.38 - index * 0.53;
      result.add(box(1.04, 0.46, 0.08, color, [0, y, 0.5], 0.04), box(0.34, 0.06, 0.06, COLORS.ink, [0, y, 0.57], 0.02));
    });
    return result;
  },

  filebeat() {
    const result = group(box(2, 0.12, 0.8, COLORS.ink, [0, 0.6, 0], 0.05));
    for (const x of [-0.8, 0.8]) for (const z of [-0.28, 0.28]) result.add(box(0.1, 0.55, 0.1, COLORS.soft, [x, 0.28, z], 0.02));
    for (let index = 0; index < 6; index++) {
      const roller = cylinder(0.07, 0.07, 0.86, COLORS.soft, [-0.85 + index * 0.34, 0.68, 0], 14);
      roller.rotation.x = Math.PI / 2;
      result.add(roller);
    }
    result.userData.parcels = [-0.55, 0.3].map((x) => {
      const parcel = box(0.42, 0.34, 0.42, COLORS.gold, [x, 0.93, 0], 0.04);
      result.add(parcel);
      return parcel;
    });
    return result;
  },

  indexer() {
    const result = group();
    for (let index = 0; index < 3; index++) {
      result.add(cylinder(0.9, 0.9, 0.5, COLORS.sky, [0, 0.27 + index * 0.6, 0]), cylinder(0.92, 0.92, 0.07, COLORS.white, [0, 0.55 + index * 0.6, 0]));
      result.add(mesh(new THREE.SphereGeometry(0.05, 12, 10), COLORS.white, [0.3, 0.27 + index * 0.6, 0.86]));
    }
    return result;
  },

  dashboard: () => monitor(2, 1.3, [[0.3, COLORS.sky], [0.6, COLORS.sky], [0.42, COLORS.sky], [0.85, COLORS.alert], [0.5, COLORS.sky]]),

  extraction() {
    const arrow = group(cylinder(0.12, 0.12, 0.6, COLORS.ink, [0, 0.35, 0], 20), cylinder(0.32, 0, 0.4, COLORS.ink, [0, -0.1, 0], 30));
    arrow.position.y = 1.15;
    const result = group(box(1.5, 0.12, 1.1, COLORS.green, [0, 0.12, 0]), arrow);
    for (const x of [-0.7, 0.7]) result.add(box(0.12, 0.5, 1.1, COLORS.green, [x, 0.3, 0]));
    for (const z of [-0.5, 0.5]) result.add(box(1.5, 0.3, 0.12, COLORS.green, [0, 0.2, z]));
    result.userData.float = arrow;
    return result;
  },

  features() {
    const wheel = gear(0.78, 14, 0.3, COLORS.rust);
    wheel.position.y = 1;
    const result = group(box(1.5, 0.2, 0.9, COLORS.ink, [0, 0.1, 0]), wheel);
    result.userData.spin = [[wheel, 1]];
    return result;
  },

  model() {
    const result = group(box(2.3, 0.14, 1, COLORS.soft, [0, 0.07, 0]));
    const layers = [[-0.85, 3], [0, 4], [0.85, 2]].map(([x, count]) =>
      Array.from({ length: count }, (_, index) => new THREE.Vector3(x, 1.05 + (index - (count - 1) / 2) * 0.46, 0)));
    const points = [];
    layers.slice(0, -1).forEach((layer, index) => layer.forEach((from) => layers[index + 1].forEach((to) => points.push(from, to))));
    result.add(new THREE.LineSegments(new THREE.BufferGeometry().setFromPoints(points), new THREE.LineBasicMaterial({ color: 0x8b8a84 })));
    layers.forEach((layer, index) => layer.forEach((point) => {
      result.add(mesh(new THREE.SphereGeometry(0.15, 24, 18), [COLORS.sky, COLORS.ink, COLORS.gold][index], point.toArray()));
    }));
    return result;
  },

  sender() {
    const flap = new THREE.Shape();
    flap.moveTo(-0.72, 0.45);
    flap.lineTo(0, -0.1);
    flap.lineTo(0.72, 0.45);
    const letter = group(box(1.5, 0.96, 0.14, COLORS.white, [0, 0, 0], 0.05), mesh(new THREE.ExtrudeGeometry(flap, { depth: 0.03, bevelEnabled: false }), COLORS.sky, [0, 0, 0.07]));
    letter.position.y = 0.95;
    letter.rotation.x = -0.2;
    const result = group(box(1.1, 0.14, 0.7, COLORS.ink, [0, 0.07, 0]), box(0.12, 0.5, 0.12, COLORS.ink, [0, 0.3, -0.08]), letter);
    return result;
  },

  streamlit() {
    const phone = group(box(0.5, 0.95, 0.07, COLORS.ink, [0, 0, 0], 0.06), box(0.42, 0.8, 0.03, COLORS.white, [0, 0, 0.03], 0.01), box(0.12, 0.3, 0.03, 0x8b8a84, [-0.08, -0.15, 0.05], 0.01), box(0.12, 0.5, 0.03, COLORS.ink, [0.1, -0.05, 0.05], 0.01));
    phone.position.set(1.5, 0.55, 0.4);
    phone.rotation.x = -0.18;
    return group(monitor(1.9, 1.25, [[0.45, 0x8b8a84], [0.75, COLORS.ink]]), phone);
  },
};
