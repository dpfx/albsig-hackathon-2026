<script lang="ts">
	import { api } from '#lib/api.ts';
	import { invalidateAll } from '$app/navigation';
	import type { PageProps } from './$types';

	// EXAMPLE page: shows data from load() in +page.ts and sends a form to the API.
	let { data }: PageProps = $props();

	// $state: values that re-render the page when they change.
	let name = $state('');
	let value = $state(0);
	let saving = $state(false);
	let formError = $state<string | null>(null);

	const number = new Intl.NumberFormat('de-DE', { maximumFractionDigits: 2 });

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
</script>

<svelte:head>
	<title>Beispiel · Hackathon</title>
</svelte:head>

<h1 class="mb-1 text-2xl font-bold">Beispiel</h1>
<p class="mb-6 text-gray-600">Grundmuster: Daten laden, anzeigen, Formular an die API senden.</p>

<form
	onsubmit={create}
	class="mb-6 flex flex-wrap items-end gap-3 rounded border border-gray-300 bg-white p-4"
>
	<label class="flex flex-col text-sm">
		Name
		<input bind:value={name} class="mt-1 rounded border border-gray-300 px-2 py-1" />
	</label>
	<label class="flex flex-col text-sm">
		Wert
		<input
			type="number"
			step="any"
			required
			bind:value
			class="mt-1 w-32 rounded border border-gray-300 px-2 py-1"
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

{#if data.examples.length === 0}
	<p class="text-gray-600">Noch keine Einträge. Lege oben einen an.</p>
{:else}
	<table class="w-full border-collapse bg-white text-sm">
		<thead>
			<tr class="border-b border-gray-300 text-left">
				<th class="px-3 py-2">Nr.</th>
				<th class="px-3 py-2">Name</th>
				<th class="px-3 py-2 text-right">Wert</th>
			</tr>
		</thead>
		<tbody>
			{#each data.examples as example (example.id)}
				<tr class="border-b border-gray-200">
					<td class="px-3 py-1.5">{example.id}</td>
					<td class="px-3 py-1.5">{example.name}</td>
					<td class="px-3 py-1.5 text-right tabular-nums">{number.format(example.value)}</td>
				</tr>
			{/each}
		</tbody>
	</table>
	<p class="mt-2 text-sm text-gray-600">
		{data.summary.count} Einträge · Mittelwert {number.format(data.summary.mean ?? 0)} · Median
		{number.format(data.summary.median ?? 0)} (berechnet im Backend mit pandas)
	</p>
{/if}
