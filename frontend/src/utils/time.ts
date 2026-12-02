// "il y a 12 s" / "il y a 3 min" / "il y a 2 h" / "il y a 5 j", pour un horodatage ISO.
export function formatAgo(iso: string, now: number = Date.now()): string {
  const seconds = Math.max(0, Math.round((now - new Date(iso).getTime()) / 1000));
  if (seconds < 60) return `il y a ${seconds} s`;
  if (seconds < 3600) return `il y a ${Math.floor(seconds / 60)} min`;
  if (seconds < 86400) return `il y a ${Math.floor(seconds / 3600)} h`;
  return `il y a ${Math.floor(seconds / 86400)} j`;
}

// "dans 59 min" / "dans 2 h" / "dans 3 j", pour un horodatage ISO dans le futur.
export function formatIn(iso: string, now: number = Date.now()): string {
  const seconds = Math.max(0, Math.round((new Date(iso).getTime() - now) / 1000));
  if (seconds < 60) return `dans ${seconds} s`;
  if (seconds < 3600) return `dans ${Math.floor(seconds / 60)} min`;
  if (seconds < 86400) return `dans ${Math.floor(seconds / 3600)} h`;
  return `dans ${Math.floor(seconds / 86400)} j`;
}
