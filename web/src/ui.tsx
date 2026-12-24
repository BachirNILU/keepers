import { X } from "lucide-react";
import { type ButtonHTMLAttributes, type ReactNode, useEffect } from "react";

type Tone = "primary" | "ghost" | "subtle" | "danger";
const tones: Record<Tone, string> = {
  primary: "bg-accent text-black hover:brightness-110 font-medium",
  ghost: "text-zinc-300 hover:bg-raised hover:text-white",
  subtle: "bg-raised text-zinc-200 hover:bg-line border border-line",
  danger: "bg-drop/15 text-drop hover:bg-drop/25",
};

export function Button({ tone = "subtle", className = "", ...rest }: ButtonHTMLAttributes<HTMLButtonElement> & { tone?: Tone }) {
  return (
    <button
      className={`inline-flex items-center gap-2 rounded-lg px-3 py-1.5 text-sm transition disabled:cursor-not-allowed disabled:opacity-40 ${tones[tone]} ${className}`}
      {...rest}
    />
  );
}

export function Badge({ children, tone = "zinc" }: { children: ReactNode; tone?: "zinc" | "keep" | "drop" | "accent" }) {
  const t = { zinc: "bg-raised text-zinc-400", keep: "bg-keep/15 text-keep", drop: "bg-drop/15 text-drop", accent: "bg-accent/15 text-accent" }[tone];
  return <span className={`inline-flex items-center gap-1 rounded-md px-1.5 py-0.5 text-[11px] font-medium ${t}`}>{children}</span>;
}

export function Dialog({ title, onClose, children, wide }: { title: string; onClose: () => void; children: ReactNode; wide?: boolean }) {
  useEffect(() => {
    const key = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", key);
    return () => window.removeEventListener("keydown", key);
  }, [onClose]);
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-6 backdrop-blur-sm" onMouseDown={onClose}>
      <div
        className={`fade-in w-full ${wide ? "max-w-3xl" : "max-w-lg"} rounded-2xl border border-line bg-panel shadow-2xl`}
        onMouseDown={(e) => e.stopPropagation()}
      >
        <div className="flex items-center justify-between border-b border-line px-5 py-3.5">
          <h2 className="text-[15px] font-semibold text-white">{title}</h2>
          <button className="rounded-md p-1 text-zinc-500 hover:bg-raised hover:text-white" onClick={onClose} aria-label="Close">
            <X size={18} />
          </button>
        </div>
        <div className="p-5">{children}</div>
      </div>
    </div>
  );
}

export function Empty({ icon, title, children }: { icon: ReactNode; title: string; children?: ReactNode }) {
  return (
    <div className="fade-in mx-auto flex max-w-md flex-col items-center py-24 text-center">
      <div className="mb-4 rounded-2xl bg-raised p-4 text-accent">{icon}</div>
      <h3 className="mb-2 text-lg font-semibold text-white">{title}</h3>
      <div className="text-sm leading-relaxed text-zinc-400">{children}</div>
    </div>
  );
}

export function Field({ label, hint, children }: { label: string; hint?: string; children: ReactNode }) {
  return (
    <label className="mb-4 block">
      <span className="mb-1.5 block text-xs font-medium uppercase tracking-wide text-zinc-500">{label}</span>
      {children}
      {hint && <span className="mt-1 block text-xs text-zinc-500">{hint}</span>}
    </label>
  );
}

export const input =
  "w-full rounded-lg border border-line bg-ink px-3 py-2 text-sm text-white outline-none placeholder:text-zinc-600 focus:border-accent/60";

export function Kbd({ children }: { children: ReactNode }) {
  return <kbd className="rounded border border-line bg-raised px-1.5 py-0.5 font-mono text-[11px] text-zinc-300">{children}</kbd>;
}
