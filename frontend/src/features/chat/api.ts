import { ApiError, apiRequest } from "../../lib/api";

type Tokens = { access_token: string; refresh_token: string };

export type KnowledgeBase = { id: string; name: string };

export type Conversation = {
  id: string;
  title: string;
  knowledge_base_ids: string[];
};

export type Page<T> = { items: T[]; page: number; total_pages: number };

type Source = {
  location: Partial<Record<"page" | "slide" | "sheet" | "section" | "line" | "table" | "row" | "path", string | number | null>>;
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
};

export type History = { items: Message[]; next_before_sequence: number | null };

export function json(method: string, body: unknown): RequestInit {
  return {
    method,
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  };
}

export class ChatSession {
  readonly id = crypto.randomUUID();
  private refreshInFlight?: Promise<Tokens>;

  private tokens: Tokens;

  constructor(tokens: Tokens) {
    this.tokens = tokens;
  }

  static async signIn(email: string, password: string, register: boolean) {
    if (register) {
      await apiRequest("/auth/register", json("POST", { email, password }));
    }
    return new ChatSession(await apiRequest<Tokens>("/auth/login", json("POST", { email, password })));
  }

  private async refresh(expiredAccessToken: string) {
    if (expiredAccessToken !== this.tokens.access_token) return;
    this.refreshInFlight ??= apiRequest<Tokens>(
      "/auth/refresh",
      json("POST", { refresh_token: this.tokens.refresh_token }),
    ).then((tokens) => {
      this.tokens = tokens;
      return tokens;
    }).finally(() => {
      this.refreshInFlight = undefined;
    });
    await this.refreshInFlight;
  }

  async request<T>(path: string, options: RequestInit = {}): Promise<T> {
    const send = (token: string) => {
      const headers = new Headers(options.headers);
      headers.set("Authorization", `Bearer ${token}`);
      return apiRequest<T>(path, { ...options, headers });
    };

    const accessToken = this.tokens.access_token;
    try {
      return await send(accessToken);
    } catch (error) {
      if (!(error instanceof ApiError) || error.status !== 401) throw error;
      await this.refresh(accessToken);
      return send(this.tokens.access_token);
    }
  }

  async signOut() {
    await this.refreshInFlight?.catch(() => undefined);
    await apiRequest("/auth/logout", json("POST", { refresh_token: this.tokens.refresh_token }));
  }
}
