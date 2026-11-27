import { getLocale } from '#lib/paraglide/runtime.js';

// Display formatting only (German numbers and dates). No calculations of KPIs here.

export const DAY_MS = 86_400_000;

const numberFormats = new Map<number, Intl.NumberFormat>();

function numberFormat(digits: number): Intl.NumberFormat {
	let format = numberFormats.get(digits);
	if (!format) {
		format = new Intl.NumberFormat(getLocale(), {
			minimumFractionDigits: digits,
			maximumFractionDigits: digits
		});
		numberFormats.set(digits, format);
	}
	return format;
}

/** 1.258,40 — or "–" for a missing value. */
export function formatNumber(value: number | null | undefined, digits = 2): string {
	return value == null || !Number.isFinite(value) ? '–' : numberFormat(digits).format(value);
}

export function formatInt(value: number | null | undefined): string {
	return formatNumber(value, 0);
}

/** A rate from the API (fraction 0..1) as "97,66 %". */
export function formatRate(value: number | null | undefined, digits = 2): string {
	return value == null ? '–' : `${formatNumber(value * 100, digits)} %`;
}

/**
 * Local midnight of an API date ("2026-09-01") or timestamp ("2026-09-01T09:25:01", no time
 * zone = local time). Date.parse would read a date-only string as UTC, so we split it ourselves.
 */
export function dayStart(value: string): number {
	const [y, mo, d] = value.slice(0, 10).split('-').map(Number);
	return new Date(y, mo - 1, d).getTime();
}

/** Milliseconds → "2026-09-01" (local date), the format of the API's date parameters. */
export function toIsoDay(ms: number): string {
	const date = new Date(ms);
	const pad = (n: number) => String(n).padStart(2, '0');
	return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}`;
}

const dateFormat = new Intl.DateTimeFormat(getLocale(), {
	day: '2-digit',
	month: '2-digit',
	year: 'numeric'
});
const dateTimeFormat = new Intl.DateTimeFormat(getLocale(), {
	day: '2-digit',
	month: '2-digit',
	year: 'numeric',
	hour: '2-digit',
	minute: '2-digit'
});

/** "17.09.2026" from milliseconds or an API date. */
export function formatDate(value: number | string | null | undefined): string {
	if (value == null) return '–';
	return dateFormat.format(typeof value === 'string' ? dayStart(value) : value);
}

/** "27.11.2026, 12:51" from an API date-time (with time zone, e.g. detected_at). */
export function formatDateTime(value: string | null | undefined): string {
	return value == null ? '–' : dateTimeFormat.format(new Date(value));
}

/** ISO calendar week of a date (for the tooltip of weekly points). */
export function isoWeek(ms: number): number {
	const date = new Date(ms);
	date.setHours(0, 0, 0, 0);
	date.setDate(date.getDate() + 3 - ((date.getDay() + 6) % 7)); // Thursday of this week
	const firstThursday = new Date(date.getFullYear(), 0, 4);
	return (
		1 +
		Math.round(
			((date.getTime() - firstThursday.getTime()) / DAY_MS -
				3 +
				((firstThursday.getDay() + 6) % 7)) /
				7
		)
	);
}
