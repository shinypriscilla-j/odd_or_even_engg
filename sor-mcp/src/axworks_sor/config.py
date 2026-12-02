"""Load the SoR MCP server configuration (repository parameters).

Config path: AXWORKS_SOR_CONFIG env, else ./config.yaml (cwd). If absent, sensible defaults
(local backend, ./sor-data). yaml is only required when a config file is actually present.
"""
import os


class Config:
    def __init__(self, d: dict, base_dir: str):
        d = d or {}
        self.backend = d.get("backend", "local")
        data_dir = d.get("data_dir", "sor-data")
        base = data_dir if os.path.isabs(data_dir) else os.path.join(base_dir, data_dir)
        self.data_file = os.path.join(base, "sor.json")
        self.artifacts_dir = os.path.join(base, "artifacts")
        self.github = d.get("github", {}) or {}
        self.repositories = d.get("repositories", {}) or {}
        # optional override dir for tracker templates (else the package's bundled defaults)
        td = d.get("trackers_dir")
        self.trackers_dir = td if (not td or os.path.isabs(td)) else os.path.join(base_dir, td)

    def repo(self, name: str) -> str:
        return self.repositories.get(name, "")

    # --- github backend parameters (token from env, never config) ---
    @property
    def github_token(self) -> str:
        return os.environ.get("GITHUB_TOKEN", "") or self.github.get("token", "")

    @property
    def github_owner(self) -> str:
        return self.github.get("owner", "")

    @property
    def github_project_id(self) -> str:
        return self.github.get("project_id", "")

    @property
    def tracker_repo(self) -> str:
        return self.repositories.get("tracker", "")

    @property
    def spec_repo(self) -> str:
        return self.repositories.get("spec", "")


def load_config(path: str | None = None) -> "Config":
    path = path or os.environ.get("AXWORKS_SOR_CONFIG") or os.path.join(os.getcwd(), "config.yaml")
    data: dict = {}
    base_dir = os.getcwd()
    if os.path.exists(path):
        try:
            import yaml  # type: ignore
        except ImportError as e:  # pragma: no cover
            raise RuntimeError("pyyaml is required to read a config file (pip install pyyaml)") from e
        with open(path, encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}
        base_dir = os.path.dirname(os.path.abspath(path))
    return Config(data, base_dir)
