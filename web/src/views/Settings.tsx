import { useQueryClient } from "@tanstack/react-query";
import { Check, Loader2 } from "lucide-react";
import { useState } from "react";
import { api, type Status } from "../api";
import { Button, Dialog, Field, input } from "../ui";

export function SettingsDialog({ status, onClose }: { status: Status; onClose: () => void }) {
  const qc = useQueryClient();
  const [form, setForm] = useState({
    vision: status.model.provider,
    vision_model: status.model.vision_model,
    chat_model: status.model.chat_model,
    ollama_url: status.model.provider === "ollama" ? status.model.url : "http://localhost:11434/v1",
  });
  const [test, setTest] = useState<{ busy?: boolean; ok?: string; error?: string }>({});
  const set = (k: keyof typeof form) => (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) => setForm({ ...form, [k]: e.target.value });

  const save = async (andTest: boolean) => {
    setTest({ busy: andTest });
    await api("api/settings", { method: "PUT", json: form });
    qc.invalidateQueries({ queryKey: ["status"] });
    if (!andTest) return onClose();
    try {
      const r = await api<{ models: string[]; has_vision_model: boolean; has_chat_model: boolean; sees_images: boolean | string | null }>("api/settings/test", {
        method: "POST",
      });
      const missing = [!r.has_vision_model && form.vision_model, !r.has_chat_model && form.chat_model].filter(Boolean);
      if (typeof r.sees_images === "string")
        setTest({ error: `${form.vision_model} can't look at images, so it can't describe photos. Choose a vision model (for example qwen2.5vl:7b). ${r.sees_images}` });
      else if (!missing.length) setTest({ ok: `Connected. ${form.vision_model} can see images.` });
      else if (form.vision === "ollama") setTest({ error: `Connected, but not installed: ${missing.join(", ")}. Run: ollama pull ${missing[0]}` });
      else setTest({ ok: `Connected. The server doesn't list ${missing.join(", ")}; on Azure that's normal for deployment names. Try Describe on one photo.` });
    } catch (e) {
      setTest({ error: (e as Error).message });
    }
  };

  return (
    <Dialog title="Settings" onClose={onClose}>
      <Field label="AI model" hint="Culling, search and sharing work without one. A model adds captions, keywords and questions in your own words.">
        <select className={input} value={form.vision} onChange={set("vision")}>
          <option value="off">Off: everything stays on this computer, no AI text</option>
          <option value="ollama">Ollama: local models, photos never leave this machine</option>
          <option value="openai">Cloud (Azure, OpenAI…): photos are sent to the server</option>
        </select>
      </Field>
      {form.vision === "ollama" && (
        <Field label="Ollama address">
          <input className={input} value={form.ollama_url} onChange={set("ollama_url")} />
        </Field>
      )}
      {form.vision === "openai" && (
        <Field label="Server address" hint="Set in ~/.keepers/.env (KEEPERS_OPENAI_URL and KEEPERS_OPENAI_API_KEY), then restart Keepers.">
          <p className={`${input} truncate text-zinc-400`}>
            {status.model.openai_url} · {status.model.has_key ? "key found" : "no key yet"}
          </p>
        </Field>
      )}
      {form.vision !== "off" && (
        <div className="grid grid-cols-2 gap-3">
          <Field label="Vision model" hint={form.vision === "openai" ? "On Azure: your deployment name" : "Describes photos"}>
            <input className={input} value={form.vision_model} onChange={set("vision_model")} />
          </Field>
          <Field label="Chat model" hint="Answers questions, must support tools">
            <input className={input} value={form.chat_model} onChange={set("chat_model")} />
          </Field>
        </div>
      )}
      {test.ok && (
        <p className="mb-3 flex items-center gap-2 text-sm text-keep">
          <Check size={15} /> {test.ok}
        </p>
      )}
      {test.error && <p className="mb-3 text-sm text-drop">{test.error}</p>}
      <p className="mb-4 text-xs text-zinc-500">Library: {status.home} · Keepers {status.version}</p>
      <div className="flex justify-end gap-2">
        {form.vision !== "off" && (
          <Button onClick={() => save(true)} disabled={test.busy}>
            {test.busy && <Loader2 size={14} className="animate-spin" />} Save and test
          </Button>
        )}
        <Button tone="primary" onClick={() => save(false)}>
          Save
        </Button>
      </div>
    </Dialog>
  );
}
