import { MessageSquare } from "lucide-react";

import { EmptyState } from "../../../components/ui/EmptyState";
import { PageHeader } from "../../../components/ui/PageHeader";

export function ChatPage() {
  return (
    <>
      <PageHeader
        title="AI chat"
        description="Ask questions and reason across your knowledge base."
      />

      <EmptyState
        icon={<MessageSquare size={26} />}
        title="Your conversations will appear here"
        description="The chat experience will support grounded answers, multi-document reasoning, conversation history, and citations back to source documents."
      />
    </>
  );
}