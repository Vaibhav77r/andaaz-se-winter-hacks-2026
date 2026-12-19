import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom';
import { Studio } from "./pages/Studio";
import { Layout } from './components/Layout';
import { AppProvider } from './context/AppContext';
import { ToastProvider } from './context/ToastContext';
import { AboutPage } from './pages/AboutPage';
import { DashboardPage } from './pages/DashboardPage';
import { ExploreRecipesPage } from './pages/ExploreRecipesPage';
import { LandingPage } from './pages/LandingPage';
import { ProcessingPage } from './pages/ProcessingPage';
import { RecipeDetailsPage } from './pages/RecipeDetailsPage';
import { RecipeReviewPage } from './pages/RecipeReviewPage';
import { UploadPage } from './pages/UploadPage';

export function AppRoutes() {
  return (
    <Layout>
      <Routes>
        <Route path="/studio/:id?" element={<Studio />} />
        <Route path="/" element={<LandingPage />} />
        <Route path="/dashboard" element={<DashboardPage />} />
        <Route path="/upload" element={<UploadPage />} />
        <Route path="/process/:jobId" element={<ProcessingPage />} />
        <Route path="/recipes/:id/review" element={<RecipeReviewPage />} />
        <Route path="/recipes/:id" element={<RecipeDetailsPage />} />
        <Route path="/share/:token" element={<RecipeDetailsPage sharedMode />} />
        <Route path="/explore" element={<ExploreRecipesPage />} />
        <Route path="/recipes" element={<Navigate to="/explore" replace />} />
        <Route path="/about" element={<AboutPage />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </Layout>
  );
}

export default function App() {
  return (
    <AppProvider>
      <ToastProvider>
        <BrowserRouter>
          <AppRoutes />
        </BrowserRouter>
      </ToastProvider>
    </AppProvider>
  );
}
