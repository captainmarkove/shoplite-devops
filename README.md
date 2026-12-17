# ShopLite: microservices CI/CD on Jenkins, Docker, Kubernetes, Prometheus and Grafana

ShopLite is a small online store made of three Python (Flask) microservices and a PostgreSQL database.
It is used to demonstrate an automated DevOps pipeline (CSC418 DevOps for Cloud Computing, lab project).

```
                 NodePort 30080
 browser / Locust ---------------> frontend (Flask, :5000)
                                    |                 |
                                    v                 v
                    product-service (:5001) <--- order-service (:5002)
                                    |                 |
                                    +--> PostgreSQL <-+
                                         (PV/PVC)
```

| Service | Responsibility | Main endpoints |
|---|---|---|
| frontend | Web UI, calls the two APIs | `/`, `/product/<id>`, `POST /order`, `/orders`, `/status` |
| product-service | Catalogue, prices with tax, stock | `/products`, `/products/<id>`, `POST /products/<id>/reserve` |
| order-service | Validates and stores orders, reserves stock through product-service | `GET/POST /orders` |
| postgres | Persistent storage (tables `products`, `orders`) | 5432 |

Every service exposes `/health`, `/metrics` (Prometheus) and the backends expose `/ready` (database check).

## Repository layout

| Path | Content |
|---|---|
| `services/*/` | Service code, `requirements.txt`, `Dockerfile`, unit tests (`tests/`) |
| `functional-tests/` | Selenium WebDriver tests, Dockerfile of the test image |
| `k8s/` | Namespace, Secret, PV/PVC, Deployments, Services, HPA |
| `monitoring/` | kube-prometheus-stack values, ServiceMonitor, Grafana dashboard |
| `load-testing/` | Locust user behaviour, step load shape, results summary |
| `scripts/` | Helper scripts called by the Jenkins stages |
| `infra/` | One-time Minikube/kubectl/helm setup on the Jenkins server |
| `Jenkinsfile` | Declarative pipeline |

## Pipeline stages

Code Fetch, Code Build (Docker agent), Unit Testing, Docker Image Creation (DockerHub `b0g3y/shoplite-*`),
Functional Testing (Selenium), Kubernetes Deployment, Prometheus/Grafana Monitoring,
Autoscaling and Load Evaluation (Locust + HPA), Fault Tolerance and Recovery, Rolling Update, Cleanup.
