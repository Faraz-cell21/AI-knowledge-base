import type { ReactNode } from "react";

interface PageHeaderProps {
  title: string;
  description: string;
  action?: ReactNode;
}

export function PageHeader({
  title,
  description,
  action,
}: PageHeaderProps) {
  return (
    <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
      <div>
        <h1 className="text-3xl leading-tight font-semibold tracking-tight text-ink sm:text-4xl">
          {title}
        </h1>

        <p className="mt-1 text-sm text-muted">
          {description}
        </p>
      </div>

      {action}
    </div>
  );
}
