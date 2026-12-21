// 3/22 reports both sessions suspended on 3/20. The 6/3 report dates reopening to 6/2.
export const suspension = {
  from: "1919-03-20",
  through: "1919-06-01",
  reopened: "1919-06-02",
};
export const haltPeriod = "1919-04";
export function inPeriod(day: string, period: string) {
  return period === haltPeriod
    ? day >= "1919-03-01" && day < "1919-07-01"
    : day.startsWith(period);
}
export function haltedDays(from: string, to: string) {
  const days: string[] = [];
  for (let d = suspension.from; d <= suspension.through && d <= to;) {
    if (d >= from) days.push(d);
    const next = new Date(d + "T00:00:00Z");
    next.setUTCDate(next.getUTCDate() + 1);
    d = next.toISOString().slice(0, 10);
  }
  return days;
}
