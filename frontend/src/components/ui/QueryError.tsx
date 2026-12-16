import { ErrorText } from "./ErrorText";
import { buttonStyle } from "./controls";

export function QueryError({ error, retry }: { error: Error; retry: () => void }) {
  return (
    <div className="flex flex-wrap items-center gap-3">
      <ErrorText error={error} />
      <button type="button" className={buttonStyle} onClick={retry}>Try again</button>
    </div>
  );
}
