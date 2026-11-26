<script lang="ts">
	import PageShell from '#lib/components/PageShell.svelte';
	import { m } from '#lib/paraglide/messages.js';
</script>

<!-- Swagger UI is its own page served by the backend (/api/docs), so it is embedded, not rebuilt. -->
<PageShell title={m.api_docs_title()} context={m.api_docs_context()}>
	<p class="mb-2 text-sm">
		<a class="text-blue-700 underline" href="/api/docs" rel="external" target="_blank">
			{m.api_docs_open_new_tab()}
		</a>
	</p>
	<iframe
		src="/api/docs"
		title={m.api_docs_iframe_title()}
		class="h-[calc(100vh-14rem)] min-h-96 w-full rounded border border-gray-300 bg-white"
	></iframe>
</PageShell>
