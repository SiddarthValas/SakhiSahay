import { useState, type FormEvent } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { LockKeyhole, LogIn, UserPlus } from "lucide-react";
import { Mark } from "@/components/layout/AppShell";
import { GhostMark } from "@/components/privacy/Ghost";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Input } from "@/components/ui/Field";
import { api, ApiError } from "@/lib/api";
import { usePrivacy } from "@/lib/privacy";
import { markOnboarded, saveProfile, setProfileAccount } from "@/lib/profile";
import { useAuth } from "./AuthContext";

export function LoginRequiredCard({
  title = "Log in to save and view your personal records",
  description = "Your periods, symptoms, saved PCOS checks, and doctor summaries are private to your own account. You can still ask questions, check medicines, and run an anonymous PCOS self-check without logging in.",
}: {
  title?: string;
  description?: string;
}) {
  return (
    <Card className="mx-auto max-w-xl text-center">
      <span className="mx-auto flex size-12 items-center justify-center rounded-2xl bg-plum-100 text-plum-700">
        <LockKeyhole className="size-6" aria-hidden />
      </span>
      <h1 className="mt-4 font-display text-2xl font-semibold text-ink-900">{title}</h1>
      <p className="mx-auto mt-2 max-w-[48ch] text-sm leading-relaxed text-ink-600">{description}</p>
      <div className="mt-6 flex flex-wrap justify-center gap-3">
        <Link
          to="/login"
          className="inline-flex h-11 items-center gap-2 rounded-2xl bg-plum-700 px-5 text-sm font-semibold text-white hover:bg-plum-800"
        >
          <LogIn className="size-4" aria-hidden /> Log in
        </Link>
        <Link
          to="/signup"
          className="inline-flex h-11 items-center gap-2 rounded-2xl border border-plum-200 bg-white px-5 text-sm font-semibold text-plum-800 hover:bg-plum-50"
        >
          <UserPlus className="size-4" aria-hidden /> Sign up
        </Link>
      </div>
      <p className="mt-4 text-xs text-ink-500">
        Or{" "}
        <Link to="/assistant" className="font-medium text-plum-700 underline underline-offset-2">
          ask a health question anonymously
        </Link>{" "}
        or{" "}
        <Link to="/medicines" className="font-medium text-plum-700 underline underline-offset-2">
          look up Jan Aushadhi medicines
        </Link>
        .
      </p>
    </Card>
  );
}

export function LoginPage() {
  const { login } = useAuth();
  const { setAnonymous } = usePrivacy();
  const navigate = useNavigate();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await login(email.trim(), password);
      setAnonymous(false);
      markOnboarded();
      navigate("/", { replace: true });
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not log in. Please try again.");
    } finally {
      setSubmitting(false);
    }
  }

  function continueAnon() {
    setAnonymous(true);
    markOnboarded();
    navigate("/", { replace: true });
  }

  return (
    <main className="grid min-h-dvh place-items-center bg-ivory-50 px-4 py-12">
      <div className="w-full max-w-md space-y-6">
        <Link to="/welcome" className="flex items-center justify-center gap-2.5 text-plum-800">
          <Mark className="size-9 text-plum-700" />
          <span className="font-display text-2xl font-semibold">SakhiSahay</span>
        </Link>
        <Card>
          <h1 className="font-display text-2xl font-semibold text-ink-900">Log in</h1>
          <p className="mt-1 text-sm text-ink-500">Access your private cycle logs, alerts, and visit summaries.</p>
          <form onSubmit={handleSubmit} className="mt-5 space-y-4">
            <Input
              label="Email"
              type="email"
              autoComplete="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
            />
            <Input
              label="Password"
              type="password"
              autoComplete="current-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
            />
            {error && (
              <p role="alert" className="rounded-xl bg-rose-50 px-3 py-2 text-sm text-rose-800">
                {error}
              </p>
            )}
            <div className="text-right">
              <Link to="/forgot-password" className="text-xs font-medium text-plum-700 hover:underline">
                Forgot password?
              </Link>
            </div>
            <Button type="submit" className="w-full" loading={submitting} disabled={!email.trim() || !password}>
              Log in
            </Button>
          </form>
          <div className="mt-5 space-y-3 border-t border-ivory-200 pt-4 text-center text-sm">
            <p className="text-ink-600">
              New to SakhiSahay?{" "}
              <Link to="/signup" className="font-semibold text-plum-700 hover:underline">
                Create an account
              </Link>
            </p>
            <button
              type="button"
              onClick={continueAnon}
              className="inline-flex items-center gap-1.5 text-xs font-medium text-ink-500 hover:text-plum-700"
            >
              <GhostMark className="size-5 text-plum-400" /> Continue anonymously without logging in
            </button>
          </div>
        </Card>
      </div>
    </main>
  );
}

