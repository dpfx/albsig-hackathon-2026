<script lang="ts">
	import PageShell from '#lib/components/PageShell.svelte';
	import { page } from '$app/state';
</script>

<PageShell title="Fehler {page.status}">
	<p>{page.error?.message}</p>
	<p class="mt-2 text-gray-600">
		Seite neu laden. Bleibt der Fehler, die Backend-Logs prüfen:
		<code>docker compose logs backend</code>
	</p>
</PageShell>
