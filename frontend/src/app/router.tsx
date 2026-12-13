import { createBrowserRouter } from "react-router-dom";

import { AppLayout } from "../components/layout/AppLayout";
import { ChatPage } from "../features/chat/pages/ChatPage";
import { DashboardPage } from "../features/dashboard/pages/DashboardPage";
import { DocumentsPage } from "../features/documents/pages/DocumentsPage";
import { KnowledgeBasesPage } from "../features/knowledge-bases/pages/KnowledgeBasesPage";
import { SettingsPage } from "../features/settings/pages/SettingsPage";

function NotFoundPage() {
  return (
    <div className="flex min-h-[60vh] flex-col items-center justify-center text-center">
      <h1 className="text-5xl font-semibold text-indigo-300">404</h1>
      <p className="mt-4 text-lg font-medium text-slate-200">
        Page not found
      </p>
      <p className="mt-2 text-sm text-slate-500">
        The page you're looking for doesn't exist.
      </p>
    </div>
  );
}

export const router = createBrowserRouter([
  {
    path: "/",
    element: <AppLayout />,
    children: [
      {
        index: true,
        element: <DashboardPage />,
      },
      {
        path: "knowledge-bases",
        element: <KnowledgeBasesPage />,
      },
      {
        path: "documents",
        element: <DocumentsPage />,
      },
      {
        path: "chat",
        element: <ChatPage />,
      },
      {
        path: "settings",
        element: <SettingsPage />,
      },
    ],
  },
  {
    path: "*",
    element: <NotFoundPage />,
  },
]);