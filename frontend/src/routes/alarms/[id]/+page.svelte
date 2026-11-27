<script lang="ts">
	import EmptyState from '#lib/components/EmptyState.svelte';
	import PageShell from '#lib/components/PageShell.svelte';
	import Panel from '#lib/components/Panel.svelte';
	import { m } from '#lib/paraglide/messages.js';
	import { resolve } from '$app/paths';
	import { page } from '$app/state';

	// Alarm detail, its own page (team decision: room for all DG §12 parts, own URL as link
	// target). [id] in the folder name makes it a route parameter: /alarms/42 → page.params.id.
	const id = $derived(page.params.id ?? '');
</script>

<PageShell title={m.alarm_detail_title({ id })} context={m.alarm_detail_context()}>
	<p class="mb-4">
		<a class="link" href={resolve('/alarms')}>{m.alarm_detail_back()}</a>
	</p>
	<Panel title={m.alarm_detail_panel()}>
		<EmptyState />
	</Panel>
</PageShell>
