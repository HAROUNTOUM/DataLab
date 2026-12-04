// The daily break, in Algiers time (UTC+1, no daylight saving). Keep in step with BREAK_START / BREAK_END on the server,
// which is the one that really locks the game; this only decides when to show the notice.
export const BREAK_START = process.env.NEXT_PUBLIC_BREAK_START ?? "12:00";
export const BREAK_END = process.env.NEXT_PUBLIC_BREAK_END ?? "13:30";

const toMinutes = (clock: string): number => {
  const [h, m] = clock.split(":").map(Number);
  return h * 60 + m;
};

export function algiersMinutes(now: Date): number {
  const parts = new Intl.DateTimeFormat("en-GB", { timeZone: "Africa/Algiers", hour: "2-digit", minute: "2-digit", hourCycle: "h23" }).formatToParts(now);
  const get = (type: string) => Number(parts.find((p) => p.type === type)?.value ?? 0);
  return get("hour") * 60 + get("minute");
}

export function isBreakTime(now: Date = new Date()): boolean {
  const current = algiersMinutes(now);
  return toMinutes(BREAK_START) <= current && current < toMinutes(BREAK_END);
}
