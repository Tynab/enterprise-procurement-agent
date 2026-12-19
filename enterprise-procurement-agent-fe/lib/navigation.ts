/** Where to go after signing in. Only paths on this site are followed: anything that would
 *  resolve to another origin (`//evil`, `/\evil`, `/<tab>/evil`, `https://evil`) falls back to "/". */
export function safeNext(value: string | null | undefined, origin: string): string {
  if (!value || !value.startsWith("/")) return "/";
  try {
    const url = new URL(value, origin);
    if (url.origin !== origin) return "/";
    return url.pathname + url.search + url.hash;
  } catch {
    return "/";
  }
}
