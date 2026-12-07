<script lang="ts">
	import { api, unwrap, type Schemas } from '#lib/api.ts';
	import { errorMessage } from '#lib/errors.ts';
	import { formatDate, formatDateTime, formatInt, formatNumber } from '#lib/format.ts';
	import { m } from '#lib/paraglide/messages.js';
	import { Resource } from '#lib/resource.svelte.ts';

	/*
	 * "Datenstand": what data is in the system and how it got there.
	 *  - Lieferungen:           GET /api/filters (batches, period, reference_period)
	 *  - Importläufe:           GET /api/imports, rejected rows of one run: GET /api/imports/{id}/rejected
	 *  - Dateien im Datenordner: GET /api/imports/files, import button: POST /api/imports {file_name}
	 * After an import all three lists are loaded again (version counter below).
	 */

	// Counting up makes every Resource below load again (they read it inside their request).
	let version = $state(0);

	const filters = new Resource(() => {
		void version;
		return () => unwrap(api.GET('/api/filters'));
	});
	const runs = new Resource(() => {
		void version;
		return () => unwrap(api.GET('/api/imports'));
	});
	const files = new Resource(() => {
		void version;
		return () => unwrap(api.GET('/api/imports/files'));
	});

	// Newest first (the API already sorts this way; sorting again keeps the page independent of it).
	const sortedRuns = $derived([...(runs.value ?? [])].sort((a, b) => b.id - a.id));

	let selectedRunId = $state<number | null>(null);
	const selectedRun = $derived(sortedRuns.find((run) => run.id === selectedRunId));

	const rejected = new Resource(() => {
		const id = selectedRunId;
		if (id === null) return null;
		void version;
		return () =>
			unwrap(api.GET('/api/imports/{run_id}/rejected', { params: { path: { run_id: id } } }));
	});

	function toggleRun(run: Schemas['ImportRunOut']) {
		selectedRunId = selectedRunId === run.id ? null : run.id;
	}

	// Import: one file at a time; the request has no timeout (big files take minutes).
	let importing = $state<string | null>(null);
	let importResult = $state<{ text: string; failed: boolean } | null>(null);

	async function importFile(fileName: string) {
		importing = fileName;
		importResult = null;
		const { data, error } = await api.POST('/api/imports', { body: { file_name: fileName } });
		if (data) {
			importResult = data.error
				? { text: m.data_import_failed_header({ file: fileName }), failed: true }
				: {
						text: m.data_import_result({
							file: fileName,
							inserted: formatInt(data.rows_inserted),
							duplicates: formatInt(data.duplicates),
							rejected: formatInt(data.rejected)
						}),
						failed: false
					};
		} else {
			importResult = {
				text: m.data_import_failed({ file: fileName, reason: errorMessage(error) }),
				failed: true
			};
		}
		importing = null;
		version++;
	}

	const referenceFrom = $derived(filters.value?.reference_period?.period_from);

	const context = $derived.by(() => {
		const value = filters.value;
		if (!value || !value.period) return m.data_context_empty();
		const cases = value.batches.reduce((sum, batch) => sum + batch.n, 0);
		return m.data_context({
			cases: formatInt(cases),
			from: formatDate(value.period.period_from),
			to: formatDate(value.period.period_to)
		});
	});

	/** Only the six known codes have a text; anything else is shown as delivered. */
	function reasonText(code: string): string {
		switch (code) {
			case 'field_count':
				return m.data_reason_field_count();
			case 'missing_value':
				return m.data_reason_missing_value();
			case 'invalid_timestamp':
				return m.data_reason_invalid_timestamp();
			case 'invalid_number':
				return m.data_reason_invalid_number();
			case 'invalid_status':
				return m.data_reason_invalid_status();
			case 'product_mismatch':
				return m.data_reason_product_mismatch();
			case 'duplicate_conflict':
				return m.data_reason_duplicate_conflict();
			default:
				return code;
		}
	}

	function runErrorText(code: string): string {
		return code === 'invalid_header' ? m.data_run_error_invalid_header() : code;
	}

	/** 9335751 → "9,3 MB"; below 1 MB in kB. */
	function formatSize(bytes: number): string {
		if (bytes < 1_000_000) return m.data_size_kb({ value: formatNumber(bytes / 1000, 0) });
		return m.data_size_mb({ value: formatNumber(bytes / 1_000_000, 1) });
	}
</script>

<svelte:head>
	<title>{m.data_title()} · {m.app_name()}</title>
</svelte:head>

