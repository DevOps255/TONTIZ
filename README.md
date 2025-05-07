# Tontine

Modular monolith.

- `apps/web`: landing page (Next.js, FlameOnePage, French copy)
- `apps/api`: rounds and payments modules

```
cd apps/api && pytest
```

## Run

```
cp .env.example .env   # fill in both secrets
docker compose up --build
```
App: http://localhost:3000

## Monitoring

```
docker compose -f compose.yml -f compose.monitoring.yml up --build
```
Grafana: http://localhost:3001 (user `admin`, password from `.env`)

## Deploy on floci

```
./infra/deploy.sh
```
Use a database password made of letters and digits only (it goes into a URL).
