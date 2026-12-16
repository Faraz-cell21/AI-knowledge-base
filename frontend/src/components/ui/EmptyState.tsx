import type { ReactNode } from "react";

interface EmptyStateProps {
  icon: ReactNode;
  title: string;
  description: string;
  action?: ReactNode;
}

export function EmptyState({
  icon,
  title,
  description,
  action,
}: EmptyStateProps) {
  return (
    <div className="flex min-h-48 flex-col items-center justify-center rounded-lg border border-dashed border-edge bg-surface px-5 py-8 text-center">
      <div className="mb-3 text-brand">
        {icon}
      </div>

      <h2 className="text-base font-semibold text-ink">
        {title}
      </h2>

      <p className="mt-1 max-w-md text-sm leading-6 text-muted">
        {description}
      </p>

      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}
