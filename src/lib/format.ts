const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const DAYS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];

export function formatDate(iso: string): string {
  const [year, month, day] = iso.split("-").map(Number);
  return `${day} ${MONTHS[month - 1]} ${year}`;
}

export function weekday(iso: string): string {
  const [year, month, day] = iso.split("-").map(Number);
  return DAYS[new Date(Date.UTC(year, month - 1, day)).getUTCDay()];
}

export function sgd(amount: number): string {
  return `S$${Math.round(amount).toLocaleString("en-SG")}`;
}

export function digits(n: number): string {
  return n.toLocaleString("en-SG");
}

export function oneIn(probability: number): string {
  if (probability <= 0) return "—";
  return `1 in ${Math.round(1 / probability).toLocaleString("en-SG")}`;
}

export function clock(time?: string): string {
  if (!time || !time.includes(":")) return "";
  const [hourText, minuteText] = time.split(":");
  const hour = Number(hourText);
  const suffix = hour >= 12 ? "pm" : "am";
  const twelve = hour % 12 || 12;
  return `${twelve}:${minuteText.slice(0, 2)}${suffix}`;
}
