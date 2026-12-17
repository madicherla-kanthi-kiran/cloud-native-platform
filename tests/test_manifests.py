import pathlib

import yaml

ROOT = pathlib.Path(__file__).resolve().parents[1]


def load(rel):
    return yaml.safe_load((ROOT / rel).read_text())


def test_compose_has_api_postgres_redis():
    services = load("docker-compose.yml")["services"]
    assert {"api", "postgres", "redis"} <= set(services)
    assert services["api"]["depends_on"]["postgres"]["condition"] == "service_healthy"


def test_deployment_probes_and_resources():
    spec = load("k8s/deployment.yaml")["spec"]["template"]["spec"]
    container = spec["containers"][0]
    assert container["livenessProbe"]["httpGet"]["path"] == "/health"
    assert container["readinessProbe"]["httpGet"]["path"] == "/ready"
    assert container["resources"]["limits"]["memory"] == "512Mi"
    assert spec["securityContext"]["runAsNonRoot"] is True


def test_hpa_bounds():
    hpa = load("k8s/hpa.yaml")["spec"]
    assert hpa["minReplicas"] >= 2
    assert hpa["maxReplicas"] > hpa["minReplicas"]


def test_ingress_routes_to_service():
    ingress = load("k8s/ingress.yaml")
    backend = ingress["spec"]["rules"][0]["http"]["paths"][0]["backend"]
    assert backend["service"]["name"] == load("k8s/service.yaml")["metadata"]["name"]


def test_helm_values():
    values = load("helm/cloud-native-platform/values.yaml")
    assert values["autoscaling"]["enabled"] is True
    assert values["image"]["tag"]


def test_migrations_exist_and_are_ordered():
    files = sorted(p.name for p in (ROOT / "db/migrations").glob("*.sql"))
    assert files == ["001_init.sql", "002_indexes.sql"]
    assert "CREATE TABLE" in (ROOT / "db/migrations/001_init.sql").read_text()
