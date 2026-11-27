<script lang="ts">
	import EmptyState from '#lib/components/EmptyState.svelte';
	import PageShell from '#lib/components/PageShell.svelte';
	import Panel from '#lib/components/Panel.svelte';
	import { m } from '#lib/paraglide/messages.js';

	// Alarm overview. Answers: which findings are relevant enough to be an alarm (F6)?
	// Plan: table (title, severity, status, detected at, context, KPI); a row links to
	// /alarms/[id] (docs/FRONTEND.md).
</script>

<PageShell title={m.alarms_title()} context={m.alarms_context()}>
	<Panel title={m.alarms_panel()}>
		<EmptyState />
	</Panel>
</PageShell>
