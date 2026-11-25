<script lang="ts">
	import PageShell from '#lib/components/PageShell.svelte';
	import { resolve } from '$app/paths';
	import type { PageProps } from './$types';

	// No +page.ts here: this page only uses the layout's data (health).
	let { data }: PageProps = $props();
</script>

<PageShell title="Start" context="Projektgerüst läuft">
	<ul class="list-disc space-y-1 pl-6">
		<li>Datenbank-Migration: <code>{data.health?.migration ?? '–'}</code></li>
		<li>
			<a class="text-blue-700 underline" href={resolve('/api-docs')}>API-Dokumentation (Swagger)</a>
		</li>
		<li>
			<a class="text-blue-700 underline" href={resolve('/examples')}>Beispielseite</a>: Daten laden,
			anzeigen, Formular an die API senden, Seitenrahmen mit Filter- und Detailbereich
		</li>
	</ul>
</PageShell>
