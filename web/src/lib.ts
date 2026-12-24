import type { Photo } from "./api";

export type Filter = "all" | "undecided" | "suggested" | "picks" | "rejects";

export interface Section {
  key: string;
  burst: boolean;
  photos: Photo[];
}

const SINGLES_PER_SECTION = 48;

export function sections(photos: Photo[]): Section[] {
  const out: Section[] = [];
  let singles: Photo[] = [];
  const flush = () => {
    if (singles.length) out.push({ key: `s${singles[0].id}`, burst: false, photos: singles });
    singles = [];
  };
  for (let i = 0; i < photos.length; ) {
    const p = photos[i];
    let j = i + 1;
    while (j < photos.length && photos[j].burst === p.burst && p.burst_size > 1) j++;
    if (j - i > 1) {
      flush();
      out.push({ key: `b${p.burst}`, burst: true, photos: photos.slice(i, j) });
    } else {
      singles.push(p);
      if (singles.length >= SINGLES_PER_SECTION) flush();
    }
    i = j;
  }
  flush();
  return out;
}

export function applyFilter(photos: Photo[], f: Filter): Photo[] {
  switch (f) {
    case "undecided":
      return photos.filter((p) => !p.decision);
    case "suggested":
      return photos.filter((p) => p.suggestion === "keep");
    case "picks":
      return photos.filter((p) => p.decision === "pick");
    case "rejects":
      return photos.filter((p) => p.decision === "reject");
    default:
      return photos;
  }
}

export function exposure(p: Pick<Photo, "shutter" | "aperture" | "iso" | "focal_length">): string {
  return [
    p.focal_length ? `${p.focal_length} mm` : null,
    p.shutter,
    p.aperture ? `f/${p.aperture}` : null,
    p.iso ? `ISO ${p.iso}` : null,
  ]
    .filter(Boolean)
    .join("  ·  ");
}

export function when(iso: string | null): string {
  if (!iso) return "";
  const d = new Date(iso);
  return d.toLocaleString(undefined, { day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" });
}

export function folderName(path: string): string {
  return path.split(/[\\/]/).filter(Boolean).pop() ?? path;
}

export function plural(n: number, word: string): string {
  return `${n} ${word}${n === 1 ? "" : "s"}`;
}
