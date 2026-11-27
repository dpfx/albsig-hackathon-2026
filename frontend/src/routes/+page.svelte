<script lang="ts">
	import EmptyState from '#lib/components/EmptyState.svelte';
	import PageShell from '#lib/components/PageShell.svelte';
	import Panel from '#lib/components/Panel.svelte';
	import { m } from '#lib/paraglide/messages.js';

	// Quality overview (start page). Answers: how do FTTQ, rework and NOK develop (F1), and
	// which findings became alarms (F6)? Plan: docs/FRONTEND.md. Data comes later from the API.
</script>

<PageShell title={m.overview_title()} context={m.overview_context()}>
	<div class="grid gap-6">
		<Panel title={m.overview_panel_kpis()}>
			<EmptyState />
		</Panel>
		<Panel title={m.overview_panel_alarms()}>
			<EmptyState />
		</Panel>
	</div>
</PageShell>
