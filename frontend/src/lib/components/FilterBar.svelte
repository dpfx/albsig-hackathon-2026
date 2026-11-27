<script lang="ts">
	import {
		type Alarm,
		type Severity,
		findingsOf,
		isActive,
		severitySymbol,
		severityTexts
	} from '#lib/alarms.ts';
	import type { Schemas } from '#lib/api.ts';
	import { formatDate, formatInt } from '#lib/format.ts';
	import { m } from '#lib/paraglide/messages.js';

	// All filters of the monitoring page in one row. The time range is shown here and in the
	// chart (slider, drag); both edit the same state in the page. All values go to the API.
	let {
		options,
		alarms,
		screwPoint = $bindable(),
		variant = $bindable(),
		carrier = $bindable(),
		granularity = $bindable(),
		from,
		to,
		onrange,
		onpreset,
		onreset,
		canReset
	}: {
		options: Schemas['FilterOptions'];
		alarms: Alarm[];
		screwPoint: string | null;
		variant: string | null;
		carrier: string | null;
		granularity: 'day' | 'week';
		/** Visible range as ISO days ("2026-09-01"). */
		from: string;
		to: string;
		onrange: (from: string, to: string) => void;
		/** 'since_reference' = all new data after the reference; a number = last n days;
		 * null = everything. */
		onpreset: (preset: 'since_reference' | number | null) => void;
		onreset: () => void;
		canReset: boolean;
	} = $props();

	const presets: { days: 'since_reference' | number | null; label: string; title: string }[] = [
		{
			days: 'since_reference',
			label: m.filter_preset_since_reference(),
			title: m.filter_preset_since_reference_title()
		},
		{ days: 28, label: m.filter_preset_4w(), title: m.filter_preset_4w_title() },
		{ days: 91, label: m.filter_preset_3m(), title: m.filter_preset_3m_title() },
		{ days: null, label: m.filter_preset_all(), title: m.filter_preset_all_title() }
	];

	/** One entry per delivery (GET /api/filters → batches): the reference and the data waves. */
	const deliveries = $derived.by(() => {
		const referenceFrom = options.reference_period?.period_from;
		let wave = 0;
		return options.batches.map((batch) => {
			const period = `${formatDate(batch.period_from)} – ${formatDate(batch.period_to)}`;
			const isReference = batch.period_from === referenceFrom;
			if (!isReference) wave += 1;
			return {
				from: batch.period_from.slice(0, 10),
				to: batch.period_to.slice(0, 10),
				label: isReference
					? m.filter_delivery_reference({ period })
					: m.filter_delivery_wave({ wave, period })
			};
		});
	});

	const minDay = $derived(options.period?.period_from.slice(0, 10));
	const maxDay = $derived(options.period?.period_to.slice(0, 10));

	/** Screw points grouped by station (a select with optgroups scales to many points). */
	const stations = $derived.by(() => {
		const byStation = new Map<string, Schemas['ScrewPointOption'][]>();
		for (const point of options.screw_points) {
			byStation.set(point.station, [...(byStation.get(point.station) ?? []), point]);
		}
		return [...byStation.entries()];
	});

	/** Most severe active finding per screw point, shown as "▲ Kritisch" in the option. An alarm
	 * bundles a whole station, so the finding (not the alarm) says how this point is affected. */
	const severityOf = $derived.by(() => {
		const result = new Map<string, Severity>();
		for (const alarm of alarms.filter(isActive)) {
			for (const finding of findingsOf(alarm)) {
				for (const id of finding.screw_point_ids) {
					if (result.get(id) !== 'critical') result.set(id, finding.severity);
				}
			}
		}
		return result;
	});

	function pointLabel(id: string): string {
		const severity = severityOf.get(id);
		if (!severity) return id;
		return `${id}  ${severitySymbol({ severity, status: 'open' })} ${severityTexts[severity]()}`;
	}
</script>

<div
	class="flex items-center gap-3 border-b border-line bg-surface-2 px-3 py-1.5"
	role="group"
	aria-label={m.filter_label()}
>
	<div class="flex shrink-0" role="group" aria-label={m.filter_range()}>
		{#each presets as preset (preset.label)}
			<button
				type="button"
				class="segment"
				title={preset.title}
				aria-label={preset.title}
				onclick={() => onpreset(preset.days)}
			>
				{preset.label}
			</button>
		{/each}
	</div>
	<select
		class="control w-36 shrink-0"
		aria-label={m.filter_delivery()}
		value=""
		onchange={(e) => {
			const delivery = deliveries[Number(e.currentTarget.value)];
			if (delivery) onrange(delivery.from, delivery.to);
			e.currentTarget.value = '';
		}}
	>
		<option value="" disabled>{m.filter_delivery()}</option>
		{#each deliveries as delivery, i (i)}
			<option value={i}>{delivery.label}</option>
		{/each}
	</select>
	<div class="flex shrink-0 items-center gap-1">
		<input
			type="date"
			class="control tabular-nums"
			aria-label={m.filter_from()}
			value={from}
			min={minDay}
			max={to}
			onchange={(e) => e.currentTarget.value && onrange(e.currentTarget.value, to)}
		/>
		<span class="text-muted" aria-hidden="true">–</span>
		<input
			type="date"
			class="control tabular-nums"
			aria-label={m.filter_to()}
			value={to}
			min={from}
			max={maxDay}
			onchange={(e) => e.currentTarget.value && onrange(from, e.currentTarget.value)}
		/>
	</div>
	<div class="flex shrink-0" role="group" aria-label={m.filter_granularity()}>
		<button
			type="button"
			class="segment"
			aria-pressed={granularity === 'day'}
			onclick={() => (granularity = 'day')}
		>
			{m.granularity_day()}
		</button>
		<button
			type="button"
			class="segment"
			aria-pressed={granularity === 'week'}
			onclick={() => (granularity = 'week')}
		>
			{m.granularity_week()}
		</button>
	</div>

	<span class="h-6 w-px bg-line" aria-hidden="true"></span>

	<select
		class={['control max-w-56 min-w-28 flex-1 basis-0', screwPoint && 'border-ink font-semibold']}
		aria-label={m.filter_screw_point()}
		bind:value={screwPoint}
	>
		<option value={null}>{m.filter_all_screw_points()}</option>
		{#each stations as [station, points] (station)}
			<optgroup label={m.filter_station({ station })}>
				{#each points as point (point.screw_point_id)}
					<option value={point.screw_point_id}>{pointLabel(point.screw_point_id)}</option>
				{/each}
			</optgroup>
		{/each}
	</select>

	<select
		class={['control max-w-56 min-w-28 flex-1 basis-0', variant && 'border-ink font-semibold']}
		aria-label={m.filter_variant()}
		bind:value={variant}
	>
		<option value={null}>{m.filter_all_variants()}</option>
		{#each options.product_variants as option (option.value)}
			<option value={option.value}>
				{m.filter_option({ value: option.value, n: formatInt(option.n) })}
			</option>
		{/each}
	</select>

	<select
		class={['control max-w-56 min-w-28 flex-1 basis-0', carrier && 'border-ink font-semibold']}
		aria-label={m.filter_carrier()}
		bind:value={carrier}
	>
		<option value={null}>{m.filter_all_carriers()}</option>
		{#each options.fixture_carriers as option (option.value)}
			<option value={option.value}>
				{m.filter_carrier_option({ value: option.value, n: formatInt(option.n) })}
			</option>
		{/each}
	</select>

	<button
		type="button"
		class="btn-secondary ml-auto shrink-0"
		disabled={!canReset}
		onclick={onreset}
	>
		{m.filter_reset()}
	</button>
</div>
