import {
  ActionIcon,
  Badge,
  Button,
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
  useCreateProject,
  useDeleteProject,
  useOrganizations,
  useProjects,
} from "../api/hooks";
import { useAuth } from "../auth/AuthContext";
import { apiError } from "../utils/errors";

export function ProjectsPage() {
  const { can } = useAuth();
  const { data: orgs } = useOrganizations();
  const [orgId, setOrgId] = useState<string | null>(null);

  useEffect(() => {
    if (!orgId && orgs && orgs.length > 0) setOrgId(orgs[0].id);
  }, [orgs, orgId]);

  const { data: projects, isLoading } = useProjects(orgId ?? undefined);
  const createProject = useCreateProject();
  const deleteProject = useDeleteProject();
  const [opened, { open, close }] = useDisclosure(false);

  const form = useForm({ initialValues: { name: "", description: "" } });

  async function onSubmit(values: typeof form.values) {
    if (!orgId) return;
    try {
      await createProject.mutateAsync({
        organization_id: orgId,
        name: values.name,
        description: values.description || undefined,
      });
      notifications.show({ color: "green", message: "Proyecto creado" });
      form.reset();
      close();
    } catch (e) {
      notifications.show({ color: "red", message: apiError(e) });
    }
  }

  async function onDelete(id: string, name: string) {
    if (!confirm(`¿Eliminar el proyecto "${name}"?`)) return;
    try {
      await deleteProject.mutateAsync(id);
      notifications.show({ color: "green", message: "Proyecto eliminado" });
    } catch (e) {
      notifications.show({ color: "red", message: apiError(e) });
    }
  }

  const orgOptions = (orgs ?? []).map((o) => ({ value: o.id, label: o.name }));

  return (
    <Stack>
      <Group justify="space-between">
        <Title order={2}>Proyectos</Title>
        {can("project.create") && orgId && (
          <Button leftSection={<IconPlus size={16} />} onClick={open}>
            Nuevo proyecto
          </Button>
        )}
      </Group>

      <Select
        label="Organización"
        data={orgOptions}
        value={orgId}
        onChange={setOrgId}
        maw={320}
        allowDeselect={false}
      />

      {isLoading ? (
        <Loader />
      ) : !projects || projects.length === 0 ? (
        <Text c="dimmed">Esta organización no tiene proyectos.</Text>
      ) : (
        <Table striped highlightOnHover>
          <Table.Thead>
            <Table.Tr>
              <Table.Th>Nombre</Table.Th>
              <Table.Th>Slug</Table.Th>
              <Table.Th>Estado</Table.Th>
              <Table.Th />
            </Table.Tr>
          </Table.Thead>
          <Table.Tbody>
            {projects.map((p) => (
              <Table.Tr key={p.id}>
                <Table.Td>{p.name}</Table.Td>
                <Table.Td>
                  <Text c="dimmed" size="sm">
                    {p.slug}
                  </Text>
                </Table.Td>
                <Table.Td>
                  <Badge color={p.is_active ? "green" : "gray"}>
                    {p.is_active ? "activo" : "inactivo"}
                  </Badge>
                </Table.Td>
                <Table.Td>
                  {can("project.delete") && (
                    <ActionIcon
                      color="red"
                      variant="subtle"
                      onClick={() => onDelete(p.id, p.name)}
                    >
                      <IconTrash size={16} />
                    </ActionIcon>
                  )}
                </Table.Td>
              </Table.Tr>
            ))}
          </Table.Tbody>
        </Table>
      )}

      <Modal opened={opened} onClose={close} title="Nuevo proyecto">
        <form onSubmit={form.onSubmit(onSubmit)}>
          <Stack>
            <TextInput label="Nombre" required {...form.getInputProps("name")} />
            <TextInput label="Descripción" {...form.getInputProps("description")} />
            <Button type="submit" loading={createProject.isPending}>
              Crear
            </Button>
          </Stack>
        </form>
      </Modal>
    </Stack>
  );
}
