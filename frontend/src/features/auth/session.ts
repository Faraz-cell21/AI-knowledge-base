import { ApiError, apiRequest, json } from "../../lib/api";

type Tokens = { access_token: string; refresh_token: string };

export class WorkspaceSession {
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
    return new WorkspaceSession(await apiRequest<Tokens>("/auth/login", json("POST", { email, password })));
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

  async request<T>(path: string, options: RequestInit = {}, format: "json" | "blob" = "json"): Promise<T> {
    const send = (token: string) => {
      const headers = new Headers(options.headers);
      headers.set("Authorization", `Bearer ${token}`);
      return apiRequest<T>(path, { ...options, headers }, format);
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
