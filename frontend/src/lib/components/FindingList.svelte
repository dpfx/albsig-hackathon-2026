<script lang="ts">
	import {
		type FindingOut,
		findingFacts,
		findingKey,
		findingObservation,
		findingPeriod,
		findingTitle
	} from '#lib/findings.ts';
	import { severityTexts } from '#lib/alarms.ts';
	import { m } from '#lib/paraglide/messages.js';

	// All findings of the new data (GET /api/findings) as sentences, in the backend's order:
	// ongoing first, then critical, warning, info. Info findings never become an alarm (inside the
	// tolerance, program changes, contradictory OKs). A click shows the finding in the chart.
	let {
		findings,
		selectedKey,
		onselect
	}: {
		findings: FindingOut[];
		selectedKey: string | null;
		onselect: (finding: FindingOut) => void;
	} = $props();

	let showAll = $state(false);

	const ongoing = $derived(findings.filter((f) => f.onset?.ongoing));
	const shown = $derived(showAll ? findings : ongoing);

	const tagClass: Record<FindingOut['severity'], string> = {
		critical: 'bg-critical text-white',
		warning: 'bg-warning text-ink',
		info: 'bg-info text-white'
	};
	const tagSymbol: Record<FindingOut['severity'], string> = {
		critical: '▲',
		warning: '●',
		info: 'i'
	};
	const tagText = (severity: FindingOut['severity']) =>
		severity === 'info' ? m.zone_info() : severityTexts[severity]();
</script>

<div class="flex items-center gap-2 border-b border-line px-3 py-2">
	<div class="flex">
		<button type="button" class="segment" aria-pressed={!showAll} onclick={() => (showAll = false)}>
			{m.findings_filter_ongoing({ count: ongoing.length })}
		</button>
		<button type="button" class="segment" aria-pressed={showAll} onclick={() => (showAll = true)}>
			{m.alarms_filter_all({ count: findings.length })}
		</button>
	</div>
</div>
<p class="border-b border-line px-3 py-1.5 text-caption text-muted">{m.findings_hint()}</p>

{#if shown.length === 0}
	<p class="px-3 py-4 text-table text-muted">
		{showAll ? m.findings_empty() : m.findings_empty_ongoing()}
	</p>
{:else}
	<ul class="min-h-0 flex-1 overflow-y-auto">
		{#each shown as finding (findingKey(finding))}
			{@const key = findingKey(finding)}
			<li class="border-b border-line">
				<button
					type="button"
					onclick={() => onselect(finding)}
					aria-current={key === selectedKey ? 'true' : undefined}
					class={[
						'flex w-full flex-col gap-1 border-l-4 px-3 py-2 text-left',
						key === selectedKey
							? 'border-brand bg-surface-2'
							: 'border-transparent hover:bg-surface-2'
					]}
				>
					<span class="flex items-center gap-2">
						<span
							class={[
								'inline-flex h-5 shrink-0 items-center gap-1 px-1.5 text-[12px] leading-none font-semibold',
								tagClass[finding.severity]
							]}
						>
							<span aria-hidden="true">{tagSymbol[finding.severity]}</span>
							{tagText(finding.severity)}
						</span>
						<span class="text-caption font-semibold text-ink-2">{finding.group}</span>
						<span class="ml-auto text-caption text-ink-2">
							{finding.onset?.ongoing ? m.finding_ongoing() : m.finding_over()}
						</span>
					</span>
					<span class="text-table font-semibold">{findingTitle(finding)}</span>
					<span class="text-caption text-ink tabular-nums">{findingObservation(finding)}</span>
					{#each findingFacts(finding) as fact (fact)}
						<span class="text-caption text-ink-2 tabular-nums">{fact}</span>
					{/each}
					<span class="text-caption text-muted tabular-nums">{findingPeriod(finding)}</span>
				</button>
			</li>
		{/each}
	</ul>
{/if}
