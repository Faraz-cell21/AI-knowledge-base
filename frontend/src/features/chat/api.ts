import type { SourceLocation } from "../../types/api";

export type Conversation = {
  id: string;
  title: string;
  knowledge_base_ids: string[];
};

type Source = {
  location: SourceLocation;
  ocr: boolean;
};

export type Citation = {
  number: number;
  filename: string;
  excerpt: string;
  chunk_index: number;
  sources: Source[];
};

export type Message = {
  id: string;
  content: string;
  role: "user" | "assistant" | "system";
  citations: Citation[];
  document_ids: string[];
  comparison: {
    documents: { id: string; filename: string }[];
    rows: {
      topic: string;
      cells: ({ text: string; citations: number[] } | null)[];
    }[];
  } | null;
};

export type History = { items: Message[]; next_before_sequence: number | null };

export type TurnMode = "question" | "summary" | "compare";
