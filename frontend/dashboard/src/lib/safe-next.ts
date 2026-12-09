/** Where to go after login. Only paths on this site, so a link can't send people elsewhere
 * (or crash the router with a disguised address). */
export function safeNext(next: string | null): string {
  // eslint-disable-next-line no-control-regex -- rejecting control characters is the point
  if (!next || !next.startsWith('/') || /[\u0000- \\]/.test(next)) return '/'
  const url = new URL(next, window.location.origin)
  if (url.origin !== window.location.origin) return '/'
  return url.pathname + url.search + url.hash
}
