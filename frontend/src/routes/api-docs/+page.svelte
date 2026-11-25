<script lang="ts">
	import PageShell from '#lib/components/PageShell.svelte';
</script>

<!-- Swagger UI is its own page served by the backend (/api/docs), so it is embedded, not rebuilt. -->
<PageShell
	title="API-Dokumentation"
	context="Automatisch aus dem Backend-Code erzeugt (OpenAPI, /api/openapi.json)"
>
	<p class="mb-2 text-sm">
		<a class="text-blue-700 underline" href="/api/docs" rel="external" target="_blank">
			In neuem Tab öffnen
		</a>
	</p>
	<iframe
		src="/api/docs"
		title="Swagger UI: API-Dokumentation"
		class="h-[calc(100vh-14rem)] min-h-96 w-full rounded border border-gray-300 bg-white"
	></iframe>
</PageShell>
