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
const ORANGE = "#ffe8cc";
const GREY = "#f1f3f5";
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

  title(content) {
    this.text(40, 54, content, { size: 38 });
  }

  note(content) {
    this.text(40, this.height - 26, content, { size: 21, color: MUTED });
  }

  ellipse(x, y, width, height, fill, lines) {
    this.add(this.generator.ellipse(x, y, width, height, this.options({ fill, fillStyle: "solid" })));
    lines.forEach((content, index) => {
      this.text(x, y + 8 + (index - (lines.length - 1) / 2) * 26, content, { size: 23, align: "center" });
    });
  }

  actor(x, y, fill, name, note) {
    this.add(this.generator.circle(x, y, 44, this.options({ fill, fillStyle: "solid" })));
    this.line(x, y + 22, x, y + 85);
    this.line(x - 32, y + 45, x + 32, y + 45);
    this.line(x, y + 85, x - 28, y + 128);
    this.line(x, y + 85, x + 28, y + 128);
    this.text(x, y + 162, name, { size: 26, align: "center" });
    this.text(x, y + 188, note, { size: 20, color: MUTED, align: "center" });
  }

  diamond(x, y, width, height, lines) {
    this.add(this.generator.polygon(
      [[x, y - height / 2], [x + width / 2, y], [x, y + height / 2], [x - width / 2, y]],
      this.options({ fill: YELLOW, fillStyle: "solid" }),
    ));
    lines.forEach((content, index) => {
      this.text(x, y + 8 + (index - (lines.length - 1) / 2) * 26, content, { size: 23, align: "center" });
    });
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
  const s = new Sketch(1360, 860);
  s.title("Architecture complète");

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
  s.box(590, 310, 200, 75, WHITE, "Règle ML", ["100201"]);
  s.arrow(408, 210, 582, 210);
  s.text(484, 195, "journal d'audit", { size: 20, align: "center" });
  s.arrow(798, 220, 832, 220);
  s.arrow(940, 272, 940, 303);
  s.arrow(1175, 303, 1175, 272);
  s.arrow(690, 272, 690, 303);
  s.arrow(798, 347, 832, 347);

  s.box(40, 640, 1280, 185, WHITE, "");
  s.text(65, 722, "Ordinateurs", { size: 27 });
  s.text(65, 754, "de l'équipe", { size: 27 });
  s.box(330, 670, 200, 125, GREEN, "Extraction", ["Python"]);
  s.box(590, 670, 200, 125, BLUE, "Variables", ["par minute", "Rust"]);
  s.box(850, 670, 200, 125, GREEN, "Modèle", ["Random Forest", "et deux seuils"]);
  s.box(1110, 670, 180, 125, GREEN, "Streamlit", ["comparaison", "et vue 3D"]);
  s.arrow(538, 732, 582, 732);
  s.arrow(798, 732, 842, 732);
  s.arrow(1058, 732, 1102, 732);

  s.arrow(370, 278, 370, 662);
  s.line(870, 393, 870, 460);
  s.line(870, 460, 490, 460);
  s.arrow(490, 460, 490, 662);
  s.arrow(950, 662, 950, 418);
  s.arrow(1200, 393, 1200, 662);

  s.box(40, 490, 1280, 60, RED, "Pare-feu et passerelle HTTPS : adresse autorisée et mot de passe");
  s.text(360, 610, "droits", { size: 20, align: "right" });
  s.text(504, 610, "événements et alertes", { size: 20 });
  s.text(964, 610, "prédictions", { size: 20 });
  s.text(1214, 610, "événements", { size: 20 });

  s.save("pipeline.svg", "Architecture complète");
}

function drawServer() {
  const s = new Sketch(1200, 565);
  s.title("Serveur partagé");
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
  s.save("serveur.svg", "Serveur partagé et accès de l'équipe");
}

function drawWindow() {
  const s = new Sketch(1200, 700);
  s.title("Calcul des variables d'une fenêtre");
  s.text(40, 88, "shop:cart-sa, de 01:15:00 à 01:16:00. Exemple fictif, vérifié à la main.", { size: 21, color: MUTED });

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
  s.note("En rouge : requête refusée.");
  s.save("fenetre.svg", "Calcul des variables d'une fenêtre");
}

