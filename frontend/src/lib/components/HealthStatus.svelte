<script lang="ts">
	import type { Schemas } from '#lib/api.ts';
	import { m } from '#lib/paraglide/messages.js';

	// Backend/database status in the dark app bar: square + symbol + text (never colour alone).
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

<span class="flex items-center gap-2 text-caption text-line">
	<span class={['size-2', ok ? 'bg-ok' : 'bg-critical']} aria-hidden="true"></span>
	<span aria-hidden="true">{ok ? '✓' : '✕'}</span>
	{text}
</span>
