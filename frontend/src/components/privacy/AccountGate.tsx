import { createContext, useContext, useEffect, useLayoutEffect, useState, type FormEvent, type ReactNode } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Input } from "@/components/ui/Field";
import { api, ApiError } from "@/lib/api";
import { setProfileAccount } from "@/lib/profile";
import type { AccountSession } from "@/lib/types";

const ACCOUNT_KEY = ["account-session"] as const;
const SIGNED_OUT: AccountSession = { mode: "session", account_id: null };
const AccountContext = createContext<{ secured: boolean; signOut: () => Promise<void> } | null>(null);

export const useAccount = () => useContext(AccountContext);

export function AccountGate({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient();
  const account = useQuery({ queryKey: ACCOUNT_KEY, queryFn: api.account, refetchOnWindowFocus: "always", refetchInterval: 30_000 });
  const [accessKey, setAccessKey] = useState("");
  const [scope, setScope] = useState<string | null>(null);
  const principal = account.isError ? null : account.data?.mode === "local" ? "local-demo" : account.data?.account_id ?? null;
  const signIn = useMutation({
    mutationFn: api.signIn,
    onSuccess: (result) => {
      setAccessKey("");
      queryClient.setQueryData(ACCOUNT_KEY, result);
    },
  });

  useLayoutEffect(() => {
    setProfileAccount(principal === "local-demo" ? null : principal);
    queryClient.removeQueries({ predicate: (query) => query.queryKey[0] !== ACCOUNT_KEY[0] });
    queryClient.getMutationCache().clear();
    setScope(principal);
  }, [principal, queryClient]);

  useEffect(() => {
    const expire = () => queryClient.setQueryData<AccountSession>(ACCOUNT_KEY, (old) => old?.mode === "session" ? SIGNED_OUT : old);
    window.addEventListener("ss-account-expired", expire);
    return () => window.removeEventListener("ss-account-expired", expire);
  }, [queryClient]);

  async function signOut() {
    await api.signOut();
    queryClient.setQueryData(ACCOUNT_KEY, SIGNED_OUT);
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    if (accessKey.trim() && !signIn.isPending) signIn.mutate(accessKey.trim());
  }

  if (principal && principal === scope) {
    return <AccountContext.Provider value={{ secured: account.data?.mode === "session", signOut }}>{children}</AccountContext.Provider>;
  }
  return (
    <main className="grid min-h-dvh place-items-center bg-ivory-50 px-4 py-12">
      <Card className="w-full max-w-md">
        {account.isError ? (
          <div className="space-y-3" role="alert">
            <h1 className="text-xl font-semibold text-ink-900">Could not check your session</h1>
            <Button variant="secondary" onClick={() => void account.refetch()}>Try again</Button>
          </div>
        ) : account.isPending || principal ? (
          <p role="status" className="text-sm text-ink-600">Opening SakhiSahay…</p>
        ) : (
          <form onSubmit={submit} className="space-y-4">
            <h1 className="text-2xl font-semibold text-ink-900">Sign in to SakhiSahay</h1>
            <Input
              label="Account access key"
              type="password"
              value={accessKey}
              maxLength={128}
              onChange={(event) => setAccessKey(event.target.value)}
              error={signIn.error instanceof ApiError ? signIn.error.message : undefined}
              hint="Use the key issued by your SakhiSahay administrator."
              required
            />
            <Button type="submit" loading={signIn.isPending} disabled={!accessKey.trim()}>Sign in</Button>
          </form>
        )}
      </Card>
    </main>
  );
}
