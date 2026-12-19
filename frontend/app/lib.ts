export type Data = Record<string, any>;
export async function api(route: string, data?: any) {
  const form = data instanceof FormData;
  const r = await fetch("/api/" + route, {
    cache: "no-store",
    method: data === undefined ? "GET" : "POST",
    headers: {
      "X-CareerPilot": "1",
      ...(!form ? { "Content-Type": "application/json" } : {}),
    },
    body: data === undefined ? undefined : form ? data : JSON.stringify(data),
  });
  const result = await r.json().catch(() => null);
  if (!r.ok || !result)
    throw Error(
      result?.detail || "Server unavailable. Check the API connection.",
    );
  return result;
}
export const fmt = (t: number, zone = "Asia/Kolkata") =>
  t
    ? new Date(t * 1000).toLocaleString("en-IN", {
        timeZone: zone,
        day: "numeric",
        month: "short",
        year: "numeric",
        hour: "numeric",
        minute: "2-digit",
      })
    : "—";
export function compensation(r: Data) {
  return (
    r.salary ||
    (r.amount != null
      ? r.amount.toLocaleString("en-IN") + " " + r.unit
      : "Undisclosed")
  );
}
export function bucket(values: string[]) {
  let map: Record<string, number> = Object.create(null);
  for (const k of values) map[k] = (map[k] || 0) + 1;
  return Object.entries(map)
    .sort((a, b) => b[1] - a[1])
    .map(([name, value]) => ({ name, value }));
}
export const attention = (r: Data) =>
  ["Needs Attention", "Verification Required", "Failed"].includes(r.status);
export const setup = (s: Data) => ({
  profile: s.profile,
  preferences: s.preferences,
  settings: s.settings,
  resume: s.resume,
  verified: s.verified,
});