{#snippet status(loading: boolean, failed: boolean, empty: boolean, emptyText: string)}
	{#if failed}
		<p class="px-3 py-4 text-table text-critical" role="alert">{m.data_error()}</p>
	{:else if loading && empty}
		<p class="px-3 py-4 text-table text-muted" role="status">{m.data_loading()}</p>
	{:else if empty}
		<p class="px-3 py-4 text-table text-muted">{emptyText}</p>
	{/if}
{/snippet}

<div class="p-3">
	<header class="mb-3">
		<h1 class="text-panel font-semibold">{m.data_title()}</h1>
		<p class="text-caption text-muted">{context}</p>
	</header>

	<div class="grid items-start gap-3 2xl:grid-cols-[2fr_3fr] [&>*]:min-w-0">
		<div class="flex flex-col gap-3">
			<!-- Lieferungen -->
			<section class="border border-line bg-surface" aria-labelledby="batches-title">
				<header class="border-b border-line px-3 py-2">
					<h2 id="batches-title" class="text-table font-semibold">{m.data_batches_title()}</h2>
				</header>
				{@render status(
					filters.loading,
					filters.failed,
					!filters.value || filters.value.batches.length === 0,
					m.data_batches_empty()
				)}
				{#if filters.value && filters.value.batches.length > 0}
					<table class="w-full border-collapse text-table">
						<caption class="sr-only">{m.data_batches_title()}</caption>
						<thead class="bg-surface-2 text-caption text-ink-2">
							<tr>
								<th scope="col" class="px-3 py-1.5 text-left font-semibold">
									{m.data_col_batch()}
								</th>
								<th scope="col" class="px-3 py-1.5 text-left font-semibold">
									{m.data_col_period()}
								</th>
								<th scope="col" class="px-3 py-1.5 text-right font-semibold">
									{m.data_col_cases()}
								</th>
							</tr>
						</thead>
						<tbody>
							{#each filters.value.batches as batch (batch.ingestion_batch)}
								<tr class="border-b border-line">
									<th scope="row" class="px-3 py-1 text-left font-normal whitespace-nowrap">
										{batch.ingestion_batch}
										{#if batch.period_from === referenceFrom}
											<span
												class="ml-1 border border-line px-1 text-[11px] text-muted"
												title={m.data_reference_title()}
											>
												{m.data_reference()}
											</span>
										{/if}
									</th>
									<td class="px-3 py-1 whitespace-nowrap tabular-nums">
										{formatDate(batch.period_from)} – {formatDate(batch.period_to)}
									</td>
									<td class="px-3 py-1 text-right tabular-nums">{formatInt(batch.n)}</td>
								</tr>
							{/each}
						</tbody>
					</table>
				{/if}
			</section>

			<!-- Dateien im Datenordner -->
			<section class="border border-line bg-surface" aria-labelledby="files-title">
				<header class="border-b border-line px-3 py-2">
					<h2 id="files-title" class="text-table font-semibold">{m.data_files_title()}</h2>
				</header>
				{#if importResult}
					<p
						class={[
							'border-b border-line px-3 py-2 text-table',
							importResult.failed ? 'text-critical' : 'text-ink'
						]}
						role={importResult.failed ? 'alert' : 'status'}
					>
						{importResult.text}
					</p>
				{/if}
				{@render status(
					files.loading,
					files.failed,
					!files.value || files.value.length === 0,
					m.data_files_empty()
				)}
				{#if files.value && files.value.length > 0}
					<table class="w-full border-collapse text-table">
						<caption class="sr-only">{m.data_files_title()}</caption>
						<thead class="bg-surface-2 text-caption text-ink-2">
							<tr>
								<th scope="col" class="px-3 py-1.5 text-left font-semibold">
									{m.data_col_file()}
								</th>
								<th scope="col" class="px-3 py-1.5 text-right font-semibold">
									{m.data_col_size()}
								</th>
								<th scope="col" class="px-3 py-1.5 text-left font-semibold">
									{m.data_col_status()}
								</th>
								<th scope="col" class="px-3 py-1.5"><span class="sr-only">&nbsp;</span></th>
							</tr>
						</thead>
						<tbody>
							{#each files.value as file (file.file_name)}
								<tr class="border-b border-line">
									<th scope="row" class="px-3 py-1 text-left font-normal">{file.file_name}</th>
									<td class="px-3 py-1 text-right whitespace-nowrap tabular-nums">
										{formatSize(file.size_bytes)}
									</td>
									<td class="px-3 py-1 whitespace-nowrap">
										<span
											class={[
												'border px-1 text-[11px]',
												file.imported ? 'border-line text-muted' : 'border-ink font-semibold'
											]}
										>
											{file.imported ? m.data_status_imported() : m.data_status_new()}
										</span>
									</td>
									<td class="px-3 py-1 text-right">
										<button
											type="button"
											class={file.imported ? 'btn-secondary' : 'btn-primary'}
											disabled={importing !== null}
											title={file.imported ? m.data_import_again_title() : undefined}
											onclick={() => importFile(file.file_name)}
										>
											{#if importing === file.file_name}
												{m.data_importing()}
											{:else if file.imported}
												{m.data_import_again()}
											{:else}
												{m.data_import()}
											{/if}
										</button>
									</td>
								</tr>
							{/each}
						</tbody>
					</table>
				{/if}
			</section>
		</div>

		<div class="flex flex-col gap-3">
			<!-- Importläufe -->
			<section class="border border-line bg-surface" aria-labelledby="runs-title">
				<header class="flex flex-wrap items-baseline gap-x-3 border-b border-line px-3 py-2">
					<h2 id="runs-title" class="text-table font-semibold">{m.data_runs_title()}</h2>
					<span class="text-caption text-muted">{m.data_runs_hint()}</span>
				</header>
				{@render status(runs.loading, runs.failed, sortedRuns.length === 0, m.data_runs_empty())}
				{#if sortedRuns.length > 0}
					<div class="max-h-[420px] overflow-auto">
						<table class="w-full border-collapse text-table">
							<caption class="sr-only">{m.data_runs_title()}</caption>
							<thead class="sticky top-0 z-10 bg-surface-2 text-caption text-ink-2">
								<tr>
									<th scope="col" class="px-3 py-1.5 text-left font-semibold">
										{m.data_col_file()}
									</th>
									<th scope="col" class="px-3 py-1.5 text-left font-semibold">
										{m.data_col_time()}
									</th>
									<th scope="col" class="px-3 py-1.5 text-right font-semibold">
										{m.data_col_read()}
									</th>
									<th scope="col" class="px-3 py-1.5 text-right font-semibold">
										{m.data_col_new()}
									</th>
									<th scope="col" class="px-3 py-1.5 text-right font-semibold">
										{m.data_col_duplicates()}
									</th>
									<th scope="col" class="px-3 py-1.5 text-right font-semibold">
										{m.data_col_rejected()}
									</th>
									<th scope="col" class="px-3 py-1.5 text-left font-semibold">
										{m.data_col_error()}
									</th>
								</tr>
							</thead>
							<tbody>
								{#each sortedRuns as run (run.id)}
									{@const clickable = run.rejected > 0}
									{@const isSelected = run.id === selectedRunId}
									<tr
										class={[
											'border-b border-line',
											clickable && 'cursor-pointer hover:bg-surface-2',
											isSelected && 'bg-brand/15 font-semibold'
										]}
										onclick={clickable ? () => toggleRun(run) : undefined}
										onkeydown={clickable
											? (e) =>
													(e.key === 'Enter' || e.key === ' ') &&
													(e.preventDefault(), toggleRun(run))
											: undefined}
										tabindex={clickable ? 0 : undefined}
										aria-selected={clickable ? isSelected : undefined}
									>
										<th scope="row" class="px-3 py-1 text-left font-normal">{run.file_name}</th>
										<td class="px-3 py-1 whitespace-nowrap tabular-nums">
											{formatDateTime(run.started_at)}
										</td>
										<td class="px-3 py-1 text-right tabular-nums">{formatInt(run.rows_read)}</td>
										<td class="px-3 py-1 text-right tabular-nums">
											{formatInt(run.rows_inserted)}
										</td>
										<td class="px-3 py-1 text-right tabular-nums">{formatInt(run.duplicates)}</td>
										<td class="px-3 py-1 text-right tabular-nums">{formatInt(run.rejected)}</td>
										<td class="px-3 py-1">
											{#if run.error}
												<span class="text-critical">{runErrorText(run.error)}</span>
											{:else}
												<span class="text-muted">{m.data_run_ok()}</span>
											{/if}
										</td>
									</tr>
								{/each}
							</tbody>
						</table>
					</div>
				{/if}
			</section>

			<!-- Abgelehnte Zeilen des gewählten Importlaufs -->
			<section class="border border-line bg-surface" aria-labelledby="rejected-title">
				<header class="border-b border-line bg-brand px-3 py-2 text-ink">
					<h2 id="rejected-title" class="text-table font-semibold">
						{m.data_rejected_title({ file: selectedRun?.file_name ?? '–' })}
					</h2>
				</header>
				{#if selectedRunId === null}
					<p class="px-3 py-4 text-table text-muted">{m.data_rejected_none_selected()}</p>
				{:else}
					{@render status(
						rejected.loading,
						rejected.failed,
						!rejected.value || rejected.value.length === 0,
						m.data_rejected_empty()
					)}
					{#if rejected.value && rejected.value.length > 0}
						<div class="max-h-[420px] overflow-auto">
							<table class="w-full border-collapse text-table">
								<caption class="sr-only">
									{m.data_rejected_title({ file: selectedRun?.file_name ?? '' })}
								</caption>
								<thead class="sticky top-0 z-10 bg-surface-2 text-caption text-ink-2">
									<tr>
										<th scope="col" class="px-3 py-1.5 text-right font-semibold">
											{m.data_col_line()}
										</th>
										<th scope="col" class="px-3 py-1.5 text-left font-semibold">
											{m.data_col_reason()}
										</th>
										<th scope="col" class="px-3 py-1.5 text-left font-semibold">
											{m.data_col_raw()}
										</th>
									</tr>
								</thead>
								<tbody>
									{#each rejected.value as row, i (i)}
										<tr class="border-b border-line">
											<td class="px-3 py-1 text-right tabular-nums">
												{formatInt(row.source_line)}
											</td>
											<td class="px-3 py-1 whitespace-nowrap">{reasonText(row.reason)}</td>
											<td class="max-w-0 px-3 py-1">
												<span class="block truncate font-mono text-caption" title={row.raw_line}>
													{row.raw_line}
												</span>
											</td>
										</tr>
									{/each}
								</tbody>
							</table>
						</div>
					{/if}
				{/if}
			</section>
		</div>
	</div>
</div>
