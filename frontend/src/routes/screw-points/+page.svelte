<script lang="ts">
	import EmptyState from '#lib/components/EmptyState.svelte';
	import PageShell from '#lib/components/PageShell.svelte';
	import Panel from '#lib/components/Panel.svelte';
	import { m } from '#lib/paraglide/messages.js';

	// Screw point comparison. Answers: which screw points stand out (F2)?
	// Plan: table per screw point, selecting a row opens the detail panel (docs/FRONTEND.md).
</script>

<PageShell title={m.screw_points_title()} context={m.screw_points_context()}>
	<Panel title={m.screw_points_panel()}>
		<EmptyState />
	</Panel>
</PageShell>
