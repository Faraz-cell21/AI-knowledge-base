import type { FormEvent } from "react";
import { Upload } from "lucide-react";

import { ErrorText } from "../../../components/ui/ErrorText";
import { primaryStyle } from "../../../components/ui/controls";
import { acceptedFiles } from "../api";

export function FileForm({ label, inputLabel, onFile, pending, disabled, error }: {
  label: string;
  inputLabel: string;
  onFile: (file: File, reset: () => void) => void;
  pending: boolean;
  disabled?: boolean;
  error: Error | null;
}) {
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const file = new FormData(form).get("file");
    if (file instanceof File && file.name) onFile(file, () => form.reset());
  }

  return (
    <form className="grid gap-3 rounded-xl border border-line bg-nav p-5" onSubmit={submit}>
      <label className="grid gap-2 text-sm font-medium">
        {inputLabel}
        <input type="file" name="file" accept={acceptedFiles} required disabled={pending || disabled} className="block w-full min-w-0 text-sm text-body file:mr-3 file:rounded-lg file:border-0 file:bg-subtle file:px-3 file:py-2 file:text-ink" />
      </label>
      <p className="text-xs leading-5 text-muted">PDF, Word, PowerPoint, Excel, CSV, text, Markdown, JSON, HTML, XML, PNG, and JPEG.</p>
      <ErrorText error={error} />
      <button className={`${primaryStyle} justify-self-start`} disabled={pending || disabled}>
        <Upload size={16} /> {pending ? "Uploading…" : label}
      </button>
    </form>
  );
}
