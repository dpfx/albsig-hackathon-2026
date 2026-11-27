<script lang="ts">
	import { api, unwrap } from '#lib/api.ts';
	import { formatInt, formatRate } from '#lib/format.ts';
	import { m } from '#lib/paraglide/messages.js';
	import { Resource } from '#lib/resource.svelte.ts';

	/*
	 * Comparison table: FTTQ, rework rate and final NOK rate per screw point, station, variant or
	 * workpiece carrier (GET /api/kpi/groups, one call per metric), for the same selection as the
	 * chart. The table ignores the filter of its own dimension, so all groups stay visible and the
	 * filtered one is highlighted. A click on a row sets that filter (chart and KPIs follow).
	 * Rates, n and "enough cases" (n >= 30) come from the backend; the bars only draw them next
	 * to the overall rate of all groups (the vertical mark).
	 */

	type By = 'screw_point_id' | 'station' | 'product_variant' | 'fixture_carrier';
	type Filters = {
		date_from?: string;
		date_to?: string;
		screw_point_id?: string;
		product_variant?: string;
		fixture_carrier?: string;
	};

	let {
		filters,
		dataVersion,
		onselect
	}: {
		filters: Filters;
		dataVersion: number;
		/** Set (or with null clear) the filter of a dimension. Stations have no filter. */
		onselect: (by: Exclude<By, 'station'>, value: string | null) => void;
	} = $props();

	const dimensions: { by: By; label: () => string }[] = [
		{ by: 'screw_point_id', label: m.compare_by_screw_point },
		{ by: 'station', label: m.compare_by_station },
		{ by: 'product_variant', label: m.compare_by_variant },
		{ by: 'fixture_carrier', label: m.compare_by_carrier }
	];

	let by = $state<By>('fixture_carrier');

	type Metric = 'fttq' | 'rework' | 'final_nok';
	const metrics: Metric[] = ['fttq', 'rework', 'final_nok'];

	interface Row {
		group: string;
		order: number;
		n: number;
		sufficient: boolean;
		rate: Record<Metric, number | null>;
		events: Record<Metric, number>;
	}

	const comparison = new Resource(() => {
		// Without the filter of the table's own dimension (and for stations without the screw
		// point filter), so the table shows all groups of this dimension.
		const query: Filters & { by: By } = { ...filters, by };
		if (by === 'screw_point_id' || by === 'station') delete query.screw_point_id;
		if (by === 'product_variant') delete query.product_variant;
		if (by === 'fixture_carrier') delete query.fixture_carrier;
		void dataVersion;
		return () =>
			Promise.all(
				metrics.map((metric) =>
					unwrap(api.GET('/api/kpi/groups', { params: { query: { ...query, metric } } }))
				)
			);
	});

	/** One row per group with the three rates side by side, plus the "all groups" values. */
	const table = $derived.by(() => {
		const results = comparison.value;
		if (!results) return null;
		const rows = new Map<string, Row>();
		results.forEach((result, i) => {
			const metric = metrics[i];
			result.groups.forEach((g, order) => {
				const row = rows.get(g.group) ?? {
					group: g.group,
					order,
					n: g.n,
					sufficient: g.sufficient,
					rate: { fttq: null, rework: null, final_nok: null },
					events: { fttq: 0, rework: 0, final_nok: 0 }
				};
				row.rate[metric] = g.rate;
				row.events[metric] = g.events;
				rows.set(g.group, row);
			});
		});
		const overall = {
			n: results[0].n,
			rate: Object.fromEntries(metrics.map((metric, i) => [metric, results[i].rate])) as Record<
				Metric,
				number | null
			>
		};
		return { rows: [...rows.values()], overall };
	});

	type SortKey = 'group' | 'n' | Metric;
	let sortKey = $state<SortKey>('rework');
	let descending = $state(true);

	function sortBy(key: SortKey) {
		if (sortKey === key) descending = !descending;
		else {
			sortKey = key;
			descending = key !== 'group' && key !== 'fttq'; // worst first: high rework, low FTTQ
		}
	}

	const rows = $derived.by(() => {
		if (!table) return [];
		const value = (row: Row) =>
			sortKey === 'group' ? row.order : sortKey === 'n' ? row.n : (row.rate[sortKey] ?? -1);
		const sorted = [...table.rows].sort((a, b) => value(a) - value(b));
		return descending ? sorted.reverse() : sorted;
	});

	/** Bar scale per column: the largest rate among groups with enough cases (or the overall
	 * rate), so one tiny group (e.g. 5 of 18) does not shrink all other bars; its bar is cut. */
	const scale = $derived.by(() => {
		const result = { rework: 0, final_nok: 0 };
		if (!table) return result;
		for (const metric of ['rework', 'final_nok'] as const) {
			const values = table.rows.filter((r) => r.sufficient).map((r) => r.rate[metric] ?? 0);
			result[metric] = Math.max(table.overall.rate[metric] ?? 0, ...values);
		}
		return result;
	});

	const selected = $derived(
		by === 'screw_point_id'
			? filters.screw_point_id
			: by === 'product_variant'
				? filters.product_variant
				: by === 'fixture_carrier'
					? filters.fixture_carrier
					: undefined
	);

	function label(group: string): string {
		if (by === 'station') return m.filter_station({ station: group });
		if (by === 'fixture_carrier') return m.compare_carrier({ value: group });
		return group;
	}

	function select(row: Row) {
		if (by === 'station') return;
		onselect(by, row.group === selected ? null : row.group);
	}

	const columns: { key: SortKey; label: () => string; numeric: boolean }[] = [
		{ key: 'n', label: m.compare_col_n, numeric: true },
		{ key: 'fttq', label: m.kpi_fttq, numeric: true },
		{ key: 'rework', label: m.compare_col_rework, numeric: true },
		{ key: 'final_nok', label: m.compare_col_nok, numeric: true }
	];
