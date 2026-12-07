<script lang="ts">
	import {
		type Finding,
		alarmTitle,
		findingsOf,
		reasonText,
		statusTexts,
		zoneTexts
	} from '#lib/alarms.ts';
	import type { Schemas } from '#lib/api.ts';
	import { groupText } from '#lib/findings.ts';
	import { formatDate, formatDateTime, formatInt, formatNumber, formatRate } from '#lib/format.ts';
	import { m } from '#lib/paraglide/messages.js';
	import SeverityTag from './SeverityTag.svelte';

	// Alarm detail (GET /api/alarms/{id}), design guideline §12: period/onset, screw points,
	// current value, reference, n, reasoning, possible influences, observation vs. interpretation.
	// One alarm bundles all findings of a station (management change T+5:00); each finding is
	// listed with its own values and can be shown in the chart.
	let {
		alarm,
		onback,
		onshow,
		onacknowledge,
		acknowledging,
		error
	}: {
		alarm: Schemas['AlarmDetailOut'];
		onback: () => void;
		onshow: (finding: Finding) => void;
		onacknowledge: () => void;
		acknowledging: boolean;
		error: string | null;
	} = $props();

	type Params = Record<string, number | null>;

	const findings = $derived(findingsOf(alarm));

	const influenceTexts: Record<Schemas['Influence']['field'], () => string> = {
		station_plc: m.influence_station_plc,
		description: m.influence_description
	};

	function unitOf(finding: Finding): string {
		return finding.metric === 'torque'
			? m.unit_torque()
			: finding.metric === 'angle'
				? m.unit_angle()
				: '';
	}

	/** Rows "label: value" of the observation at one screw point, depending on the finding kind. */
	function observation(finding: Finding, p: Params): [string, string][] {
		const unit = unitOf(finding);
		const withUnit = (value: number | null | undefined) => `${formatNumber(value)} ${unit}`;
		const withN = (value: number | null | undefined, n: number | null | undefined) =>
			m.alarm_value_n({ value: withUnit(value), n: formatInt(n) });
		if (finding.kind === 'mean_shift')
			return [
				[m.alarm_reference_mean(), withN(p.reference_mean, p.reference_n)],
				[m.alarm_current_mean(), withN(p.current_mean, p.current_n)],
				[
					m.alarm_delta(),
					`${withUnit(p.delta)} (${m.alarm_delta_sd({ value: formatNumber(p.delta_sd, 1) })})`
				]
			];
		if (finding.kind === 'spread_increase')
			return [
				[m.alarm_reference_sd(), withN(p.reference_stddev, p.reference_n)],
				[m.alarm_current_sd(), withN(p.current_stddev, p.current_n)],
				[m.alarm_factor(), `${formatNumber(p.ratio, 1)} ×`]
			];
		const rate = (value: number | null, events: number | null, n: number | null) =>
			m.alarm_rate_events({
				rate: formatRate(value),
				events: formatInt(events),
				n: formatInt(n)
			});
		if (finding.kind === 'carrier_anomaly')
			return [
				[m.alarm_carrier_rate(), rate(p.rate, p.events, p.n)],
				[m.alarm_others_rate(), rate(p.others_rate, p.others_events, p.others_n)],
				[m.alarm_factor(), `${formatNumber(p.factor, 1)} ×`]
			];
		return [
			[m.alarm_reference_rate(), rate(p.reference_rate, p.reference_events, p.reference_n)],
			[m.alarm_current_rate(), rate(p.current_rate, p.current_events, p.current_n)],
			[m.alarm_factor(), `${formatNumber(p.factor, 1)} ×`]
		];
	}

	function reasons(p: Params): [string, number][] {
		return Object.entries(p)
			.filter(([key, value]) => key.startsWith('reason_') && value)
			.map(
				([key, value]) =>
					[reasonText(key.slice('reason_'.length)), value as number] as [string, number]
			)
			.sort((a, b) => b[1] - a[1]);
	}

	function period(finding: Finding): string {
		const range = `${formatDate(finding.onset_started)} – ${formatDate(finding.onset_detected)}`;
		return finding.periods ? `${range} · ${m.alarm_days({ count: finding.periods })}` : range;
	}
</script>

