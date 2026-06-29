import { Badge, Button, Group, Stack, Text } from "@mantine/core";
import { IconArrowLeft, IconKeyboard } from "@tabler/icons-react";
import { useEffect, useRef, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import RFB from "@novnc/novnc";

import { api } from "../api/client";

export function ConsolePage() {
  const { vmId } = useParams();
  const navigate = useNavigate();
  const screenRef = useRef<HTMLDivElement>(null);
  const rfbRef = useRef<RFB | null>(null);
  const [status, setStatus] = useState<"connecting" | "connected" | "disconnected">(
    "connecting",
  );

  useEffect(() => {
    if (!screenRef.current || !vmId) return;
    let cancelled = false;
    let rfb: RFB | null = null;

    (async () => {
      // 1) Crea la sesión de consola (REST renueva el token si hace falta) y
      //    obtiene el ticket = contraseña VNC.
      let consoleId: string;
      let ticket: string;
      try {
        const { data } = await api.post(`/vms/${vmId}/console`);
        consoleId = data.console_id;
        ticket = data.ticket;
      } catch {
        if (!cancelled) setStatus("disconnected");
        return;
      }
      if (cancelled || !screenRef.current) return;

      const scheme = location.protocol === "https:" ? "wss" : "ws";
      // En Windows 'localhost' resuelve a IPv6 (::1) y el WebSocket no completa;
      // forzamos IPv4 que sí funciona. En otro host se respeta tal cual.
      const hostname = location.hostname === "localhost" ? "127.0.0.1" : location.hostname;
      const host = location.port ? `${hostname}:${location.port}` : hostname;
      const url = `${scheme}://${host}/api/v1/vms/${vmId}/console/ws?console_id=${consoleId}`;

      rfb = new RFB(screenRef.current, url, { credentials: { password: ticket } });
      rfb.scaleViewport = true;
      rfb.focusOnClick = true;
      rfb.viewOnly = false;
      rfb.addEventListener("connect", () => {
        setStatus("connected");
        rfb?.focus(); // foco para que el teclado vaya a la VM
      });
      rfb.addEventListener("disconnect", () => setStatus("disconnected"));
      rfb.addEventListener("credentialsrequired", () =>
        rfb?.sendCredentials({ password: ticket }),
      );
      rfbRef.current = rfb;
    })();

    return () => {
      cancelled = true;
      try {
        rfb?.disconnect();
      } catch {
        /* noop */
      }
      rfbRef.current = null;
    };
  }, [vmId]);

  const statusBadge = {
    connecting: <Badge color="yellow">Conectando…</Badge>,
    connected: <Badge color="green">Conectado</Badge>,
    disconnected: <Badge color="red">Desconectado</Badge>,
  }[status];

  return (
    <Stack gap="sm" h="calc(100vh - 88px)">
      <Group justify="space-between">
        <Group>
          <Button
            variant="default"
            size="xs"
            leftSection={<IconArrowLeft size={14} />}
            onClick={() => navigate("/vms")}
          >
            Volver
          </Button>
          <Text fw={600}>Consola</Text>
          {statusBadge}
        </Group>
        <Button
          variant="default"
          size="xs"
          leftSection={<IconKeyboard size={14} />}
          onClick={() => rfbRef.current?.sendCtrlAltDel()}
        >
          Ctrl+Alt+Supr
        </Button>
      </Group>
      <div
        ref={screenRef}
        style={{ flex: 1, background: "#000", borderRadius: 8, overflow: "hidden" }}
      />
    </Stack>
  );
}
