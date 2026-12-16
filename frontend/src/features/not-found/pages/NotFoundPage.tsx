import { ArrowLeft, Compass } from "lucide-react";
import { Link } from "react-router-dom";

import { primaryStyle } from "../../../components/ui/controls";

export function NotFoundPage() {
  return (
    <div className="panel flex min-h-80 flex-col items-center justify-center p-6 text-center">
      <span className="mb-4 grid size-12 place-items-center rounded-xl bg-accent-soft text-accent-ink"><Compass size={24} aria-hidden="true" /></span>
      <h1 className="text-3xl font-semibold tracking-tight">Page not found</h1>
      <p className="mt-2 text-sm text-muted">Check the address or return to the dashboard.</p>
      <Link className={`${primaryStyle} mt-5`} to="/"><ArrowLeft size={16} aria-hidden="true" /> Back to dashboard</Link>
    </div>
  );
}
