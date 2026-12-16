import { useMutation } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";

import { ErrorText } from "../../components/ui/ErrorText";
import { buttonStyle, inputStyle, primaryStyle } from "../../components/ui/controls";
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
    <form className="panel grid max-w-md gap-4 p-5 sm:p-6" onSubmit={(event: FormEvent<HTMLFormElement>) => {
      event.preventDefault();
      auth.mutate(new FormData(event.currentTarget));
    }}>
      <h2 className="text-lg font-semibold">{register ? "Create an account" : "Sign in to your workspace"}</h2>
      <label className="grid gap-2 text-sm">Email
        <input className={inputStyle} name="email" type="email" autoComplete="email" required />
      </label>
      <label className="grid gap-2 text-sm">Password
        <input className={inputStyle} name="password" type="password" autoComplete={register ? "new-password" : "current-password"} minLength={register ? 12 : 1} maxLength={128} required />
      </label>
      <ErrorText error={auth.error} />
      <div className="flex flex-wrap gap-3">
        <button className={primaryStyle} disabled={auth.isPending}>{register ? "Create account" : "Sign in"}</button>
        <button className={buttonStyle} type="button" disabled={auth.isPending} onClick={() => { auth.reset(); setRegister(!register); }}>
          {register ? "Back to sign in" : "Create an account"}
        </button>
      </div>
    </form>
  );
}
