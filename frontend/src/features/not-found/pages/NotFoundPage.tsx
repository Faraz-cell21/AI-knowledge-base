export function NotFoundPage() {
  return (
    <div className="flex min-h-[60vh] flex-col items-center justify-center text-center">
      <h1 className="text-5xl font-semibold text-indigo-300">404</h1>
      <p className="mt-4 text-lg font-medium text-slate-200">
        Page not found
      </p>
      <p className="mt-2 text-sm text-slate-500">
        The page you're looking for doesn't exist.
      </p>
    </div>
  );
}
