export const VIEWS = {
  all: { label: "Vue complète", target: [0, 0, -1.2], size: [33, 34] },
  aws: { label: "AWS", target: [-0.5, 0, -5], size: [34, 27] },
  kube: { label: "Kubernetes", target: [-6.8, 0.6, -1.9], size: [11, 9] },
  wazuh: { label: "Wazuh", target: [4.7, 0.6, -1.9], size: [15, 10] },
  access: { label: "Accès", target: [0.6, 0.6, 5.2], size: [12, 7] },
  team: { label: "Équipe et ML", target: [0, 0.6, 11], size: [25, 9] },
};

export const ZONES = [
  { id: "region", label: "Région AWS", at: [-13.2, 2.1, -16.2], view: "aws" },
  { id: "zone", label: "Zone", at: [-9.5, 1.7, -12.7], view: "aws", wide: true },
  { id: "datacenter", label: "Centre de données", at: [2.4, 1.5, -9.4], view: "aws", wide: true },
  { id: "server", label: "Notre machine", at: [-10.6, 4.7, 4.2], view: "aws", wide: true },
  { id: "kube", label: "Kubernetes", at: [-6.8, 1.9, -5.6], view: "kube" },
  { id: "wazuh", label: "Wazuh", at: [5.6, 2.1, -5.6], view: "wazuh" },
  { id: "access", label: "Accès", at: [0, 3.3, 6.9], view: "access" },
  { id: "team", label: "Équipe et ML", at: [1.5, 2.6, 11], view: "team" },
];

