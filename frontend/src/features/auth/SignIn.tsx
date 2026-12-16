import { useMutation } from "@tanstack/react-query";
import { ArrowRight, LockKeyhole } from "lucide-react";
import { useState, type FormEvent } from "react";

import { ErrorText } from "../../components/ui/ErrorText";
import { inputStyle, primaryStyle } from "../../components/ui/controls";
import { WorkspaceSession } from "./session";

export function SignIn({ onSignIn }: { onSignIn: (session: WorkspaceSession) => void }) {
  const [register, setRegister] = useState(false);
  const auth = useMutation({
    mutationFn: (form: FormData) => WorkspaceSession.signIn(
      String(form.get("email")), String(form.get("password")), register,
    ),
    onSuccess: onSignIn,
  });

  return (
    <form id="workspace-sign-in" className="panel grid content-center gap-4 p-5 sm:p-7" onSubmit={(event: FormEvent<HTMLFormElement>) => {
      event.preventDefault();
      auth.mutate(new FormData(event.currentTarget));
    }}>
      <div>
        <span className="mb-4 grid size-10 place-items-center rounded-xl bg-accent-soft text-accent-ink"><LockKeyhole size={18} aria-hidden="true" /></span>
        <h2 className="text-xl font-semibold tracking-tight">{register ? "Create an account" : "Sign in to your workspace"}</h2>
        <p className="mt-1 text-sm text-muted">{register ? "Use at least 12 characters for your password." : "Use your email and password to continue."}</p>
      </div>
      <label className="grid gap-1.5 text-sm font-medium">Email
        <input className={inputStyle} name="email" type="email" autoComplete="email" required placeholder="you@example.com" />
      </label>
      <label className="grid gap-1.5 text-sm font-medium">Password
        <input className={inputStyle} name="password" type="password" autoComplete={register ? "new-password" : "current-password"} minLength={register ? 12 : 1} maxLength={128} required />
      </label>
      <ErrorText error={auth.error} />
      <button className={primaryStyle} disabled={auth.isPending}>
        {auth.isPending ? (register ? "Creating account…" : "Signing in…") : (register ? "Create account" : "Sign in")}
        <ArrowRight size={16} aria-hidden="true" />
      </button>
      <p className="text-center text-sm text-muted">
        {register ? "Already have an account?" : "New to the workspace?"}{" "}
        <button className="font-semibold text-brand underline decoration-brand/35 underline-offset-4 enabled:cursor-pointer hover:decoration-brand disabled:opacity-50" type="button" disabled={auth.isPending} onClick={() => { auth.reset(); setRegister(!register); }}>
          {register ? "Sign in" : "Create an account"}
        </button>
      </p>
    </form>
  );
}
