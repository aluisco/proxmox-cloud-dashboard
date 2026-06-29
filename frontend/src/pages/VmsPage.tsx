import {
  ActionIcon,
  Badge,
  Button,
  Group,
  Loader,
  Menu,
  Modal,
  MultiSelect,
  NumberInput,
  SegmentedControl,
  Select,
  Stack,
  Switch,
  Table,
  Text,
  TextInput,
  Title,
  Tooltip,
} from "@mantine/core";
import { useForm } from "@mantine/form";
import { useDisclosure } from "@mantine/hooks";
import { notifications } from "@mantine/notifications";
import {
  IconDeviceDesktop,
  IconDotsVertical,
  IconPlayerPlay,
  IconPlayerStop,
  IconPlus,
  IconRefresh,
  IconTrash,
} from "@tabler/icons-react";
import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";

import {
  useCreateVm,
  useDeleteVm,
  useNetworks,
  useOrganizations,
  useProjects,
  useSshKeys,
  useTemplates,
  useVmPower,
  useVms,
  useVmStatus,
} from "../api/hooks";
import type { VirtualMachine } from "../api/types";
import { useAuth } from "../auth/AuthContext";
import { apiError } from "../utils/errors";

function StatusBadge({ vmId }: { vmId: string }) {
  const { data } = useVmStatus(vmId, true);
  const s = data?.status ?? "…";
  const color = s === "running" ? "green" : s === "stopped" ? "gray" : "yellow";
  return <Badge color={color}>{s}</Badge>;
}

