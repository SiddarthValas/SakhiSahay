import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Download, EyeOff, KeyRound, LogOut, ShieldCheck, Trash2 } from "lucide-react";
import { PageHeader } from "@/components/layout/PageHeader";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Dialog } from "@/components/ui/Dialog";
import { api } from "@/lib/api";
import { pinSupported, usePrivacy } from "@/lib/privacy";
import { GhostMark } from "@/components/privacy/Ghost";
import { useAccount } from "@/components/privacy/AccountGate";
import { clearProfile } from "@/lib/profile";
import { Link } from "react-router-dom";

const inputCls = "h-10 w-full rounded-xl border border-plum-200 bg-white px-3 text-sm";

export function PrivacyPage() {
  const qc = useQueryClient();
  const account = useAccount();
  const signOut = useMutation({ mutationFn: () => account?.signOut() ?? Promise.resolve() });
  const { settings, setDiscreet, setLockMinutes, setPin, removePin, lock, quickExit, anonymous, setAnonymous } = usePrivacy();
  const summary = useQuery({ queryKey: ["privacy-summary"], queryFn: api.privacySummary, enabled: !anonymous });
  const [pin1, setPin1] = useState("");
  const [pin2, setPin2] = useState("");
  const [pinMsg, setPinMsg] = useState("");
  const [confirmErase, setConfirmErase] = useState(false);
  const [typed, setTyped] = useState("");

  const exportData = useMutation({
    mutationFn: api.privacyExport,
    onSuccess: (data) => {
      const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `my-data-${new Date().toISOString().slice(0, 10)}.json`;
      a.click();
      URL.revokeObjectURL(url);
    },
  });
  const erase = useMutation({
    mutationFn: api.privacyEraseAll,
    onSuccess: () => {
      setConfirmErase(false);
      setTyped("");
      clearProfile();
      qc.invalidateQueries();
    },
  });

  async function savePin() {
    if (!/^\d{4,8}$/.test(pin1)) return setPinMsg("Use 4 to 8 digits.");
    if (pin1 !== pin2) return setPinMsg("The two PINs do not match.");
    await setPin(pin1);
    setPin1("");
    setPin2("");
    setPinMsg("PIN saved. The app locks when you leave it or after the time below.");
  }

  const total = summary.data?.stored.reduce((n, s) => n + s.count, 0) ?? 0;

  return (
    <div>
      <PageHeader
        eyebrow="Your data"
        title="Privacy and discreet mode"
        description="See what is kept about you, take it with you, delete it, and make the app harder for others to notice on a shared phone."
      />

      <div className="grid gap-6 lg:grid-cols-2">
        <div className="space-y-6">
          <Card>
            <h2 className="flex items-center gap-2 font-sans text-base font-semibold text-ink-900">
              <EyeOff className="size-5 text-plum-700" aria-hidden /> Discreet mode
            </h2>
            <p className="mt-1 text-sm text-ink-500">
              For a shared phone: the tab is called "Notes" with a plain icon, menu items get everyday names, and an Exit
              button (or Esc three times) jumps to a weather search. Set a PIN too: the Back button can still reach
              earlier pages of the app, and with a PIN they open locked.
            </p>
            <label className="mt-3 flex items-center gap-2 text-sm font-medium text-ink-700">
              <input type="checkbox" checked={settings.discreet} onChange={(e) => setDiscreet(e.target.checked)} /> Turn on discreet mode
            </label>
            <Button variant="secondary" size="sm" className="mt-3" onClick={quickExit}>
              <LogOut className="size-4" aria-hidden /> Try quick exit
            </Button>
          </Card>

          <Card>
            <h2 className="flex items-center gap-2 font-sans text-base font-semibold text-ink-900">
              <KeyRound className="size-5 text-plum-700" aria-hidden /> PIN lock
            </h2>
            {!pinSupported() ? (
              <p className="mt-2 text-sm text-ink-500">This browser cannot set a PIN on this connection (it needs https).</p>
            ) : settings.pinHash ? (
              <div className="mt-2 space-y-3 text-sm text-ink-700">
                <p>A PIN is set on this device.</p>
                <label className="grid gap-1">
                  <span className="font-medium">Lock after</span>
                  <select className={inputCls} value={settings.lockMinutes} onChange={(e) => setLockMinutes(Number(e.target.value))}>
                    {[1, 2, 5, 10].map((m) => (
                      <option key={m} value={m}>{m} minute{m > 1 ? "s" : ""} without use</option>
                    ))}
                  </select>
                </label>
                <div className="flex flex-wrap gap-2">
                  <Button size="sm" onClick={lock}>Lock now</Button>
                  <Button size="sm" variant="ghost" onClick={removePin}>Remove PIN</Button>
                </div>
              </div>
            ) : (
              <div className="mt-2 grid gap-2 text-sm">
                <input className={inputCls} type="password" inputMode="numeric" placeholder="New PIN (4-8 digits)" value={pin1} onChange={(e) => setPin1(e.target.value.replace(/\D/g, ""))} />
                <input className={inputCls} type="password" inputMode="numeric" placeholder="Repeat PIN" value={pin2} onChange={(e) => setPin2(e.target.value.replace(/\D/g, ""))} />
                <Button size="sm" onClick={savePin} disabled={!pin1 || !pin2}>Set PIN</Button>
              </div>
            )}
            {pinMsg && <p className="mt-2 text-sm text-ink-700">{pinMsg}</p>}
            <p className="mt-3 text-xs text-ink-400">
              The PIN is stored on this device as a salted hash. It locks the screen on this browser.
              {account?.secured && " Use account sign-out to end your server session."}
            </p>
          </Card>

          <Card>
            <div className="flex items-start gap-4">
              <GhostMark className="size-12 shrink-0 text-plum-300" />
              <div className="flex-1">
                <h2 className="font-sans text-base font-semibold text-ink-900">Anonymous mode</h2>
                <p className="mt-1 text-sm leading-relaxed text-ink-500">
                  For this tab only: the app does not read your periods, symptoms or past checks, and saves nothing new. The Assistant
                  answers without your records, checks run without saving, and the home screen and tracker stay hidden. Safety checks
                  still run on what you type. Live AI can still send your question to its provider. It ends when you close the tab.
                </p>
                <label className="mt-3 flex items-center gap-2 text-sm font-medium text-ink-900">
                  <input type="checkbox" className="size-4" checked={anonymous} onChange={(e) => setAnonymous(e.target.checked)} />
                  Turn on anonymous mode
                </label>
              </div>
            </div>
          </Card>
        </div>

        <div className="space-y-6">
          {account?.secured && (
            <Card>
              <h2 className="text-base font-semibold text-ink-900">Account session</h2>
              <Button variant="secondary" size="sm" className="mt-3" loading={signOut.isPending} onClick={() => signOut.mutate()}>
                <LogOut className="size-4" aria-hidden /> Sign out
              </Button>
              {signOut.isError && <p role="alert" className="mt-2 text-sm text-danger-600">Could not sign out. Please try again.</p>}
            </Card>
          )}
          <Card>
            <h2 className="flex items-center gap-2 font-sans text-base font-semibold text-ink-900">
              <ShieldCheck className="size-5 text-plum-700" aria-hidden /> What is kept about you
            </h2>
            {anonymous ? <p className="mt-3 text-sm text-ink-700">Leave anonymous mode to view or manage your saved records.</p> : (
            <>
            <ul className="mt-3 divide-y divide-plum-100 text-sm">
              {summary.data?.stored.map((s) => (
                <li key={s.key} className="flex items-start justify-between gap-4 py-2">
                  <span className="text-ink-700">{s.what}</span>
                  <span className="font-semibold text-ink-900">{s.count}</span>
                </li>
              ))}
            </ul>
            <h3 className="mt-5 text-sm font-semibold text-ink-900">What SakhiSahay does not store</h3>
            <ul className="mt-1 list-disc space-y-0.5 pl-5 text-sm text-ink-700">
              {summary.data?.never_stored.map((n) => (
                <li key={n}>{n}</li>
              ))}
            </ul>
            </>
            )}
            <p className="mt-3 text-sm text-ink-700">
              Live questions go to the model provider shown in the Assistant, such as Groq or Google Gemini. If you choose to
              share tracker context, cycle statistics and symptom counts are sent with the question. Turn off live AI to keep
              your question within SakhiSahay. The provider handles live requests under its own data policy.
            </p>
            <p className="mt-4 text-sm text-ink-700">
              Your setup answers (name, language, what you want help with, pregnancy status) are kept on this phone only.{" "}
              <Link to="/onboarding" className="font-medium text-plum-700 underline decoration-plum-300 underline-offset-2">Change them</Link>
            </p>
            {!anonymous && summary.data && <p className="mt-4 text-xs text-ink-400">{summary.data.rights_note}</p>}
          </Card>

          {!anonymous && <Card>
            <h2 className="font-sans text-base font-semibold text-ink-900">Take it with you, or delete it</h2>
            <div className="mt-3 flex flex-wrap gap-2">
              <Button variant="secondary" loading={exportData.isPending} onClick={() => exportData.mutate()}>
                <Download className="size-4" aria-hidden /> Download my data
              </Button>
              <Button variant="danger" disabled={total === 0} onClick={() => setConfirmErase(true)}>
                <Trash2 className="size-4" aria-hidden /> Delete everything
              </Button>
            </div>
            {erase.isSuccess && <p className="mt-2 text-sm text-ink-700">Everything was deleted.</p>}
          </Card>}
        </div>
      </div>

      <Dialog
        open={confirmErase && !anonymous}
        onClose={() => setConfirmErase(false)}
        title="Delete everything?"
        description={`This permanently deletes all ${total} records: periods, symptoms and saved check results. It cannot be undone. Type DELETE to confirm.`}
        footer={
          <>
            <Button variant="ghost" onClick={() => setConfirmErase(false)}>Cancel</Button>
            <Button variant="danger" disabled={typed !== "DELETE"} loading={erase.isPending} onClick={() => erase.mutate()}>
              Delete permanently
            </Button>
          </>
        }
      >
        <input className={inputCls} value={typed} onChange={(e) => setTyped(e.target.value)} placeholder="DELETE" aria-label="Type DELETE to confirm" />
      </Dialog>
    </div>
  );
}
