<script lang="ts">
	import { m } from '#lib/paraglide/messages.js';

	// Shown when there is no data for the current context (DG §14). It must not look like a
	// technical fault, so: muted text, no error colour, and a hint what to do if there is one.
	let { message = m.empty_no_data(), hint }: { message?: string; hint?: string } = $props();
</script>

<div class="py-6 text-center">
	<p class="text-ink-soft">{message}</p>
	{#if hint}
		<p class="mt-1 text-caption text-muted">{hint}</p>
	{/if}
</div>
