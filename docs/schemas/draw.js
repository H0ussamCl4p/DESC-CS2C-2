import { readFileSync, writeFileSync } from "node:fs";
import opentype from "opentype.js";
import rough from "roughjs";
import wawoff2 from "wawoff2";

const here = new URL("./", import.meta.url);
const fontFile = readFileSync(
  new URL("node_modules/@fontsource/patrick-hand/files/patrick-hand-latin-400-normal.woff2", here),
);
const font = opentype.parse(new Uint8Array(await wawoff2.decompress(fontFile)).buffer);

const INK = "#1e1e1e";
const MUTED = "#5c5c5c";
const YELLOW = "#fff3bf";
const BLUE = "#d0ebff";
const GREEN = "#d3f9d8";
const RED = "#ffe3e3";
const WHITE = "#ffffff";

class Sketch {
  constructor(width, height) {
    this.width = width;
    this.height = height;
    this.generator = rough.generator();
    this.parts = [];
    this.seed = 1;
  }

  add(drawable) {
    const pattern = drawable.options.strokeLineDash;
    const dash = pattern ? ` stroke-dasharray="${pattern.join(" ")}"` : "";
    for (const p of this.generator.toPaths(drawable)) {
      this.parts.push(
        `<path d="${p.d}" stroke="${p.stroke}" stroke-width="${p.strokeWidth}" fill="${p.fill || "none"}"${dash}/>`,
      );
    }
  }

  options(extra) {
    return { seed: this.seed++, stroke: INK, strokeWidth: 1.6, roughness: 1.2, ...extra };
  }

  text(x, y, content, { size = 22, color = INK, align = "left" } = {}) {
    const shift = { left: 0, center: 0.5, right: 1 }[align];
    const start = x - font.getAdvanceWidth(content, size) * shift;
    const d = font.getPath(content, start, y, size).toPathData(1);
    this.parts.push(`<path d="${d}" fill="${color}"/>`);
  }

  box(x, y, width, height, fill, title, lines = [], extra = {}) {
    this.add(this.generator.rectangle(x, y, width, height, this.options({ fill, fillStyle: "solid", ...extra })));
    const middle = x + width / 2;
    let line = y + height / 2 - lines.length * 13 + 9;
    this.text(middle, line, title, { size: 27, align: "center" });
    for (const content of lines) {
      line += 26;
      this.text(middle, line, content, { size: 20, color: MUTED, align: "center" });
    }
  }

  line(x1, y1, x2, y2, extra) {
    this.add(this.generator.line(x1, y1, x2, y2, this.options(extra)));
  }

  arrow(x1, y1, x2, y2, extra) {
    this.line(x1, y1, x2, y2, extra);
    const angle = Math.atan2(y2 - y1, x2 - x1);
    for (const side of [-0.45, 0.45]) {
      this.line(x2, y2, x2 - 16 * Math.cos(angle + side), y2 - 16 * Math.sin(angle + side), { roughness: 0.6 });
    }
  }

  save(name, title) {
    const svg = [
      `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${this.width} ${this.height}" role="img">`,
      `<title>${title}</title>`,
      `<rect width="100%" height="100%" fill="${WHITE}"/>`,
      ...this.parts,
      "</svg>",
      "",
    ].join("\n");
    writeFileSync(new URL(name, here), svg);
  }
}

