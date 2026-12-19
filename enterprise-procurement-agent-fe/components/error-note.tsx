import { errorMessage } from "@/lib/errors";

export function ErrorNote({ error, fallback }: { error: unknown; fallback?: string }) {
  if (!error) return null;
  return (
    <p role="alert" className="mt-3 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm font-medium text-red-700">
      {errorMessage(error, fallback)}
    </p>
  );
}
