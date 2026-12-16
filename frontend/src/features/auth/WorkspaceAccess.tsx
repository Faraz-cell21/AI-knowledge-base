import { Check, type LucideIcon } from "lucide-react";

import { SignIn } from "./SignIn";
import type { WorkspaceSession } from "./session";

export function WorkspaceAccess({ icon: Icon, title, features, onSignIn }: {
  icon: LucideIcon;
  title: string;
  features: string[];
  onSignIn: (session: WorkspaceSession) => void;
}) {
  return (
    <div className="grid gap-5 md:grid-cols-[minmax(0,1.15fr)_minmax(0,1fr)]">
      <section className="flex flex-col justify-center rounded-2xl bg-sidebar p-6 text-white sm:p-9">
        <span className="mb-5 grid size-12 place-items-center rounded-xl bg-accent text-sidebar"><Icon size={23} aria-hidden="true" /></span>
        <h2 className="max-w-md text-2xl leading-tight font-semibold tracking-tight sm:text-3xl">{title}</h2>
        <ul className="mt-5 grid max-w-md gap-3 text-sm leading-6 text-sidebar-text">
          {features.map((feature) => (
            <li key={feature} className="flex items-start gap-3">
              <Check size={16} className="mt-1 shrink-0 text-accent" aria-hidden="true" />
              {feature}
            </li>
          ))}
        </ul>
      </section>
      <SignIn onSignIn={onSignIn} />
    </div>
  );
}
