"""Parse every YAML manifest so a typo fails CI, not the deploy."""
import pathlib
import sys

import yaml

root = pathlib.Path(__file__).resolve().parents[1]
files = [root / "docker-compose.yml", *sorted((root / "k8s").glob("*.yaml")),
         root / "helm/cloud-native-platform/Chart.yaml",
         root / "helm/cloud-native-platform/values.yaml",
         root / ".github/workflows/ci.yml"]
bad = []
for path in files:
    try:
        list(yaml.safe_load_all(path.read_text()))
    except Exception as exc:  # noqa: BLE001
        bad.append(f"{path.relative_to(root)}: {exc}")
if bad:
    print("\n".join(bad))
    sys.exit(1)
print(f"YAML OK: {len(files)} files")
