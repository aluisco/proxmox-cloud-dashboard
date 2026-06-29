import {
  ActionIcon,
  Badge,
  Button,
  Group,
  Loader,
  Modal,
  NumberInput,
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

import { useCreateOrganization, useDeleteOrganization, useOrganizations } from "../api/hooks";
import { useAuth } from "../auth/AuthContext";
import { apiError } from "../utils/errors";

export function OrganizationsPage() {
  const { can } = useAuth();
  const { data: orgs, isLoading } = useOrganizations();
  const createOrg = useCreateOrganization();
  const deleteOrg = useDeleteOrganization();
  const [opened, { open, close }] = useDisclosure(false);

  const form = useForm({
    initialValues: { name: "", description: "", quota_vcpus: 0, quota_memory_mb: 0 },
  });

  async function onSubmit(values: typeof form.values) {
    try {
      await createOrg.mutateAsync({
        name: values.name,
        description: values.description || null,
        quota_vcpus: values.quota_vcpus || null,
        quota_memory_mb: values.quota_memory_mb || null,
      });
      notifications.show({ color: "green", message: "Organización creada" });
      form.reset();
      close();
    } catch (e) {
      notifications.show({ color: "red", message: apiError(e) });
    }
  }

  async function onDelete(id: string, name: string) {
    if (!confirm(`¿Eliminar la organización "${name}"? Esto borra sus proyectos.`)) return;
    try {
      await deleteOrg.mutateAsync(id);
      notifications.show({ color: "green", message: "Organización eliminada" });
    } catch (e) {
      notifications.show({ color: "red", message: apiError(e) });
    }
  }

  return (
    <Stack>
      <Group justify="space-between">
        <Title order={2}>Organizaciones</Title>
        {can("org.create") && (
          <Button leftSection={<IconPlus size={16} />} onClick={open}>
            Nueva organización
          </Button>
        )}
      </Group>

      {isLoading ? (
        <Loader />
      ) : !orgs || orgs.length === 0 ? (
        <Text c="dimmed">No hay organizaciones todavía.</Text>
      ) : (
        <Table.ScrollContainer minWidth={600}>
          <Table striped highlightOnHover>
            <Table.Thead>
              <Table.Tr>
                <Table.Th>Nombre</Table.Th>
                <Table.Th>Slug</Table.Th>
                <Table.Th>Cuota vCPU</Table.Th>
                <Table.Th>Cuota RAM</Table.Th>
                <Table.Th>Estado</Table.Th>
                <Table.Th />
              </Table.Tr>
            </Table.Thead>
            <Table.Tbody>
              {orgs.map((o) => (
                <Table.Tr key={o.id}>
                  <Table.Td>{o.name}</Table.Td>
                  <Table.Td>
                    <Text c="dimmed" size="sm">
                      {o.slug}
                    </Text>
                  </Table.Td>
                  <Table.Td>{o.quota_vcpus ?? "∞"}</Table.Td>
                  <Table.Td>
                    {o.quota_memory_mb ? `${Math.round(o.quota_memory_mb / 1024)} GB` : "∞"}
                  </Table.Td>
                  <Table.Td>
                    <Badge color={o.is_active ? "green" : "gray"}>
                      {o.is_active ? "activa" : "inactiva"}
                    </Badge>
                  </Table.Td>
                  <Table.Td>
                    {can("org.delete") && (
                      <ActionIcon
                        color="red"
                        variant="subtle"
                        onClick={() => onDelete(o.id, o.name)}
                      >
                        <IconTrash size={16} />
                      </ActionIcon>
                    )}
                  </Table.Td>
                </Table.Tr>
              ))}
            </Table.Tbody>
          </Table>
        </Table.ScrollContainer>
      )}

      <Modal opened={opened} onClose={close} title="Nueva organización">
        <form onSubmit={form.onSubmit(onSubmit)}>
          <Stack>
            <TextInput label="Nombre" required {...form.getInputProps("name")} />
            <TextInput label="Descripción" {...form.getInputProps("description")} />
            <NumberInput
              label="Cuota vCPU (0 = ilimitado)"
              min={0}
              {...form.getInputProps("quota_vcpus")}
            />
            <NumberInput
              label="Cuota RAM en MB (0 = ilimitado)"
              min={0}
              step={1024}
              {...form.getInputProps("quota_memory_mb")}
            />
            <Button type="submit" loading={createOrg.isPending}>
              Crear
            </Button>
          </Stack>
        </form>
      </Modal>
    </Stack>
  );
}