export function SignupPage() {
  const { signup } = useAuth();
  const { setAnonymous } = usePrivacy();
  const navigate = useNavigate();
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    if (password.length < 8) {
      setError("Password must be at least 8 characters.");
      return;
    }
    if (password !== confirm) {
      setError("Passwords do not match.");
      return;
    }
    setSubmitting(true);
    try {
      const created = await signup(email.trim(), password, name.trim() || "Friend");
      setAnonymous(false);
      setProfileAccount(created.account_id);
      if (name.trim()) saveProfile({ name: name.trim().slice(0, 40) });
      // New accounts go straight to onboarding; returning users on Log in skip it.
      navigate("/onboarding", { replace: true });
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not create account. Please try again.");
    } finally {
      setSubmitting(false);
    }
  }

  function continueAnon() {
    setAnonymous(true);
    markOnboarded();
    navigate("/", { replace: true });
  }

  return (
    <main className="grid min-h-dvh place-items-center bg-ivory-50 px-4 py-12">
      <div className="w-full max-w-md space-y-6">
        <Link to="/welcome" className="flex items-center justify-center gap-2.5 text-plum-800">
          <Mark className="size-9 text-plum-700" />
          <span className="font-display text-2xl font-semibold">SakhiSahay</span>
        </Link>
        <Card>
          <h1 className="font-display text-2xl font-semibold text-ink-900">Create your account</h1>
          <p className="mt-1 text-sm text-ink-500">Your records stay private to your own account and start empty.</p>
          <form onSubmit={handleSubmit} className="mt-5 space-y-4">
            <Input
              label="First name or nickname"
              value={name}
              maxLength={80}
              onChange={(e) => setName(e.target.value)}
              placeholder="e.g. Priya"
              required
            />
            <Input
              label="Email"
              type="email"
              autoComplete="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
            />
            <Input
              label="Password"
              type="password"
              autoComplete="new-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              hint="At least 8 characters."
              required
            />
            <Input
              label="Confirm password"
              type="password"
              autoComplete="new-password"
              value={confirm}
              onChange={(e) => setConfirm(e.target.value)}
              required
            />
            {error && (
              <p role="alert" className="rounded-xl bg-rose-50 px-3 py-2 text-sm text-rose-800">
                {error}
              </p>
            )}
            <Button type="submit" className="w-full" loading={submitting} disabled={!email.trim() || !password || !confirm}>
              Sign up
            </Button>
          </form>
          <div className="mt-5 space-y-3 border-t border-ivory-200 pt-4 text-center text-sm">
            <p className="text-ink-600">
              Already have an account?{" "}
              <Link to="/login" className="font-semibold text-plum-700 hover:underline">
                Log in
              </Link>
            </p>
            <button
              type="button"
              onClick={continueAnon}
              className="inline-flex items-center gap-1.5 text-xs font-medium text-ink-500 hover:text-plum-700"
            >
              <GhostMark className="size-5 text-plum-400" /> Continue anonymously without signing up
            </button>
          </div>
        </Card>
      </div>
    </main>
  );
}

