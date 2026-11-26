<script lang="ts">
	import { api, type Schemas } from '#lib/api.ts';
	import PageShell from '#lib/components/PageShell.svelte';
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

	const number = new Intl.NumberFormat('de-DE', { maximumFractionDigits: 2 });
	const format = (n: number | null) => (n === null ? '–' : number.format(n));

	async function create(event: SubmitEvent) {
		event.preventDefault();
		saving = true;
		formError = null;
		try {
			const { error } = await api.POST('/api/examples', { body: { name, value } });
			if (error) {
				// HTTP 422 from FastAPI: one entry per invalid field
				formError = error.detail?.map((d) => `${d.loc.at(-1)}: ${d.msg}`).join(', ') ?? 'Ungültig';
				return;
			}
			name = '';
			value = 0;
			await invalidateAll(); // re-run load() so the list and summary update
		} catch {
			formError = 'Backend nicht erreichbar. Bitte erneut versuchen.';
		} finally {
			saving = false;
		}
	}

	async function remove(example: Schemas['ExampleOut']) {
		if (!confirm(`„${example.name}“ löschen?`)) return;
		deletingId = example.id;
		listError = null;
		try {
			const { response } = await api.DELETE('/api/examples/{example_id}', {
				params: { path: { example_id: example.id } }
			});
			if (!response.ok) {
				// 404: already deleted elsewhere (e.g. another tab); the reload below fixes the list.
				listError =
					response.status === 404
						? 'Beispiel nicht gefunden. Die Liste wurde aktualisiert.'
						: 'Löschen fehlgeschlagen.';
			}
			await invalidateAll(); // re-run load() so the list and summary update
		} catch {
			listError = 'Backend nicht erreichbar. Bitte erneut versuchen.';
		} finally {
			deletingId = null;
		}
	}
</script>

<PageShell
	title="Beispiel"
	context="Grundmuster: Daten laden, anzeigen, Formular an die API senden"
>
	<!-- Filter bar. Here it holds a form; on the day, filters (period, screw position …) go here. -->
	{#snippet filters()}
		<form onsubmit={create} class="flex flex-wrap items-end gap-3">
			<label class="flex flex-col text-sm">
				Name
				<input bind:value={name} class="mt-1 rounded border border-gray-300 bg-white px-2 py-1" />
			</label>
			<label class="flex flex-col text-sm">
				Wert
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
				{saving ? 'Speichert …' : 'Hinzufügen'}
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
		<p class="text-gray-600">Noch keine Einträge. Lege oben einen an.</p>
	{:else}
		<table class="w-full border-collapse bg-white text-sm">
			<thead>
				<tr class="border-b border-gray-300 text-left">
					<th class="px-3 py-2">Nr.</th>
					<th class="px-3 py-2">Name</th>
					<th class="px-3 py-2 text-right">Wert</th>
					<th class="px-3 py-2"><span class="sr-only">Aktionen</span></th>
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
								{deletingId === example.id ? 'Löscht …' : 'Löschen'}
							</button>
						</td>
					</tr>
				{/each}
			</tbody>
		</table>
	{/if}

	<!-- Detail panel on the right -->
	{#snippet detail()}
		<h2 class="mb-2 font-semibold">Zusammenfassung</h2>
		<dl class="grid grid-cols-[max-content_1fr] gap-x-4 gap-y-1 text-sm">
			<dt class="text-gray-600">Einträge</dt>
			<dd class="text-right tabular-nums">{data.summary.count}</dd>
			<dt class="text-gray-600">Mittelwert</dt>
			<dd class="text-right tabular-nums">{format(data.summary.mean)}</dd>
			<dt class="text-gray-600">Median</dt>
			<dd class="text-right tabular-nums">{format(data.summary.median)}</dd>
		</dl>
		<p class="mt-3 text-xs text-gray-500">Berechnet im Backend mit pandas.</p>
	{/snippet}
</PageShell>
