<script lang="ts">
	import type { Schemas } from '#lib/api.ts';

	// EXAMPLE component: receives data through props and derives what to display.
	let { health }: { health: Schemas['Health'] | null } = $props();

	const ok = $derived(health?.database === true);
	const text = $derived(
		!health
			? 'Backend nicht erreichbar'
			: !health.database
				? 'Datenbank nicht erreichbar'
				: 'Backend und Datenbank verbunden'
	);
</script>

<span
	class={[
		'rounded px-2 py-0.5 text-sm',
		ok ? 'bg-green-100 text-green-900' : 'bg-red-100 text-red-900'
	]}
>
	<span aria-hidden="true">{ok ? '✓' : '✕'}</span>
	{text}
</span>
