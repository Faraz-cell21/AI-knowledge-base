import { Settings } from "lucide-react";

import { EmptyState } from "../../../components/ui/EmptyState";
import { PageHeader } from "../../../components/ui/PageHeader";

export function SettingsPage() {
  return (
    <>
      <PageHeader
        title="Settings"
        description="Manage your account and application preferences."
      />

      <EmptyState
        icon={<Settings size={26} />}
        title="Settings are not available yet"
        description="Account and workspace preferences will appear here when available."
      />
    </>
  );
}
