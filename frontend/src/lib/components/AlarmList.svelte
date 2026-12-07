<script lang="ts">
	import { type Alarm, alarmTitle, findingsOf, isActive, statusTexts } from '#lib/alarms.ts';
	import { formatDate, formatDateTime } from '#lib/format.ts';
	import { m } from '#lib/paraglide/messages.js';
	import SeverityTag from './SeverityTag.svelte';

	// Alarm overview (GET /api/alarms) in the backend's priority order: active, critical, more
	// screw points, longer lasting, newer. One alarm = all findings of a station; the row shows
	// the headline finding and how many more there are. A click opens the detail and the chart.
	let {
		alarms,
		selectedId,
		onselect
	}: { alarms: Alarm[]; selectedId: number | null; onselect: (alarm: Alarm) => void } = $props();

	let showAll = $state(false);

	const active = $derived(alarms.filter(isActive));
	const shown = $derived(showAll ? alarms : active);
</script>

<div class="flex items-center gap-2 border-b border-line px-3 py-2">
	<div class="flex">
		<button type="button" class="segment" aria-pressed={!showAll} onclick={() => (showAll = false)}>
			{m.alarms_filter_active({ count: active.length })}
		</button>
		<button type="button" class="segment" aria-pressed={showAll} onclick={() => (showAll = true)}>
			{m.alarms_filter_all({ count: alarms.length })}
		</button>
	</div>
</div>

{#if shown.length === 0}
	<p class="px-3 py-4 text-table text-muted">
		{showAll ? m.alarms_empty() : m.alarms_empty_active()}
	</p>
{:else}
	<ul class="min-h-0 flex-1 overflow-y-auto">
		{#each shown as alarm (alarm.id)}
			{@const more = findingsOf(alarm).length - 1}
			<li class="border-b border-line">
				<button
					type="button"
					onclick={() => onselect(alarm)}
					aria-current={alarm.id === selectedId ? 'true' : undefined}
					class={[
						'flex w-full flex-col gap-1 border-l-4 px-3 py-2 text-left',
						alarm.id === selectedId
							? 'border-brand bg-surface-2'
							: 'border-transparent hover:bg-surface-2'
					]}
				>
					<span class="flex items-center gap-2">
						<SeverityTag {alarm} />
						<span class="text-caption text-muted tabular-nums">#{alarm.id}</span>
						<span class="ml-auto text-caption text-ink-2">{statusTexts[alarm.status]()}</span>
					</span>
					<span class="text-table font-semibold">
						{alarmTitle(findingsOf(alarm)[0])}
						{#if more > 0}
							<span class="font-normal text-ink-2">{m.alarms_more_findings({ count: more })}</span>
						{/if}
					</span>
					<span class="text-caption text-ink-2">
						{m.alarm_station({ station: alarm.station })} · {alarm.screw_point_ids.join(', ')}
					</span>
					<span class="text-caption text-muted tabular-nums">
						{alarm.onset_started
							? m.alarms_since({ date: formatDate(alarm.onset_started) })
							: m.alarms_detected({ date: formatDateTime(alarm.detected_at) })}
						{#if alarm.duration_days}
							· {m.alarm_days({ count: alarm.duration_days })}
						{/if}
					</span>
				</button>
			</li>
		{/each}
	</ul>
{/if}
