import { useState } from "react";
import { createPortal } from "react-dom";
import { Copy, Printer } from "lucide-react";
import { Button } from "@/components/ui/Button";
import { Dialog } from "@/components/ui/Dialog";
import { usePrivacy } from "@/lib/privacy";
import { loadAttachedNote, saveAttachedNote } from "@/lib/profile";
import { formatVisitNote, NOTE_FIELDS, type VisitNote } from "./visitNote";

export function VisitNoteDialog({ note, onChange, onClose }: {
  note: VisitNote;
  onChange: (note: VisitNote) => void;
  onClose: () => void;
}) {
  const [copyStatus, setCopyStatus] = useState<"idle" | "copied" | "manual">("idle");
  const text = formatVisitNote(note);
  const { anonymous } = usePrivacy();
  const [attached, setAttached] = useState(() => !anonymous && loadAttachedNote()?.text === text && !!text);

  function toggleAttach(on: boolean) {
    setAttached(on);
    saveAttachedNote(on ? text : null);
  }

  async function copyNote() {
    try {
      await navigator.clipboard.writeText(text);
      setCopyStatus("copied");
    } catch {
      setCopyStatus("manual");
    }
  }

  return (
    <>
      <Dialog
        open
        onClose={onClose}
        title="Your note for the doctor"
        description="Review the details taken from your messages. You can edit or remove anything. The draft stays in this chat."
        footer={
          <>
            <Button type="button" variant="secondary" disabled={!text} onClick={() => window.print()}>
              <Printer className="size-4" aria-hidden /> Print or save PDF
            </Button>
            <Button type="button" disabled={!text} onClick={() => void copyNote()}>
              <Copy className="size-4" aria-hidden /> Copy note
            </Button>
          </>
        }
      >
        <div className="max-h-[46dvh] space-y-3 overflow-y-auto p-1">
          {NOTE_FIELDS.map(({ key, label }) => (
            <label key={key} className="block text-sm font-medium text-ink-900">
              {label}
              <textarea
                rows={2}
                value={note[key]}
                onChange={event => {
                  setCopyStatus("idle");
                  const next = { ...note, [key]: event.target.value };
                  onChange(next);
                  if (attached) saveAttachedNote(formatVisitNote(next));   // keep the attached copy in step with edits
                }}
                className="mt-1 block w-full resize-y rounded-xl border border-plum-200 bg-white px-3 py-2 text-sm font-normal"
                dir="auto"
              />
            </label>
          ))}
        </div>
        <label className="mt-3 flex items-start gap-2 text-sm text-ink-700">
          <input
            type="checkbox"
            className="mt-0.5"
            checked={attached}
            disabled={anonymous || !text}
            onChange={event => toggleAttach(event.target.checked)}
          />
          <span>
            Add this note to my Doctor Connect summary
            <span className="block text-xs text-ink-500">
              {anonymous ? "Not available in anonymous mode: nothing is kept." : "Kept in this browser only. Untick to remove it."}
            </span>
          </span>
        </label>
        {copyStatus === "copied" && <p role="status" className="mt-3 text-sm text-ink-700">Note copied.</p>}
        {copyStatus === "manual" && (
          <label className="mt-3 block text-sm text-ink-700">
            Select and copy the note below.
            <textarea readOnly value={text} rows={3} onFocus={event => event.target.select()} className="mt-1 block w-full rounded-xl border border-plum-200 px-3 py-2" />
          </label>
        )}
      </Dialog>
      {createPortal(
        <article id="visit-note-print" className="hidden text-black print:block">
          <h1 className="mb-5 text-2xl font-semibold">My note for the doctor</h1>
          <div className="whitespace-pre-wrap [overflow-wrap:anywhere]">{text}</div>
        </article>,
        document.body,
      )}
    </>
  );
}
