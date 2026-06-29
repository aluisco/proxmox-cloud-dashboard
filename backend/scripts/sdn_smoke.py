"""Smoke test SDN: crea tenant+proyecto+red vía API y muestra el resultado.
Ejecutar: docker compose exec backend python scripts/sdn_smoke.py
"""
import sys
import time

import requests

API = "http://localhost:8000/api/v1"


def main() -> int:
    h = {"Authorization": "Bearer " + requests.post(
        f"{API}/auth/login", json={"email": "admin@pcd.local", "password": "admin1234"}
    ).json()["access_token"]}

    suffix = str(int(time.time()))[-5:]
    org = requests.post(f"{API}/organizations", headers=h,
                        json={"name": f"NetTest {suffix}"}).json()
    print(f"ORG: {org['name']} ({org['slug']})")
    proj = requests.post(f"{API}/projects", headers=h,
                         json={"organization_id": org["id"], "name": "redes"}).json()
    print(f"PROYECTO: {proj['name']}")

    r = requests.post(f"{API}/networks", headers=h, json={
        "project_id": proj["id"], "name": "lan-prod", "cidr": "10.50.0.0/24",
    })
    if r.status_code != 201:
        print("FALLO creando red:", r.status_code, r.text)
        return 1
    net = r.json()
    print(f"RED creada: name={net['name']} cidr={net['cidr']} gw={net['gateway']} "
          f"vni={net['vni']} proxmox_vnet={net['proxmox_vnet']} status={net['status']}")

    # Segunda red para ver asignación incremental de VNI
    r2 = requests.post(f"{API}/networks", headers=h, json={
        "project_id": proj["id"], "name": "lan-db", "cidr": "10.50.1.0/24",
    }).json()
    print(f"RED 2: {r2['name']} vni={r2['vni']} vnet={r2['proxmox_vnet']} gw={r2['gateway']}")

    listed = requests.get(f"{API}/networks", headers=h, params={"project_id": proj["id"]}).json()
    print(f"LISTAR redes del proyecto: {[n['name'] for n in listed]}")
    print("IDS:", org["id"], net["id"], r2["id"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
