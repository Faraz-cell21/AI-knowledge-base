import { FileText } from "lucide-react";

import { EmptyState } from "../../../components/ui/EmptyState";
import { PageHeader } from "../../../components/ui/PageHeader";

export function DocumentsPage() {
  return (
    <>
      <PageHeader
        title="Documents"
        description="View, organize, and monitor your uploaded documents."
      />

      <EmptyState
        icon={<FileText size={26} />}
        title="No documents available"
        description="Uploaded documents and their ingestion statuses will appear here once document upload and processing are implemented."
      />
    </>
  );
}