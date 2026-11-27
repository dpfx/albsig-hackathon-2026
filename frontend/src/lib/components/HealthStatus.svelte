<script lang="ts">
	import type { Schemas } from '#lib/api.ts';
	import { m } from '#lib/paraglide/messages.js';

	// EXAMPLE component: receives data through props and derives what to display.
	let { health }: { health: Schemas['Health'] | null } = $props();

	const ok = $derived(health?.database === true);
	const text = $derived(
		!health
			? m.health_backend_unreachable()
			: !health.database
				? m.health_database_unreachable()
				: m.health_ok()
	);
</script>

<span
	class={[
		// Status pill (DG §5: fully round); status colours with their text colours (DG §2).
		'rounded-full px-2.5 py-0.5 text-caption',
		ok ? 'bg-ok text-ink' : 'bg-critical text-white'
	]}
>
	<span aria-hidden="true">{ok ? '✓' : '✕'}</span>
	{text}
</span>