function drawPipeline() {
  const s = new Sketch(1360, 910);
  const later = { strokeLineDash: [9, 7] };
  s.text(40, 52, "Du journal à l'alerte : le système complet", { size: 38 });

  s.box(40, 80, 1280, 360, WHITE, "");
  s.text(65, 118, "Un serveur AWS", { size: 27 });
  s.box(70, 145, 330, 125, WHITE, "Cluster kind", ["API Kubernetes", "comptes et faux Secrets"]);
  s.box(70, 325, 260, 90, GREEN, "Scénarios", ["L1 à L5, A1 à A4"]);
  s.arrow(170, 318, 170, 278);
  s.text(184, 305, "demandes", { size: 20 });
  s.box(560, 110, 730, 300, YELLOW, "");
  s.text(585, 146, "Wazuh", { size: 27 });
  s.box(590, 175, 200, 90, WHITE, "Collecte", ["lit les fichiers"]);
  s.box(840, 175, 200, 90, WHITE, "Règles", ["R1 à R4"]);
  s.box(1090, 175, 170, 90, WHITE, "Écran", ["recherche"]);
  s.box(840, 310, 420, 75, WHITE, "Archives et alertes");
  s.box(590, 310, 200, 75, WHITE, "Règle ML", ["à venir"], later);
  s.arrow(408, 210, 582, 210);
  s.text(484, 195, "journal d'audit", { size: 20, align: "center" });
  s.arrow(798, 220, 832, 220);
  s.arrow(940, 272, 940, 303);
  s.arrow(1175, 303, 1175, 272);
  s.arrow(690, 272, 690, 303, later);
  s.arrow(798, 347, 832, 347, later);

  s.box(40, 640, 1280, 185, WHITE, "");
  s.text(65, 722, "Ordinateurs", { size: 27 });
  s.text(65, 754, "de l'équipe", { size: 27 });
  s.box(330, 670, 200, 125, GREEN, "Extraction", ["Python"]);
  s.box(590, 670, 200, 125, BLUE, "Variables", ["par minute", "Rust"]);
  s.box(850, 670, 200, 125, GREEN, "Modèle", ["score et deux seuils", "à venir"], later);
  s.box(1110, 670, 180, 125, GREEN, "Streamlit", ["comparaison", "et vue 3D"]);
  s.arrow(538, 732, 582, 732);
  s.arrow(798, 732, 842, 732, later);
  s.arrow(1058, 732, 1102, 732, later);

  s.arrow(370, 278, 370, 662);
  s.line(870, 393, 870, 460);
  s.line(870, 460, 490, 460);
  s.arrow(490, 460, 490, 662);
  s.arrow(950, 662, 950, 418, later);
  s.arrow(1200, 393, 1200, 662);

  s.box(40, 490, 1280, 60, RED, "Pare-feu et passerelle HTTPS : adresse autorisée et mot de passe");
  s.text(360, 610, "droits", { size: 20, align: "right" });
  s.text(504, 610, "événements et alertes", { size: 20 });
  s.text(964, 610, "prédictions", { size: 20 });
  s.text(1214, 610, "événements", { size: 20 });

  s.line(40, 870, 110, 870, later);
  s.text(125, 877, "En pointillés : à venir.", { size: 21, color: MUTED });
  s.text(1320, 877, "Le même programme Rust sert à l'entraînement et à la détection.", { size: 21, color: MUTED, align: "right" });
  s.save("pipeline.svg", "Du journal à l'alerte : le système complet");
}

function drawServer() {
  const s = new Sketch(1200, 600);
  s.text(40, 52, "Un seul Wazuh pour toute l'équipe", { size: 38 });
  s.text(40, 115, "Ordinateurs de l'équipe", { size: 25 });
  s.box(40, 140, 290, 110, GREEN, "Règles et écran", ["navigateur"]);
  s.box(40, 275, 290, 110, GREEN, "Essais", ["kubectl et Python"]);
  s.box(40, 410, 290, 110, BLUE, "Modèle et Streamlit", ["Python et Rust"]);

  s.add(s.generator.rectangle(600, 90, 560, 440, s.options({ strokeLineDash: [10, 8] })));
  s.text(625, 128, "Serveur AWS", { size: 25 });
  s.box(640, 150, 480, 140, YELLOW, "Wazuh", ["archives, alertes et règles", "images réduites de 59 %"]);
  s.box(640, 390, 480, 110, WHITE, "Cluster kind", ["comptes de service et faux Secrets"]);
  s.arrow(880, 382, 880, 300);
  s.text(900, 350, "journal d'audit", { size: 21 });

  for (const y of [195, 330, 465]) s.line(338, y, 440, 330);
  s.arrow(440, 330, 592, 330);
  s.text(516, 300, "HTTPS", { size: 23, align: "center" });
  s.text(516, 365, "mot de passe", { size: 20, color: MUTED, align: "center" });
  s.text(516, 390, "et adresse autorisée", { size: 20, color: MUTED, align: "center" });
  s.text(40, 570, "Seules les adresses autorisées peuvent se connecter.", { size: 22, color: MUTED });
  s.save("serveur.svg", "Serveur partagé et accès de l'équipe");
}