export const NODES = [
  {
    id: "region", view: "aws", at: [-13.2, -0.9, -16.2], label: "Région Irlande",
    plain: "Amazon regroupe ses centres de données par région du monde. La nôtre est en Irlande.",
    tech: "eu-west-1. Une région contient plusieurs zones séparées, reliées par un réseau rapide.",
  },
  {
    id: "zones", view: "aws", at: [1.5, -0.9, -16.2], label: "Deux autres zones",
    plain: "Si une zone tombe en panne, les autres continuent. Nous n'utilisons pas ce secours : une panne de notre zone arrêterait le projet.",
    tech: "eu-west-1a et eu-west-1b, disponibles mais non utilisées.",
  },
  {
    id: "zone", view: "aws", at: [-9.5, -0.6, -12.7], label: "Notre zone",
    plain: "Une zone est un ou plusieurs centres de données, avec leur propre électricité et leur propre réseau.",
    tech: "eu-west-1c, identifiant euw1-az1.",
  },
  {
    id: "datacenter", view: "aws", at: [-3.5, -0.3, -9.4], label: "Centre de données",
    plain: "Le bâtiment qui abrite des rangées de serveurs. AWS ne dit pas lequel contient le nôtre : ce dessin est une illustration.",
    tech: "AWS gère le bâtiment, l'électricité et le matériel. Nous gérons la machine et ce qu'elle contient.",
  },
  {
    id: "rack", view: "aws", at: [-10.6, 0, 4.2], label: "Notre machine",
    plain: "Une machine virtuelle, louée à l'heure, fait tourner tout ce qui est sur ce plateau.",
    tech: "EC2 m7i-flex.large : 2 processeurs virtuels, 8 Gio de mémoire, Ubuntu et Docker.",
  },
  {
    id: "laptops", view: "team", at: [-9, 0, 11], label: "Équipe",
    plain: "Cinq étudiants travaillent sur le même serveur, sans rien installer de lourd.",
    tech: "Accès par un lien HTTPS, avec un compte limité.",
  },
  {
    id: "firewall", view: "access", at: [0, 0, 6.9], label: "Pare-feu",
    plain: "Un mur laisse passer seulement les adresses autorisées.",
    tech: "Groupe de sécurité AWS. Le port 80 reste ouvert, pour le certificat seulement.",
  },
  {
    id: "caddy", view: "access", at: [0, 0, 4.2], label: "Porte HTTPS",
    plain: "La seule entrée de l'équipe. Elle chiffre les échanges, puis les dirige vers le bon service.",
    tech: "Conteneur Caddy, certificat reconnu par les navigateurs.",
  },
  {
    id: "pods", view: "kube", at: [-6.8, 0, -4.4], label: "Applications",
    plain: "Chaque application a son identité, le compte de service. C'est elle qu'un pirate cherche à voler.",
    tech: "Nos scénarios utilisent ces comptes, avec leurs vrais jetons.",
  },
  {
    id: "api", view: "kube", at: [-6.8, 0, -0.9], label: "API Kubernetes", stat: "cluster",
    plain: "Le guichet du cluster : toute demande passe par lui. Il accepte ou refuse.",
    tech: "kube-apiserver, dans un cluster kind à un seul nœud.",
  },
  {
    id: "secrets", view: "kube", at: [-9.8, 0, -0.9], label: "Secrets",
    plain: "Le coffre des mots de passe. Les nôtres sont tous faux.",
    tech: "Les Secrets sont enregistrés dans etcd, la base de Kubernetes.",
  },
  {
    id: "audit", view: "kube", at: [-3.8, 0, -0.9], label: "Journal d'audit",
    plain: "Chaque demande y laisse une ligne : qui, quoi, quand, acceptée ou refusée. Jamais le contenu des Secrets.",
    tech: "audit.log, niveau Metadata.",
  },
  {
    id: "collector", view: "wazuh", at: [0, 0, -0.9], label: "Collecte", stat: "delay",
    plain: "Wazuh lit le journal ligne par ligne, au fur et à mesure.",
    tech: "wazuh-logcollector lit audit.log et predictions.jsonl.",
  },
  {
    id: "analysis", view: "wazuh", at: [2.8, 0, -0.9], label: "Analyse", stat: "alerts",
    plain: "Chaque ligne est comparée aux règles. Si l'une correspond, une alerte est créée.",
    tech: "wazuh-analysisd, sur un seul fil pour compter sans erreur.",
  },
  {
    id: "rules", view: "wazuh", at: [2.8, 0, -4.4], label: "Règles",
    plain: "Quatre règles : lister les Secrets, lire ceux d'un autre espace, trop de refus, trop de lectures.",
    tech: "R1 à R4, dans detection/rules.",
  },
  {
    id: "files", view: "wazuh", at: [5.6, 0, -0.9], label: "Archives et alertes", stat: "recent",
    plain: "Toutes les demandes sont archivées. Celles qui déclenchent une règle vont aussi dans les alertes.",
    tech: "archives.json et alerts.json.",
  },
  {
    id: "filebeat", view: "wazuh", at: [5.6, 0, -4.4], label: "Transport",
    plain: "Un convoyeur envoie ces fichiers vers la base de recherche.",
    tech: "Filebeat, dans le conteneur du serveur Wazuh.",
  },
  {
    id: "indexer", view: "wazuh", at: [9.3, 0, -4.4], label: "Base de recherche", stat: "total",
    plain: "Elle range les événements pour les retrouver en une seconde.",
    tech: "Wazuh indexer, une version d'OpenSearch.",
  },
  {
    id: "disk", view: "aws", at: [9.3, -0.6, -12.7], label: "Disque",
    plain: "Les données sont écrites sur un disque chiffré, séparé de la machine. Il est dans la même zone qu'elle.",
    tech: "Volume EBS gp3 de 30 Gio, relié à la machine par le réseau.",
  },
  {
    id: "dashboard", view: "wazuh", at: [9.3, 0, -0.2], label: "Écran Wazuh", stat: "dashboard",
    plain: "L'écran où l'on cherche les alertes et les demandes d'origine.",
    tech: "Wazuh dashboard.",
  },
  {
    id: "extraction", view: "team", at: [-4.6, 0, 11], label: "Extraction",
    plain: "Un script récupère dans Wazuh les événements d'une période.",
    tech: "Python, jobs/ml-pipeline/extract.py.",
  },
  {
    id: "features", view: "team", at: [-0.6, 0, 11], label: "Calcul Rust",
    plain: "Il résume une minute d'activité d'un compte en une ligne de chiffres.",
    tech: "Le même programme Rust sert à l'entraînement et à la détection.",
  },
  {
    id: "model", view: "team", at: [3.6, 0, 11], label: "Modèle ML", stat: "model",
    plain: "Il donne une note de risque à chaque minute, puis une décision.",
    tech: "Régression logistique ou Random Forest, avec deux limites calibrées.",
  },
  {
    id: "sender", view: "access", at: [4.4, 0, 4.2], label: "Prédictions", stat: "predictions",
    plain: "Les décisions du modèle retournent dans Wazuh, comme un journal de plus.",
    tech: "predictions.jsonl, un objet JSON par ligne.",
  },
  {
    id: "streamlit", view: "team", at: [8.4, 0, 11], label: "DESC",
    plain: "Cette application. Elle compare Wazuh seul et Wazuh aidé par le modèle.",
    tech: "Streamlit, sur l'ordinateur de l'équipe.",
  },
];

export const PATHS = {
  remote: [[-9, 11], [-9, 8.9], [0, 8.9], [0, 4.2], [0, 3], [-6.8, 3], [-6.8, -0.9]],
  local: [[-6.8, -4.4], [-6.8, -0.9]],
  secret: [[-6.8, -0.9], [-9.8, -0.9]],
  journal: [[-6.8, -0.9], [-3.8, -0.9], [0, -0.9]],
  wazuh: [[0, -0.9], [2.8, -0.9], [5.6, -0.9], [5.6, -4.4], [9.3, -4.4], [9.3, -0.2]],
  view: [[9.3, -0.2], [9.3, 3], [0, 3]],
  disk: [[9.3, -4.4], [9.3, -12.7]],
  rules: [[2.8, -4.4], [2.8, -0.9]],
  data: [[0, 8.9], [-4.6, 8.9], [-4.6, 11], [-0.6, 11], [3.6, 11]],
  prediction: [[3.6, 11], [3.6, 8.9], [0.5, 8.9], [0.5, 5.6], [4.4, 5.6], [4.4, 4.2], [4.4, 2.2], [0, 2.2], [0, -0.9]],
  results: [[3.6, 11], [8.4, 11]],
};
