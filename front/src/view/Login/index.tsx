// ===========================================================================
//
// ████████╗███████╗██╗███╗   ██╗ ██████╗ ██╗  ██╗██╗   ██╗ █████╗
// ╚══██╔══╝██╔════╝██║████╗  ██║██╔════╝ ██║  ██║██║   ██║██╔══██╗
//    ██║   ███████╗██║██╔██╗ ██║██║  ███╗███████║██║   ██║███████║
//    ██║   ╚════██║██║██║╚██╗██║██║   ██║██╔══██║██║   ██║██╔══██║
//    ██║   ███████║██║██║ ╚████║╚██████╔╝██║  ██║╚██████╔╝██║  ██║
//    ╚═╝   ╚══════╝╚═╝╚═╝  ╚═══╝ ╚═════╝ ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝
//
// File        : index.tsx
// Project     : Distributed-Data-Center
// Author      : Enzo Dubeaurepaire
//
// Created     : Sunday December 06 2026
//
// ===========================================================================

import type { FormEvent } from "react";
import { useState } from "react";
import { Navigate, useLocation } from "react-router-dom";

import { Button } from "~/components/Button";
import { Field, FormError } from "~/components/Field";
import { APP_NAME, APP_SUBTITLE } from "~/constants/app";
import { useAuth } from "~/contexts/Auth";
import { errorMessage } from "~/helpers/Errors";

export default function Login() {
  const { login, status } = useAuth();
  const location = useLocation();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (status === "authenticated") {
    const target = (location.state as { from?: string } | null)?.from ?? "/";
    return <Navigate to={target} replace />;
  }

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      await login(username.trim(), password);
    } catch (loginError) {
      setError(errorMessage(loginError));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="flex min-h-full items-center justify-center bg-slate-50 px-6 py-12">
      <div className="w-full max-w-sm">
        <div className="mb-6">
          <p className="text-lg font-semibold text-slate-900">{APP_NAME}</p>
          <p className="text-sm text-slate-500">{APP_SUBTITLE}</p>
        </div>
        <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-card">
          <h1 className="text-base font-semibold text-slate-900">Sign in</h1>
          <p className="mt-1 text-sm text-slate-500">Administrator or editor account.</p>
          <form className="mt-6 space-y-4" onSubmit={handleSubmit}>
            <Field label="Username" htmlFor="username">
              <input id="username" className="input" autoComplete="username" autoFocus required value={username} onChange={(event) => setUsername(event.target.value)} />
            </Field>
            <Field label="Password" htmlFor="password">
              <input id="password" type="password" className="input" autoComplete="current-password" required value={password} onChange={(event) => setPassword(event.target.value)} />
            </Field>
            <FormError message={error} />
            <Button type="submit" className="w-full" loading={submitting || status === "loading"}>
              Sign in
            </Button>
          </form>
        </div>
      </div>
    </div>
  );
}
