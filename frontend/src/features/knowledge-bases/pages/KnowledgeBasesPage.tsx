import { Boxes } from "lucide-react";

import { EmptyState } from "../../../components/ui/EmptyState";
import { PageHeader } from "../../../components/ui/PageHeader";

export function KnowledgeBasesPage() {
  return (
    <>
      <PageHeader
        title="Knowledge bases"
        description="Create and manage collections of related documents."
      />

      <EmptyState
        icon={<Boxes size={26} />}
        title="No knowledge bases yet"
        description="Knowledge bases will let you organize documents by project, subject, or purpose. Their creation workflow will be implemented in a later milestone."
      />
    </>
  );
}