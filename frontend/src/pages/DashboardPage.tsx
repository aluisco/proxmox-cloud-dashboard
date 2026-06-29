import {
  Alert,
  Badge,
  Card,
  Grid,
  Group,
  Loader,
  SimpleGrid,
  Stack,
  Text,
  Title,
} from "@mantine/core";
import { IconAlertTriangle, IconServer } from "@tabler/icons-react";

import { useInventory, useProviders } from "../api/hooks";
import { useAuth } from "../auth/AuthContext";

function StatCard({ label, value }: { label: string; value: string | number }) {
  return (
    <Card withBorder radius="md" padding="md">
      <Text size="xs" c="dimmed" tt="uppercase" fw={600}>
        {label}
      </Text>
      <Text fw={700} size="xl">
        {value}
      </Text>
    </Card>
  );
}

export function DashboardPage() {
  const { user, can } = useAuth();
  const canSeeProviders = can("provider.manage");
  const { data: providers, isLoading } = useProviders();
  const providerId = providers?.[0]?.id;
  const { data: inv } = useInventory(providerId);

  const nodes = inv?.nodes ?? [];
  const online = nodes.filter((n) => n.status === "online").length;
  const vms = (inv?.resources ?? []).filter((r) => r.type === "qemu").length;
  const cts = (inv?.resources ?? []).filter((r) => r.type === "lxc").length;
  const storages = (inv?.resources ?? []).filter((r) => r.type === "storage").length;

  return (
    <Stack>
      <div>
        <Title order={2}>Dashboard</Title>
        <Text c="dimmed" size="sm">
          Bienvenido, {user?.full_name || user?.email}
        </Text>
      </div>

      {!canSeeProviders ? (
        <Alert color="blue" title="Sin acceso a infraestructura">
          Tu rol no incluye la gestión de la infraestructura física. Verás aquí los
          recursos de tu organización cuando estén disponibles.
        </Alert>
      ) : isLoading ? (
        <Loader />
      ) : !providers || providers.length === 0 ? (
        <Alert color="yellow" title="Sin clústers registrados">
          No hay ningún Proxmox registrado todavía.
        </Alert>
      ) : (
        <>
          <Group>
            <Title order={4}>
              Clúster {inv?.cluster_name ?? providers[0].name}
            </Title>
            {inv?.ok ? (
              <Badge color="green">conectado</Badge>
            ) : (
              <Badge color="red">sin datos</Badge>
            )}
          </Group>

          {inv && !inv.ok && (
            <Alert color="red" icon={<IconAlertTriangle size={18} />}>
              {inv.error ?? "El clúster no respondió en el último ciclo."}
            </Alert>
          )}

          <SimpleGrid cols={{ base: 2, sm: 4 }}>
            <StatCard label="Nodos online" value={`${online}/${nodes.length}`} />
            <StatCard label="VMs (qemu)" value={vms} />
            <StatCard label="Contenedores" value={cts} />
            <StatCard label="Storages" value={storages} />
          </SimpleGrid>

          <Title order={4} mt="md">
            Nodos
          </Title>
          <Grid>
            {nodes.map((n) => {
              const node = n as Record<string, number | string>;
              const maxmem = Number(node.maxmem) || 0;
              const mem = Number(node.mem) || 0;
              const memPct = maxmem ? Math.round((mem / maxmem) * 100) : 0;
              const cpuPct = Math.round((Number(node.cpu) || 0) * 100);
              return (
                <Grid.Col key={String(node.node)} span={{ base: 12, sm: 6, md: 4 }}>
                  <Card withBorder radius="md" padding="md">
                    <Group justify="space-between">
                      <Group gap="xs">
                        <IconServer size={18} />
                        <Text fw={600}>{String(node.node)}</Text>
                      </Group>
                      <Badge color={node.status === "online" ? "green" : "gray"}>
                        {String(node.status)}
                      </Badge>
                    </Group>
                    <Text size="sm" c="dimmed" mt="sm">
                      CPU: {cpuPct}% · RAM: {memPct}% de{" "}
                      {Math.round(maxmem / 1024 ** 3)} GB
                    </Text>
                  </Card>
                </Grid.Col>
              );
            })}
          </Grid>
          {inv && (
            <Text size="xs" c="dimmed">
              Snapshot del caché · actualizado hace{" "}
              {Math.max(0, Math.round(Date.now() / 1000 - inv.fetched_at))} s
            </Text>
          )}
        </>
      )}
    </Stack>
  );
}
