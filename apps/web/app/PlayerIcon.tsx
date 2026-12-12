export default function PlayerIcon({ kind }: { kind: "play" | "pause" | "expand" | "collapse" | "close" | "replay" }) {
  return <svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true" focusable="false">
    {kind === "play" ? <path d="m8 5 11 7-11 7Z" fill="currentColor" />
      : kind === "pause" ? <path d="M6 5h4v14H6zm8 0h4v14h-4z" fill="currentColor" />
      : <path d={kind === "close" ? "m6 6 12 12M18 6 6 18" : kind === "replay" ? "M4 10a8 8 0 1 1 1 8M4 4v6h6" : kind === "collapse" ? "M4 9h5V4m6 0v5h5M4 15h5v5m6 0v-5h5" : "M9 4H4v5m11-5h5v5M4 15v5h5m11-5v5h-5"} fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />}
  </svg>;
}
