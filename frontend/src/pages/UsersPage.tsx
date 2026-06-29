import {
  ActionIcon,
  Badge,
  Button,
  Group,
  Loader,
  Modal,
  PasswordInput,
  Select,
  Stack,
  Table,
  Text,
  TextInput,
  Title,
  Tooltip,
} from "@mantine/core";
import { useForm } from "@mantine/form";
import { useDisclosure } from "@mantine/hooks";
import { notifications } from "@mantine/notifications";
import { IconPlus, IconShield, IconTrash } from "@tabler/icons-react";
import { useState } from "react";

import {
  useCreateAssignment,
  useCreateUser,
  useDeleteUser,
  useOrganizations,
  useRoles,
  useUsers,
} from "../api/hooks";
import { useAuth } from "../auth/AuthContext";
import type { User } from "../api/types";
import { apiError } from "../utils/errors";

export function UsersPage() {
  const { can } = useAuth();
  const { data: users, isLoading } = useUsers();
  const { data: orgs } = useOrganizations();
  const { data: roles } = useRoles();
  const createUser = useCreateUser();
  const deleteUser = useDeleteUser();
  const assign = useCreateAssignment();

  const [createOpen, createCtl] = useDisclosure(false);
  const [roleTarget, setRoleTarget] = useState<User | null>(null);

  const orgOptions = (orgs ?? []).map((o) => ({ value: o.id, label: o.name }));
  const orgRoleOptions = (roles ?? [])
    .filter((r) => r.scope === "org")
    .map((r) => ({ value: r.id, label: r.name }));

  const userForm = useForm({
    initialValues: { email: "", password: "", full_name: "", organization_id: "" },
    validate: {
      email: (v) => (v.includes("@") ? null : "Email inválido"),
      password: (v) => (v.length >= 8 ? null : "Mínimo 8 caracteres"),
      organization_id: (v) => (v ? null : "Selecciona una organización"),
    },
  });

  const roleForm = useForm({ initialValues: { role_id: "" } });

  async function onCreate(values: typeof userForm.values) {
    try {
      await createUser.mutateAsync({
        email: values.email,
        password: values.password,
        full_name: values.full_name || undefined,
        organization_id: values.organization_id,
      });
      notifications.show({ color: "green", message: "Usuario creado" });
      userForm.reset();
      createCtl.close();
    } catch (e) {
      notifications.show({ color: "red", message: apiError(e) });
    }
  }

  async function onAssign(values: { role_id: string }) {
    if (!roleTarget?.organization_id) return;
    try {
      await assign.mutateAsync({
        user_id: roleTarget.id,
        role_id: values.role_id,
        scope: "org",
        organization_id: roleTarget.organization_id,
      });
      notifications.show({ color: "green", message: "Rol asignado" });
      roleForm.reset();
      setRoleTarget(null);
    } catch (e) {
      notifications.show({ color: "red", message: apiError(e) });
    }
  }

  async function onDelete(u: User) {
    if (!confirm(`¿Eliminar al usuario "${u.email}"?`)) return;
    try {
      await deleteUser.mutateAsync(u.id);
      notifications.show({ color: "green", message: "Usuario eliminado" });
    } catch (e) {
      notifications.show({ color: "red", message: apiError(e) });
    }
  }

  const orgName = (id: string | null) =>
    orgs?.find((o) => o.id === id)?.name ?? (id ? "—" : "Plataforma");

  return (
    <Stack>
      <Group justify="space-between">
        <Title order={2}>Usuarios</Title>
        {can("org.manage_members") && (
          <Button leftSection={<IconPlus size={16} />} onClick={createCtl.open}>
            Nuevo usuario
          </Button>
        )}
      </Group>

      {isLoading ? (
        <Loader />
      ) : !users || users.length === 0 ? (
        <Text c="dimmed">No hay usuarios visibles.</Text>
      ) : (
        <Table striped highlightOnHover>
          <Table.Thead>
            <Table.Tr>
              <Table.Th>Email</Table.Th>
              <Table.Th>Nombre</Table.Th>
              <Table.Th>Organización</Table.Th>
              <Table.Th>Tipo</Table.Th>
              <Table.Th />
            </Table.Tr>
          </Table.Thead>
          <Table.Tbody>
            {users.map((u) => (
              <Table.Tr key={u.id}>
                <Table.Td>{u.email}</Table.Td>
                <Table.Td>{u.full_name ?? "—"}</Table.Td>
                <Table.Td>{orgName(u.organization_id)}</Table.Td>
                <Table.Td>
                  {u.is_superuser ? (
                    <Badge color="grape">superuser</Badge>
                  ) : (
                    <Badge color="blue" variant="light">
                      usuario
                    </Badge>
                  )}
                </Table.Td>
                <Table.Td>
                  <Group gap="xs" justify="flex-end">
                    {can("org.manage_roles") && u.organization_id && (
                      <Tooltip label="Asignar rol">
                        <ActionIcon
                          variant="subtle"
                          onClick={() => setRoleTarget(u)}
                        >
                          <IconShield size={16} />
                        </ActionIcon>
                      </Tooltip>
                    )}
                    {can("org.manage_members") && (
                      <ActionIcon color="red" variant="subtle" onClick={() => onDelete(u)}>
                        <IconTrash size={16} />
                      </ActionIcon>
                    )}
                  </Group>
                </Table.Td>
              </Table.Tr>
            ))}
          </Table.Tbody>
        </Table>
      )}

      {/* Crear usuario */}
      <Modal opened={createOpen} onClose={createCtl.close} title="Nuevo usuario">
        <form onSubmit={userForm.onSubmit(onCreate)}>
          <Stack>
            <TextInput label="Email" required {...userForm.getInputProps("email")} />
            <TextInput label="Nombre completo" {...userForm.getInputProps("full_name")} />
            <PasswordInput
              label="Contraseña"
              required
              {...userForm.getInputProps("password")}
            />
            <Select
              label="Organización"
              data={orgOptions}
              required
              {...userForm.getInputProps("organization_id")}
            />
            <Button type="submit" loading={createUser.isPending}>
              Crear
            </Button>
          </Stack>
        </form>
      </Modal>

      {/* Asignar rol */}
      <Modal
        opened={!!roleTarget}
        onClose={() => setRoleTarget(null)}
        title={`Asignar rol a ${roleTarget?.email ?? ""}`}
      >
        <form onSubmit={roleForm.onSubmit(onAssign)}>
          <Stack>
            <Text size="sm" c="dimmed">
              Scope: organización «{orgName(roleTarget?.organization_id ?? null)}»
            </Text>
            <Select
              label="Rol"
              data={orgRoleOptions}
              required
              {...roleForm.getInputProps("role_id")}
            />
            <Button type="submit" loading={assign.isPending}>
              Asignar
            </Button>
          </Stack>
        </form>
      </Modal>
    </Stack>
  );
}