</script>

{#snippet bar(row: Row, metric: 'rework' | 'final_nok')}
	{@const max = scale[metric]}
	{@const value = row.rate[metric] ?? 0}
	{@const overall = table?.overall.rate[metric] ?? 0}
	<span class="relative block h-2 w-full bg-surface-2" aria-hidden="true">
		{#if max > 0}
			<span
				class={['absolute inset-y-0 left-0', selected === row.group ? 'bg-brand' : 'bg-ink-2/45']}
				style:width="{Math.min(value / max, 1) * 100}%"
			></span>
			<span class="absolute -inset-y-0.5 w-px bg-ink" style:left="{(overall / max) * 100}%"></span>
		{/if}
	</span>
{/snippet}

{#snippet rate(row: Row, metric: Metric)}
	<span class="tabular-nums">{formatRate(row.rate[metric])}</span>
	<span class="text-[11px] text-muted tabular-nums">{formatInt(row.events[metric])}</span>
{/snippet}

<section class="relative border border-line bg-surface" aria-labelledby="compare-title">
	<header class="flex flex-wrap items-center gap-3 border-b border-line px-3 py-2">
		<h2 id="compare-title" class="text-table font-semibold">{m.compare_title()}</h2>
		<div class="flex" role="group" aria-label={m.compare_title()}>
			{#each dimensions as dimension (dimension.by)}
				<button
					type="button"
					class="segment"
					aria-pressed={by === dimension.by}
					onclick={() => (by = dimension.by)}
				>
					{dimension.label()}
				</button>
			{/each}
		</div>
	</header>

	{#if comparison.failed}
		<p class="px-3 py-4 text-table text-critical" role="alert">{m.compare_error()}</p>
	{:else if table && table.rows.length === 0}
		<p class="px-3 py-4 text-table text-muted">{m.chart_empty()}</p>
	{:else if table}
		<div class="max-h-[440px] overflow-y-auto">
			<table class="w-full border-collapse text-table">
				<caption class="sr-only">{m.compare_title()}</caption>
				<thead class="sticky top-0 z-10 bg-surface-2 text-caption text-ink-2">
					<tr>
						<th
							scope="col"
							class="px-3 py-1.5 text-left font-semibold"
							aria-sort={sortKey === 'group' ? (descending ? 'descending' : 'ascending') : 'none'}
						>
							<button type="button" class="hover:text-ink" onclick={() => sortBy('group')}>
								{dimensions.find((d) => d.by === by)?.label()}
								{sortKey === 'group' ? (descending ? '▼' : '▲') : ''}
							</button>
						</th>
						{#each columns as column (column.key)}
							<th
								scope="col"
								class={[
									'px-3 py-1.5 text-right font-semibold',
									(column.key === 'rework' || column.key === 'final_nok') && 'w-[22%]'
								]}
								aria-sort={sortKey === column.key
									? descending
										? 'descending'
										: 'ascending'
									: 'none'}
							>
								<button type="button" class="hover:text-ink" onclick={() => sortBy(column.key)}>
									{column.label()}
									{sortKey === column.key ? (descending ? '▼' : '▲') : ''}
								</button>
							</th>
						{/each}
					</tr>
					<!-- All groups together: the comparison value (the vertical mark in the bars). -->
					<tr class="border-y border-line bg-surface text-table font-semibold text-ink">
						<th scope="row" class="px-3 py-1 text-left">{m.compare_all()}</th>
						<td class="px-3 py-1 text-right tabular-nums">{formatInt(table.overall.n)}</td>
						<td class="px-3 py-1 text-right tabular-nums">{formatRate(table.overall.rate.fttq)}</td>
						<td class="px-3 py-1 text-right tabular-nums">
							{formatRate(table.overall.rate.rework)}
						</td>
						<td class="px-3 py-1 text-right tabular-nums">
							{formatRate(table.overall.rate.final_nok)}
						</td>
					</tr>
				</thead>
				<tbody>
					{#each rows as row (row.group)}
						{@const isSelected = row.group === selected}
						<tr
							class={[
								'border-b border-line',
								by !== 'station' && 'cursor-pointer hover:bg-surface-2',
								isSelected && 'bg-brand/15 font-semibold',
								!row.sufficient && 'text-muted'
							]}
							onclick={() => select(row)}
							onkeydown={(e) =>
								(e.key === 'Enter' || e.key === ' ') && (e.preventDefault(), select(row))}
							tabindex={by === 'station' ? undefined : 0}
							aria-selected={by === 'station' ? undefined : isSelected}
						>
							<th scope="row" class="px-3 py-1 text-left font-normal whitespace-nowrap">
								<span class={isSelected ? 'font-semibold' : ''}>{label(row.group)}</span>
								{#if !row.sufficient}
									<span
										class="ml-1 border border-line px-1 text-[11px] text-muted"
										title={m.compare_small_n_title()}
									>
										{m.compare_small_n()}
									</span>
								{/if}
							</th>
							<td class="px-3 py-1 text-right tabular-nums">{formatInt(row.n)}</td>
							<td class="px-3 py-1 text-right">{@render rate(row, 'fttq')}</td>
							<td class="px-3 py-1">
								<div class="flex items-center gap-2">
									<span class="min-w-16 flex-1">{@render bar(row, 'rework')}</span>
									<span class="w-24 text-right whitespace-nowrap">
										{@render rate(row, 'rework')}
									</span>
								</div>
							</td>
							<td class="px-3 py-1">
								<div class="flex items-center gap-2">
									<span class="min-w-16 flex-1">{@render bar(row, 'final_nok')}</span>
									<span class="w-24 text-right whitespace-nowrap">
										{@render rate(row, 'final_nok')}
									</span>
								</div>
							</td>
						</tr>
					{/each}
				</tbody>
			</table>
		</div>
	{/if}
	{#if comparison.loading}
		<div
			class="absolute inset-0 z-20 flex items-start justify-center bg-surface/70 pt-6"
			role="status"
		>
			<span
				class="flex items-center gap-2 border border-line bg-surface px-3 py-1.5 text-table text-ink-2"
			>
				<span class="size-2 animate-pulse bg-brand" aria-hidden="true"></span>
				{m.chart_loading()}
			</span>
		</div>
	{/if}
</section>
