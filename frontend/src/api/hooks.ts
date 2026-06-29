import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "./client";
import type {
  Inventory,
  Network,
  Organization,
  Project,
  Provider,
  Role,
  SshKey,
  SshKeyGenerated,
  Template,
  User,
  VirtualMachine,
  VmStatus,
} from "./types";

// ---- Organizaciones ----
export function useOrganizations() {
  return useQuery({
    queryKey: ["organizations"],
    queryFn: async () => (await api.get<Organization[]>("/organizations")).data,
  });
}

export function useCreateOrganization() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (body: Partial<Organization>) =>
      (await api.post<Organization>("/organizations", body)).data,
    onSuccess: () => qc.invalidateQueries({ queryKey: ["organizations"] }),
  });
}

export function useDeleteOrganization() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (id: string) => api.delete(`/organizations/${id}`),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["organizations"] }),
  });
}

// ---- Proyectos ----
export function useProjects(organizationId: string | undefined) {
  return useQuery({
    queryKey: ["projects", organizationId],
    enabled: !!organizationId,
    queryFn: async () =>
      (await api.get<Project[]>("/projects", { params: { organization_id: organizationId } }))
        .data,
  });
}

export function useCreateProject() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (body: { organization_id: string; name: string; description?: string }) =>
      (await api.post<Project>("/projects", body)).data,
    onSuccess: (_d, v) =>
      qc.invalidateQueries({ queryKey: ["projects", v.organization_id] }),
  });
}

export function useDeleteProject() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (id: string) => api.delete(`/projects/${id}`),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["projects"] }),
  });
}

// ---- Usuarios ----
export function useUsers() {
  return useQuery({
    queryKey: ["users"],
    queryFn: async () => (await api.get<User[]>("/users")).data,
  });
}

export function useCreateUser() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (body: {
      email: string;
      password: string;
      full_name?: string;
      organization_id?: string | null;
    }) => (await api.post<User>("/users", body)).data,
    onSuccess: () => qc.invalidateQueries({ queryKey: ["users"] }),
  });
}

export function useDeleteUser() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (id: string) => api.delete(`/users/${id}`),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["users"] }),
  });
}

// ---- Roles y asignaciones ----
export function useRoles() {
  return useQuery({
    queryKey: ["roles"],
    queryFn: async () => (await api.get<Role[]>("/roles")).data,
  });
}

export function useCreateAssignment() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (body: {
      user_id: string;
      role_id: string;
      scope: string;
      organization_id?: string | null;
      project_id?: string | null;
    }) => (await api.post("/role-assignments", body)).data,
    onSuccess: () => qc.invalidateQueries({ queryKey: ["users"] }),
  });
}

// ---- Redes (SDN) ----
export function useNetworks(projectId: string | undefined) {
  return useQuery({
    queryKey: ["networks", projectId],
    enabled: !!projectId,
    queryFn: async () =>
      (await api.get<Network[]>("/networks", { params: { project_id: projectId } })).data,
  });
}

export function useCreateNetwork() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (body: {
      project_id: string;
      name: string;
      cidr: string;
      gateway?: string;
    }) => (await api.post<Network>("/networks", body)).data,
    onSuccess: (_d, v) => qc.invalidateQueries({ queryKey: ["networks", v.project_id] }),
  });
}

export function useDeleteNetwork() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (id: string) => api.delete(`/networks/${id}`),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["networks"] }),
  });
}

// ---- Llaves SSH ----
export function useSshKeys(projectId: string | undefined) {
  return useQuery({
    queryKey: ["ssh-keys", projectId],
    enabled: !!projectId,
    queryFn: async () =>
      (await api.get<SshKey[]>("/ssh-keys", { params: { project_id: projectId } })).data,
  });
}

export function useUploadSshKey() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (body: { project_id: string; name: string; public_key: string }) =>
      (await api.post<SshKey>("/ssh-keys", body)).data,
    onSuccess: (_d, v) => qc.invalidateQueries({ queryKey: ["ssh-keys", v.project_id] }),
  });
}

export function useGenerateSshKey() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (body: { project_id: string; name: string; key_type: string }) =>
      (await api.post<SshKeyGenerated>("/ssh-keys/generate", body)).data,
    onSuccess: (_d, v) => qc.invalidateQueries({ queryKey: ["ssh-keys", v.project_id] }),
  });
}

export function useDeleteSshKey() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (id: string) => api.delete(`/ssh-keys/${id}`),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["ssh-keys"] }),
  });
}

// ---- VMs ----
export function useTemplates() {
  return useQuery({
    queryKey: ["templates"],
    queryFn: async () => (await api.get<Template[]>("/vms/templates")).data,
  });
}

export function useVms(projectId: string | undefined) {
  return useQuery({
    queryKey: ["vms", projectId],
    enabled: !!projectId,
    refetchInterval: 5000,
    queryFn: async () =>
      (await api.get<VirtualMachine[]>("/vms", { params: { project_id: projectId } })).data,
  });
}

export function useVmStatus(vmId: string, enabled: boolean) {
  return useQuery({
    queryKey: ["vm-status", vmId],
    enabled,
    refetchInterval: 5000,
    queryFn: async () => (await api.get<VmStatus>(`/vms/${vmId}/status`)).data,
  });
}

export function useCreateVm() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (body: {
      project_id: string;
      name: string;
      template_vmid: number;
      cores: number;
      memory_mb: number;
      disk_gb: number;
      network_id: string;
      ip_address?: string | null;
      username?: string | null;
      ssh_key_ids?: string[];
      start: boolean;
    }) => (await api.post<VirtualMachine>("/vms", body)).data,
    onSuccess: (_d, v) => qc.invalidateQueries({ queryKey: ["vms", v.project_id] }),
  });
}

export function useVmPower() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async ({ id, action }: { id: string; action: string }) =>
      (await api.post(`/vms/${id}/power`, { action })).data,
    onSuccess: () => qc.invalidateQueries({ queryKey: ["vms"] }),
  });
}

export function useDeleteVm() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (id: string) => api.delete(`/vms/${id}`),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["vms"] }),
  });
}

// ---- Providers / inventario ----
export function useProviders() {
  return useQuery({
    queryKey: ["providers"],
    queryFn: async () => (await api.get<Provider[]>("/providers")).data,
  });
}

export function useInventory(providerId: string | undefined) {
  return useQuery({
    queryKey: ["inventory", providerId],
    enabled: !!providerId,
    refetchInterval: 5000,
    queryFn: async () =>
      (await api.get<Inventory>(`/providers/${providerId}/inventory`)).data,
  });
}