function drawWindow() {
  const s = new Sketch(1200, 700);
  s.text(40, 52, "Une minute d'activité devient une ligne de variables", { size: 36 });
  s.text(40, 88, "Compte shop:cart-sa, fenêtre de 01:15:00 à 01:16:00. Exemple fictif, vérifié à la main.", { size: 21, color: MUTED });

  const requests = [
    ["01:15:05", "create selfsubjectrulesreviews", 201],
    ["01:15:10", "get secret shop/cart-db", 200],
    ["01:15:20", "get secret pay/pay-db", 403],
    ["01:15:30", "list secrets pay", 403],
    ["01:15:40", "get secret pay/pay-db", 403],
    ["01:15:59", "list pods shop", 200],
  ];
  s.text(50, 140, "6 requêtes", { size: 27 });
  requests.forEach(([time, action, code], index) => {
    const y = 160 + index * 80;
    const fill = code === 403 ? RED : WHITE;
    s.add(s.generator.rectangle(50, y, 510, 60, s.options({ fill, fillStyle: "solid" })));
    s.text(68, y + 38, time, { size: 21, color: MUTED });
    s.text(168, y + 38, action, { size: 23 });
    s.text(542, y + 38, String(code), { size: 23, align: "right" });
  });

  s.arrow(580, 385, 700, 385);
  s.text(640, 366, "Rust", { size: 25, align: "center" });

  s.text(720, 140, "1 ligne de features.csv", { size: 27 });
  s.add(s.generator.rectangle(720, 160, 430, 460, s.options({ fill: BLUE, fillStyle: "solid" })));
  const features = [
    ["requêtes", "6"],
    ["lectures de Secrets", "3"],
    ["list sur les Secrets", "1"],
    ["Secrets distincts", "2"],
    ["namespaces distincts", "2"],
    ["refus 403", "3"],
    ["part de refus", "0,50"],
    ["IP nouvelle", "non"],
    ["user-agent nouveau", "oui"],
    ["droits sensibles détenus", "2"],
    ["part des droits utilisée", "0,50"],
    ["premier usage d'un droit", "non"],
  ];
  features.forEach(([name, value], index) => {
    const y = 194 + index * 37;
    s.text(745, y, name, { size: 23 });
    s.text(1125, y, value, { size: 25, align: "right" });
  });
  s.text(50, 672, "En rouge : requête refusée. Les règles Wazuh ne servent pas à ce calcul.", { size: 21, color: MUTED });
  s.save("fenetre.svg", "Une minute d'activité devient une ligne de variables");
}

function drawBars(s, { x, top = 115, width = 330, title, digits, unit = "" }, entries) {
  const longest = Math.max(...entries.map((entry) => entry.value));
  const scale = (value) => (value / longest) * width;
  s.text(x, top, title, { size: 26 });
  entries.forEach((entry, index) => {
    const y = top + 30 + index * 80;
    const end = scale(entry.value);
    s.add(s.generator.rectangle(x, y, end, 46, s.options({
      fill: entry.color, fillStyle: "hachure", hachureGap: 6, fillWeight: 2, roughness: 0.7,
    })));
    s.text(x - 14, y + 32, entry.name, { size: 25, align: "right" });
    let right = x + end;
    if (entry.high > entry.low) {
      right = Math.max(right, x + scale(entry.high));
      s.line(x + scale(entry.low), y + 23, x + scale(entry.high), y + 23, { roughness: 0, strokeWidth: 2.5 });
      for (const mark of [x + scale(entry.low), x + scale(entry.high)]) {
        s.line(mark, y + 14, mark, y + 32, { roughness: 0, strokeWidth: 2.5 });
      }
    }
    s.text(right + 14, y + 32, formatNumber(entry.value, digits) + unit, { size: 25 });
  });
  s.line(x, top + 18, x, top + 10 + entries.length * 80, { roughness: 0.5 });
}

