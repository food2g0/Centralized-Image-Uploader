// The business operates on Philippine time (fixed UTC+8, no DST). Browser
// built-ins like `new Date().toISOString()` give the UTC calendar date,
// which is still "yesterday" for up to 8 hours every Manila morning -
// using that for "today" silently shows/defaults the wrong date during
// that window. This shifts the clock before reading the date, so it
// matches Manila's calendar day regardless of the browser's own timezone.
export function manilaTodayIso(): string {
  const manila = new Date(Date.now() + 8 * 60 * 60 * 1000);
  return manila.toISOString().slice(0, 10);
}

// The Manila calendar day (YYYY-MM-DD) of a server timestamp.
export function manilaDateIso(value: string): string {
  return new Date(new Date(value).getTime() + 8 * 60 * 60 * 1000).toISOString().slice(0, 10);
}

// Server timestamps (upload/audit/request times) are stored in UTC and
// rendered with `new Date(...).toLocaleString()` almost everywhere - that
// formats in the VIEWER's own browser/OS timezone, not Manila's. An admin
// whose laptop is set to a different timezone (or just UTC) sees the wrong
// wall-clock time for an event that actually happened on Philippine time.
// These pin the timezone explicitly so every viewer sees the same Manila
// time regardless of their own device's timezone setting.
const MANILA_DATETIME_FORMAT = new Intl.DateTimeFormat("en-PH", {
  timeZone: "Asia/Manila",
  year: "numeric",
  month: "short",
  day: "numeric",
  hour: "numeric",
  minute: "2-digit",
  hour12: true,
});

const MANILA_DATE_FORMAT = new Intl.DateTimeFormat("en-PH", {
  timeZone: "Asia/Manila",
  year: "numeric",
  month: "short",
  day: "numeric",
});

export function formatManilaDateTime(value: string | number | Date): string {
  return MANILA_DATETIME_FORMAT.format(new Date(value));
}

export function formatManilaDate(value: string | number | Date): string {
  return MANILA_DATE_FORMAT.format(new Date(value));
}
