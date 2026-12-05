import { useState, type FormEvent } from "react";
import { NotebookPen } from "lucide-react";
import { Button } from "@/components/ui/Button";
import { Dialog } from "@/components/ui/Dialog";
import { usePrivacy } from "@/lib/privacy";

/** Neutral-looking lock screen shown over the app when a PIN is set and the app is locked. */
export function LockScreen() {
  const { unlock, removePin, quickExit } = usePrivacy();
  const [pin, setPin] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [forgot, setForgot] = useState(false);

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    const ok = await unlock(pin);
    setBusy(false);
    if (!ok) {
      setError("That PIN is not right.");
      setPin("");
    }
  }

  return (
    <div className="fixed inset-0 z-[100] flex items-center justify-center bg-ivory-100 px-6" role="dialog" aria-modal="true" aria-label="Locked">
      <form onSubmit={onSubmit} className="w-full max-w-xs text-center">
        <span className="mx-auto flex size-12 items-center justify-center rounded-2xl bg-ivory-300 text-ink-700">
          <NotebookPen className="size-6" aria-hidden />
        </span>
        <h1 className="mt-4 font-sans text-xl font-semibold text-ink-900">Notes</h1>
        <p className="mt-1 text-sm text-ink-500">Enter your PIN</p>
        <input
          autoFocus
          type="password"
          inputMode="numeric"
          autoComplete="off"
          maxLength={8}
          value={pin}
          onChange={(e) => {
            setPin(e.target.value.replace(/\D/g, ""));
            setError("");
          }}
          className="mt-4 h-12 w-full rounded-xl border border-ivory-300 bg-white text-center text-2xl tracking-[0.5em]"
          aria-label="PIN"
        />
        {error && <p className="mt-2 text-sm text-danger-800">{error}</p>}
        <Button type="submit" className="mt-4 w-full" loading={busy} disabled={pin.length < 4}>
          Open
        </Button>
        <div className="mt-4 flex justify-between text-xs text-ink-500">
          <button type="button" className="underline" onClick={() => setForgot(true)}>Forgot PIN</button>
          <button type="button" className="underline" onClick={quickExit}>Leave</button>
        </div>
      </form>
      <Dialog
        open={forgot}
        onClose={() => setForgot(false)}
        title="Turn off the lock?"
        description="This removes the PIN on this device. Your records are not deleted. The lock is meant to stop a quick look at your phone; it is not a password for your data."
        footer={
          <>
            <Button variant="ghost" onClick={() => setForgot(false)}>Cancel</Button>
            <Button variant="danger" onClick={() => { removePin(); setForgot(false); }}>Remove PIN</Button>
          </>
        }
      />
    </div>
  );
}
