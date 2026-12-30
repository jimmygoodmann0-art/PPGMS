import { Navigate, Route, Routes, useLocation } from "react-router-dom";
import { useAuth } from "./auth/AuthContext";
import { Layout } from "./components/Layout";
import { Loading } from "./components/ui";
import { Dashboard } from "./pages/Dashboard";
import { ForcedPassword, MfaEnrol } from "./pages/Enrol";
import { Login } from "./pages/Login";
import { Setup } from "./pages/Setup";
import { ResetPassword } from "./pages/Reset";
import { ForgotPassword } from "./pages/ForgotPassword";
import { RecoverMfa } from "./pages/RecoverMfa";
import { Verify } from "./pages/Verify";
import { RollCall } from "./pages/RollCall";
import { lazyPage } from "./lib/lazyPage";

// Sign-in, the dashboard and the roll call come with the app (the roll call must open on a weak signal); every other page is
// fetched the first time it is opened, so the app starts faster on a slow connection.
const AuditLog = lazyPage(() => import("./pages/AuditLog"), "AuditLog");
const Account = lazyPage(() => import("./pages/Account"), "Account");
const Attendance = lazyPage(() => import("./pages/Attendance"), "Attendance");
const Ammunition = lazyPage(() => import("./pages/Ammunition"), "Ammunition");
const Weapons = lazyPage(() => import("./pages/Weapons"), "Weapons");
const Inventories = lazyPage(() => import("./pages/Inventories"), "Inventories");
const Ppe = lazyPage(() => import("./pages/Ppe"), "Ppe");
const VehicleDetail = lazyPage(() => import("./pages/Vehicles"), "VehicleDetail");
const VehicleTracking = lazyPage(() => import("./pages/VehicleTracking"), "VehicleTracking");
const VehiclesEntry = lazyPage(() => import("./pages/VehiclesEntry"), "VehiclesEntry");
const Equipment = lazyPage(() => import("./pages/Equipment"), "Equipment");
const EquipmentDetail = lazyPage(() => import("./pages/Equipment"), "EquipmentDetail");
const VehicleLog = lazyPage(() => import("./pages/VehicleLog"), "VehicleLog");
const Leave = lazyPage(() => import("./pages/Leave"), "Leave");
const Promotion = lazyPage(() => import("./pages/Promotion"), "Promotion");
const Fitness = lazyPage(() => import("./pages/Fitness"), "Fitness");
const Credentials = lazyPage(() => import("./pages/Credentials"), "Credentials");
const CredentialView = lazyPage(() => import("./pages/CredentialView"), "CredentialView");
const Schedules = lazyPage(() => import("./pages/Schedules"), "Schedules");
const DueSoon = lazyPage(() => import("./pages/DueSoon"), "DueSoon");
const SystemHealth = lazyPage(() => import("./pages/SystemHealth"), "SystemHealth");
const PersonnelReport = lazyPage(() => import("./pages/PersonnelReport"), "PersonnelReport");
const Holdings = lazyPage(() => import("./pages/Holdings"), "Holdings");
const AmmoAccountability = lazyPage(() => import("./pages/AmmoAccountability"), "AmmoAccountability");
const AmmoControl = lazyPage(() => import("./pages/AmmoControl"), "AmmoControl");
const Survivors = lazyPage(() => import("./pages/Survivors"), "Survivors");
const Payroll = lazyPage(() => import("./pages/Payroll"), "Payroll");
const ReportingLines = lazyPage(() => import("./pages/ReportingLines"), "ReportingLines");
const UsersBulk = lazyPage(() => import("./pages/UsersBulk"), "UsersBulk");
const AccessReview = lazyPage(() => import("./pages/AccessReview"), "AccessReview");
const PersonnelDetail = lazyPage(() => import("./pages/Personnel"), "PersonnelDetail");
const PersonnelForm = lazyPage(() => import("./pages/Personnel"), "PersonnelForm");
const PersonnelImport = lazyPage(() => import("./pages/Personnel"), "PersonnelImport");
const PersonnelList = lazyPage(() => import("./pages/Personnel"), "PersonnelList");
const AssetDetail = lazyPage(() => import("./pages/Logistics"), "AssetDetail");
const LogisticsHome = lazyPage(() => import("./pages/Logistics"), "LogisticsHome");
const ReconDetail = lazyPage(() => import("./pages/Logistics"), "ReconDetail");
const StockDetail = lazyPage(() => import("./pages/Logistics"), "StockDetail");
const TrainingHome = lazyPage(() => import("./pages/Training"), "TrainingHome");
const TrainingRecordDetail = lazyPage(() => import("./pages/Training"), "TrainingRecordDetail");
const Notifications = lazyPage(() => import("./pages/Notifications"), "Notifications");
const CrossSearch = lazyPage(() => import("./pages/CrossSearch"), "CrossSearch");
const ReportDetail = lazyPage(() => import("./pages/Reports"), "ReportDetail");
const ReportForm = lazyPage(() => import("./pages/Reports"), "ReportForm");
const ReportList = lazyPage(() => import("./pages/Reports"), "ReportList");
const Summary = lazyPage(() => import("./pages/Summary"), "Summary");
const Organization = lazyPage(() => import("./pages/Organization"), "Organization");
const Structure = lazyPage(() => import("./pages/Structure"), "Structure");
const Institutions = lazyPage(() => import("./pages/Institutions"), "Institutions");
const Ranks = lazyPage(() => import("./pages/Ranks"), "Ranks");
const Presence = lazyPage(() => import("./pages/Presence"), "Presence");
const ScannedCard = lazyPage(() => import("./pages/Presence"), "ScannedCard");
const HorinRoster = lazyPage(() => import("./pages/HorinRoster"), "HorinRoster");
const Analytics = lazyPage(() => import("./pages/Analytics"), "Analytics");
const Integrations = lazyPage(() => import("./pages/Integrations"), "Integrations");
const FoodStores = lazyPage(() => import("./pages/FoodStores"), "FoodStores");
const UnitOverview = lazyPage(() => import("./pages/UnitOverview"), "UnitOverview");
const UnitsHome = lazyPage(() => import("./pages/UnitOverview"), "UnitsHome");
const ChangeRequests = lazyPage(() => import("./pages/ChangeRequests"), "ChangeRequests");
const Tasks = lazyPage(() => import("./pages/Tasks"), "Tasks");
const DepartmentProfile = lazyPage(() => import("./pages/DepartmentProfile"), "DepartmentProfile");
const OrgSettings = lazyPage(() => import("./pages/OrgSettings"), "OrgSettings");
const OrgTree = lazyPage(() => import("./pages/OrgTree"), "OrgTree");
const MyRecord = lazyPage(() => import("./pages/MyRecord"), "MyRecord");
const StructureChanges = lazyPage(() => import("./pages/StructureChanges"), "StructureChanges");
const UserDetail = lazyPage(() => import("./pages/Users"), "UserDetail");
const Users = lazyPage(() => import("./pages/Users"), "Users");

