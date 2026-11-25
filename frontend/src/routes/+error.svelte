<script lang="ts">
	import { page } from '$app/state';
</script>

<svelte:head>
	<title>Fehler · Hackathon</title>
</svelte:head>

<h1 class="mb-2 text-2xl font-bold">Fehler {page.status}</h1>
<p>{page.error?.message}</p>
<p class="mt-2 text-gray-600">
	Seite neu laden. Bleibt der Fehler, die Backend-Logs prüfen: <code>
		docker compose logs backend
	</code>
</p>
