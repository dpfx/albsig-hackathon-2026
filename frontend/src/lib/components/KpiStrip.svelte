<script lang="ts">
	import type { Schemas } from '#lib/api.ts';
	import { formatDate, formatInt, formatRate } from '#lib/format.ts';
	import { m } from '#lib/paraglide/messages.js';

	// KPIs of the visible time window (from GET /api/kpi): value, n, period and the reference
	// (same filters except time, on the reference delivery). Values are computed in the backend.
	let { summary, loading }: { summary: Schemas['KpiSummary'] | undefined; loading: boolean } =
		$props();

	const current = $derived(summary?.current);
	const reference = $derived(summary?.reference);

	const cells = $derived([
		{
			label: m.kpi_fttq(),
			value: formatRate(current?.fttq),
			reference: formatRate(reference?.fttq)
		},
		{
			label: m.kpi_rework(),
			value: formatRate(current?.rework_rate),
			reference: formatRate(reference?.rework_rate)
		},
		{
			label: m.kpi_final_nok(),
			value: formatRate(current?.final_nok_rate),
			reference: formatRate(reference?.final_nok_rate)
		},
		{ label: m.kpi_cases(), value: formatInt(current?.n), reference: formatInt(reference?.n) }
	]);

	function period(values: Schemas['KpiValues'] | undefined): string {
		return values?.period_from && values.period_to
			? `${formatDate(values.period_from)} – ${formatDate(values.period_to)}`
			: '–';
	}
</script>

<dl
	class={['grid grid-cols-[repeat(4,1fr)_1.3fr] border-b border-line', loading && 'opacity-60']}
	aria-busy={loading}
>
	{#each cells as cell (cell.label)}
		<div class="border-r border-line px-3 py-1">
			<dt class="text-[12px] text-ink-2">{cell.label}</dt>
			<dd class="flex items-baseline gap-2 whitespace-nowrap tabular-nums">
				<span class="text-panel leading-6 font-semibold">{cell.value}</span>
				<span class="text-[12px] text-muted">{m.kpi_reference({ value: cell.reference })}</span>
			</dd>
		</div>
	{/each}
	<div class="px-3 py-1">
		<dt class="text-[12px] text-ink-2">{m.kpi_period()}</dt>
		<dd class="text-caption leading-6 font-semibold tabular-nums">{period(current)}</dd>
		<dd class="-mt-1 text-[12px] text-muted tabular-nums">
			{m.kpi_reference({ value: period(reference) })}
		</dd>
	</div>
</dl>
