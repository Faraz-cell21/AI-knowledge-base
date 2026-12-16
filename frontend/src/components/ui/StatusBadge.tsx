interface StatusBadgeProps {
  status: "success" | "warning" | "error" | "neutral" | "progress";
  children: string;
}

const styles: Record<StatusBadgeProps["status"], string> = {
  success: "border-transparent bg-brand-soft text-brand",
  warning: "border-transparent bg-warn-soft text-warn",
  error: "border-transparent bg-danger-soft text-danger",
  neutral: "border-line bg-surface text-body",
  progress: "border-transparent bg-accent-soft text-accent-ink",
};

export function StatusBadge({ status, children }: StatusBadgeProps) {
  return (
    <span className={`inline-flex shrink-0 items-center rounded-full border px-2 text-[11px] leading-[18px] font-medium whitespace-nowrap ${styles[status]}`}>
      {children}
    </span>
  );
}
