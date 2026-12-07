export interface BackendConfig {
  apiUrl: string;
  apiToken: string;
}

declare global {
  interface Window {
    amsDesktop?: {
      getConfig: () => Promise<BackendConfig>;
    };
  }
}

export async function resolveConfig(): Promise<BackendConfig> {
  if (window.amsDesktop) {
    return window.amsDesktop.getConfig();
  }
  const env = (import.meta as unknown as { env: Record<string, string | undefined> }).env || {};
  return {
    apiUrl: env.VITE_API_URL || "http://127.0.0.1:18765",
    apiToken: env.VITE_API_TOKEN || "",
  };
}

export class ApiClient {
  constructor(public readonly cfg: BackendConfig) {}

  private headers(extra: Record<string, string> = {}): Record<string, string> {
    const h: Record<string, string> = { ...extra };
    if (this.cfg.apiToken) h["Authorization"] = `Bearer ${this.cfg.apiToken}`;
    return h;
  }

  async req<T = unknown>(path: string, init: RequestInit = {}): Promise<T> {
    const res = await fetch(`${this.cfg.apiUrl}${path}`, {
      ...init,
      headers: this.headers(init.headers as Record<string, string>),
    });
    if (!res.ok) {
      let detail = `${res.status} ${res.statusText}`;
      try {
        const j = await res.json();
        if (j?.detail) detail = j.detail;
      } catch {
        // ignore
      }
      throw new Error(detail);
    }
    return res.json() as Promise<T>;
  }

  get<T = unknown>(path: string) {
    return this.req<T>(path);
  }

  post<T = unknown>(path: string, body?: unknown) {
    return this.req<T>(path, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: body !== undefined ? JSON.stringify(body) : undefined,
    });
  }

  patch<T = unknown>(path: string, body: unknown) {
    return this.req<T>(path, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
  }

  put<T = unknown>(path: string, body: unknown) {
    return this.req<T>(path, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
  }

  del<T = unknown>(path: string) {
    return this.req<T>(path, { method: "DELETE" });
  }

  async uploadRecording(projectId: string, blob: Blob, label: string) {
    const fd = new FormData();
    fd.append("file", blob, `${label}.webm`);
    const q = `?label=${encodeURIComponent(label)}`;
    const res = await fetch(`${this.cfg.apiUrl}/projects/${projectId}/record-vocal${q}`, {
      method: "POST",
      headers: this.headers(),
      body: fd,
    });
    if (!res.ok) throw new Error(await res.text());
    return res.json();
  }

  async uploadAudio(projectId: string, file: File) {
    const fd = new FormData();
    fd.append("file", file);
    const res = await fetch(`${this.cfg.apiUrl}/projects/${projectId}/assets/upload`, {
      method: "POST",
      headers: this.headers(),
      body: fd,
    });
    if (!res.ok) throw new Error(await res.text());
    return res.json();
  }

  audioUrl(projectId: string, versionId: string): string {
    const q = this.cfg.apiToken ? `?token=${encodeURIComponent(this.cfg.apiToken)}` : "";
    return `${this.cfg.apiUrl}/projects/${projectId}/versions/${versionId}/audio${q}`;
  }
}
