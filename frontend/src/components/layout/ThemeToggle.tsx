import { Monitor, Moon, Sun } from "lucide-react";
import { cn } from "@/lib/cn";
import { useTheme, type ThemeMode } from "@/lib/theme";

const OPTIONS: { mode: ThemeMode; label: string; icon: typeof Sun }[] = [
  { mode: "light", label: "Light", icon: Sun },
  { mode: "system", label: "Match device", icon: Monitor },
  { mode: "dark", label: "Dark", icon: Moon },
];

/** Three-way switch for the sidebar. */
export function ThemeToggle() {
  const { mode, setMode } = useTheme();
  return (
    <div role="radiogroup" aria-label="Appearance" className="grid grid-cols-3 rounded-xl bg-white/[0.06] p-1">
      {OPTIONS.map(({ mode: m, label, icon: Icon }) => (
        <button
          key={m}
          type="button"
          role="radio"
          aria-checked={mode === m}
          title={label}
          onClick={() => setMode(m)}
          className={cn(
            "flex h-8 items-center justify-center rounded-lg transition-colors",
            mode === m ? "bg-white/15 text-white" : "text-plum-100/80 hover:text-white",
          )}
        >
          <Icon className="size-4" aria-hidden />
          <span className="sr-only">{label}</span>
        </button>
      ))}
    </div>
  );
}

/** One button for the mobile header: toggles between light and dark. */
export function ThemeButton() {
  const { resolved, setMode } = useTheme();
  const Icon = resolved === "dark" ? Sun : Moon;
  return (
    <button
      type="button"
      onClick={() => setMode(resolved === "dark" ? "light" : "dark")}
      aria-label={resolved === "dark" ? "Switch to light mode" : "Switch to dark mode"}
      className="flex size-9 items-center justify-center rounded-xl text-ink-500 hover:bg-ivory-200"
    >
      <Icon className="size-5" aria-hidden />
    </button>
  );
}