function drawBars(s, { x, top = 115, width = 330, title, digits, unit = "" }, entries) {
  const longest = Math.max(...entries.map((entry) => entry.value));
  const scale = (value) => (value / longest) * width;
  s.text(x, top, title, { size: 26 });
  entries.forEach((entry, index) => {
    const y = top + 30 + index * 80;
    const end = scale(entry.value);
    s.add(s.generator.rectangle(x, y, end, 46, s.options({
      fill: entry.color, fillStyle: "solid",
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
  const versions = [["C++", ORANGE], ["Rust", BLUE], ["Python", GREEN]];
  const stats = versions.map(([name, color]) => {
    const selected = runs.filter((run) => Number(run[0]) === size && run[1] === name);
    const times = selected.map((run) => Number(run[3]));
    const mean = times.reduce((a, b) => a + b, 0) / times.length;
    const variance = times.reduce((a, b) => a + (b - mean) ** 2, 0) / (times.length - 1);
    const margin = 2.045 * Math.sqrt(variance / times.length);
    return { name, color, mean, margin, memory: Math.max(...selected.map((run) => Number(run[4]))) };
  });

  const s = new Sketch(1200, 440);
  s.title("C++, Rust et Python");
  drawBars(s, { x: 130, title: "Temps moyen (s)", digits: 2 }, stats.map((v) => (
    { ...v, value: v.mean, low: v.mean - v.margin, high: v.mean + v.margin })));
  drawBars(s, { x: 720, title: "Mémoire maximale (Mio)", digits: 0 }, stats.map((v) => ({ ...v, value: v.memory })));
  s.note(`${formatNumber(size, 0)} événements, 30 lancements par version. Trait noir : intervalle de confiance à 95 %.`);
  s.save("benchmark.svg", "Temps et mémoire de C++, Rust et Python");
}

const SOLUTIONS = [
  ["runc", "Docker + runc", ORANGE],
  ["crun", "Docker + crun", BLUE],
  ["kiri", "Kiri", GREEN],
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
  const s = new Sketch(1200, 440);
  s.title("Moteurs de conteneurs");
  drawBars(s, { x: 190, width: 280, title: "Lancer un conteneur (ms)", digits: 0 }, summarize(runs, "container_run"));
  drawBars(s, { x: 780, width: 280, title: "Mémoire du moteur (Mio)", digits: 0 }, summarize(runs, "engine_memory_5"));
  s.note("Médianes. Trait noir : moitié centrale des mesures. Mémoire du moteur avec 5 conteneurs.");
  s.save("moteurs.svg", "Temps de lancement et mémoire de Docker avec runc, Docker avec crun et Kiri");
}

function drawApplication() {
  const runs = readContainerRuns();
  const s = new Sketch(1200, 440);
  s.title("Streamlit selon le moteur");
  drawBars(s, { x: 190, width: 260, title: "Démarrer Streamlit (ms)", digits: 0 }, summarize(runs, "app_start"));
  drawBars(s, { x: 780, width: 280, title: "Mémoire de Streamlit (Mio)", digits: 0 }, summarize(runs, "app_memory"));
  s.note("Médianes de 10 mesures. Trait noir : moitié centrale des mesures.");
  s.save("application.svg", "Démarrage et mémoire de Streamlit selon le moteur");
}

function drawImages() {
  const s = new Sketch(1200, 360);
  const entries = (simple, light) => [
    { name: "simple", color: GREY, value: simple },
    { name: "optimisée", color: BLUE, value: light },
  ];
  s.title("Image Streamlit, avant et après");
  drawBars(s, { x: 170, width: 300, title: "Taille de l'image (Mo)", digits: 0 }, entries(1430, 724));
  drawBars(s, { x: 760, width: 300, title: "Mémoire (Mio)", digits: 0 }, entries(175, 132));
  s.note("Mémoire mesurée une fois par version, après la visite des 5 pages.");
  s.save("images.svg", "Taille et mémoire de l'image Streamlit, avant et après optimisation");
}

function drawFailure() {
  const s = new Sketch(1200, 530);
  s.title("Panne du moteur Docker");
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
  s.note("Docker 29.10.2, arrêt brutal du moteur. Durées non à l'échelle.");
  s.save("panne.svg", "Effet d'une panne du moteur Docker sur l'application selon le réglage");
}

function drawMisuse() {
  const s = new Sketch(1360, 760);
  s.title("Usages et attaques");
  s.add(s.generator.rectangle(220, 90, 920, 590, s.options()));
  s.text(245, 126, "Cluster Kubernetes surveillé par Wazuh", { size: 25 });

  s.actor(110, 290, GREEN, "Application", "compte de service");
  s.actor(1250, 290, RED, "Attaquant", "jeton volé");

  ["Lire ses Secrets", "Déployer", "Sauvegarder", "Changer les Secrets"].forEach((name, index) => {
    const y = 200 + index * 125;
    s.line(152, 335, 262, y);
    s.ellipse(375, y, 220, 82, GREEN, [name]);
  });
  [
    ["Lister puis lire", "tous les Secrets"],
    ["Lire les Secrets", "d'autres espaces"],
    ["Tester ses droits,", "puis lire un Secret"],
    ["Lire lentement,", "un Secret par minute"],
  ].forEach((lines, index) => {
    const y = 200 + index * 125;
    s.line(1208, 335, 1108, y);
    s.ellipse(985, y, 240, 92, RED, lines);
  });
  s.ellipse(655, 262, 190, 90, YELLOW, ["Règles Wazuh", "R1 à R4"]);
  s.ellipse(655, 450, 190, 90, BLUE, ["Modèle ML"]);
  const dash = { strokeLineDash: [8, 7] };
  s.arrow(752, 252, 860, 205, dash);
  s.arrow(752, 272, 860, 320, dash);
  s.arrow(752, 450, 860, 450, dash);
  s.text(778, 212, "détecte", { size: 20, color: MUTED, align: "center" });
  s.text(806, 435, "détecte", { size: 20, color: MUTED, align: "center" });
  s.note("Flèche : meilleure détection pendant le test. L'attaque lente est peu vue, 4 fenêtres sur 18 dans les deux cas.");
  s.save("cas-abus.svg", "Cas d'usage et cas d'abus");
}

function drawSequence() {
  const s = new Sketch(1360, 940);
  s.title("Séquence d'une attaque");
  const names = [["Attaquant", RED], ["API Kubernetes", WHITE], ["Wazuh", YELLOW], ["Python et Rust", GREEN], ["Modèle", BLUE]];
  const at = names.map((_, index) => 150 + index * 265);
  names.forEach(([name, fill], index) => {
    s.box(at[index] - 100, 90, 200, 62, fill, name);
    s.line(at[index], 158, at[index], 870, { roughness: 0.5, strokeLineDash: [9, 9], stroke: MUTED });
  });
  const send = (from, to, y, label, back = false) => {
    const way = Math.sign(to - from);
    s.arrow(at[from] + way * 6, y, at[to] - way * 6, y, back ? { strokeLineDash: [8, 7] } : {});
    s.text((at[from] + at[to]) / 2, y - 12, label, { size: 21, align: "center" });
  };
  const event = (index, y, fill, lines) => {
    s.add(s.generator.rectangle(at[index] - 118, y, 236, 28 + lines.length * 26, s.options({ fill, fillStyle: "solid" })));
    lines.forEach((content, line) => s.text(at[index], y + 34 + line * 26, content, { size: 21, align: "center" }));
  };
  send(0, 1, 215, "liste de mes droits ?");
  send(1, 0, 270, "droits du compte", true);
  send(1, 2, 325, "journal, 13:24:53");
  event(2, 350, WHITE, ["aucune règle", "déclenchée"]);
  send(3, 2, 490, "événements ?");
  send(2, 3, 545, "la minute 13:24", true);
  send(3, 4, 600, "12 variables");
  send(4, 3, 655, "score 0,996", true);
  send(3, 2, 710, "décision : alerte");
  event(2, 735, RED, ["règle 100201", "alerte à 18:00:18"]);
  s.note("Fenêtre réelle ops:backup-sa, 28 décembre 2026, heure UTC. Prédictions envoyées par lot après le test.");
  s.save("sequence.svg", "Séquence d'une attaque détectée par le modèle");
}

function drawDecision() {
  const s = new Sketch(1360, 640);
  s.title("Décision finale");
  s.box(470, 95, 720, 70, RED, "Alerte");
  s.box(470, 490, 720, 70, GREEN, "Pas d'alerte");
  for (const y of [130, 525]) {
    s.arrow(1198, y, 1262, y);
    s.add(s.generator.circle(1290, y, 40, s.options()));
    s.add(s.generator.circle(1290, y, 22, s.options({ fill: INK, fillStyle: "solid" })));
  }
  const y = 328;
  s.add(s.generator.circle(65, y, 32, s.options({ fill: INK, fillStyle: "solid" })));
  s.arrow(88, y, 132, y);
  s.box(140, y - 48, 200, 96, BLUE, "Score", ["entre 0 et 1"]);
  s.arrow(348, y, 432, y);
  s.diamond(530, y, 180, 130, ["score", "> 0,46 ?"]);
  s.arrow(530, y - 70, 530, 175);
  s.text(545, 220, "oui", { size: 22 });
  s.arrow(626, y, 692, y);
  s.text(658, y - 14, "non", { size: 22, align: "center" });
  s.diamond(790, y, 180, 130, ["score", "< 0,17 ?"]);
  s.arrow(790, y + 70, 790, 480);
  s.text(805, 440, "oui", { size: 22 });
  s.arrow(886, y, 952, y);
  s.text(918, y - 14, "non", { size: 22, align: "center" });
  s.diamond(1070, y, 220, 150, ["règle Wazuh", "déclenchée ?"]);
  s.arrow(1070, y - 80, 1070, 175);
  s.text(1085, 220, "oui", { size: 22 });
  s.arrow(1070, y + 80, 1070, 480);
  s.text(1085, 450, "non", { size: 22 });
  s.text(1190, y - 4, "cas marqué", { size: 21, color: MUTED });
  s.text(1190, y + 22, "à vérifier", { size: 21, color: MUTED });
  s.note("Seuils fixés avant le test.");
  s.save("decision.svg", "Décision finale selon le score et la règle Wazuh");
}

function drawRequirements() {
  const s = new Sketch(1360, 930);
  s.title("Exigences et preuves");
  s.text(210, 108, "Réalisation", { size: 26, align: "center" });
  s.text(680, 108, "Exigence", { size: 26, align: "center" });
  s.text(1150, 108, "Vérification", { size: 26, align: "center" });
  const rows = [
    ["Collecte", "E1, E2", ["Journal d'audit", "extract.py"], ["3 777 appels sur 3 777", "retrouvés dans Wazuh"]],
    ["Règles et écran", "E3, E4", ["Règles R1 à R4", "tableau de bord Wazuh"], ["11 essais sur 11", "wazuh-logtest"]],
    ["Modèle", "E5, E6, E13, E14, E15", ["Random Forest, deux seuils", "variables RBAC, Rust"], ["784 fenêtres", "Rust = Python"]],
    ["Retour dans Wazuh", "E8, E9", ["send.py", "règle ML 100201"], ["163 prédictions", "54 alertes"]],
    ["Évaluation", "E7, E10, E11", ["Test après le gel", "Streamlit"], ["Deux calculs séparés", "mêmes résultats"]],
    ["Réinstallation", "E12", ["README", "setup.py"], ["Un autre PC", "112 tests réussis"]],
  ];
  const dash = { strokeLineDash: [8, 7] };
  rows.forEach(([name, codes, made, proof], index) => {
    const y = 130 + index * 124;
    s.box(60, y, 300, 96, GREEN, made[0], [made[1]]);
    s.box(530, y, 300, 96, YELLOW, name, [codes]);
    s.box(1000, y, 300, 96, BLUE, proof[0], [proof[1]]);
    s.arrow(368, y + 48, 522, y + 48, dash);
    s.arrow(992, y + 48, 838, y + 48, dash);
    s.text(442, y + 36, "satisfy", { size: 20, color: MUTED, align: "center" });
    s.text(918, y + 36, "verify", { size: 20, color: MUTED, align: "center" });
  });
  s.note("Notation SysML. E16, modèle exécuté en Rust, est un bonus non réalisé.");
  s.save("exigences.svg", "Exigences, réalisation et vérification");
}

function drawAvailability() {
  const s = new Sketch(1360, 930);
  s.title("Haute disponibilité");
  s.text(40, 92, "Architecture proposée, non déployée", { size: 23, color: MUTED });
  s.box(380, 115, 600, 80, RED, "Répartiteur de charge", ["une adresse pour l'équipe et les agents"]);
  const roles = ["nœud maître", "nœud de travail", "nœud de travail"];
  roles.forEach((role, index) => {
    const x = 40 + index * 440;
    s.add(s.generator.rectangle(x, 270, 400, 560, s.options({ strokeLineDash: [10, 8] })));
    s.text(x + 24, 308, `Zone ${index + 1}`, { size: 27 });
    s.box(x + 30, 330, 340, 90, WHITE, "Kubernetes", ["nœud de contrôle et agent Wazuh"]);
    s.box(x + 30, 455, 340, 90, YELLOW, "Serveur Wazuh", [role]);
    s.box(x + 30, 580, 340, 90, YELLOW, "Indexeur Wazuh", ["données copiées"]);
    if (index < 2) s.box(x + 30, 705, 340, 90, BLUE, "Streamlit", [`copie ${index + 1}`]);
    else s.box(x + 30, 705, 340, 90, GREEN, "Variables et score", ["tâche relancée si échec"]);
    s.arrow(680 + (index - 1) * 200, 203, x + 200, 262);
    if (index < 2) for (const y of [375, 500, 625]) s.line(x + 374, y, x + 466, y);
  });
  s.note("Pour grandir : ajouter des nœuds de travail, des indexeurs, des tâches et des copies de Streamlit.");
  s.save("disponibilite.svg", "Architecture proposée à haute disponibilité, sur trois zones");
}

drawPipeline();
drawServer();
drawWindow();
drawBenchmark();
drawEngines();
drawApplication();
drawImages();
drawFailure();
drawMisuse();
drawSequence();
drawDecision();
drawRequirements();
drawAvailability();
