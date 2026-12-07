<script lang="ts">
	import { type Alarm, type Finding, findingsOf } from '#lib/alarms.ts';
	import { api, type Schemas, unwrap } from '#lib/api.ts';
	import AlarmDetail from '#lib/components/AlarmDetail.svelte';
	import AlarmList from '#lib/components/AlarmList.svelte';
	import Chart from '#lib/components/Chart.svelte';
	import FilterBar from '#lib/components/FilterBar.svelte';
	import FindingList from '#lib/components/FindingList.svelte';
	import GroupTable from '#lib/components/GroupTable.svelte';
	import KpiStrip from '#lib/components/KpiStrip.svelte';
	import Legend from '#lib/components/Legend.svelte';
	import { errorMessage } from '#lib/errors.ts';
	import { type FindingOut, findingKey } from '#lib/findings.ts';
	import { DAY_MS, dayStart, toIsoDay } from '#lib/format.ts';
	import {
		ALARM_PREFIX,
		CHART_RIGHT,
		buildChartOption,
		minChartHeight,
		panelsOf
	} from '#lib/monitor/chartOption.ts';
	import { PANEL_LEGEND, defaultVisibility } from '#lib/monitor/series.ts';
	import { m } from '#lib/paraglide/messages.js';
	import { Resource } from '#lib/resource.svelte.ts';

	/*
	 * Monitoring page: one main chart over time (quality, torque, angle, number of cases) with the
	 * alarms marked in it, KPIs of the visible window above, alarms on the right.
	 * Everything is computed in the backend; this page keeps the filter state and asks the API.
	 */

	const POLL_MS = 30_000; // new deliveries and alarms arrive during the day
	const FALLBACK_DAYS = 91; // first view without a reference: the last three months

	// --- Data that is polled: filter values (incl. data period) and alarms ---------------------
	let options = $state.raw<Schemas['FilterOptions'] | null>(null);
	let alarms = $state.raw<Alarm[]>([]);
	let unreachable = $state(false);
	/** Raised when a new delivery arrived: all series reload. */
	let dataVersion = $state(0);
	/** Raised by "Erneut laden". */
	let reloadKey = $state(0);

	// --- Filter and view state ------------------------------------------------------------------
	let screwPoint = $state<string | null>(null);
	let variant = $state<string | null>(null);
	let carrier = $state<string | null>(null);
	let granularity = $state<'day' | 'week'>('day');
	/** Visible time window in ms (end exclusive). Chart, presets and date fields all change it. */
	let range = $state.raw<[number, number] | null>(null);
	let visible = $state(defaultVisibility());
	let selectedAlarmId = $state<number | null>(null);
	/** Right panel: the alarms or all findings (incl. info that never becomes an alarm). */
	let sidebarTab = $state<'alarms' | 'findings'>('alarms');
	let selectedFindingKey = $state<string | null>(null);
	let findingFilter = $state<'problems' | 'hints'>('problems');
	let chartHeight = $state(0);

	function extentOf(filters: Schemas['FilterOptions'] | null): [number, number] | null {
		const period = filters?.period;
		return period ? [dayStart(period.period_from), dayStart(period.period_to) + DAY_MS] : null;
	}

	const extent = $derived(extentOf(options));
	const referencePeriod = $derived<[number, number] | null>(
		options?.reference_period
			? [
					dayStart(options.reference_period.period_from),
					dayStart(options.reference_period.period_to) + DAY_MS
				]
			: null
	);

	/** Keep a window inside the data and at least three days wide. */
	function clamp(window: [number, number], bounds: [number, number]): [number, number] {
		const width = Math.max(window[1] - window[0], 3 * DAY_MS);
		const start = Math.max(bounds[0], Math.min(window[0], bounds[1] - width));
		return [start, Math.min(bounds[1], start + width)];
	}

	function lastDays(days: number | null, bounds: [number, number]): [number, number] {
		return days === null ? bounds : clamp([bounds[1] - days * DAY_MS, bounds[1]], bounds);
	}

	/** All new data after the reference period (the default view: the reference is what the
	 * KPIs compare against, so it should not be part of the compared window). */
	function sinceReference(filters: Schemas['FilterOptions'], bounds: [number, number]) {
		const end = filters.reference_period
			? dayStart(filters.reference_period.period_to) + DAY_MS
			: null;
		return end !== null && end < bounds[1]
			? clamp([end, bounds[1]], bounds)
			: lastDays(FALLBACK_DAYS, bounds);
	}

	function preset(choice: 'since_reference' | number | null) {
		if (!extent || !options) return;
		range =
			choice === 'since_reference' ? sinceReference(options, extent) : lastDays(choice, extent);
	}

	async function refresh() {
		try {
			const [filters, alarmList] = await Promise.all([
				unwrap(api.GET('/api/filters')),
				unwrap(api.GET('/api/alarms'))
			]);
			// Backend back after an outage: reload everything that failed meanwhile.
			if (unreachable) reloadKey += 1;
			unreachable = false;
			if (JSON.stringify(filters) !== JSON.stringify(options)) {
				const before = extentOf(options);
				const after = extentOf(filters);
				if (after && !range) range = sinceReference(filters, after);
				// Following the newest data: if the window ended at the old end, move it to the new end.
				else if (after && before && range && range[1] >= before[1] - DAY_MS && after[1] > before[1])
					range = clamp([after[1] - (range[1] - range[0]), after[1]], after);
				options = filters;
				dataVersion += 1;
			}
			if (JSON.stringify(alarmList) !== JSON.stringify(alarms)) alarms = alarmList;
		} catch {
			unreachable = true;
		}
	}

	$effect(() => {
		refresh();
		const timer = setInterval(refresh, POLL_MS);
		return () => clearInterval(timer);
	});

	// --- API requests that follow the filters ----------------------------------------------------
	const baseQuery = $derived({
		screw_point_id: screwPoint ?? undefined,
		product_variant: variant ?? undefined,
		fixture_carrier: carrier ?? undefined
	});
	const fromDay = $derived(range ? toIsoDay(range[0]) : null);
	const toDay = $derived(range ? toIsoDay(range[1] - 1) : null);

	// Series cover all data (so the chart can be swiped through); only the KPIs use the window.
	const kpiSeries = new Resource(() => {
		if (!options?.period) return null;
		const query = { ...baseQuery, granularity };
		void dataVersion;
		void reloadKey;
		return () => unwrap(api.GET('/api/kpi/timeseries', { params: { query } }));
	});

	function processSeries(metric: 'torque' | 'angle') {
		return new Resource(() => {
			if (!options?.period || !screwPoint) return null;
			const query = { ...baseQuery, screw_point_id: screwPoint, metric, granularity };
			void dataVersion;
			void reloadKey;
			return () => unwrap(api.GET('/api/process/timeseries', { params: { query } }));
		});
	}
	const torque = processSeries('torque');
	const angle = processSeries('angle');

	const kpiSummary = new Resource(() => {
		if (!fromDay || !toDay) return null;
		const query = { ...baseQuery, date_from: fromDay, date_to: toDay };
		void dataVersion;
		void reloadKey;
		return () => unwrap(api.GET('/api/kpi', { params: { query } }));
	});

	// Findings of the new data, incl. "info" that never becomes an alarm (drawn in the chart).
	const findings = new Resource(() => {
		if (!options?.period) return null;
		void dataVersion;
		void reloadKey;
		return () => unwrap(api.GET('/api/findings'));
	});

	const alarmDetail = new Resource(() => {
		const id = selectedAlarmId;
		void alarms; // reload after polling or acknowledging
		if (id === null) return null;
		return () => unwrap(api.GET('/api/alarms/{alarm_id}', { params: { path: { alarm_id: id } } }));
	});

	// --- Chart ------------------------------------------------------------------------------
	// Primitives, so the chart is not redrawn when only the KPIs of the window reload.
	const refFttq = $derived(kpiSummary.value?.reference.fttq);
	const refRework = $derived(kpiSummary.value?.reference.rework_rate);
	const refNok = $derived(kpiSummary.value?.reference.final_nok_rate);

	const chartInput = $derived.by(() => {
		if (!extent || !range) return null;
		const matches = (series: Schemas['ProcessTimeseries'] | undefined) =>
			series?.screw_point_id === screwPoint ? series : undefined;
		return {
			height: chartHeight,
			extent,
			window: range,
			granularity,
			kpi: kpiSeries.value,
			kpiReference:
				refFttq === undefined
					? undefined
					: { fttq: refFttq, rework_rate: refRework ?? null, final_nok_rate: refNok ?? null },
			torque: matches(torque.value),
			angle: matches(angle.value),
			alarms,
			findings: findings.value ?? [],
			screwPoint,
			scope: [
				screwPoint ?? m.chart_scope_all(),
				variant,
				carrier && m.compare_carrier({ value: carrier })
			]
				.filter(Boolean)
				.join(' · '),
			referencePeriod,
			visible,
			selectedAlarmId,
			selectedFinding: sidebarTab === 'findings' ? selectedFindingKey : null
		};
	});
	const chart = $derived(chartInput ? buildChartOption(chartInput) : null);
	/** The chart never gets smaller than this; on a small screen the page scrolls instead. */
	const chartMinHeight = $derived(
		minChartHeight(
			panelsOf({ kpi: kpiSeries.value, torque: chartInput?.torque, angle: chartInput?.angle })
		)
	);

	const loading = $derived(kpiSeries.loading || torque.loading || angle.loading);
	const failed = $derived(kpiSeries.failed || torque.failed || angle.failed);
	const empty = $derived(kpiSeries.value?.length === 0);

	let zoomTimer: ReturnType<typeof setTimeout> | undefined;
	function onzoom(next: [number, number]) {
		clearTimeout(zoomTimer);
		zoomTimer = setTimeout(() => {
			const same =
				range && Math.abs(range[0] - next[0]) < 60_000 && Math.abs(range[1] - next[1]) < 60_000;
			if (!same) range = next;
		}, 250);
	}

	// --- Alarms -----------------------------------------------------------------------------
	/**
	 * Select an alarm and show one of its findings (default: the headline, the first one):
	 * open the detail, select a screw point of the finding, switch its values on and zoom to
	 * its period.
	 */
	function focusAlarm(alarm: Alarm, finding: Finding = findingsOf(alarm)[0]) {
		selectedAlarmId = alarm.id;
		sidebarTab = 'alarms';
		const points = finding.screw_point_ids;
		if (points.length && !(screwPoint && points.includes(screwPoint))) screwPoint = points[0];
		// A conspicuous carrier: show only its cases, so its rework stands out in the chart.
		carrier = finding.context?.fixture_carrier ?? null;
		visible.alarms = true;
		if (finding.metric === 'rework') visible.rework = true;
		else visible[`${finding.metric}_mean`] = true;
		if (finding.kind === 'spread_increase' && finding.metric !== 'rework')
			visible[`${finding.metric}_spread`] = true;
		showInChart(finding);
	}

	/**
	 * Show a finding of the findings list: its screw point (and carrier), its values switched on,
	 * zoomed to its period. Program changes show the limits, contradictory OKs the final NOK rate.
	 */
	const sidebarTabs = $derived([
		{ tab: 'alarms' as const, label: m.sidebar_tab_alarms({ count: alarms.length }) },
		{
			tab: 'findings' as const,
			label: m.sidebar_tab_findings({ count: findings.value?.length ?? 0 })
		}
	]);

	function focusFinding(finding: FindingOut) {
		selectedFindingKey = findingKey(finding);
		screwPoint = finding.group;
		carrier = finding.context?.fixture_carrier ?? null;
		visible.findings = true;
		if (finding.metric === 'rework') visible.rework = true;
		else if (finding.metric === 'measurement') visible.nok = true;
		else if (finding.metric === 'program') visible.torque_limits = visible.angle_limits = true;
		else visible[`${finding.metric}_mean`] = true;
		if (
			finding.kind === 'spread_increase' &&
			(finding.metric === 'torque' || finding.metric === 'angle')
		)
			visible[`${finding.metric}_spread`] = true;
		if (finding.onset)
			showInChart({ onset_started: finding.onset.started, onset_detected: finding.onset.detected });
	}

	function showInChart(period: Pick<Finding, 'onset_started' | 'onset_detected'>) {
		if (!period.onset_started || !extent) return;
		const start = dayStart(period.onset_started) - 14 * DAY_MS;
		const end = dayStart(period.onset_detected ?? period.onset_started) + 4 * DAY_MS;
		range = clamp([start, end], extent);
	}

	/** Click on a marked area "alarm:<id>:<finding index>" in the chart. */
	function onareaclick(name: string) {
		if (!name.startsWith(ALARM_PREFIX)) return;
		const [id, index] = name.slice(ALARM_PREFIX.length).split(':').map(Number);
		const alarm = alarms.find((a) => a.id === id);
		if (alarm) focusAlarm(alarm, findingsOf(alarm)[index] ?? findingsOf(alarm)[0]);
	}

	let acknowledging = $state(false);
	let acknowledgeError = $state<string | null>(null);

	async function acknowledge() {
		if (selectedAlarmId === null) return;
		acknowledging = true;
		acknowledgeError = null;
		try {
			const { error } = await api.PATCH('/api/alarms/{alarm_id}', {
				params: { path: { alarm_id: selectedAlarmId } },
				body: { status: 'acknowledged' }
			});
			if (error) acknowledgeError = errorMessage(error);
			await refresh();
		} catch {
			acknowledgeError = m.error_backend_unreachable();
		} finally {
			acknowledging = false;
		}
	}

	// --- Filters ----------------------------------------------------------------------------
	/** A row of the comparison table sets (or clears) the filter of its dimension. */
	function selectGroup(
		by: 'screw_point_id' | 'product_variant' | 'fixture_carrier',
		value: string | null
	) {
		if (by === 'screw_point_id') screwPoint = value;
		else if (by === 'product_variant') variant = value;
		else carrier = value;
	}

	const filtered = $derived(
		screwPoint !== null || variant !== null || carrier !== null || granularity !== 'day'
	);

	function reset() {
		screwPoint = null;
		variant = null;
		carrier = null;
		granularity = 'day';
		visible = defaultVisibility();
		selectedAlarmId = null;
		selectedFindingKey = null;
		preset('since_reference');
	}
