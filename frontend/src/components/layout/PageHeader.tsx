import type { ReactNode } from "react";

/** Page title block. `eyebrow` is accepted for compatibility but no longer shown: the title says enough. */
export function PageHeader({ title, description, action }: { eyebrow?: string; title: ReactNode; description?: ReactNode; action?: ReactNode }) {
  return (
    <div className="mb-7 flex flex-col gap-4 sm:mb-9 sm:flex-row sm:items-end sm:justify-between">
      <div className="max-w-2xl">
        <h1 className="text-[2rem] font-semibold leading-[1.1] text-ink-900 sm:text-[2.6rem]">{title}</h1>
        {description && <p className="mt-3 max-w-[62ch] text-base leading-relaxed text-ink-500">{description}</p>}
      </div>
      {action && <div className="shrink-0">{action}</div>}
    </div>
  );
}
