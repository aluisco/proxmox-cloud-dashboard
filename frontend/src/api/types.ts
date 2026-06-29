export interface TokenPair {
  access_token: string;
  refresh_token: string;
  token_type: string;
}

export interface Me {
  id: string;
  email: string;
  full_name: string | null;
  is_active: boolean;
  is_superuser: boolean;
  organization_id: string | null;
  permissions: string[];
}

export interface Organization {
  id: string;
  name: string;
  slug: string;
  description: string | null;
  is_active: boolean;
  quota_vcpus: number | null;
  quota_memory_mb: number | null;
  quota_disk_gb: number | null;
}

export interface Project {
  id: string;
  organization_id: string;
  name: string;
  slug: string;
  description: string | null;
  is_active: boolean;
}

export interface User {
  id: string;
  email: string;
  full_name: string | null;
  is_active: boolean;
  is_superuser: boolean;
  organization_id: string | null;
}

export interface Role {
  id: string;
  name: string;
  description: string | null;
  scope: "system" | "org" | "project";
  is_system: boolean;
  permissions: string[];
  organization_id: string | null;
}

export interface RoleAssignment {
  id: string;
  user_id: string;
  role_id: string;
  scope: "system" | "org" | "project";
  organization_id: string | null;
  project_id: string | null;
}

export interface Network {
  id: string;
  project_id: string;
  name: string;
  cidr: string;
  gateway: string;
  vni: number;
  proxmox_vnet: string;
  status: string;
}

export interface VirtualMachine {
  id: string;
  project_id: string;
  network_id: string | null;
  name: string;
  vmid: number;
  node: string;
  cores: number;
  memory_mb: number;
  disk_gb: number;
  ip_address: string | null;
  status: string;
}

export interface Template {
  vmid: number;
  name: string;
  node: string;
}

export interface VmStatus {
  vmid: number;
  status: string;
  uptime: number | null;
  raw: Record<string, unknown>;
}

export interface SshKey {
  id: string;
  project_id: string;
  name: string;
  public_key: string;
  fingerprint: string | null;
}

export interface SshKeyGenerated extends SshKey {
  private_key: string;
}

export interface Provider {
  id: string;
  name: string;
  description: string | null;
  hosts: string[];
  port: number;
  username: string;
  auth_method: string;
  token_name: string | null;
  verify_ssl: boolean;
  is_active: boolean;
}

export interface Inventory {
  provider_id: string;
  provider_name: string;
  ok: boolean;
  cluster_name: string | null;
  fetched_at: number;
  error: string | null;
  nodes: Array<Record<string, unknown>>;
  resources: Array<Record<string, unknown>>;
  status: Array<Record<string, unknown>>;
}