</script>

<svelte:head>
	<title>{m.nav_monitoring()} · {m.app_name()}</title>
</svelte:head>

<div class="flex min-h-full flex-col">
	{#if options}
		<FilterBar
			{options}
			{alarms}
			bind:screwPoint
			bind:variant
			bind:carrier
			bind:granularity
			from={fromDay ?? ''}
			to={toDay ?? ''}
			onrange={(from, to) =>
				extent && (range = clamp([dayStart(from), dayStart(to) + DAY_MS], extent))}
			onpreset={preset}
			onreset={reset}
			canReset={filtered}
		/>
	{/if}

	{#if unreachable}
		<div class="flex items-center gap-3 bg-critical px-4 py-2 text-table text-white" role="alert">
			<span aria-hidden="true">✕</span>
			{m.error_backend_unreachable()}
			<button type="button" class="ml-auto border border-white px-2 py-0.5" onclick={refresh}>
				{m.chart_retry()}
			</button>
		</div>
	{/if}

	<div class="flex flex-1 gap-3 p-3">
		<div class="flex min-w-0 flex-1 flex-col gap-3">
			<section class="flex flex-1 flex-col border border-line bg-surface">
				<h1 class="sr-only">{m.nav_monitoring()}</h1>
				<KpiStrip
					summary={kpiSummary.value}
					loading={kpiSummary.loading}
					failed={kpiSummary.failed}
					overlapsReference={!!range && !!referencePeriod && range[0] < referencePeriod[1]}
				/>

				<div
					class="relative flex-1"
					style:min-height="{chartMinHeight}px"
					bind:clientHeight={chartHeight}
				>
					<!-- While new data loads, the old values stay underneath but are clearly covered. -->
					{#if loading}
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

					{#if chart && chart.layout.length}
						<Chart
							option={chart.option}
							visibleRange={range}
							label={m.chart_aria()}
							{onzoom}
							{onareaclick}
						/>
						<!-- Legend of each panel on its title line, right-aligned above the plot. -->
						{#each chart.layout as { panel, top } (panel)}
							<div class="absolute z-10" style:top="{top - 27}px" style:right="{CHART_RIGHT}px">
								<Legend items={PANEL_LEGEND[panel]} bind:visible />
							</div>
						{/each}
					{/if}

					{#if options && !options.period}
						{@render notice(m.chart_no_data(), null)}
					{:else if failed}
						{@render notice(m.chart_error(), {
							label: m.chart_retry(),
							action: () => (reloadKey += 1)
						})}
					{:else if empty}
						{@render notice(m.chart_empty(), { label: m.filter_reset(), action: reset })}
					{/if}
				</div>
			</section>

			<GroupTable
				filters={{ ...baseQuery, date_from: fromDay ?? undefined, date_to: toDay ?? undefined }}
				dataVersion={dataVersion + reloadKey}
				onselect={selectGroup}
			/>
		</div>
		<aside
			class="sticky top-3 flex max-h-[calc(100dvh-4.25rem)] w-80 shrink-0 flex-col self-start border border-line bg-surface"
			aria-labelledby="alarms-title"
		>
			<h2 id="alarms-title" class="sr-only">{m.alarms_title()}</h2>
			<div class="flex h-8 shrink-0 bg-brand text-table font-semibold text-ink" role="tablist">
				{#each sidebarTabs as item (item.tab)}
					<button
						type="button"
						role="tab"
						aria-selected={sidebarTab === item.tab}
						class={[
							'flex-1 border-b-2 px-3',
							sidebarTab === item.tab ? 'border-ink' : 'border-transparent font-normal'
						]}
						onclick={() => {
							sidebarTab = item.tab;
							selectedAlarmId = null;
						}}
					>
						{item.label}
					</button>
				{/each}
			</div>
			{#if sidebarTab === 'findings'}
				<FindingList
					findings={findings.value ?? []}
					selectedKey={selectedFindingKey}
					bind:filter={findingFilter}
					onselect={focusFinding}
				/>
			{:else if selectedAlarmId !== null}
				{#if alarmDetail.value && alarmDetail.value.id === selectedAlarmId}
					<AlarmDetail
						alarm={alarmDetail.value}
						onback={() => (selectedAlarmId = null)}
						onshow={(finding) => alarmDetail.value && focusAlarm(alarmDetail.value, finding)}
						onacknowledge={acknowledge}
						{acknowledging}
						error={acknowledgeError}
					/>
				{:else if alarmDetail.failed}
					<p class="px-3 py-4 text-table text-critical" role="alert">{m.alarm_detail_error()}</p>
				{:else}
					<p class="px-3 py-4 text-table text-muted" role="status">{m.chart_loading()}</p>
				{/if}
			{:else}
				<AlarmList {alarms} selectedId={selectedAlarmId} onselect={focusAlarm} />
			{/if}
		</aside>
	</div>
</div>

{#snippet notice(text: string, button: { label: string; action: () => void } | null)}
	<div class="absolute inset-0 flex flex-col items-center justify-center gap-3 bg-surface/80">
		<p class="text-body text-ink-2">{text}</p>
		{#if button}
			<button type="button" class="btn-secondary" onclick={button.action}>{button.label}</button>
		{/if}
	</div>
{/snippet}
