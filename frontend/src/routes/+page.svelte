<script lang="ts">
	import { resolve } from '$app/paths';
	import type { PageProps } from './$types';

	// No +page.ts here: this page only uses the layout's data (health).
	let { data }: PageProps = $props();
</script>

<svelte:head>
	<title>Start · Hackathon</title>
</svelte:head>

<h1 class="mb-4 text-2xl font-bold">Projektgerüst läuft</h1>

<ul class="list-disc space-y-1 pl-6">
	<li>Datenbank-Migration: <code>{data.health?.migration ?? '–'}</code></li>
	<li>
		<!-- rel="external": Swagger is served by the backend, not by SvelteKit's router -->
		<a class="text-blue-700 underline" href="/api/docs" rel="external">
			API-Dokumentation (Swagger)
		</a>
	</li>
	<li>
		<a class="text-blue-700 underline" href={resolve('/examples')}>Beispielseite</a>: Daten laden,
		anzeigen und ein Formular an die API senden
	</li>
</ul>
