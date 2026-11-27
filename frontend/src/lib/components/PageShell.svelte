<script lang="ts">
	import { m } from '#lib/paraglide/messages.js';
	import type { Snippet } from 'svelte';

	// Frame for every page (regions from the design guideline §6): title + context line,
	// optional filter bar, main content, optional detail panel on the right.
	let {
		title,
		context,
		filters,
		detail,
		children
	}: {
		title: string;
		/** Short line under the title, e.g. the period or data status. */
		context?: string;
		/** Optional bar above the content for filters (or page actions). */
		filters?: Snippet;
		/** Optional panel on the right, e.g. details of a selected row. */
		detail?: Snippet;
		children: Snippet;
	} = $props();
</script>

<svelte:head>
	<title>{title} · {m.app_name()}</title>
</svelte:head>

<div class="flex min-h-full flex-col">
	<header class="border-b border-line bg-surface px-6 py-4">
		<h1 class="text-page-title font-bold">{title}</h1>
		{#if context}
			<p class="mt-1 text-caption text-muted">{context}</p>
		{/if}
	</header>

	{#if filters}
		<section
			aria-label={m.shell_filters_label()}
			class="border-b border-line bg-surface-alt px-6 py-3"
		>
			{@render filters()}
		</section>
	{/if}

	<div class="flex flex-1 gap-6 p-6">
		<div class="min-w-0 flex-1">
			{@render children()}
		</div>
		{#if detail}
			<aside aria-label={m.shell_details_label()} class="w-80 shrink-0">
				<!-- Panel (DG §7): white, 1 px border, 8 px radius. -->
				<div class="sticky top-6 rounded-lg border border-line bg-surface p-4">
					{@render detail()}
				</div>
			</aside>
		{/if}
	</div>
</div>
