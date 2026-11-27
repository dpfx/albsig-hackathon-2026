<script lang="ts">
	import { type Alarm, severitySymbol, severityTexts, statusTexts } from '#lib/alarms.ts';

	// Square status tag: colour + symbol + text. A resolved alarm is grey ("Behoben").
	let { alarm }: { alarm: Pick<Alarm, 'severity' | 'status'> } = $props();

	const resolved = $derived(alarm.status === 'resolved');
</script>

<span
	class={[
		'inline-flex h-5 shrink-0 items-center gap-1 px-1.5 text-[12px] leading-none font-semibold',
		resolved
			? 'bg-muted text-white'
			: alarm.severity === 'critical'
				? 'bg-critical text-white'
				: 'bg-warning text-ink'
	]}
>
	<span aria-hidden="true">{severitySymbol(alarm)}</span>
	{resolved ? statusTexts.resolved() : severityTexts[alarm.severity]()}
</span>
