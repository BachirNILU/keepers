export type Suggestion = "keep" | "maybe" | "reject" | "error";
export type Decision = "pick" | "reject" | null;

export interface Photo {
  id: number;
  name: string;
  folder: string;
  taken_at: string | null;
  width: number;
  height: number;
  camera: string | null;
  lens: string | null;
  focal_length: number | null;
  aperture: number | null;
  shutter: string | null;
  iso: number | null;
  has_gps: number;
  sharpness: number;
  highlights: number;
  shadows: number;
  brightness: number;
  burst: number;
  burst_size: number;
  duplicate_of: number | null;
  suggestion: Suggestion;
  reasons: string[];
  decision: Decision;
  rating: number | null;
  caption: string | null;
  alt_text: string | null;
  keywords: string[];
  description_status: "suggested" | "flagged" | "approved" | "edited" | "failed" | null;
  flagged: string | null;
  described_by: string | null;
  xmp_written_at: string | null;
  why?: string[];
  story_reason?: string;
}

export interface Folder {
  folder: string;
  photos: number;
  picks: number;
  rejects: number;
  undecided: number;
  first: string | null;
  last: string | null;
}

export interface Job {
  running: boolean;
  kind?: string;
  stage?: string;
  done?: number;
  total?: number;
  result?: Record<string, unknown>;
  error?: string;
  cancel?: boolean;
  cancelled?: boolean;
  seconds?: number;
}

export interface Status {
  version: string;
  counts: { photos: number; picks: number | null; rejects: number | null; described: number | null };
  job: Job;
  visual_search: boolean;
  model: { provider: "off" | "ollama" | "openai"; vision_model: string; chat_model: string; url: string; openai_url: string; has_key: boolean };
  home: string;
  photoshop: boolean;
}

export interface GalleryPhoto {
  id: number;
  name: string;
  caption: string | null;
  alt_text: string | null;
  width: number;
  height: number;
  position: number;
  client_pick: number;
}

export interface Gallery {
  id?: number;
  token?: string;
  name: string;
  client: string;
  status: "draft" | "sent" | "chosen" | "exported";
  message: string | null;
  created_at: string;
  photos: GalleryPhoto[];
}

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

export async function api<T>(path: string, init?: RequestInit & { json?: unknown }): Promise<T> {
  const { json, ...rest } = init ?? {};
  const res = await fetch(path, {
    ...rest,
    headers: json === undefined ? rest.headers : { "Content-Type": "application/json", ...rest.headers },
    body: json === undefined ? rest.body : JSON.stringify(json),
  });
  if (!res.ok) {
    let detail = res.statusText;
    try {
      const body = await res.json();
      detail = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail);
    } catch {
      /* not JSON */
    }
    throw new ApiError(res.status, detail);
  }
  return res.json() as Promise<T>;
}

// Browsers kept images from older versions for a day without checking; a new address skips those copies.
export const FRESH = "?v=2";
export const thumb = (id: number) => `api/photos/${id}/thumb${FRESH}`;
export const preview = (id: number) => `api/photos/${id}/preview${FRESH}`;