export default function App() {
  const { me, loading } = useAuth();
  const location = useLocation();
  // the public check that a scanned QR code opens: no sign-in, so it comes before every sign-in step
  if (location.pathname.startsWith("/verify/")) return <Routes><Route path="verify/:code" element={<Verify />} /></Routes>;
  if (loading) return <main><Loading /></main>;
  if (!me) {
    if (location.pathname === "/reset") return <ResetPassword />;
    if (location.pathname === "/forgot") return <ForgotPassword />;
    if (location.pathname === "/setup") return <Setup />;
    if (location.pathname === "/recover") return <RecoverMfa />;
    return <Login />;
  }
  if (me.restrictions.includes("password_change")) return <ForcedPassword />;
  if (me.restrictions.includes("mfa_enrollment")) return <MfaEnrol />;
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<Dashboard />} />
        <Route path="organization" element={<Organization />} />
        <Route path="structure" element={<Structure />} />
        <Route path="units" element={<UnitsHome />} />
        <Route path="units/:id" element={<UnitOverview />} />
        <Route path="units/:id/departments/:deptId" element={<DepartmentProfile />} />
        <Route path="org-settings" element={<OrgSettings />} />
        <Route path="change-requests" element={<ChangeRequests />} />
        <Route path="tasks" element={<Tasks />} />
        <Route path="food" element={<FoodStores />} />
        <Route path="institutions" element={<Institutions />} />
        <Route path="tree" element={<OrgTree />} />
        <Route path="structure-changes" element={<StructureChanges />} />
        <Route path="analytics" element={<Analytics />} />
        <Route path="integrations" element={<Integrations />} />
        <Route path="my-record" element={<MyRecord />} />
        <Route path="personnel" element={<PersonnelList />} />
        <Route path="personnel/new" element={<PersonnelForm />} />
        <Route path="personnel/import" element={<PersonnelImport />} />
        <Route path="attendance" element={<Attendance />} />
        <Route path="weapons" element={<Weapons />} />
        <Route path="inventories" element={<Inventories />} />
        <Route path="vehicles" element={<VehiclesEntry />} />
        <Route path="vehicles/:id" element={<VehicleDetail />} />
        <Route path="vehicle-log" element={<VehicleLog />} />
        <Route path="vehicle-tracking" element={<VehicleTracking />} />
        <Route path="leave" element={<Leave />} />
        <Route path="promotion" element={<Promotion />} />
        <Route path="fitness" element={<Fitness />} />
        <Route path="credentials" element={<Credentials />} />
        <Route path="credentials/:id" element={<CredentialView />} />
        <Route path="schedules" element={<Schedules />} />
        <Route path="due-soon" element={<DueSoon />} />
        <Route path="system-health" element={<SystemHealth />} />
        <Route path="personnel-report" element={<PersonnelReport />} />
        <Route path="equipment" element={<Equipment />} />
        <Route path="equipment/:id" element={<EquipmentDetail />} />
        <Route path="holdings" element={<Holdings />} />
        <Route path="accountability" element={<AmmoAccountability />} />
        <Route path="ammo-control" element={<AmmoControl />} />
        <Route path="survivors" element={<Survivors />} />
        <Route path="payroll" element={<Payroll />} />
        <Route path="ammunition" element={<Ammunition />} />
        <Route path="ppe" element={<Ppe />} />
        <Route path="personnel/reporting-lines" element={<ReportingLines />} />
        <Route path="personnel/:id" element={<PersonnelDetail />} />
        <Route path="search" element={<CrossSearch />} />
        <Route path="combined" element={<Navigate to="/reports" replace />} />
        <Route path="reports" element={<ReportList />} />
        <Route path="reports/new" element={<ReportForm />} />
        <Route path="reports/:id/edit" element={<ReportForm />} />
        <Route path="reports/:id" element={<ReportDetail />} />
        <Route path="summary" element={<Summary />} />
        <Route path="notifications" element={<Notifications />} />
        <Route path="account" element={<Account />} />
        <Route path="logistics" element={<LogisticsHome />} />
        <Route path="logistics/stock/:id" element={<StockDetail />} />
        <Route path="logistics/assets/:id" element={<AssetDetail />} />
        <Route path="logistics/reconciliations/:id" element={<ReconDetail />} />
        <Route path="training" element={<TrainingHome />} />
        <Route path="training/records/:id" element={<TrainingRecordDetail />} />
        <Route path="ranks" element={<Ranks />} />
        <Route path="roll-call" element={<RollCall />} />
        <Route path="presence" element={<Presence />} />
        <Route path="card/:token" element={<ScannedCard />} />
        <Route path="horin" element={<HorinRoster />} />
        <Route path="users" element={<Users />} />
        <Route path="users/import" element={<UsersBulk />} />
        <Route path="users/review" element={<AccessReview />} />
        <Route path="users/:id" element={<UserDetail />} />
        <Route path="audit" element={<AuditLog />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  );
}
