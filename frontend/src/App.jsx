import React from "react";
import { Navigate, Route, Routes } from "react-router-dom";
import HomePage from "@/pages/HomePage";
import LoginPage from "@/pages/LoginPage";
import Dashboard from "@/pages/Dashboard";
import Cases from "@/pages/Cases";
import Clients from "@/pages/Clients";
import Documents from "@/pages/Documents";
import Messages from "@/pages/Messages";
import Leads from "@/pages/Leads";
import NeedsAssigning from "@/pages/NeedsAssigning";
import TextsPage from "@/pages/TextsPage";
import UploadPage from "@/pages/UploadPage";
import Settings from "@/pages/Settings";
import AzureCallback from './pages/AzureCallback'
import SmsLandingPage from './pages/SmsLandingPage'
import CaseDetail from '@/pages/CaseDetail'
import CreateCase from '@/pages/CreateCase'
import AdminDashboard from "@/pages/AdminDashboard";
import InviteAcceptPage from "@/pages/InviteAcceptPage";
import { Toaster } from "sonner";
import { RequireAuth, RequireRole } from "@/components/auth/RouteGuards";

const DevLeadsDataGate = import.meta.env.DEV
  ? React.lazy(() => import("@/dev/LeadsStressToggle"))
  : null;

function LeadsRoute() {
  if (!DevLeadsDataGate) return <Leads />;
  return (
    <React.Suspense fallback={<Leads />}>
      <DevLeadsDataGate>{(mode) => <Leads key={mode} />}</DevLeadsDataGate>
    </React.Suspense>
  );
}

export default function App() {
  const personnelRoles = ["lawyer", "accounting", "other", "case manager", "admin"];

  return (
    <>
      <Routes>
        <Route path="/" element={<Navigate to="/login" replace />} />
        <Route path="/home" element={<HomePage />} />
        <Route path="/login" element={<LoginPage />} />
        <Route path="/invite" element={<InviteAcceptPage />} />
        <Route path="/dashboard" element={<RequireAuth><Dashboard /></RequireAuth>} />
        <Route path="/settings/:pane?" element={<RequireAuth><Settings /></RequireAuth>} />
        <Route path="/admin-settings" element={<Navigate to="/settings/documents" replace />} />
        <Route path="/cases" element={<RequireAuth><Cases /></RequireAuth>} />
        <Route path="/clients" element={<RequireRole allowedRoles={personnelRoles}><Clients /></RequireRole>} />
        <Route path="/contacts" element={<Navigate to="/clients" replace />} />
        <Route path="/documents" element={<RequireAuth><Documents /></RequireAuth>} />
        <Route path="/messages" element={<RequireAuth><Messages /></RequireAuth>} />
        <Route path="/leads" element={<RequireRole allowedRoles={personnelRoles}><LeadsRoute /></RequireRole>} />
        <Route path="/needs-assigning" element={<RequireRole allowedRoles={personnelRoles}><NeedsAssigning /></RequireRole>} />
        <Route path="/texts/:id" element={<RequireRole allowedRoles={personnelRoles}><TextsPage /></RequireRole>} />
        {/* The old SMS inbox; its texts now live in conversations. */}
        <Route path="/case-inbox" element={<Navigate to="/needs-assigning" replace />} />
        <Route path="/auth/callback" element={<AzureCallback />} />
        <Route path="/requests/:token" element={<SmsLandingPage />} />
        {/* Document request links texted to leads (no login; the link is the key). */}
        <Route path="/u/:token" element={<UploadPage />} />
        <Route path="/cases/:id" element={<RequireAuth><CaseDetail /></RequireAuth>} />
        <Route path="/createcase" element={<RequireRole allowedRoles={personnelRoles}><CreateCase /></RequireRole>} />
        <Route path="/admin-dashboard" element={<RequireRole allowedRoles={personnelRoles}><AdminDashboard /></RequireRole>} />
      </Routes>
      <Toaster richColors position="top-center" />
    </>
  );
}
