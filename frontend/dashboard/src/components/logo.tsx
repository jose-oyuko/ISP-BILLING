export function Logo({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 32 32" aria-hidden className={className}>
      <rect width="32" height="32" rx="8" className="fill-primary" />
      <path
        d="M9 20a10 10 0 0 1 14 0M12 23a5.5 5.5 0 0 1 8 0"
        className="stroke-primary-foreground"
        strokeWidth="2.5"
        fill="none"
        strokeLinecap="round"
      />
      <circle cx="16" cy="25.5" r="1.5" className="fill-primary-foreground" />
    </svg>
  )
}
