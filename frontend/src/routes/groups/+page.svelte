<script lang="ts">
	import EmptyState from '#lib/components/EmptyState.svelte';
	import PageShell from '#lib/components/PageShell.svelte';
	import Panel from '#lib/components/Panel.svelte';
	import { m } from '#lib/paraglide/messages.js';
	import { resolve } from '$app/paths';
	import { page } from '$app/state';

	// Group comparison. Answers: do findings cluster at certain variants or fixture carriers (F4)?
	// One page for both (team decision); the toggle lives in the URL (?by=carrier), so links from
	// other pages can open the right view and the browser's back button works.
	type GroupBy = 'variant' | 'carrier';
	const groupBy: GroupBy = $derived(
		page.url.searchParams.get('by') === 'carrier' ? 'carrier' : 'variant'
	);

	const options: { value: GroupBy; label: string }[] = [
		{ value: 'variant', label: m.groups_by_variant() },
		{ value: 'carrier', label: m.groups_by_carrier() }
	];
	const panelTitle = $derived(
		groupBy === 'carrier' ? m.groups_by_carrier() : m.groups_by_variant()
	);
</script>

<PageShell title={m.groups_title()} context={m.groups_context()}>
	{#snippet filters()}
		<nav aria-label={m.groups_by_label()} class="flex items-center gap-3">
			<span class="text-caption text-muted">{m.groups_by_label()}</span>
			<div class="flex">
				{#each options as option (option.value)}
					{@const active = option.value === groupBy}
					<!-- Active option: orange (active element, DG §2) and aria-current, not colour alone. -->
					<a
						href={`${resolve('/groups')}?by=${option.value}`}
						aria-current={active ? 'page' : undefined}
						class={[
							'border border-line px-3 py-1 first:rounded-l last:rounded-r',
							active
								? 'bg-brand font-semibold text-ink'
								: 'bg-surface text-ink-soft hover:bg-surface-alt'
						]}
					>
						{option.label}
					</a>
				{/each}
			</div>
		</nav>
	{/snippet}

	<Panel title={panelTitle}>
		<EmptyState />
	</Panel>
</PageShell>
