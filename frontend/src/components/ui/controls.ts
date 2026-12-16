export const inputStyle = "min-h-10 w-full rounded-lg border border-edge bg-surface px-3 py-2 text-sm text-ink placeholder:text-muted focus:border-focus";

const buttonBase = "inline-flex min-h-10 items-center justify-center gap-2 rounded-lg border px-3.5 py-2 text-sm font-semibold transition-colors enabled:cursor-pointer disabled:opacity-50";

export const buttonStyle = `${buttonBase} border-line bg-surface shadow-xs hover:bg-subtle`;
export const primaryStyle = `${buttonBase} border-brand bg-brand text-white hover:border-brand-hover hover:bg-brand-hover`;
export const accentStyle = `${buttonBase} border-transparent bg-accent text-sidebar hover:bg-accent-hover focus-visible:outline-accent`;
