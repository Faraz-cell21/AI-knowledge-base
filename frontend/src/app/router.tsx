import { createBrowserRouter } from "react-router-dom";

import { AppLayout } from "../components/layout/AppLayout";
import { ChatPage } from "../features/chat/pages/ChatPage";
import { DashboardPage } from "../features/dashboard/pages/DashboardPage";
import { DocumentsPage } from "../features/documents/pages/DocumentsPage";
import { KnowledgeBasesPage } from "../features/knowledge-bases/pages/KnowledgeBasesPage";
import { NotFoundPage } from "../features/not-found/pages/NotFoundPage";
import { SettingsPage } from "../features/settings/pages/SettingsPage";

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