function formatNumber(value, digits) {
  return value.toFixed(digits).replace(".", ",").replace(/\B(?=(\d{3})+(?!\d))/g, " ");
}

function drawBenchmark() {
  const [, ...lines] = readFileSync(new URL("../../libs/features-rs/bench/runs.csv", here), "utf8").trim().split("\n");
  const runs = lines.map((line) => line.split(","));
  const size = Math.max(...runs.map((run) => Number(run[0])));
  const versions = [["C++", "#f47230"], ["Rust", "#257de0"], ["Python", "#00b894"]];
  const stats = versions.map(([name, color]) => {
    const selected = runs.filter((run) => Number(run[0]) === size && run[1] === name);
    const times = selected.map((run) => Number(run[3]));
    const mean = times.reduce((a, b) => a + b, 0) / times.length;
    const variance = times.reduce((a, b) => a + (b - mean) ** 2, 0) / (times.length - 1);
    const margin = 2.045 * Math.sqrt(variance / times.length);
    return { name, color, mean, margin, memory: Math.max(...selected.map((run) => Number(run[4]))) };
  });

  const s = new Sketch(1200, 470);
  s.text(40, 52, `Calcul des variables sur ${size.toLocaleString("fr-FR").replace(/\s/g, " ")} événements`, { size: 36 });
  drawBars(s, { x: 130, title: "Temps moyen (s)", digits: 2 }, stats.map((v) => (
    { ...v, value: v.mean, low: v.mean - v.margin, high: v.mean + v.margin })));
  drawBars(s, { x: 720, title: "Mémoire maximale (Mio)", digits: 0 }, stats.map((v) => ({ ...v, value: v.memory })));
  s.text(40, 415, "30 lancements par version. Les traits noirs donnent l'intervalle de confiance à 95 % du temps moyen.", { size: 21, color: MUTED });
  s.text(40, 443, "Le délai disponible est de 60 s : les trois versions conviennent.", { size: 21, color: MUTED });
  s.save("benchmark.svg", "Comparaison de C++, Rust et Python");
}

const SOLUTIONS = [
  ["runc", "Docker + runc", "#f47230"],
  ["crun", "Docker + crun", "#257de0"],
  ["kiri", "Kiri", "#00b894"],
];

function readContainerRuns() {
  const [, ...lines] = readFileSync(new URL("../../services/bench/runs.csv", here), "utf8").trim().split("\n");
  return lines.map((line) => line.split(","));
}

function quantile(values, share) {
  const sorted = [...values].sort((a, b) => a - b);
  const position = (sorted.length - 1) * share;
  const below = Math.floor(position);
  return sorted[below] + (sorted[Math.ceil(position)] - sorted[below]) * (position - below);
}

function summarize(runs, measure) {
  return SOLUTIONS.map(([key, name, color]) => {
    const values = runs.filter((run) => run[0] === measure && run[1] === key).map((run) => Number(run[3]));
    return { name, color, value: quantile(values, 0.5), low: quantile(values, 0.25), high: quantile(values, 0.75) };
  });
}

function drawEngines() {
  const runs = readContainerRuns();
  const s = new Sketch(1200, 470);
  s.text(40, 52, "Kiri démarre plus vite et utilise moins de mémoire", { size: 36 });
  drawBars(s, { x: 190, width: 280, title: "Lancer un conteneur (ms)", digits: 0 }, summarize(runs, "container_run"));
  drawBars(s, { x: 780, width: 280, title: "Mémoire du moteur (Mio)", digits: 0 }, summarize(runs, "engine_memory_5"));
  s.text(40, 415, "Médianes. Trait noir : la moitié centrale des 30 mesures de temps.", { size: 21, color: MUTED });
  s.text(40, 443, "Mémoire du moteur mesurée avec 5 conteneurs allumés, sans compter les applications.", { size: 21, color: MUTED });
  s.save("moteurs.svg", "Temps de lancement et mémoire de Docker avec runc, Docker avec crun et Kiri");
}

