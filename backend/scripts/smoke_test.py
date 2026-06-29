"""Smoke test del CRUD de tenancy + aislamiento RBAC. Se ejecuta dentro del
contenedor backend: `docker compose exec backend python scripts/smoke_test.py`.
"""
import sys

import requests

API = "http://localhost:8000/api/v1"


def login(email: str, password: str) -> dict:
    r = requests.post(f"{API}/auth/login", json={"email": email, "password": password})
    r.raise_for_status()
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def main() -> int:
    admin = login("admin@pcd.local", "admin1234")

    org = requests.post(f"{API}/organizations", headers=admin, json={
        "name": "ACME Corp", "description": "Tenant de prueba",
        "quota_vcpus": 32, "quota_memory_mb": 65536,
    }).json()
    print(f"ORG creada: {org['name']}  slug={org['slug']}")

    proj = requests.post(f"{API}/projects", headers=admin, json={
        "organization_id": org["id"], "name": "Produccion",
    }).json()
    print(f"PROYECTO creado: {proj['name']}  slug={proj['slug']}")

    ana = requests.post(f"{API}/users", headers=admin, json={
        "email": "ana@acme.test", "password": "ana12345",
        "full_name": "Ana Admin", "organization_id": org["id"],
    }).json()
    print(f"USUARIO creado: {ana['email']}")

    roles = requests.get(f"{API}/roles", headers=admin).json()
    org_admin = next(r for r in roles if r["name"] == "org_admin")
    print(f"ROL org_admin scope={org_admin['scope']} permisos={len(org_admin['permissions'])}")

    asg = requests.post(f"{API}/role-assignments", headers=admin, json={
        "user_id": ana["id"], "role_id": org_admin["id"],
        "scope": "org", "organization_id": org["id"],
    })
    asg.raise_for_status()
    print(f"ASIGNACION creada id={asg.json()['id']}")

    org2 = requests.post(f"{API}/organizations", headers=admin, json={
        "name": "Otra Empresa",
    }).json()
    print(f"ORG2 creada: {org2['name']} (Ana NO debe verla)")

    print("\n===== Como ANA (RBAC scoping) =====")
    ana_h = login("ana@acme.test", "ana12345")
    me = requests.get(f"{API}/me", headers=ana_h).json()
    print(f"Ana /me: superuser={me['is_superuser']} permisos={len(me['permissions'])}")

    orgs = requests.get(f"{API}/organizations", headers=ana_h).json()
    print(f"Ana ve {len(orgs)} org(s): {[o['name'] for o in orgs]}")

    projs = requests.get(f"{API}/projects", headers=ana_h, params={"organization_id": org["id"]}).json()
    print(f"Ana ve proyectos de ACME: {[p['name'] for p in projs]}")

    r = requests.get(f"{API}/organizations/{org2['id']}", headers=ana_h)
    print(f"Ana lee ORG2 -> HTTP {r.status_code} (esperado 403)")

    # Ana intenta crear otra org (no tiene org.create) -> 403
    r = requests.post(f"{API}/organizations", headers=ana_h, json={"name": "Hack"})
    print(f"Ana crea org -> HTTP {r.status_code} (esperado 403)")

    # Validaciones
    ok = (
        len(orgs) == 1 and orgs[0]["name"] == "ACME Corp"
        and me["is_superuser"] is False
        and "org.update" in me["permissions"]
        and requests.get(f"{API}/organizations/{org2['id']}", headers=ana_h).status_code == 403
    )
    print("\nRESULTADO:", "OK ✅" if ok else "FALLO ❌")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
