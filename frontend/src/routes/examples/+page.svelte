<script lang="ts">
	import { api, type Schemas } from '#lib/api.ts';
	import PageShell from '#lib/components/PageShell.svelte';
	import { errorMessage } from '#lib/errors.ts';
	import { m } from '#lib/paraglide/messages.js';
	import { getLocale } from '#lib/paraglide/runtime.js';
	import { invalidateAll } from '$app/navigation';
	import type { PageProps } from './$types';

	// EXAMPLE page: shows data from load() in +page.ts, sends a form to the API,
	// and uses all regions of the PageShell (filter bar, main content, detail panel).
	let { data }: PageProps = $props();

	// $state: values that re-render the page when they change.
	let name = $state('');
	let value = $state(0);
	let saving = $state(false);
	let formError = $state<string | null>(null);
	let deletingId = $state<number | null>(null); // row whose delete request is running
	let listError = $state<string | null>(null);

	// Number format follows the UI language: German "1.258,5", English "1,258.5".
	const number = new Intl.NumberFormat(getLocale(), { maximumFractionDigits: 2 });
	const format = (n: number | null) => (n === null ? '–' : number.format(n));

	// Labels for validation errors from the API ("Name: mindestens 1 Zeichen").
	const fieldLabels = { name: m.examples_name(), value: m.examples_value() };

	async function create(event: SubmitEvent) {
		event.preventDefault();
		saving = true;
		formError = null;
		try {
			const { error } = await api.POST('/api/examples', { body: { name, value } });
			if (error) {
				formError = errorMessage(error, fieldLabels); // HTTP 422: one entry per invalid field
				return;
			}
			name = '';
			value = 0;
			await invalidateAll(); // re-run load() so the list and summary update
		} catch {
			formError = m.error_backend_unreachable();
		} finally {
			saving = false;
		}
	}

	async function remove(example: Schemas['ExampleOut']) {
		if (!confirm(m.examples_delete_confirm({ name: example.name }))) return;
		deletingId = example.id;
		listError = null;
		try {
			const { error, response } = await api.DELETE('/api/examples/{example_id}', {
				params: { path: { example_id: example.id } }
			});
			// 404: already deleted elsewhere (e.g. another tab); the reload below fixes the list.
			if (!response.ok) listError = errorMessage(error);
			await invalidateAll(); // re-run load() so the list and summary update
		} catch {
			listError = m.error_backend_unreachable();
		} finally {
			deletingId = null;
		}
	}
</script>

<PageShell title={m.examples_title()} context={m.examples_context()}>
	<!-- Filter bar. Here it holds a form; on the day, filters (period, screw position …) go here. -->
	{#snippet filters()}
		<form onsubmit={create} class="flex flex-wrap items-end gap-3">
			<label class="flex flex-col text-sm">
				{m.examples_name()}
				<input bind:value={name} class="mt-1 rounded border border-gray-300 bg-white px-2 py-1" />
			</label>
			<label class="flex flex-col text-sm">
				{m.examples_value()}
				<input
					type="number"
					step="any"
					required
					bind:value
					class="mt-1 w-32 rounded border border-gray-300 bg-white px-2 py-1"
				/>
			</label>
			<button
				type="submit"
				disabled={saving}
				class="rounded bg-gray-900 px-3 py-1.5 text-white disabled:opacity-50"
			>
				{saving ? m.examples_saving() : m.examples_add()}
			</button>
			{#if formError}
				<p role="alert" class="w-full text-sm text-red-700">{formError}</p>
			{/if}
		</form>
	{/snippet}

	<!-- Main content -->
	{#if listError}
		<p role="alert" class="mb-2 text-sm text-red-700">{listError}</p>
	{/if}
	{#if data.examples.length === 0}
		<p class="text-gray-600">{m.examples_empty()}</p>
	{:else}
		<table class="w-full border-collapse bg-white text-sm">
			<thead>
				<tr class="border-b border-gray-300 text-left">
					<th class="px-3 py-2">{m.examples_col_id()}</th>
					<th class="px-3 py-2">{m.examples_name()}</th>
					<th class="px-3 py-2 text-right">{m.examples_value()}</th>
					<th class="px-3 py-2"><span class="sr-only">{m.examples_col_actions()}</span></th>
				</tr>
			</thead>
			<tbody>
				{#each data.examples as example (example.id)}
					<tr class="border-b border-gray-200">
						<td class="px-3 py-1.5">{example.id}</td>
						<td class="px-3 py-1.5">{example.name}</td>
						<td class="px-3 py-1.5 text-right tabular-nums">{number.format(example.value)}</td>
						<td class="px-3 py-1.5 text-right">
							<!-- All buttons are disabled while one delete runs: deletingId tracks one request. -->
							<button
								type="button"
								onclick={() => remove(example)}
								disabled={deletingId !== null}
								class="rounded border border-gray-300 bg-white px-2 py-0.5 hover:bg-gray-100 disabled:opacity-50"
							>
								{deletingId === example.id ? m.examples_deleting() : m.examples_delete()}
							</button>
						</td>
					</tr>
				{/each}
			</tbody>
		</table>
	{/if}

	<!-- Detail panel on the right -->
	{#snippet detail()}
		<h2 class="mb-2 font-semibold">{m.examples_summary()}</h2>
		<dl class="grid grid-cols-[max-content_1fr] gap-x-4 gap-y-1 text-sm">
			<dt class="text-gray-600">{m.examples_count()}</dt>
			<dd class="text-right tabular-nums">{data.summary.count}</dd>
			<dt class="text-gray-600">{m.examples_mean()}</dt>
			<dd class="text-right tabular-nums">{format(data.summary.mean)}</dd>
			<dt class="text-gray-600">{m.examples_median()}</dt>
			<dd class="text-right tabular-nums">{format(data.summary.median)}</dd>
		</dl>
		<p class="mt-3 text-xs text-gray-500">{m.examples_summary_note()}</p>
	{/snippet}
</PageShell>
