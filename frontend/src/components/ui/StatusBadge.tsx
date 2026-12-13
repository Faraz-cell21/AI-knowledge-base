interface StatusBadgeProps {
  status: "success" | "warning" | "error" | "neutral";
  children: string;
}

const styles: Record<StatusBadgeProps["status"], string> = {
  success: "bg-emerald-400/10 text-emerald-300",
  warning: "bg-amber-400/10 text-amber-300",
  error: "bg-rose-400/10 text-rose-300",
  neutral: "bg-slate-400/10 text-slate-300",
};

export function StatusBadge({ status, children }: StatusBadgeProps) {
  return (
    <span
      className={`inline-flex items-center rounded-full px-2.5 py-1 text-xs font-medium ${styles[status]}`}
    >
      {children}
    </span>
  );
}