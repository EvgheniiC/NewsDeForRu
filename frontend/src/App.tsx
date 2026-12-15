import { Navigate, Outlet, Route, Routes, useLocation } from "react-router-dom";
import { useAuth } from "./context/AuthContext";
import { useDocumentHead } from "./hooks/useDocumentHead";
import { isMaintenanceExemptPath, isMaintenanceMode } from "./lib/maintenanceMode";
import { resolveDocumentHead, type DocumentHeadSpec } from "./lib/seo";
import { AndroidBackButtonListener } from "./mobile/AndroidBackButtonListener";
import { DeepLinkListener } from "./mobile/DeepLinkListener";
import { PushNotificationListener } from "./mobile/PushNotificationListener";
import { AboutPage } from "./pages/AboutPage";
import { AccountPage } from "./pages/AccountPage";
import { ForgotPasswordPage } from "./pages/ForgotPasswordPage";
import { ResetPasswordPage } from "./pages/ResetPasswordPage";
import { VerifyEmailPage } from "./pages/VerifyEmailPage";
import { ResendVerificationPage } from "./pages/ResendVerificationPage";
import { FeedPage } from "./pages/FeedPage";
import { LoginPage } from "./pages/LoginPage";
import { ModerationPage } from "./pages/ModerationPage";
import { StatisticsPage } from "./pages/StatisticsPage";
import { InstallRecorder } from "./components/InstallRecorder";
import { VisitRecorder } from "./components/VisitRecorder";
import { NewsDetailsPage } from "./pages/NewsDetailsPage";
import { AnalyticsConsentBanner } from "./components/AnalyticsConsentBanner";
import { AppHeader } from "./components/AppHeader";
import { AndroidInstallPrompt } from "./components/AndroidInstallPrompt";
import { IosHomeScreenHint } from "./components/IosHomeScreenHint";
import { ImpressumPage } from "./pages/ImpressumPage";
import { ContactPage } from "./pages/ContactPage";
import { MaintenancePage } from "./pages/MaintenancePage";
import { PrivacyPage } from "./pages/PrivacyPage";

/** Keeps crawlable title/robots tags aligned with the current public or private route. */
function RouteDocumentHead(): null {
  const location = useLocation();
  const spec: DocumentHeadSpec = resolveDocumentHead(location.pathname);
  useDocumentHead(spec);
  return null;
}

/** Renders child routes only when the user can moderate (after session is hydrated). */
function ModeratorRoute(): JSX.Element {
  const { initializing, user } = useAuth();
  const location = useLocation();

  if (initializing) {
    return (
      <section>
        <p className="loading-inline">Проверка доступа…</p>
      </section>
    );
  }

  if (!user?.can_moderate) {
    return <Navigate replace to="/account" state={{ from: location.pathname }} />;
  }

  return <Outlet />;
}

function App(): JSX.Element {
  const location = useLocation();
  const maintenance: boolean = isMaintenanceMode();
  const showPublicApp: boolean = !maintenance || isMaintenanceExemptPath(location.pathname);

  if (!showPublicApp) {
    return (
      <main className="container">
        <Routes>
          <Route element={<MaintenancePage />} path="*" />
        </Routes>
      </main>
    );
  }

  return (
    <main className="container">
      <RouteDocumentHead />
      <DeepLinkListener />
      <AndroidBackButtonListener />
      <PushNotificationListener />
      <AppHeader />
      <IosHomeScreenHint />
      <AndroidInstallPrompt />
      <AnalyticsConsentBanner />
      <VisitRecorder />
      <InstallRecorder />
      <Routes>
        <Route element={<FeedPage />} path="/" />
        <Route element={<NewsDetailsPage />} path="/news/:id" />
        <Route element={<ModeratorRoute />}>
          <Route element={<ModerationPage />} path="/moderation" />
          <Route element={<StatisticsPage />} path="/statistics" />
        </Route>
        <Route element={<LoginPage />} path="/login" />
        <Route element={<AccountPage />} path="/account" />
        <Route element={<ForgotPasswordPage />} path="/account/forgot" />
        <Route element={<ResetPasswordPage />} path="/account/reset" />
        <Route element={<VerifyEmailPage />} path="/account/verify" />
        <Route element={<ResendVerificationPage />} path="/account/resend-verification" />
        <Route element={<AboutPage />} path="/about" />
        <Route element={<PrivacyPage />} path="/privacy" />
        <Route element={<ContactPage />} path="/contact" />
        <Route element={<ImpressumPage />} path="/impressum" />
      </Routes>
    </main>
  );
}

export default App;