export function VmsPage() {
  const { can } = useAuth();
  const navigate = useNavigate();
  const { data: orgs } = useOrganizations();
  const [orgId, setOrgId] = useState<string | null>(null);
  const [projectId, setProjectId] = useState<string | null>(null);

  useEffect(() => {
    if (!orgId && orgs && orgs.length > 0) setOrgId(orgs[0].id);
  }, [orgs, orgId]);

  const { data: projects } = useProjects(orgId ?? undefined);
  useEffect(() => {
    if (projects && projects.length > 0) {
      if (!projectId || !projects.find((p) => p.id === projectId)) setProjectId(projects[0].id);
    } else {
      setProjectId(null);
    }
  }, [projects]); // eslint-disable-line react-hooks/exhaustive-deps

  const { data: vms, isLoading } = useVms(projectId ?? undefined);
  const { data: templates } = useTemplates();
  const { data: networks } = useNetworks(projectId ?? undefined);
  const { data: sshKeys } = useSshKeys(projectId ?? undefined);
  const createVm = useCreateVm();
  const power = useVmPower();
  const deleteVm = useDeleteVm();
  const [opened, { open, close }] = useDisclosure(false);

  const form = useForm({
    initialValues: {
      name: "",
      template_vmid: "",
      cores: 1,
      memory_mb: 1024,
      disk_gb: 10,
      network_id: "",
      ip_mode: "auto",
      ip_address: "",
      username: "",
      ssh_key_ids: [] as string[],
      start: true,
    },
    validate: {
      name: (v) => (v.trim() ? null : "Nombre requerido"),
      template_vmid: (v) => (v ? null : "Elige una plantilla"),
      network_id: (v) => (v ? null : "La VM debe ir en una red"),
    },
  });

  async function onDeploy(values: typeof form.values) {
    if (!projectId) return;
    try {
      await createVm.mutateAsync({
        project_id: projectId,
        name: values.name,
        template_vmid: Number(values.template_vmid),
        cores: values.cores,
        memory_mb: values.memory_mb,
        disk_gb: values.disk_gb,
        network_id: values.network_id,
        ip_address: values.ip_mode === "manual" ? values.ip_address : null,
        username: values.username || null,
        ssh_key_ids: values.ssh_key_ids,
        start: values.start,
      });
      notifications.show({ color: "green", message: "VM desplegada" });
      form.reset();
      close();
    } catch (e) {
      notifications.show({ color: "red", message: apiError(e) });
    }
  }

  async function onPower(vm: VirtualMachine, action: string) {
    try {
      await power.mutateAsync({ id: vm.id, action });
      notifications.show({ color: "blue", message: `${action} enviado a ${vm.name}` });
    } catch (e) {
      notifications.show({ color: "red", message: apiError(e) });
    }
  }

  async function onDelete(vm: VirtualMachine) {
    if (!confirm(`¿Eliminar la VM "${vm.name}"? Se destruye en Proxmox.`)) return;
    try {
      await deleteVm.mutateAsync(vm.id);
      notifications.show({ color: "green", message: "VM eliminada" });
    } catch (e) {
      notifications.show({ color: "red", message: apiError(e) });
    }
  }

  const orgOptions = (orgs ?? []).map((o) => ({ value: o.id, label: o.name }));
  const projectOptions = (projects ?? []).map((p) => ({ value: p.id, label: p.name }));
  const templateOptions = (templates ?? []).map((t) => ({
    value: String(t.vmid),
    label: `${t.name} (${t.vmid})`,
  }));
  const networkOptions = (networks ?? []).map((n) => ({
    value: n.id,
    label: `${n.name} — ${n.cidr}`,
  }));
  const sshKeyOptions = (sshKeys ?? []).map((k) => ({ value: k.id, label: k.name }));
  const noNetworks = !networks || networks.length === 0;

  return (
    <Stack>
      <Group justify="space-between">
        <Title order={2}>Máquinas virtuales</Title>
        {can("vm.create") && projectId && (
          <Tooltip
            label="Crea una red en el proyecto antes de desplegar una VM"
            disabled={!noNetworks}
          >
            <Button
              leftSection={<IconPlus size={16} />}
              onClick={open}
              disabled={noNetworks}
            >
              Desplegar VM
            </Button>
          </Tooltip>
        )}
      </Group>

      <Group align="flex-end">
        <Select
          label="Organización"
          data={orgOptions}
          value={orgId}
          onChange={(v) => {
            setOrgId(v);
            setProjectId(null);
          }}
          maw={260}
          allowDeselect={false}
        />
        <Select
          label="Proyecto"
          data={projectOptions}
          value={projectId}
          onChange={setProjectId}
          maw={260}
          allowDeselect={false}
          disabled={projectOptions.length === 0}
          placeholder={projectOptions.length === 0 ? "Sin proyectos" : undefined}
        />
      </Group>

      {!projectId ? (
        <Text c="dimmed">Selecciona un proyecto.</Text>
      ) : isLoading ? (
        <Loader />
      ) : !vms || vms.length === 0 ? (
        <Text c="dimmed">Este proyecto no tiene VMs. Despliega la primera.</Text>
      ) : (
        <Table striped highlightOnHover>
          <Table.Thead>
            <Table.Tr>
              <Table.Th>Nombre</Table.Th>
              <Table.Th>Estado</Table.Th>
              <Table.Th>VMID</Table.Th>
              <Table.Th>Recursos</Table.Th>
              <Table.Th>IP</Table.Th>
              <Table.Th>Nodo</Table.Th>
              <Table.Th />
            </Table.Tr>
          </Table.Thead>
          <Table.Tbody>
            {vms.map((vm) => (
              <Table.Tr key={vm.id}>
                <Table.Td>{vm.name}</Table.Td>
                <Table.Td>
                  <StatusBadge vmId={vm.id} />
                </Table.Td>
                <Table.Td>{vm.vmid}</Table.Td>
                <Table.Td>
                  <Text size="sm">
                    {vm.cores} vCPU · {Math.round(vm.memory_mb / 1024)} GB · {vm.disk_gb} GB
                  </Text>
                </Table.Td>
                <Table.Td>{vm.ip_address ?? "—"}</Table.Td>
                <Table.Td>{vm.node}</Table.Td>
                <Table.Td>
                  <Group gap="xs" justify="flex-end">
                    {can("vm.console") && (
                      <Tooltip label="Consola">
                        <ActionIcon
                          variant="subtle"
                          onClick={() => navigate(`/vms/${vm.id}/console`)}
                        >
                          <IconDeviceDesktop size={16} />
                        </ActionIcon>
                      </Tooltip>
                    )}
                    {can("vm.power") && (
                      <>
                        <Tooltip label="Encender">
                          <ActionIcon variant="subtle" color="green" onClick={() => onPower(vm, "start")}>
                            <IconPlayerPlay size={16} />
                          </ActionIcon>
                        </Tooltip>
                        <Tooltip label="Apagar">
                          <ActionIcon variant="subtle" color="orange" onClick={() => onPower(vm, "stop")}>
                            <IconPlayerStop size={16} />
                          </ActionIcon>
                        </Tooltip>
                        <Menu position="bottom-end">
                          <Menu.Target>
                            <ActionIcon variant="subtle">
                              <IconDotsVertical size={16} />
                            </ActionIcon>
                          </Menu.Target>
                          <Menu.Dropdown>
                            <Menu.Item leftSection={<IconRefresh size={14} />} onClick={() => onPower(vm, "reboot")}>
                              Reiniciar
                            </Menu.Item>
                            <Menu.Item onClick={() => onPower(vm, "shutdown")}>Apagar (ACPI)</Menu.Item>
                            {can("vm.delete") && (
                              <>
                                <Menu.Divider />
                                <Menu.Item color="red" leftSection={<IconTrash size={14} />} onClick={() => onDelete(vm)}>
                                  Eliminar
                                </Menu.Item>
                              </>
                            )}
                          </Menu.Dropdown>
                        </Menu>
                      </>
                    )}
                  </Group>
                </Table.Td>
              </Table.Tr>
            ))}
          </Table.Tbody>
        </Table>
      )}

      <Modal opened={opened} onClose={close} title="Desplegar VM" size="lg">
        <form onSubmit={form.onSubmit(onDeploy)}>
          <Stack>
            <TextInput label="Nombre" required {...form.getInputProps("name")} />
            <Select
              label="Plantilla (imagen)"
              data={templateOptions}
              required
              searchable
              placeholder={templateOptions.length === 0 ? "Sin plantillas en el clúster" : "Elige una"}
              {...form.getInputProps("template_vmid")}
            />
            <Group grow>
              <NumberInput label="vCPU" min={1} max={128} {...form.getInputProps("cores")} />
              <NumberInput label="RAM (MB)" min={128} step={512} {...form.getInputProps("memory_mb")} />
              <NumberInput label="Disco (GB)" min={1} {...form.getInputProps("disk_gb")} />
            </Group>
            <Select
              label="Red"
              data={networkOptions}
              required
              placeholder="Elige una red del proyecto"
              description="La VM se conecta a una red del tenant (nunca a la red de gestión)"
              {...form.getInputProps("network_id")}
            />
            <div>
              <Text size="sm" fw={500} mb={4}>
                Dirección IP
              </Text>
              <SegmentedControl
                data={[
                  { label: "Automática", value: "auto" },
                  { label: "Manual", value: "manual" },
                ]}
                {...form.getInputProps("ip_mode")}
              />
              {form.values.ip_mode === "manual" && (
                <TextInput
                  mt="xs"
                  placeholder="10.20.0.50"
                  description="Debe pertenecer a la subred y estar libre"
                  {...form.getInputProps("ip_address")}
                />
              )}
            </div>
            <MultiSelect
              label="Llaves SSH a inyectar"
              data={sshKeyOptions}
              placeholder={sshKeyOptions.length === 0 ? "No hay llaves en el proyecto" : "Elige una o varias"}
              description="Acceso solo por ssh-key. Se inyectan al usuario por defecto de la imagen."
              {...form.getInputProps("ssh_key_ids")}
            />
            <TextInput
              label="Usuario (opcional)"
              placeholder="por defecto el de la imagen: debian, ubuntu..."
              description="El usuario por defecto ya trae sudo. Cámbialo solo si lo necesitas."
              {...form.getInputProps("username")}
            />
            <Switch label="Arrancar tras crear" {...form.getInputProps("start", { type: "checkbox" })} />
            <Button type="submit" loading={createVm.isPending}>
              Desplegar
            </Button>
          </Stack>
        </form>
      </Modal>
    </Stack>
  );
}
