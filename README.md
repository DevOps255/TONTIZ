#  Tontine Platform

<p align="center">
  <a href="#-installation-instructions"><img src="https://img.shields.io/badge/Installation-Guide-blue?style=for-the-badge&logo=docker" alt="Installation"></a>
  <a href="#-architecture-overview"><img src="https://img.shields.io/badge/Architecture-Modular_Monolith-orange?style=for-the-badge&logo=gear" alt="Architecture"></a>
  <a href="#-api-documentation"><img src="https://img.shields.io/badge/API-FastAPI_Docs-green?style=for-the-badge&logo=fastapi" alt="API Documentation"></a>
  <a href="#-screenshots--workflow-diagrams"><img src="https://img.shields.io/badge/Workflow-Diagrams-purple?style=for-the-badge&logo=git" alt="Workflows"></a>
  <a href="#-deployment-links"><img src="https://img.shields.io/badge/Deployment-Floci_&_K8s-red?style=for-the-badge&logo=kubernetes" alt="Deployment"></a>
</p>

---

## About

**Tontine** is a modern platform for managing revolving and solidarity-based tontines, developed using a **modular monolithic** architecture. It combines a high-performance Python backend (FastAPI) and an interactive frontend (Next.js), coupled with a comprehensive observability suite (Prometheus, Grafana, Alloy) and automated deployment tools.

---

##  Installation Instructions

### Prerequisites
- [Docker](https://www.docker.com/) & Docker Compose
- Python 3.11+ (for local unit tests)
- Node.js 20+ (for front-end development)

###  1. Cloning and Configuration
```bash
git clone <url-du-repo>
cd tontine-v8
cp .env.example .env
```
*(Edit the `.env` file to enter your secrets and passwords)*

### 2. Running the application with Docker Compose
To run the complete application (API + Web + PostgreSQL database):
```bash
docker compose up --build
```
- **Application Web (Landing / App) :** [http://localhost:3000](http://localhost:3000)
- **API FastAPI (Docs Swagger) :** [http://localhost:8000/docs](http://localhost:8000/docs)

### Launch the observability suite (Grafana & Prometheus)
```bash
docker compose -f compose.yml -f compose.monitoring.yml up --build
```
- **Grafana :** [http://localhost:3001](http://localhost:3001) *(Utilisateur : `admin`, mot de passe défini dans votre `.env`)*

---

## Architecture Overview

The project follows a **Modular Monolith** design, with a clear separation between the backend API and the frontend:

```text
tontine-v8/
├── apps/
│   ├── api/                  # Backend FastAPI (Monolithe modulaire Python)
│   │   │   ├── auth/         # Secure authentication module (scrypt + httpOnly cookies)
│   │   │   ├── rounds/       # Gestion des cercles de tontines, membres et cotisations
│   │   │   ├── payments/     # Managing tontine groups, members and contributions
│   │   │   ├── assistant/    # AI agent and conversational router
│   │   │   ├── db.py         # PostgreSQL connection and management
│   │   │   └── metrics.py    # Prometheus Instrumentation
│   │   ├── schema.sql        # Database relationship diagram
│   │   └── tests/            # Unit and integration tests (pytest)
│   │
│   └── web/                  # Next.js front-end 
│
├── infra/                    # Infrastructure & Deployment (Terraform, Kubernetes, scripts)
├── ops/                      # Observability (Grafana, Prometheus, Alloy, Alertmanager)
└── compose.yml               # Core Docker Orchestration

---

##  API Documentation

The REST API is documented interactively via Swagger UI and ReDoc as soon as the application is launched.

### Principaux Endpoints :

| Méthode | Endpoint | Description |
| :--- | :--- | :--- |
| `POST` | `/api/auth/register` | Inscription d'un nouvel utilisateur |
| `POST` | `/api/auth/login` | Connexion et émission du cookie de session sécurisé |
| `POST` | `/api/auth/logout` | Déconnexion et invalidation de session |
| `GET`  | `/api/groups` | Liste les tontines/groupes de l'utilisateur connecté |
| `POST` | `/api/groups` | Création d'une nouvelle tontine |
| `POST` | `/api/groups/{id}/members` | Ajout d'un membre (avant le début du cycle) |
| `POST` | `/api/groups/{id}/members/{mid}/paid` | Enregistrement d'une cotisation (Cash, Mixx, Flooz) |
| `POST` | `/api/groups/{id}/payouts` | Validation du versement du tour au bénéficiaire |

---

## Screenshots & Workflow Diagrams

### Cycle de Vie d'une Tontine (Workflow)
```text
[ Création du Groupe ] 
        │
        ▼
[ Ajout des Membres ] ──(Cycle bloqué dès le 1er paiement)
        │
        ▼
[ Cotisations du Tour ] ──(Enregistrement Cash / Mobile Money)
        │
        ▼
[ Vérification (100% cotisé) ] ──(Statut: ready)
        │
        ▼
[ Versement du Payout ] ──(Incrémentation du round suivant)
```

###  Observabilité & Monitoring
- **Métriques collectées :** Nombre de connexions en échec, volume des paiements par méthode, versements (`payouts`) effectués.
- **Dashboards Grafana pré-configurés :** Visualisation en temps réel de la santé de l'API et de l'activité des tontines.

---

## Deployment Links

- **Déploiement sur Floci / VPS :**
  ```bash
  ./infra/deploy.sh
  ```
  *(Utilisez un mot de passe de base de données alphanumérique uniquement).*
- **Manifestes Kubernetes :** Disponibles dans `infra/k8s/app.yaml`.
- **Infrastructure as Code (Terraform) :** Configurations prêtes pour le cloud dans `infra/terraform/main.tf`.
