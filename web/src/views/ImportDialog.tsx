import { useQuery, useQueryClient } from "@tanstack/react-query";
import { ChevronUp, Folder, Images, Sparkles } from "lucide-react";
import { useState } from "react";
import { api } from "../api";
import { plural } from "../lib";
import { Button, Dialog, input } from "../ui";

interface Listing {
  path: string;
  parent: string;
  folders: string[];
  photos: number;
  more: boolean;
  unsupported: number;
  samples: string[];
}

export function ImportDialog({ onClose }: { onClose: () => void }) {
  const qc = useQueryClient();
  const [path, setPath] = useState("~");
  const [error, setError] = useState("");
  const listing = useQuery({ queryKey: ["browse", path], queryFn: () => api<Listing>(`api/browse?path=${encodeURIComponent(path)}`), retry: false });

  const start = async (url: string, json?: unknown) => {
    setError("");
    try {
      await api(url, { method: "POST", json });
      qc.invalidateQueries({ queryKey: ["status"] });
      onClose();
    } catch (e) {
      setError((e as Error).message);
    }
  };

  return (
    <Dialog title="Import photos" onClose={onClose} wide>
      <p className="mb-4 text-sm text-zinc-400">
        Choose a folder or memory card. Keepers reads the photos (JPEG, PNG, TIFF and RAW previews), measures them, and groups bursts. It never changes your files.
      </p>
      <div className="mb-3 flex gap-2">
        <input className={input} value={listing.data?.path ?? path} onChange={(e) => setPath(e.target.value)} spellCheck={false} />
        <Button onClick={() => listing.data && setPath(listing.data.parent)} title="Up one folder">
          <ChevronUp size={15} />
        </Button>
      </div>
      <div className="mb-3 h-52 overflow-y-auto rounded-lg border border-line bg-ink p-1">
        {listing.error && <p className="p-3 text-sm text-drop">{(listing.error as Error).message}</p>}
        {listing.data?.folders.map((f) => (
          <button
            key={f}
            onClick={() => setPath(`${listing.data.path}/${f}`)}
            className="flex w-full items-center gap-2 rounded-md px-3 py-1.5 text-left text-sm text-zinc-300 hover:bg-raised"
          >
            <Folder size={15} className="text-zinc-500" /> {f}
          </button>
        ))}
        {listing.data && !listing.data.folders.length && <p className="p-3 text-sm text-zinc-600">No subfolders. The photos in this folder are shown below.</p>}
      </div>
      {listing.data && (
        <div className="mb-4">
          {listing.data.samples.length ? (
            <div className="flex gap-2 overflow-hidden">
              {listing.data.samples.map((f) => (
                <img
                  key={f}
                  src={`api/browse/preview?path=${encodeURIComponent(f)}`}
                  className="h-20 w-28 shrink-0 rounded-md bg-raised object-cover"
                  alt=""
                  title={f.slice(listing.data.path.length + 1)}
                  onError={(e) => (e.currentTarget.style.visibility = "hidden")}
                />
              ))}
            </div>
          ) : (
            <p className="text-sm text-zinc-500">No photos Keepers can read in this folder{listing.data.folders.length ? " or its subfolders" : ""}.</p>
          )}
          {!!listing.data.unsupported && (
            <p className="mt-2 text-xs text-zinc-500">
              {plural(listing.data.unsupported, "HEIC/HEIF photo")} here can't be read yet (an iPhone format). Export them as JPEG to include them.
            </p>
          )}
        </div>
      )}
      {error && <p className="mb-3 text-sm text-drop">{error}</p>}
      <div className="flex items-center gap-2">
        <Button tone="ghost" onClick={() => start("api/demo")} title="A generated shoot with bursts, soft frames and blown highlights">
          <Sparkles size={15} /> Try a demo shoot
        </Button>
        <span className="ml-auto text-xs text-zinc-500">{listing.data ? `${plural(listing.data.photos, "photo")}${listing.data.more ? "+" : ""}, subfolders included` : ""}</span>
        <Button tone="primary" disabled={!listing.data?.photos} onClick={() => start("api/scan", { folder: listing.data!.path })}>
          <Images size={15} /> Import this folder
        </Button>
      </div>
    </Dialog>
  );
}
