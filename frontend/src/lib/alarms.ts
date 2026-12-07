import type { Schemas } from '#lib/api.ts';
import { m } from '#lib/paraglide/messages.js';

// German texts for the codes the backend sends with an alarm (kind, metric, severity, status).

export type Alarm = Schemas['AlarmOut'];
/** One finding inside an alarm. Since the management change (T+5:00) an alarm bundles all
 * ongoing findings of a station; the first finding is the headline. */
export type Finding = Schemas['AlarmFindingOut'];
export type Severity = Alarm['severity'];
export type AlarmStatus = Alarm['status'];

export function isActive(alarm: Alarm): boolean {
	return alarm.status !== 'resolved';
}

/** The findings of an alarm; older alarms without a list count as one finding (the headline). */
export function findingsOf(alarm: Alarm): Finding[] {
	if (alarm.findings.length) return alarm.findings;
	return [
		{
			kind: alarm.kind,
			metric: alarm.metric,
			direction: alarm.direction,
			severity: alarm.severity,
			screw_point_ids: alarm.screw_point_ids,
			onset_started: alarm.onset_started,
			onset_detected: alarm.onset_detected,
			periods: null,
			context: {},
			details: alarm.details
		}
	];
}

const kindTexts: Record<Alarm['kind'], () => string> = {
	mean_shift: m.alarm_kind_mean_shift,
	spread_increase: m.alarm_kind_spread_increase,
	rework_increase: m.alarm_kind_rework_increase,
	carrier_anomaly: m.alarm_kind_carrier_anomaly
};

const metricTexts: Record<Alarm['metric'], () => string> = {
	torque: m.alarm_metric_torque,
	angle: m.alarm_metric_angle,
	rework: m.alarm_metric_rework
};

export const severityTexts: Record<Severity, () => string> = {
	critical: m.severity_critical,
	warning: m.severity_warning
};

/** Zone of a finding's level between the technical limits (backend: app/services/zones.py). */
export const zoneTexts: Record<NonNullable<Finding['zone']>, () => string> = {
	normal: m.zone_normal,
	info: m.zone_info,
	warning: m.zone_warning,
	critical: m.zone_critical
};

export const statusTexts: Record<AlarmStatus, () => string> = {
	open: m.status_open,
	acknowledged: m.status_acknowledged,
	resolved: m.status_resolved
};

/** Symbol next to the colour (status never by colour alone). */
export function severitySymbol(alarm: Pick<Alarm, 'severity' | 'status'>): string {
	if (alarm.status === 'resolved') return '✓';
	return alarm.severity === 'critical' ? '▲' : '●';
}

/** "Streuungszunahme · Drehmoment", "Mittelwertverschiebung · Drehwinkel ↑" or "Auffälliger
 * Werkstückträger 230" (an alarm's title is the title of its headline finding). */
export function alarmTitle(
	item: Pick<Finding, 'kind' | 'metric' | 'direction'> & { context?: Finding['context'] }
): string {
	if (item.kind === 'carrier_anomaly') {
		const carrier = item.context?.fixture_carrier;
		return carrier ? m.alarm_kind_carrier_anomaly_of({ carrier }) : kindTexts.carrier_anomaly();
	}
	if (item.kind === 'rework_increase') return kindTexts.rework_increase();
	const arrow = item.kind === 'mean_shift' ? (item.direction > 0 ? ' ↑' : ' ↓') : '';
	return `${kindTexts[item.kind]()} · ${metricTexts[item.metric]()}${arrow}`;
}

export function metricText(metric: Alarm['metric']): string {
	return metricTexts[metric]();
}

const reasonTexts: Record<string, () => string> = {
	plc_nio: m.reason_plc_nio,
	plc_unconfirmed: m.reason_plc_unconfirmed,
	torque_low: m.reason_torque_low,
	torque_high: m.reason_torque_high,
	torque_flag: m.reason_torque_flag,
	angle_low: m.reason_angle_low,
	angle_high: m.reason_angle_high,
	angle_flag: m.reason_angle_flag,
	angle_no_value: m.reason_angle_no_value,
	unexplained: m.reason_unexplained
};

/** German text of a reason code; an unknown code is shown as delivered. */
export function reasonText(code: string): string {
	return reasonTexts[code]?.() ?? code;
}
