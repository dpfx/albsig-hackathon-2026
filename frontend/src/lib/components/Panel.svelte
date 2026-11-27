<script lang="ts">
	import type { Snippet } from 'svelte';

	// A panel groups one piece of related information (DG §7): white surface, 1 px border,
	// 8 px radius, compact padding, clear heading.
	let { title, children }: { title?: string; children: Snippet } = $props();

	// Unique id so screen readers announce the section by its heading.
	const headingId = $props.id();
</script>

<section
	aria-labelledby={title ? headingId : undefined}
	class="rounded-lg border border-line bg-surface"
>
	{#if title}
		<h2 id={headingId} class="border-b border-line px-4 py-2 text-panel font-semibold">
			{title}
		</h2>
	{/if}
	<div class="p-4">
		{@render children()}
	</div>
</section>
