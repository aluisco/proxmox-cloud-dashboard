import { Center, Loader } from "@mantine/core";
import { Navigate, Route, Routes } from "react-router-dom";

import { useAuth } from "./auth/AuthContext";
import { AppLayout } from "./components/AppLayout";
import { DashboardPage } from "./pages/DashboardPage";
import { LoginPage } from "./pages/LoginPage";
import { NetworksPage } from "./pages/NetworksPage";
import { OrganizationsPage } from "./pages/OrganizationsPage";
import { ConsolePage } from "./pages/ConsolePage";
import { ProjectsPage } from "./pages/ProjectsPage";
import { SshKeysPage } from "./pages/SshKeysPage";
import { UsersPage } from "./pages/UsersPage";
import { VmsPage } from "./pages/VmsPage";

export function App() {
  const { user, loading } = useAuth();

  if (loading) {
    return (
      <Center h="100vh">
        <Loader />
      </Center>
    );
  }

  return (
    <Routes>
      <Route path="/login" element={user ? <Navigate to="/" replace /> : <LoginPage />} />
      <Route element={user ? <AppLayout /> : <Navigate to="/login" replace />}>
        <Route path="/" element={<DashboardPage />} />
        <Route path="/organizations" element={<OrganizationsPage />} />
        <Route path="/projects" element={<ProjectsPage />} />
        <Route path="/networks" element={<NetworksPage />} />
        <Route path="/vms" element={<VmsPage />} />
        <Route path="/vms/:vmId/console" element={<ConsolePage />} />
        <Route path="/ssh-keys" element={<SshKeysPage />} />
        <Route path="/users" element={<UsersPage />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  );
}