function drawApplication() {
  const runs = readContainerRuns();
  const s = new Sketch(1200, 470);
  s.text(40, 52, "Pour notre application, pas de différence démontrée", { size: 36 });
  drawBars(s, { x: 190, width: 260, title: "Démarrer Streamlit (ms)", digits: 0 }, summarize(runs, "app_start"));
  drawBars(s, { x: 780, width: 280, title: "Mémoire de Streamlit (Mio)", digits: 0 }, summarize(runs, "app_memory"));
  s.text(40, 415, "Médianes de 10 mesures. Trait noir : la moitié centrale des mesures.", { size: 21, color: MUTED });
  s.text(40, 443, "Les temps se recouvrent largement : l'essentiel est le démarrage de Python et de Streamlit.", { size: 21, color: MUTED });
  s.save("application.svg", "Démarrage et mémoire de Streamlit selon le moteur");
}

function drawImages() {
  const s = new Sketch(1200, 390);
  const entries = (simple, light) => [
    { name: "simple", color: "#868e96", value: simple },
    { name: "optimisée", color: "#7048e8", value: light },
  ];
  s.text(40, 52, "Image de Streamlit : avant et après", { size: 36 });
  drawBars(s, { x: 170, width: 300, title: "Taille de l'image (Mo)", digits: 0 }, entries(1430, 724));
  drawBars(s, { x: 760, width: 300, title: "Mémoire après visite des 5 pages (Mio)", digits: 0 }, entries(175, 132));
  s.text(40, 335, "Une seule mesure de mémoire par version : c'est un ordre de grandeur.", { size: 21, color: MUTED });
  s.text(40, 363, "La mémoire baisse car l'assistant n'utilise plus scikit-learn.", { size: 21, color: MUTED });
  s.save("images.svg", "Taille et mémoire de l'image Streamlit, avant et après optimisation");
}

function drawFailure() {
  const s = new Sketch(1200, 560);
  s.text(40, 52, "Si le moteur Docker tombe en panne, que devient l'application ?", { size: 36 });
  const start = 330;
  const restart = 690;
  const end = 1150;
  s.text(490, 105, "panne du moteur", { size: 22, align: "center" });
  s.text(restart, 105, "le moteur redémarre", { size: 22, align: "center" });
  for (const x of [490, restart]) s.line(x, 118, x, 465, { roughness: 0.6, strokeLineDash: [8, 8] });
  const rows = [
    ["restart: unless-stopped", "l'application reste arrêtée", [[start, restart, true], [restart, end, false]]],
    ["restart: always", "elle redémarre, en 4 s environ", [[start, restart, true], [restart, 860, false], [860, end, true]]],
    ["live-restore", "elle continue de répondre", [[start, end, true]]],
  ];
  rows.forEach(([name, result, segments], index) => {
    const y = 140 + index * 112;
    s.text(40, y + 26, name, { size: 25 });
    s.text(40, y + 54, result, { size: 20, color: MUTED });
    for (const [from, to, up] of segments) {
      s.add(s.generator.rectangle(from, y, to - from, 58, s.options({ fill: up ? GREEN : RED, fillStyle: "solid" })));
      s.text((from + to) / 2, y + 37, up ? "répond" : "arrêtée", { size: 22, align: "center" });
    }
  });
  s.text(40, 505, "Observé avec Docker 29.10.2 et un arrêt brutal du moteur. Les durées ne sont pas à l'échelle.", { size: 21, color: MUTED });
  s.text(40, 533, "Si l'ordinateur tombe en panne, tout s'arrête dans les trois cas.", { size: 21, color: MUTED });
  s.save("panne.svg", "Effet d'une panne du moteur Docker sur l'application selon le réglage");
}

drawPipeline();
drawServer();
drawWindow();
drawBenchmark();
drawEngines();
drawApplication();
drawImages();
drawFailure();