<div class="flex items-center gap-2 border-b border-line px-3 py-2">
	<button type="button" class="btn-secondary" onclick={onback}>← {m.alarms_back()}</button>
	{#if alarm.status === 'open'}
		<button
			type="button"
			class="btn-primary ml-auto"
			onclick={onacknowledge}
			disabled={acknowledging}
		>
			{acknowledging ? m.alarms_acknowledging() : m.alarms_acknowledge()}
		</button>
	{/if}
</div>
{#if error}
	<p class="border-b border-line px-3 py-1 text-caption text-critical" role="alert">{error}</p>
{/if}

<div class="min-h-0 flex-1 space-y-4 overflow-y-auto px-3 py-3 text-table">
	<header class="space-y-1">
		<div class="flex items-center gap-2">
			<SeverityTag {alarm} />
			<span class="text-caption text-muted tabular-nums">#{alarm.id}</span>
		</div>
		<h2 class="text-panel leading-snug font-semibold">{alarmTitle(findings[0])}</h2>
	</header>

	<dl class="grid grid-cols-[auto_1fr] gap-x-3 gap-y-1">
		<dt class="text-ink-2">{m.alarm_field_status()}</dt>
		<dd>{statusTexts[alarm.status]()}</dd>
		<dt class="text-ink-2">{m.alarm_field_station()}</dt>
		<dd>{alarm.station}</dd>
		<dt class="text-ink-2">{m.alarm_field_points()}</dt>
		<dd>{alarm.screw_point_ids.join(', ')}</dd>
		<dt class="text-ink-2">{m.alarm_field_onset()}</dt>
		<dd class="tabular-nums">{formatDate(alarm.onset_started)}</dd>
		<dt class="text-ink-2">{m.alarm_field_last()}</dt>
		<dd class="tabular-nums">{formatDate(alarm.onset_detected)}</dd>
		{#if alarm.duration_days}
			<dt class="text-ink-2">{m.alarm_field_duration()}</dt>
			<dd class="tabular-nums">{m.alarm_days({ count: alarm.duration_days })}</dd>
		{/if}
		<dt class="text-ink-2">{m.alarm_field_detected()}</dt>
		<dd class="tabular-nums">{formatDateTime(alarm.detected_at)}</dd>
		<dt class="text-ink-2">{m.alarm_field_evaluated()}</dt>
		<dd class="tabular-nums">{formatDateTime(alarm.last_evaluated_at)}</dd>
	</dl>

	<section>
		<h3 class="bg-brand px-2 py-1 text-caption font-semibold tracking-wide text-ink uppercase">
			{m.alarm_observation({ count: findings.length })}
		</h3>
		{#each findings as finding, i (i)}
			<article class="border-b border-line py-2">
				<div class="flex items-start gap-2">
					<SeverityTag alarm={{ severity: finding.severity, status: alarm.status }} />
					<span class="font-semibold">{alarmTitle(finding)}</span>
				</div>
				<div class="mt-0.5 flex items-start gap-2">
					<p class="min-w-0 flex-1 text-caption text-ink-2 tabular-nums">
						{finding.screw_point_ids.join(', ')} · {period(finding)}
						{#if finding.zone}
							· {m.alarm_zone({ zone: zoneTexts[finding.zone]() })}
						{/if}
					</p>
					<button
						type="button"
						class="h-6 shrink-0 border border-line px-2 text-caption whitespace-nowrap hover:border-muted"
						disabled={!finding.onset_started}
						onclick={() => onshow(finding)}
					>
						{m.alarms_show_finding()}
					</button>
				</div>
				{#each Object.entries(finding.details) as [point, params] (point)}
					<div class="mt-2">
						<div class="text-caption font-semibold">{point}</div>
						<dl class="grid grid-cols-[auto_1fr] gap-x-3 gap-y-0.5">
							{#each observation(finding, params) as [label, value] (label)}
								<dt class="text-ink-2">{label}</dt>
								<dd class="text-right tabular-nums">{value}</dd>
							{/each}
						</dl>
						{#if reasons(params).length}
							<div class="mt-1 text-caption text-ink-2">{m.alarm_reasons()}</div>
							<ul class="text-caption">
								{#each reasons(params) as [reason, count] (reason)}
									<li class="flex justify-between tabular-nums">
										<span>{reason}</span><span>{formatInt(count)}</span>
									</li>
								{/each}
							</ul>
						{/if}
					</div>
				{/each}
			</article>
		{/each}
	</section>

	<section>
		<h3
			class="mb-1 border-b border-line pb-1 text-caption font-semibold tracking-wide text-ink-2 uppercase"
		>
			{m.alarm_groups()}
		</h3>
		{#if alarm.groups?.length}
			<ul class="space-y-1 tabular-nums">
				{#each alarm.groups as group (group.field + group.value)}
					<li>{groupText(group)}</li>
				{/each}
			</ul>
		{:else}
			<p class="text-muted">{m.alarm_groups_none()}</p>
		{/if}
	</section>

	<section>
		<h3
			class="mb-1 border-b border-line pb-1 text-caption font-semibold tracking-wide text-ink-2 uppercase"
		>
			{m.alarm_influences()}
		</h3>
		{#if alarm.influences.length === 0}
			<p class="text-muted">{m.alarm_influences_none()}</p>
		{:else}
			<dl class="grid grid-cols-[auto_1fr] gap-x-3 gap-y-1">
				{#each alarm.influences as influence (influence.field)}
					<dt class="text-ink-2">{influenceTexts[influence.field]()}</dt>
					<dd>{influence.values.join(', ')}</dd>
				{/each}
			</dl>
		{/if}
	</section>

	{#if alarm.other_programs.length}
		<section>
			<h3
				class="mb-1 border-b border-line pb-1 text-caption font-semibold tracking-wide text-ink-2 uppercase"
			>
				{m.alarm_other_programs()}
			</h3>
			<ul class="space-y-1 text-caption tabular-nums">
				{#each alarm.other_programs as program, i (i)}
					<li>
						{program.screw_point_id} · {m.alarm_program({
							torque: `${formatNumber(program.torque_min, 1)}–${formatNumber(program.torque_max, 1)}`,
							angle: `${formatNumber(program.angle_min, 0)}–${formatNumber(program.angle_max, 0)}`,
							n: formatInt(program.n)
						})}
					</li>
				{/each}
			</ul>
		</section>
	{/if}

	<section>
		<h3
			class="mb-1 border-b border-line pb-1 text-caption font-semibold tracking-wide text-ink-2 uppercase"
		>
			{m.alarm_interpretation()}
		</h3>
		<p>{m.alarm_cause_not_confirmed()}</p>
	</section>
</div>
