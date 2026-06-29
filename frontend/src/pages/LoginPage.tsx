import {
  Button,
  Card,
  Center,
  PasswordInput,
  Stack,
  Text,
  TextInput,
  Title,
} from "@mantine/core";
import { useForm } from "@mantine/form";
import { notifications } from "@mantine/notifications";
import { useState } from "react";
import { useNavigate } from "react-router-dom";

import { useAuth } from "../auth/AuthContext";

export function LoginPage() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const [loading, setLoading] = useState(false);
  const form = useForm({
    initialValues: { email: "", password: "" },
    validate: {
      email: (v) => (v.length > 2 ? null : "Email requerido"),
      password: (v) => (v.length > 0 ? null : "Contraseña requerida"),
    },
  });

  async function onSubmit(values: { email: string; password: string }) {
    setLoading(true);
    try {
      await login(values.email, values.password);
      navigate("/");
    } catch {
      notifications.show({ color: "red", message: "Credenciales incorrectas" });
    } finally {
      setLoading(false);
    }
  }

  return (
    <Center h="100vh">
      <Card shadow="md" padding="xl" radius="md" w={380} withBorder>
        <Stack>
          <div>
            <Title order={3}>Proxmox Cloud</Title>
            <Text size="sm" c="dimmed">
              Inicia sesión en tu panel
            </Text>
          </div>
          <form onSubmit={form.onSubmit(onSubmit)}>
            <Stack>
              <TextInput
                label="Email"
                placeholder="tu@empresa.com"
                {...form.getInputProps("email")}
              />
              <PasswordInput
                label="Contraseña"
                placeholder="••••••••"
                {...form.getInputProps("password")}
              />
              <Button type="submit" loading={loading} fullWidth mt="sm">
                Entrar
              </Button>
            </Stack>
          </form>
        </Stack>
      </Card>
    </Center>
  );
}
