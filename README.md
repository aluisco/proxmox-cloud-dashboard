# Proxmox Cloud Dashboard

Panel multitenant para Proxmox VE (estilo VMware Cloud Director). Aplica un RBAC
propio por encima de uno o varios clústers Proxmox, sin duplicar lo que Proxmox
ya gestiona (red/SDN, ejecución de VMs).

## Principios de arquitectura

- **La red/SDN es 100% de Proxmox.** El backend no la modela ni la duplica;
  como mucho referencia recursos existentes. La segmentación EVPN/VNets se crea
  y vive en el SDN de Proxmox.
- **Nuestra DB guarda lo que Proxmox NO sabe:** tenancy (Org→Proyecto), RBAC
  real, propiedad de recursos, cuotas, catálogo, auditoría.
- **Plano de control, no espejo.** El backend orquesta creando recursos reales
  en Proxmox vía API; no mantiene un estado paralelo.
- **Caché, no descubrimiento por request.** Un poller refresca un snapshot del
  clúster en Redis cada pocos segundos (`/cluster/resources` + `/cluster/status`,
  ~70 ms). El frontend lee del caché → sin latencia. Proxmox sigue siendo la
  fuente de verdad.

## Stack

- **Backend:** FastAPI + SQLAlchemy (async) + PostgreSQL
- **Caché:** Redis
- **Proxmox:** proxmoxer, con failover entre endpoints del clúster
- **Auth:** JWT local (access + refresh). RBAC por scopes SYSTEM/ORG/PROJECT.
- **Frontend:** SPA React + TypeScript + Vite + Mantine (contenedor aparte). En
  dev, Vite proxysea `/api` al backend (sin CORS).

## Arrancar (laboratorio)

```bash
docker compose up --build -d
docker compose logs -f backend
```

- **Interfaz web: http://127.0.0.1:5173**  (en Windows usar `127.0.0.1`, no `localhost`)
- API: http://127.0.0.1:8000  ·  Docs: http://127.0.0.1:8000/docs
- Healthcheck: http://127.0.0.1:8000/health
- Login inicial: `admin@pcd.local` / `admin1234`

### Login de bootstrap

El seed crea un provider admin (superuser) y, si `PROXMOX_SEED=true`, registra el
clúster Proxmox como `Provider`.

```bash
# Login
curl -s http://localhost:8000/api/v1/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"email":"admin@pcd.local","password":"admin1234"}'

# Usuario actual + permisos (usar el access_token)
curl -s http://localhost:8000/api/v1/me -H "Authorization: Bearer <TOKEN>"

# Inventario cacheado del clúster
curl -s http://localhost:8000/api/v1/providers -H "Authorization: Bearer <TOKEN>"
curl -s "http://localhost:8000/api/v1/providers/<ID>/inventory" -H "Authorization: Bearer <TOKEN>"
```

## Estado

Construido: núcleo multitenant + RBAC, conector Proxmox con caché, registro de
clústers cifrado.

Siguiente: tenants/proyectos/usuarios CRUD, aprovisionamiento de VMs y SDN
(creación de zona EVPN + VNet por tenant en Proxmox), consola noVNC, cuotas.
Migración a Alembic cuando el esquema se estabilice.
