import type { Schemas } from '#lib/api.ts';
import { alarmTitle } from '#lib/alarms.ts';
import { formatDate, formatInt, formatNumber, formatRate } from '#lib/format.ts';
import { m } from '#lib/paraglide/messages.js';

// German sentences for the findings the backend sends as codes (GET /api/findings: kind, metric,
// params, onset). The backend computes every number; this file only puts them into words.

export type FindingOut = Schemas['FindingOut'];

/** Stable key of a finding (for the list and the selection). */
export function findingKey(f: FindingOut): string {
	return [f.kind, f.group, f.metric, f.onset?.started ?? '', f.context?.fixture_carrier ?? ''].join(
		':'
	);
}

/** "Mittelwertverschiebung · Drehmoment ↑", "Auffälliger Werkstückträger 230", "Programmwechsel". */
export function findingTitle(f: FindingOut): string {
	if (f.kind === 'program_change') return m.finding_kind_program_change();
	if (f.kind === 'contradictory_ok') return m.finding_kind_contradictory_ok();
	const direction = f.kind === 'mean_shift' && (f.params.delta ?? 0) < 0 ? -1 : 1;
	return alarmTitle({
		kind: f.kind,
		metric: f.metric as 'torque' | 'angle' | 'rework',
		direction,
		context: f.context
	});
}

function unit(metric: FindingOut['metric']): string {
	return metric === 'torque' ? m.unit_torque() : metric === 'angle' ? m.unit_angle() : '';
}

/** The observation in one line, with the reference it was compared with. */
export function findingObservation(f: FindingOut): string {
	const p = f.params;
	const u = unit(f.metric);
	const value = (v: number | null | undefined, digits = 2) => `${formatNumber(v, digits)} ${u}`;
	switch (f.kind) {
		case 'mean_shift':
			return m.finding_mean_shift({
				current: value(p.current_mean),
				reference: value(p.reference_mean),
				sd: formatNumber(p.delta_sd, 1)
			});
		case 'spread_increase':
			return m.finding_spread_increase({
				current: value(p.current_stddev),
				reference: value(p.reference_stddev),
				factor: formatNumber(p.ratio, 1)
			});
		case 'rework_increase':
			return m.finding_rework_increase({
				current: formatRate(p.current_rate),
				reference: formatRate(p.reference_rate),
				factor: formatNumber(p.factor, 1)
			});
		case 'carrier_anomaly':
			return m.finding_carrier_anomaly({
				rate: formatRate(p.rate),
				events: formatInt(p.events),
				n: formatInt(p.n),
				others: formatRate(p.others_rate)
			});
		case 'program_change':
			return m.finding_program_change({
				torque: `${formatNumber(p.torque_min, 1)}–${formatNumber(p.torque_max, 1)}`,
				angle: `${formatNumber(p.angle_min, 0)}–${formatNumber(p.angle_max, 0)}`,
				previous: `${formatNumber(p.previous_torque_min, 1)}–${formatNumber(p.previous_torque_max, 1)}`
			});
		case 'contradictory_ok':
			return m.finding_contradictory_ok({
				events: formatInt(p.events),
				n: formatInt(p.n),
				zero: formatInt(p.zero_values)
			});
	}
}

/** Extra facts: sample size, kind of reference, products to check. */
export function findingFacts(f: FindingOut): string[] {
	const p = f.params;
	const facts: string[] = [];
	const n = p.current_n ?? p.n;
	if (n != null && f.kind !== 'contradictory_ok' && f.kind !== 'carrier_anomaly')
		facts.push(m.finding_n({ n: formatInt(n) }));
	if (f.kind === 'program_change')
		facts.push(
			p.replaces
				? m.finding_program_replaces()
				: m.finding_program_beside({ share: formatRate(p.share, 0) })
		);
	if (f.reference_kind === 'program_start') facts.push(m.finding_start_reference());
	if (f.product_ids?.length) facts.push(m.finding_products({ ids: f.product_ids.join(', ') }));
	return facts;
}

/** "01.09.2026 – 25.11.2026 · 51 Tage". */
export function findingPeriod(f: FindingOut): string {
	if (!f.onset) return '';
	const { started, detected, periods } = f.onset;
	const range =
		started === detected ? formatDate(started) : `${formatDate(started)} – ${formatDate(detected)}`;
	return `${range} · ${m.alarm_days({ count: periods })}`;
}
