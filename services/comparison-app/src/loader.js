let library;

function load() {
  library ??= fetch(new URL("app/static/architecture.js", document.baseURI))
    .then((answer) => (answer.ok ? answer.text() : Promise.reject(new Error(answer.status))))
    .then((code) => import(URL.createObjectURL(new Blob([code], { type: "text/javascript" }))));
  return library;
}

const scenes = new WeakMap();

export default function ({ data, parentElement }) {
  const root = parentElement.querySelector(".scene");
  const scene = scenes.get(root) ?? { data };
  scene.data = data;
  if (scene.view) scene.view.update(data);
  else if (!scene.waiting) {
    scene.waiting = load()
      .then(({ mount }) => {
        if (!scene.closed) scene.view = mount(root, scene.data);
      })
      .catch(() => {
        root.innerHTML = '<p class="failed">Votre navigateur ne peut pas afficher la 3D. Les demandes restent visibles dans la liste ci-dessous.</p>';
      });
  }
  scenes.set(root, scene);
  return () => {
    scene.closed = true;
    scene.view?.dispose();
    scenes.delete(root);
  };
}
