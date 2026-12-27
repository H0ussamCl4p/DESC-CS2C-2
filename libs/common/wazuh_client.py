"""Connexion à l'index Wazuh (partagée par ml-pipeline et detector)."""
import os
from pathlib import Path

import requests
import urllib3

ROOT = Path(__file__).resolve().parents[2]


def load_env(path=ROOT / ".env"):
    """Lit le fichier .env (CLE=valeur) sans écraser les variables déjà définies."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip("\"'"))


class WazuhIndexer:
    def __init__(self, session=None):
        load_env()
        self.url = os.environ.get("WAZUH_INDEXER_URL", "https://localhost:9200").rstrip("/")
        self.session = session or requests.Session()
        self.session.auth = (
            os.environ.get("WAZUH_INDEXER_USER", ""),
            os.environ.get("WAZUH_INDEXER_PASSWORD", ""),
        )
        # Laboratoire local : le certificat de Wazuh est auto-signé.
        if os.environ.get("WAZUH_INDEXER_VERIFY", "true").lower() == "false":
            self.session.verify = False
            urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

    def _post(self, path, body):
        response = self.session.post(f"{self.url}/{path}", json=body, timeout=60)
        response.raise_for_status()
        return response.json()

    def search(self, index, query, page_size=1000):
        """Renvoie TOUS les documents trouvés, page par page (API scroll)."""
        page = self._post(f"{index}/_search?scroll=2m", {"size": page_size, "query": query})
        while True:
            failed = page.get("_shards", {}).get("failed", 0)
            if failed or page.get("timed_out"):
                raise RuntimeError("Réponse incomplète de Wazuh : relancez l'extraction.")
            hits = page["hits"]["hits"]
            if not hits:
                return
            for hit in hits:
                yield hit["_source"]
            page = self._post("_search/scroll", {"scroll": "2m", "scroll_id": page["_scroll_id"]})
