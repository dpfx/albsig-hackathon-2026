<script lang="ts">
	import { api, type Schemas } from '#lib/api.ts';
	import { errorMessage } from '#lib/errors.ts';
	import { formatNumber } from '#lib/format.ts';
	import { m } from '#lib/paraglide/messages.js';

	/*
	 * Zones per screw point and metric (torque, angle): table plus inline editor.
	 * Endpoints: GET /api/zone-settings, PUT and DELETE /api/zone-settings/{screw_point_id}/{metric}.
	 * The backend computes the zone lines and validates (info % < warning %); we only send input.
	 */

	type Zone = Schemas['ZoneSettingOut'];

	let zones = $state<Zone[]>();
	let loadFailed = $state(false);

	async function load() {
		try {
			const { data } = await api.GET('/api/zone-settings');
			zones = data;
			loadFailed = data === undefined;
		} catch {
			loadFailed = true;
		}
	}
	void load();

	const key = (zone: Zone) => `${zone.screw_point_id}/${zone.metric}`;
	const unit = (zone: Zone) => (zone.metric === 'torque' ? m.unit_torque() : m.unit_angle());
	const range = (low: number, high: number) => `${formatNumber(low)} – ${formatNumber(high)}`;

	function sourceLabel(source: Zone['center_source']): string {
		if (source === 'midpoint') return m.settings_zones_source_midpoint();
		if (source === 'reference_median') return m.settings_zones_source_reference_median();
		return m.settings_zones_source_custom();
	}

	// --- inline editor (one row at a time) ---
	let editing = $state<string>();
	let center = $state<number | null>(null);
	let infoPct = $state<number | null>(null);
	let warningPct = $state<number | null>(null);
	let saving = $state(false);
	let error = $state('');

	function startEdit(zone: Zone) {
		editing = key(zone);
		// The centre field stays empty while the default is used.
		center = zone.center_source === 'custom' ? zone.center : null;
		infoPct = zone.info_pct;
		warningPct = zone.warning_pct;
		error = '';
	}

	async function save(zone: Zone) {
		saving = true;
		error = '';
		try {
			const { error: apiError } = await api.PUT('/api/zone-settings/{screw_point_id}/{metric}', {
				params: { path: { screw_point_id: zone.screw_point_id, metric: zone.metric } },
				// An empty number input is null (= default centre); the percentages are required.
				body: { center, info_pct: infoPct ?? 0, warning_pct: warningPct ?? 0 }
			});
			if (apiError) {
				error = errorMessage(apiError, {
					center: m.settings_zones_col_center(),
					info_pct: m.settings_zones_field_info_pct(),
					warning_pct: m.settings_zones_field_warning_pct(),
					body: m.settings_zones_title()
				});
				return;
			}
			editing = undefined;
			await load();
		} catch {
			error = m.error_backend_unreachable();
		} finally {
			saving = false;
		}
	}

	async function reset(zone: Zone) {
		error = '';
		try {
			const { error: apiError } = await api.DELETE('/api/zone-settings/{screw_point_id}/{metric}', {
				params: { path: { screw_point_id: zone.screw_point_id, metric: zone.metric } }
			});
			if (apiError) {
				error = errorMessage(apiError);
				return;
			}
			editing = undefined;
			await load();
		} catch {
			error = m.error_backend_unreachable();
		}
	}
</script>

