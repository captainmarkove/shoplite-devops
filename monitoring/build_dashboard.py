"""Generates grafana-dashboard-configmap.yaml (ShopLite application dashboard)."""
import json

DS = {"type": "prometheus", "uid": "prometheus"}
NS = 'namespace="shoplite"'
panels = []


def ts(title, exprs, x, y, w=12, h=8, unit="short", legend="{{pod}}"):
    targets = []
    for i, e in enumerate(exprs):
        expr, leg = e if isinstance(e, tuple) else (e, legend)
        targets.append({"datasource": DS, "expr": expr, "legendFormat": leg, "refId": chr(65 + i)})
    panels.append({
        "type": "timeseries", "title": title, "datasource": DS,
        "gridPos": {"x": x, "y": y, "w": w, "h": h}, "targets": targets,
        "fieldConfig": {"defaults": {"unit": unit, "custom": {"lineWidth": 2, "fillOpacity": 10}},
                        "overrides": []},
        "options": {"legend": {"displayMode": "list", "placement": "bottom"},
                    "tooltip": {"mode": "multi"}},
    })


def stat(title, expr, x, y, w=4, h=4, unit="short"):
    panels.append({
        "type": "stat", "title": title, "datasource": DS,
        "gridPos": {"x": x, "y": y, "w": w, "h": h},
        "targets": [{"datasource": DS, "expr": expr, "refId": "A"}],
        "fieldConfig": {"defaults": {"unit": unit}, "overrides": []},
        "options": {"reduceOptions": {"calcs": ["lastNotNull"]}, "colorMode": "value"},
    })


stat("Running pods", f'sum(kube_pod_status_phase{{{NS},phase="Running"}})', 0, 0)
stat("Ready pods", f'sum(kube_pod_status_ready{{{NS},condition="true"}})', 4, 0)
stat("product-service replicas",
     f'kube_deployment_status_replicas_available{{{NS},deployment="product-service"}}', 8, 0)
stat("Requests / s", f'sum(rate(flask_http_request_total{{{NS}}}[1m]))', 12, 0, unit="reqps")
stat("p95 response time",
     f'histogram_quantile(0.95, sum by (le) (rate(flask_http_request_duration_seconds_bucket{{{NS}}}[1m])))',
     16, 0, unit="s")
stat("Container restarts", f'sum(kube_pod_container_status_restarts_total{{{NS}}})', 20, 0)

ts("Pod CPU usage (cores)",
   [f'sum by (pod) (rate(container_cpu_usage_seconds_total{{{NS},container!="",container!="POD"}}[1m]))'],
   0, 4, unit="short")
ts("Pod memory working set",
   [f'sum by (pod) (container_memory_working_set_bytes{{{NS},container!="",container!="POD"}})'],
   12, 4, unit="bytes")
ts("Available replicas per deployment",
   [(f'kube_deployment_status_replicas_available{{{NS}}}', "{{deployment}}")], 0, 12)
ts("HPA current vs desired replicas",
   [(f'kube_horizontalpodautoscaler_status_current_replicas{{{NS}}}', "current {{horizontalpodautoscaler}}"),
    (f'kube_horizontalpodautoscaler_status_desired_replicas{{{NS}}}', "desired {{horizontalpodautoscaler}}"),
    (f'kube_horizontalpodautoscaler_spec_max_replicas{{{NS}}}', "max {{horizontalpodautoscaler}}")],
   12, 12)
ts("Request throughput by service (req/s)",
   [(f'sum by (service) (rate(flask_http_request_total{{{NS}}}[1m]))', "{{service}}")], 0, 20, unit="reqps")
ts("Response time by service (p50 / p95)",
   [(f'histogram_quantile(0.50, sum by (le, service) '
     f'(rate(flask_http_request_duration_seconds_bucket{{{NS}}}[1m])))', "p50 {{service}}"),
    (f'histogram_quantile(0.95, sum by (le, service) '
     f'(rate(flask_http_request_duration_seconds_bucket{{{NS}}}[1m])))', "p95 {{service}}")],
   12, 20, unit="s")
ts("Container restarts",
   [f'sum by (pod) (kube_pod_container_status_restarts_total{{{NS}}})'], 0, 28)
ts("Pod availability (ready pods per deployment)",
   [(f'sum by (deployment) (kube_deployment_status_replicas_ready{{{NS}}})', "{{deployment}}"),
    (f'sum(kube_pod_status_phase{{{NS},phase=~"Pending|Failed|Unknown"}})', "not running")],
   12, 28)
ts("HTTP errors (5xx req/s)",
   [(f'sum by (service) (rate(flask_http_request_total{{{NS},status=~"5.."}}[1m]))', "{{service}}")],
   0, 36, unit="reqps")
ts("CPU throttling (throttled periods/s)",
   [f'sum by (pod) (rate(container_cpu_cfs_throttled_periods_total{{{NS},container!=""}}[1m]))'],
   12, 36)

for i, p in enumerate(panels, start=1):
    p["id"] = i

dashboard = {
    "uid": "shoplite-app", "title": "ShopLite - Application and Kubernetes", "tags": ["shoplite"],
    "timezone": "browser", "schemaVersion": 39, "refresh": "10s",
    "time": {"from": "now-30m", "to": "now"}, "panels": panels,
}

body = json.dumps(dashboard, indent=2)
indented = "\n".join("    " + line for line in body.splitlines())
with open("grafana-dashboard-configmap.yaml", "w") as f:
    f.write(
        "apiVersion: v1\nkind: ConfigMap\nmetadata:\n  name: shoplite-dashboard\n"
        "  namespace: monitoring\n  labels:\n    grafana_dashboard: \"1\"\n"
        "data:\n  shoplite-dashboard.json: |\n" + indented + "\n"
    )