export function ForgotPasswordPage() {
  const [email, setEmail] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [result, setResult] = useState<{ message: string; delivery: string } | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      setResult(await api.forgotPassword(email.trim()));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not request a reset right now.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <main className="grid min-h-dvh place-items-center bg-ivory-50 px-4 py-12">
      <div className="w-full max-w-md space-y-6">
        <Link to="/welcome" className="flex items-center justify-center gap-2.5 text-plum-800">
          <Mark className="size-9 text-plum-700" />
          <span className="font-display text-2xl font-semibold">SakhiSahay</span>
        </Link>
        <Card>
          <h1 className="font-display text-2xl font-semibold text-ink-900">Reset your password</h1>
          <p className="mt-1 text-sm text-ink-500">Enter your account email to generate a 15-minute password reset link.</p>
          {result ? (
            <div className="mt-5 space-y-3 text-sm text-ink-700">
              <p className="rounded-xl bg-sage-50 px-3.5 py-3 text-sage-900">{result.message}</p>
              {result.delivery === "log" && (
                <p className="text-xs text-ink-500">
                  SMTP email delivery is not configured on this server; the reset link has been written to the backend server log (<code>scripts/laptop-backend.log</code>).
                </p>
              )}
              <Link to="/login" className="inline-block text-sm font-semibold text-plum-700 hover:underline">
                Back to Log in
              </Link>
            </div>
          ) : (
            <form onSubmit={handleSubmit} className="mt-5 space-y-4">
              <Input label="Email" type="email" autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} required />
              {error && <p role="alert" className="rounded-xl bg-rose-50 px-3 py-2 text-sm text-rose-800">{error}</p>}
              <Button type="submit" className="w-full" loading={submitting} disabled={!email.trim()}>
                Send reset link
              </Button>
              <p className="text-center text-sm text-ink-600">
                <Link to="/login" className="font-semibold text-plum-700 hover:underline">Back to Log in</Link>
              </p>
            </form>
          )}
        </Card>
      </div>
    </main>
  );
}

export function ResetPasswordPage() {
  const [params] = useSearchParams();
  const token = params.get("token") ?? "";
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [done, setDone] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    if (!token) {
      setError("Missing reset token. Open the link from your reset message.");
      return;
    }
    if (password.length < 8) {
      setError("Password must be at least 8 characters.");
      return;
    }
    if (password !== confirm) {
      setError("Passwords do not match.");
      return;
    }
    setSubmitting(true);
    try {
      await api.resetPassword(token, password);
      setDone(true);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not reset password.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <main className="grid min-h-dvh place-items-center bg-ivory-50 px-4 py-12">
      <div className="w-full max-w-md space-y-6">
        <Link to="/welcome" className="flex items-center justify-center gap-2.5 text-plum-800">
          <Mark className="size-9 text-plum-700" />
          <span className="font-display text-2xl font-semibold">SakhiSahay</span>
        </Link>
        <Card>
          <h1 className="font-display text-2xl font-semibold text-ink-900">Set a new password</h1>
          {done ? (
            <div className="mt-4 space-y-4 text-sm text-ink-700">
              <p className="rounded-xl bg-sage-50 px-3.5 py-3 text-sage-900">Your password has been updated. All earlier sessions were signed out.</p>
              <Link to="/login" className="inline-flex h-11 w-full items-center justify-center rounded-2xl bg-plum-700 text-sm font-semibold text-white hover:bg-plum-800">
                Log in with your new password
              </Link>
            </div>
          ) : (
            <form onSubmit={handleSubmit} className="mt-5 space-y-4">
              <Input label="New password" type="password" autoComplete="new-password" value={password} onChange={(e) => setPassword(e.target.value)} hint="At least 8 characters." required />
              <Input label="Confirm new password" type="password" autoComplete="new-password" value={confirm} onChange={(e) => setConfirm(e.target.value)} required />
              {error && <p role="alert" className="rounded-xl bg-rose-50 px-3 py-2 text-sm text-rose-800">{error}</p>}
              <Button type="submit" className="w-full" loading={submitting} disabled={!password || !confirm}>
                Reset password
              </Button>
            </form>
          )}
        </Card>
      </div>
    </main>
  );
}
