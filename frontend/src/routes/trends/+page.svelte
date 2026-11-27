<script lang="ts">
	import EmptyState from '#lib/components/EmptyState.svelte';
	import PageShell from '#lib/components/PageShell.svelte';
	import Panel from '#lib/components/Panel.svelte';
	import { m } from '#lib/paraglide/messages.js';

	// Time analysis. Answers: do torque and angle change over time (F3), how do the KPIs
	// develop (F1)? Plan: charts with limits and reference band (docs/FRONTEND.md).
</script>

<PageShell title={m.trends_title()} context={m.trends_context()}>
	<Panel title={m.trends_panel()}>
		<EmptyState />
	</Panel>
</PageShell>
