import { createContext, useCallback, useContext, useEffect, useLayoutEffect, useRef, type ReactNode } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { clearProfile, setProfileAccount } from "@/lib/profile";
import type { AccountSession } from "@/lib/types";

const SESSION_KEY = ["account-session"] as const;
const SIGNED_OUT: AccountSession = {
  mode: "session",
  authenticated: false,
  account_id: null,
  display_name: null,
  email: null,
};

interface AuthApi {
  session: AccountSession;
  authenticated: boolean;
  loading: boolean;
  login: (email: string, password: string) => Promise<AccountSession>;
  signup: (email: string, password: string, displayName: string) => Promise<AccountSession>;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthApi | null>(null);

export function useAuth(): AuthApi {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient();
  const query = useQuery({
    queryKey: SESSION_KEY,
    queryFn: api.account,
    refetchOnWindowFocus: "always",
    refetchInterval: 60_000,
    retry: false,
  });

  const session: AccountSession = query.data ?? SIGNED_OUT;
  const principal = session.authenticated ? session.account_id : null;
  const prevPrincipal = useRef<string | null | undefined>(undefined);

  // Clear cached personal queries and browser-scoped profile whenever the active account changes or logs out.
  useLayoutEffect(() => {
    if (prevPrincipal.current !== undefined && prevPrincipal.current !== principal) {
      if (prevPrincipal.current) {
        setProfileAccount(prevPrincipal.current);
        clearProfile();
      }
      queryClient.removeQueries({ predicate: (q) => q.queryKey[0] !== SESSION_KEY[0] });
      queryClient.getMutationCache().clear();
    }
    setProfileAccount(principal);
    prevPrincipal.current = principal;
  }, [principal, queryClient]);

  useEffect(() => {
    const expire = () => {
      queryClient.removeQueries({ predicate: (q) => q.queryKey[0] !== SESSION_KEY[0] });
      queryClient.setQueryData<AccountSession>(SESSION_KEY, SIGNED_OUT);
    };
    window.addEventListener("ss-account-expired", expire);
    return () => window.removeEventListener("ss-account-expired", expire);
  }, [queryClient]);

  const login = useCallback(
    async (email: string, password: string) => {
      const next = await api.login(email, password);
      queryClient.removeQueries({ predicate: (q) => q.queryKey[0] !== SESSION_KEY[0] });
      queryClient.setQueryData(SESSION_KEY, next);
      return next;
    },
    [queryClient],
  );

  const signup = useCallback(
    async (email: string, password: string, displayName: string) => {
      const next = await api.signup(email, password, displayName);
      queryClient.removeQueries({ predicate: (q) => q.queryKey[0] !== SESSION_KEY[0] });
      queryClient.setQueryData(SESSION_KEY, next);
      return next;
    },
    [queryClient],
  );

  const logout = useCallback(async () => {
    try {
      await api.logout();
    } finally {
      if (principal) {
        setProfileAccount(principal);
        clearProfile();
      }
      setProfileAccount(null);
      queryClient.removeQueries({ predicate: (q) => q.queryKey[0] !== SESSION_KEY[0] });
      queryClient.getMutationCache().clear();
      queryClient.setQueryData(SESSION_KEY, SIGNED_OUT);
    }
  }, [principal, queryClient]);

  return (
    <AuthContext.Provider
      value={{
        session,
        authenticated: !!session.authenticated && !!session.account_id,
        loading: query.isPending,
        login,
        signup,
        logout,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}
