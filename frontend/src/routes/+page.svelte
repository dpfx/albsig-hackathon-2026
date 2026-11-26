<script lang="ts">
	import PageShell from '#lib/components/PageShell.svelte';
	import { m } from '#lib/paraglide/messages.js';
	import { resolve } from '$app/paths';
	import type { PageProps } from './$types';

	// No +page.ts here: this page only uses the layout's data (health).
	let { data }: PageProps = $props();
</script>

<PageShell title={m.start_title()} context={m.start_context()}>
	<ul class="list-disc space-y-1 pl-6">
		<li>{m.start_migration()} <code>{data.health?.migration ?? '–'}</code></li>
		<li>
			<a class="text-blue-700 underline" href={resolve('/api-docs')}>{m.start_api_docs_link()}</a>
		</li>
		<li>
			<a class="text-blue-700 underline" href={resolve('/examples')}>{m.start_examples_link()}</a>:
			{m.start_examples_description()}
		</li>
	</ul>
</PageShell>