<section class="border border-line bg-surface" aria-labelledby="zones-title">
	<header class="border-b border-line bg-brand px-3 py-2 text-ink">
		<h2 id="zones-title" class="text-table font-semibold">{m.settings_zones_title()}</h2>
	</header>
	<p class="border-b border-line px-3 py-2 text-caption text-muted">{m.settings_zones_legend()}</p>

	{#if loadFailed}
		<p class="px-3 py-4 text-table text-critical" role="alert">{m.settings_load_error()}</p>
	{:else if !zones}
		<p class="px-3 py-4 text-table text-muted" role="status">{m.settings_loading()}</p>
	{:else if zones.length === 0}
		<p class="px-3 py-4 text-table text-muted">{m.settings_zones_empty()}</p>
	{:else}
		<div class="max-h-[560px] overflow-auto">
			<table class="w-full border-collapse text-table">
				<caption class="sr-only">{m.settings_zones_title()}</caption>
				<thead class="sticky top-0 z-10 bg-surface-2 text-caption text-ink-2">
					<tr>
						<th scope="col" class="px-3 py-1.5 text-left font-semibold">
							{m.settings_zones_col_point()}
						</th>
						<th scope="col" class="px-3 py-1.5 text-left font-semibold">
							{m.settings_zones_col_metric()}
						</th>
						<th scope="col" class="px-3 py-1.5 text-right font-semibold">
							{m.settings_zones_col_limits()}
						</th>
						<th scope="col" class="px-3 py-1.5 text-right font-semibold">
							{m.settings_zones_col_center()}
						</th>
						<th scope="col" class="px-3 py-1.5 text-right font-semibold">
							{m.settings_zones_col_info_pct()}
						</th>
						<th scope="col" class="px-3 py-1.5 text-right font-semibold">
							{m.settings_zones_col_warning_pct()}
						</th>
						<th scope="col" class="px-3 py-1.5 text-right font-semibold">
							{m.settings_zones_col_info_lines()}
						</th>
						<th scope="col" class="px-3 py-1.5 text-right font-semibold">
							{m.settings_zones_col_warning_lines()}
						</th>
						<th scope="col" class="px-3 py-1.5 text-left font-semibold">{m.settings_actions()}</th>
					</tr>
				</thead>
				<tbody>
					{#each zones as zone (key(zone))}
						<tr class="border-b border-line">
							<th scope="row" class="px-3 py-1 text-left font-semibold whitespace-nowrap">
								{zone.screw_point_id}
								{#if zone.custom}
									<span class="ml-1 border border-line px-1 text-[11px] font-normal text-ink-2">
										{m.settings_zones_custom()}
									</span>
								{/if}
							</th>
							<td class="px-3 py-1">
								{zone.metric === 'torque' ? m.alarm_metric_torque() : m.alarm_metric_angle()}
							</td>
							<td class="px-3 py-1 text-right whitespace-nowrap tabular-nums">
								{range(zone.limit_low, zone.limit_high)}
								{unit(zone)}
							</td>
							<td class="px-3 py-1 text-right whitespace-nowrap tabular-nums">
								{formatNumber(zone.center)}
								{unit(zone)}
								<span class="block text-[11px] text-muted">{sourceLabel(zone.center_source)}</span>
							</td>
							<td class="px-3 py-1 text-right tabular-nums">{formatNumber(zone.info_pct, 0)} %</td>
							<td class="px-3 py-1 text-right tabular-nums">
								{formatNumber(zone.warning_pct, 0)} %
							</td>
							<td class="px-3 py-1 text-right whitespace-nowrap tabular-nums">
								{range(zone.info_low, zone.info_high)}
							</td>
							<td class="px-3 py-1 text-right whitespace-nowrap tabular-nums">
								{range(zone.warning_low, zone.warning_high)}
							</td>
							<td class="px-3 py-1 whitespace-nowrap">
								<button type="button" class="btn-secondary" onclick={() => startEdit(zone)}>
									{m.settings_zones_edit()}
								</button>
							</td>
						</tr>
						{#if editing === key(zone)}
							<tr class="border-b border-line bg-surface-2">
								<td colspan="9" class="px-3 py-3">
									<form
										class="flex flex-wrap items-end gap-3"
										onsubmit={(event) => {
											event.preventDefault();
											void save(zone);
										}}
									>
										<label class="flex flex-col gap-1 text-caption text-ink-2">
											{m.settings_zones_field_center()}
											<input
												class="control w-40 tabular-nums"
												type="number"
												step="any"
												bind:value={center}
												placeholder={m.settings_zones_default_center({
													value: formatNumber(zone.default_center)
												})}
											/>
										</label>
										<label class="flex flex-col gap-1 text-caption text-ink-2">
											{m.settings_zones_field_info_pct()}
											<input
												class="control w-28 tabular-nums"
												type="number"
												step="any"
												bind:value={infoPct}
												required
											/>
										</label>
										<label class="flex flex-col gap-1 text-caption text-ink-2">
											{m.settings_zones_field_warning_pct()}
											<input
												class="control w-28 tabular-nums"
												type="number"
												step="any"
												bind:value={warningPct}
												required
											/>
										</label>
										<button type="submit" class="btn-primary" disabled={saving}>
											{m.settings_zones_save()}
										</button>
										<button
											type="button"
											class="btn-secondary"
											onclick={() => (editing = undefined)}
										>
											{m.settings_zones_cancel()}
										</button>
										{#if zone.custom}
											<button type="button" class="btn-secondary" onclick={() => reset(zone)}>
												{m.settings_zones_reset()}
											</button>
										{/if}
									</form>
									{#if error}
										<p class="mt-2 text-table text-critical" role="alert">{error}</p>
									{/if}
								</td>
							</tr>
						{/if}
					{/each}
				</tbody>
			</table>
		</div>
	{/if}
</section>
