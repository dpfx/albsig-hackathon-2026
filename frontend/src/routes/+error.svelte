<script lang="ts">
	import PageShell from '#lib/components/PageShell.svelte';
	import { m } from '#lib/paraglide/messages.js';
	import { page } from '$app/state';
</script>

<PageShell title={m.error_page_title({ status: page.status })}>
	<p>{page.error?.message}</p>
	<p class="mt-2 text-gray-600">
		{m.error_page_hint()}
		<code>docker compose logs backend</code>
	</p>
</PageShell>
