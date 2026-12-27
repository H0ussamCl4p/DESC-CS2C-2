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
    for (const p of this.generator.toPaths(drawable)) {
      this.parts.push(
        `<path d="${p.d}" stroke="${p.stroke}" stroke-width="${p.strokeWidth}" fill="${p.fill || "none"}"/>`,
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

  box(x, y, width, height, fill, title, lines = []) {
    this.add(this.generator.rectangle(x, y, width, height, this.options({ fill, fillStyle: "solid" })));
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

  arrow(x1, y1, x2, y2) {
    this.line(x1, y1, x2, y2);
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
  const s = new Sketch(1200, 700);
  s.text(40, 52, "Du journal à l'alerte", { size: 38 });

  s.box(50, 110, 270, 130, WHITE, "Cluster kind", ["comptes de service", "scénarios L1-L5, A1-A4"]);
  s.box(480, 110, 290, 130, YELLOW, "Wazuh", ["archives et alertes", "règles R1 à R4, règle ML"]);
  s.arrow(328, 175, 470, 175);
  s.text(399, 160, "journaux d'audit", { size: 20, align: "center" });

  s.box(50, 390, 230, 120, GREEN, "Extraction", ["Python"]);
  s.box(360, 390, 230, 120, BLUE, "Variables", ["Rust"]);
  s.box(670, 390, 230, 120, GREEN, "Modèle", ["score et deux seuils", "Python"]);
  s.box(980, 390, 180, 120, GREEN, "Streamlit", ["comparaison"]);

  s.arrow(500, 248, 190, 380);
  s.text(320, 300, "événements", { size: 20, align: "right" });
  s.arrow(288, 450, 350, 450);
  s.arrow(598, 450, 660, 450);
  s.arrow(908, 450, 970, 450);
  s.arrow(785, 380, 690, 250);
  s.text(728, 330, "prédictions", { size: 20, align: "right" });
  s.arrow(780, 200, 1060, 380);
  s.text(945, 275, "alertes", { size: 20 });

  s.box(360, 595, 230, 70, WHITE, "Droits RBAC");
  s.arrow(475, 587, 475, 520);
  s.text(620, 625, "Le même programme Rust sert", { size: 21, color: MUTED });
  s.text(620, 651, "à l'entraînement et à la détection.", { size: 21, color: MUTED });
  s.save("pipeline.svg", "Du journal à l'alerte");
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
  const panels = [
    { x: 130, title: "Temps moyen (s)", value: (v) => v.mean, digits: 2, margin: (v) => v.margin },
    { x: 720, title: "Mémoire maximale (Mio)", value: (v) => v.memory, digits: 0, margin: () => 0 },
  ];
  const width = 330;
  for (const panel of panels) {
    const longest = Math.max(...stats.map(panel.value));
    s.text(panel.x, 115, panel.title, { size: 26 });
    stats.forEach((entry, index) => {
      const y = 145 + index * 80;
      const scale = (value) => (value / longest) * width;
      const end = scale(panel.value(entry));
      s.add(s.generator.rectangle(panel.x, y, end, 46, s.options({
        fill: entry.color, fillStyle: "hachure", hachureGap: 6, fillWeight: 2, roughness: 0.7,
      })));
      s.text(panel.x - 14, y + 32, entry.name, { size: 25, align: "right" });
      const margin = scale(panel.margin(entry));
      if (margin > 0) {
        s.line(panel.x + end - margin, y + 23, panel.x + end + margin, y + 23, { roughness: 0, strokeWidth: 2.5 });
        for (const x of [panel.x + end - margin, panel.x + end + margin]) {
          s.line(x, y + 14, x, y + 32, { roughness: 0, strokeWidth: 2.5 });
        }
      }
      const label = panel.value(entry).toFixed(panel.digits).replace(".", ",");
      s.text(panel.x + end + margin + 14, y + 32, label, { size: 25 });
    });
    s.line(panel.x, 133, panel.x, 365, { roughness: 0.5 });
  }
  s.text(40, 415, "30 lancements par version. Les traits noirs donnent l'intervalle de confiance à 95 % du temps moyen.", { size: 21, color: MUTED });
  s.text(40, 443, "Le délai disponible est de 60 s : les trois versions conviennent.", { size: 21, color: MUTED });
  s.save("benchmark.svg", "Comparaison de C++, Rust et Python");
}

drawPipeline();
drawWindow();
drawBenchmark();
