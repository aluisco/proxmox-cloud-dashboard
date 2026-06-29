import {
  ActionIcon,
  Alert,
  Button,
  Code,
  CopyButton,
  Group,
  Loader,
  Modal,
  Select,
  Stack,
  Table,
  Text,
  Textarea,
  TextInput,
  Title,
} from "@mantine/core";
import { useForm } from "@mantine/form";
import { useDisclosure } from "@mantine/hooks";
import { notifications } from "@mantine/notifications";
import { IconDownload, IconKey, IconPlus, IconTrash, IconWand } from "@tabler/icons-react";
import { useEffect, useState } from "react";

import {
  useDeleteSshKey,
  useGenerateSshKey,
  useOrganizations,
  useProjects,
  useSshKeys,
  useUploadSshKey,
} from "../api/hooks";
import { useAuth } from "../auth/AuthContext";
import { apiError } from "../utils/errors";

export function SshKeysPage() {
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
      if (!projectId || !projects.find((p) => p.id === projectId)) setProjectId(projects[0].id);
    } else setProjectId(null);
  }, [projects]); // eslint-disable-line react-hooks/exhaustive-deps

  const { data: keys, isLoading } = useSshKeys(projectId ?? undefined);
  const upload = useUploadSshKey();
  const generate = useGenerateSshKey();
  const del = useDeleteSshKey();

  const [uploadOpen, uploadCtl] = useDisclosure(false);
  const [genOpen, genCtl] = useDisclosure(false);
  const [privateKey, setPrivateKey] = useState<{ name: string; pem: string } | null>(null);

  const uploadForm = useForm({ initialValues: { name: "", public_key: "" } });
  const genForm = useForm({ initialValues: { name: "", key_type: "ed25519" } });

  function downloadPem(name: string, content: string) {
    const blob = new Blob([content], { type: "application/x-pem-file" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${name}.pem`;
    a.click();
    URL.revokeObjectURL(url);
  }

  async function onUpload(v: typeof uploadForm.values) {
    if (!projectId) return;
    try {
      await upload.mutateAsync({ project_id: projectId, name: v.name, public_key: v.public_key });
      notifications.show({ color: "green", message: "Llave añadida" });
      uploadForm.reset();
      uploadCtl.close();
    } catch (e) {
      notifications.show({ color: "red", message: apiError(e) });
    }
  }

  async function onGenerate(v: typeof genForm.values) {
    if (!projectId) return;
    try {
      const k = await generate.mutateAsync({ project_id: projectId, name: v.name, key_type: v.key_type });
      genForm.reset();
      genCtl.close();
      setPrivateKey({ name: k.name, pem: k.private_key });
    } catch (e) {
      notifications.show({ color: "red", message: apiError(e) });
    }
  }

  async function onDelete(id: string, name: string) {
    if (!confirm(`¿Eliminar la llave "${name}"?`)) return;
    try {
      await del.mutateAsync(id);
      notifications.show({ color: "green", message: "Llave eliminada" });
    } catch (e) {
      notifications.show({ color: "red", message: apiError(e) });
    }
  }

  const orgOptions = (orgs ?? []).map((o) => ({ value: o.id, label: o.name }));
  const projectOptions = (projects ?? []).map((p) => ({ value: p.id, label: p.name }));

  return (
    <Stack>
      <Group justify="space-between">
        <Title order={2}>Llaves SSH</Title>
        {can("sshkey.manage") && projectId && (
          <Group>
            <Button variant="default" leftSection={<IconWand size={16} />} onClick={genCtl.open}>
              Generar par
            </Button>
            <Button leftSection={<IconPlus size={16} />} onClick={uploadCtl.open}>
              Subir clave
            </Button>
          </Group>
        )}
      </Group>

      <Group align="flex-end">
        <Select label="Organización" data={orgOptions} value={orgId}
          onChange={(v) => { setOrgId(v); setProjectId(null); }} maw={260} allowDeselect={false} />
        <Select label="Proyecto" data={projectOptions} value={projectId} onChange={setProjectId}
          maw={260} allowDeselect={false} disabled={projectOptions.length === 0}
          placeholder={projectOptions.length === 0 ? "Sin proyectos" : undefined} />
      </Group>

      {!projectId ? (
        <Text c="dimmed">Selecciona un proyecto.</Text>
      ) : isLoading ? (
        <Loader />
      ) : !keys || keys.length === 0 ? (
        <Text c="dimmed">Este proyecto no tiene llaves SSH. Genera o sube una.</Text>
      ) : (
        <Table striped highlightOnHover>
          <Table.Thead>
            <Table.Tr>
              <Table.Th>Nombre</Table.Th>
              <Table.Th>Fingerprint</Table.Th>
              <Table.Th />
            </Table.Tr>
          </Table.Thead>
          <Table.Tbody>
            {keys.map((k) => (
              <Table.Tr key={k.id}>
                <Table.Td>
                  <Group gap="xs">
                    <IconKey size={16} />
                    {k.name}
                  </Group>
                </Table.Td>
                <Table.Td>
                  <Code>{k.fingerprint}</Code>
                </Table.Td>
                <Table.Td>
                  {can("sshkey.manage") && (
                    <ActionIcon color="red" variant="subtle" onClick={() => onDelete(k.id, k.name)}>
                      <IconTrash size={16} />
                    </ActionIcon>
                  )}
                </Table.Td>
              </Table.Tr>
            ))}
          </Table.Tbody>
        </Table>
      )}

      <Modal opened={uploadOpen} onClose={uploadCtl.close} title="Subir clave pública">
        <form onSubmit={uploadForm.onSubmit(onUpload)}>
          <Stack>
            <TextInput label="Nombre" required {...uploadForm.getInputProps("name")} />
            <Textarea label="Clave pública (OpenSSH)" placeholder="ssh-ed25519 AAAA..." required
              autosize minRows={3} {...uploadForm.getInputProps("public_key")} />
            <Button type="submit" loading={upload.isPending}>Añadir</Button>
          </Stack>
        </form>
      </Modal>

      <Modal opened={genOpen} onClose={genCtl.close} title="Generar par de llaves">
        <form onSubmit={genForm.onSubmit(onGenerate)}>
          <Stack>
            <Text size="sm" c="dimmed">
              La clave privada se mostrará UNA sola vez; descárgala o cópiala.
            </Text>
            <TextInput label="Nombre" required {...genForm.getInputProps("name")} />
            <Select
              label="Tipo de llave"
              data={[
                { value: "ed25519", label: "Ed25519 (recomendada, moderna)" },
                { value: "rsa", label: "RSA 4096 (máxima compatibilidad)" },
              ]}
              allowDeselect={false}
              {...genForm.getInputProps("key_type")}
            />
            <Button type="submit" loading={generate.isPending}>Generar</Button>
          </Stack>
        </form>
      </Modal>

      <Modal
        opened={!!privateKey}
        onClose={() => setPrivateKey(null)}
        title={`Clave privada de "${privateKey?.name}"`}
        size="lg"
      >
        <Stack>
          <Alert color="orange" title="Guárdala ahora">
            Esta clave privada NO se vuelve a mostrar ni se almacena. Cópiala y guárdala en un
            lugar seguro.
          </Alert>
          <Code block>{privateKey?.pem}</Code>
          <Group justify="flex-end">
            <Button
              variant="light"
              leftSection={<IconDownload size={16} />}
              onClick={() => privateKey && downloadPem(privateKey.name, privateKey.pem)}
            >
              Descargar .pem
            </Button>
            <CopyButton value={privateKey?.pem ?? ""}>
              {({ copied, copy }) => (
                <Button color={copied ? "teal" : "blue"} onClick={copy}>
                  {copied ? "Copiada" : "Copiar"}
                </Button>
              )}
            </CopyButton>
            <Button variant="default" onClick={() => setPrivateKey(null)}>
              Cerrar
            </Button>
          </Group>
        </Stack>
      </Modal>
    </Stack>
  );
}
