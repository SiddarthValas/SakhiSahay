import { Navigate, Route, Routes, useLocation } from "react-router-dom";
import { AppShell } from "./components/layout/AppShell";
import { ChecksPage } from "./features/checks/ChecksPage";
import { LockScreen } from "./components/privacy/LockScreen";
import { PrivacyPage } from "./features/privacy/PrivacyPage";
import { usePrivacy } from "./lib/privacy";
import { AssistantPage } from "./features/assistant/AssistantPage";
import { useAuth } from "./features/auth/AuthContext";
import { ForgotPasswordPage, LoginPage, ResetPasswordPage, SignupPage } from "./features/auth/AuthPages";
import { DashboardPage } from "./features/dashboard/DashboardPage";
import { DoctorsPage } from "./features/doctors/DoctorsPage";
import { MedicinesPage } from "./features/medicines/MedicinesPage";
import { SourcesPage } from "./features/sources/SourcesPage";
import { TrackerPage } from "./features/tracker/TrackerPage";
import { WelcomePage } from "./features/welcome/WelcomePage";
import { OnboardingPage } from "./features/onboarding/OnboardingPage";
import { isOnboarded } from "./lib/profile";

export default function App() {
  const { locked, settings, anonymous } = usePrivacy();
  const { authenticated, loading } = useAuth();
  const { pathname } = useLocation();
  // While locked nothing of the app is rendered, not even behind the lock screen.
  if (locked) return <LockScreen />;
  // Show the public welcome homepage first for logged-out visitors who haven't chosen anonymous mode yet.
  if (pathname === "/" && !loading && !authenticated && !isOnboarded() && !settings.discreet && !anonymous) {
    return <Navigate to="/welcome" replace />;
  }
  return (
    <Routes>
      <Route path="login" element={authenticated ? <Navigate to="/" replace /> : <LoginPage />} />
      <Route path="signup" element={authenticated ? <Navigate to="/" replace /> : <SignupPage />} />
      <Route path="forgot-password" element={<ForgotPasswordPage />} />
      <Route path="reset-password" element={<ResetPasswordPage />} />
      <Route path="onboarding" element={<OnboardingPage />} />
      <Route path="welcome" element={settings.discreet ? <Navigate to="/" replace /> : <WelcomePage />} />
      <Route element={<AppShell />}>
        <Route index element={<DashboardPage />} />
        <Route path="assistant" element={<AssistantPage />} />
        <Route path="tracker" element={<TrackerPage />} />
        <Route path="checks" element={<ChecksPage />} />
        <Route path="medicines" element={<MedicinesPage />} />
        <Route path="doctors" element={<DoctorsPage />} />
        <Route path="sources" element={<SourcesPage />} />
        <Route path="privacy" element={<PrivacyPage />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  );
}
