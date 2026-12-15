import { lazy, Suspense, type ReactNode } from "react";
import { BrowserRouter, Navigate, Route, Routes, useLocation } from "react-router-dom";
import { ConsentProvider } from "@/components/Consent";
import AppLayout from "@/components/Layout";
import { Spinner, ToastProvider } from "@/components/ui";
import { AuthProvider, homeFor, useAuth } from "@/lib/auth";
import { I18nProvider } from "@/lib/i18n";
import type { Role } from "@/lib/types";

const Landing = lazy(() => import("@/pages/Landing"));
const Login = lazy(() => import("@/pages/auth/Login"));
const Register = lazy(() => import("@/pages/auth/Register"));
const VerifyEmail = lazy(() => import("@/pages/auth/VerifyEmail"));
const ForgotPassword = lazy(() => import("@/pages/auth/ForgotPassword"));
const ResetPassword = lazy(() => import("@/pages/auth/ResetPassword"));
const Dashboard = lazy(() => import("@/pages/app/Dashboard"));
const Assistant = lazy(() => import("@/pages/app/Assistant"));
const Complaints = lazy(() => import("@/pages/app/Complaints"));
const ComplaintForm = lazy(() => import("@/pages/app/ComplaintForm"));
const ComplaintDetail = lazy(() => import("@/pages/app/ComplaintDetail"));
const Directory = lazy(() => import("@/pages/app/Directory"));
const Cases = lazy(() => import("@/pages/app/Cases"));
const CaseWorkspace = lazy(() => import("@/pages/app/CaseWorkspace"));
const ReportPrint = lazy(() => import("@/pages/app/ReportPrint"));
const Documents = lazy(() => import("@/pages/app/Documents"));
const Consultations = lazy(() => import("@/pages/app/Consultations"));
const Notifications = lazy(() => import("@/pages/app/Notifications"));
const Drafts = lazy(() => import("@/pages/app/Drafts"));
const Analytics = lazy(() => import("@/pages/app/Analytics"));
const Profile = lazy(() => import("@/pages/app/Profile"));
const OfficerQueue = lazy(() => import("@/pages/officer/OfficerQueue"));
const OfficerComplaint = lazy(() => import("@/pages/officer/OfficerComplaint"));
const ProDashboard = lazy(() => import("@/pages/professional/ProDashboard"));
const AdminOverview = lazy(() => import("@/pages/admin/AdminOverview"));
const AdminComplaints = lazy(() => import("@/pages/admin/AdminComplaints"));
const AdminUsers = lazy(() => import("@/pages/admin/AdminUsers"));
const AdminProfessionals = lazy(() => import("@/pages/admin/AdminProfessionals"));
const AdminKnowledge = lazy(() => import("@/pages/admin/AdminKnowledge"));
const AdminAI = lazy(() => import("@/pages/admin/AdminAI"));
const AdminAudit = lazy(() => import("@/pages/admin/AdminAudit"));

const Fallback = () => <div className="grid min-h-[50vh] place-items-center text-teal-300"><Spinner size={28} /></div>;

function RequireAuth({ children, roles }: { children: ReactNode; roles?: Role[] }) {
  const { user, loading } = useAuth();
  const loc = useLocation();
  if (loading) return <Fallback />;
  if (!user) return <Navigate to={`/login?next=${encodeURIComponent(loc.pathname)}`} replace />;
  if (roles && !roles.includes(user.role)) return <Navigate to={homeFor(user.role)} replace />;
  return <>{children}</>;
}

function HomeRedirect() {
  const { user } = useAuth();
  return user?.role && user.role !== "citizen" ? <Navigate to={homeFor(user.role)} replace /> : <Dashboard />;
}

const C: Role[] = ["citizen", "legal_professional"];

export default function App() {
  return (
    <I18nProvider>
      <AuthProvider>
        <ToastProvider>
          <ConsentProvider>
            <BrowserRouter>
              <Suspense fallback={<Fallback />}>
                <Routes>
                  <Route path="/" element={<Landing />} />
                  <Route path="/login" element={<Login />} />
                  <Route path="/register" element={<Register />} />
                  <Route path="/verify-email" element={<VerifyEmail />} />
                  <Route path="/forgot-password" element={<ForgotPassword />} />
                  <Route path="/reset-password" element={<ResetPassword />} />
                  <Route path="/app/cases/:id/print" element={<RequireAuth><ReportPrint /></RequireAuth>} />
                  <Route path="/app" element={<RequireAuth><AppLayout /></RequireAuth>}>
                    <Route index element={<HomeRedirect />} />
                    <Route path="assistant" element={<RequireAuth roles={C}><Assistant /></RequireAuth>} />
                    <Route path="complaints" element={<Complaints />} />
                    <Route path="complaints/new" element={<ComplaintForm />} />
                    <Route path="complaints/:id/edit" element={<ComplaintForm />} />
                    <Route path="complaints/:id" element={<ComplaintDetail />} />
                    <Route path="directory" element={<Directory />} />
                    <Route path="cases" element={<RequireAuth roles={C}><Cases /></RequireAuth>} />
                    <Route path="cases/:id" element={<CaseWorkspace />} />
                    <Route path="documents" element={<RequireAuth roles={C}><Documents /></RequireAuth>} />
                    <Route path="consultations" element={<RequireAuth roles={C}><Consultations /></RequireAuth>} />
                    <Route path="drafts" element={<RequireAuth roles={C}><Drafts /></RequireAuth>} />
                    <Route path="analytics" element={<Analytics />} />
                    <Route path="notifications" element={<Notifications />} />
                    <Route path="profile" element={<Profile />} />
                    <Route path="officer" element={<RequireAuth roles={["complaint_officer"]}><OfficerQueue /></RequireAuth>} />
                    <Route path="officer/complaints/:id" element={<RequireAuth roles={["complaint_officer"]}><OfficerComplaint /></RequireAuth>} />
                    <Route path="professional" element={<RequireAuth roles={["legal_professional"]}><ProDashboard /></RequireAuth>} />
                    <Route path="professional/cases/:id" element={<RequireAuth roles={["legal_professional"]}><CaseWorkspace /></RequireAuth>} />
                    <Route path="admin" element={<RequireAuth roles={["administrator"]}><AdminOverview /></RequireAuth>} />
                    <Route path="admin/complaints" element={<RequireAuth roles={["administrator"]}><AdminComplaints /></RequireAuth>} />
                    <Route path="admin/users" element={<RequireAuth roles={["administrator"]}><AdminUsers /></RequireAuth>} />
                    <Route path="admin/professionals" element={<RequireAuth roles={["administrator"]}><AdminProfessionals /></RequireAuth>} />
                    <Route path="admin/knowledge" element={<RequireAuth roles={["administrator"]}><AdminKnowledge /></RequireAuth>} />
                    <Route path="admin/ai" element={<RequireAuth roles={["administrator"]}><AdminAI /></RequireAuth>} />
                    <Route path="admin/audit" element={<RequireAuth roles={["administrator"]}><AdminAudit /></RequireAuth>} />
                  </Route>
                  <Route path="*" element={<Navigate to="/" replace />} />
                </Routes>
              </Suspense>
            </BrowserRouter>
          </ConsentProvider>
        </ToastProvider>
      </AuthProvider>
    </I18nProvider>
  );
}
