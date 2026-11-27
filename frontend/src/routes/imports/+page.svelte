<script lang="ts">
	import EmptyState from '#lib/components/EmptyState.svelte';
	import PageShell from '#lib/components/PageShell.svelte';
	import Panel from '#lib/components/Panel.svelte';
	import { m } from '#lib/paraglide/messages.js';

	// Data status. Answers: which data does a statement rest on (F5)? Plan: one row per import
	// run (wave, time, new / duplicate / invalid rows) and later the CSV drag & drop upload
	// (docs/FRONTEND.md).
</script>

<PageShell title={m.imports_title()} context={m.imports_context()}>
	<Panel title={m.imports_panel()}>
		<EmptyState />
	</Panel>
</PageShell>
