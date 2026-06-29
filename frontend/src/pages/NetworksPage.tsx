import {
  ActionIcon,
  Badge,
  Button,
  Code,
  Group,
  Loader,
  Modal,
  Select,
  Stack,
  Table,
  Text,
  TextInput,
  Title,
} from "@mantine/core";
import { useForm } from "@mantine/form";
import { useDisclosure } from "@mantine/hooks";
import { notifications } from "@mantine/notifications";
import { IconPlus, IconTrash } from "@tabler/icons-react";
import { useEffect, useState } from "react";

import {
  useCreateNetwork,
  useDeleteNetwork,
  useNetworks,
  useOrganizations,
  useProjects,
} from "../api/hooks";
import { useAuth } from "../auth/AuthContext";
import { apiError } from "../utils/errors";

export function NetworksPage() {
  const { can } = useAuth();
  const { data: orgs } = useOrganizations();
  const [orgId, setOrgId] = useState<string | null>(null);
  const [projectId, setProjectId] = useState<string | null>(null);

  useEffect(() => {
    if (!orgId && orgs && orgs.length > 0) setOrgId(orgs[0].id);
  }, [orgs, orgId]);

  const { data: projects } = useProjects(orgId ?? undefined);
  useEffect(() => {
    if (projects && projects.length > 0) {
      if (!projectId || !projects.find((p) => p.id === projectId)) {
        setProjectId(projects[0].id);
      }
    } else {
      setProjectId(null);
    }
  }, [projects]); // eslint-disable-line react-hooks/exhaustive-deps

  const { data: networks, isLoading } = useNetworks(projectId ?? undefined);
  const createNet = useCreateNetwork();
  const deleteNet = useDeleteNetwork();
  const [opened, { open, close }] = useDisclosure(false);

  const form = useForm({
    initialValues: { name: "", cidr: "", gateway: "" },
    validate: {
      name: (v) => (v.trim() ? null : "Nombre requerido"),
      cidr: (v) => (/^\d+\.\d+\.\d+\.\d+\/\d+$/.test(v) ? null : "CIDR inválido (ej. 10.20.0.0/24)"),
    },
  });

  async function onSubmit(values: typeof form.values) {
    if (!projectId) return;
    try {
      await createNet.mutateAsync({
        project_id: projectId,
        name: values.name,
        cidr: values.cidr,
        gateway: values.gateway || undefined,
      });
      notifications.show({ color: "green", message: "Red creada en el SDN" });
      form.reset();
      close();
    } catch (e) {
      notifications.show({ color: "red", message: apiError(e) });
    }
  }

  async function onDelete(id: string, name: string) {
    if (!confirm(`¿Eliminar la red "${name}"? Se borrará del SDN de Proxmox.`)) return;
    try {
      await deleteNet.mutateAsync(id);
      notifications.show({ color: "green", message: "Red eliminada" });
    } catch (e) {
      notifications.show({ color: "red", message: apiError(e) });
    }
  }

  const orgOptions = (orgs ?? []).map((o) => ({ value: o.id, label: o.name }));
  const projectOptions = (projects ?? []).map((p) => ({ value: p.id, label: p.name }));

  return (
    <Stack>
      <Group justify="space-between">
        <Title order={2}>Redes</Title>
        {can("network.create") && projectId && (
          <Button leftSection={<IconPlus size={16} />} onClick={open}>
            Nueva red
          </Button>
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
        <Text c="dimmed">Selecciona un proyecto para ver sus redes.</Text>
      ) : isLoading ? (
        <Loader />
      ) : !networks || networks.length === 0 ? (
        <Text c="dimmed">Este proyecto no tiene redes. Crea la primera.</Text>
      ) : (
        <Table striped highlightOnHover>
          <Table.Thead>
            <Table.Tr>
              <Table.Th>Nombre</Table.Th>
              <Table.Th>Subred</Table.Th>
              <Table.Th>Gateway</Table.Th>
              <Table.Th>Estado</Table.Th>
              <Table.Th />
            </Table.Tr>
          </Table.Thead>
          <Table.Tbody>
            {networks.map((n) => (
              <Table.Tr key={n.id}>
                <Table.Td>{n.name}</Table.Td>
                <Table.Td>
                  <Code>{n.cidr}</Code>
                </Table.Td>
                <Table.Td>
                  <Code>{n.gateway}</Code>
                </Table.Td>
                <Table.Td>
                  <Badge color={n.status === "active" ? "green" : "yellow"}>{n.status}</Badge>
                </Table.Td>
                <Table.Td>
                  {can("network.delete") && (
                    <ActionIcon color="red" variant="subtle" onClick={() => onDelete(n.id, n.name)}>
                      <IconTrash size={16} />
                    </ActionIcon>
                  )}
                </Table.Td>
              </Table.Tr>
            ))}
          </Table.Tbody>
        </Table>
      )}

      <Modal opened={opened} onClose={close} title="Nueva red">
        <form onSubmit={form.onSubmit(onSubmit)}>
          <Stack>
            <TextInput label="Nombre" required {...form.getInputProps("name")} />
            <TextInput
              label="Subred (CIDR)"
              placeholder="10.20.0.0/24"
              required
              {...form.getInputProps("cidr")}
            />
            <TextInput
              label="Gateway (opcional)"
              placeholder="Por defecto: primera IP usable"
              {...form.getInputProps("gateway")}
            />
            <Text size="xs" c="dimmed">
              Se creará en el SDN de Proxmox como una VNet EVPN aislada del tenant. El
              VNI se asigna automáticamente.
            </Text>
            <Button type="submit" loading={createNet.isPending}>
              Crear red
            </Button>
          </Stack>
        </form>
      </Modal>
    </Stack>
  );
}
