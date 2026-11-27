<script lang="ts">
	import type { LegendItem, Swatch, Visibility } from '#lib/monitor/series.ts';

	// Legend of one chart panel, placed on the panel's title line. Every entry is a toggle.
	let { items, visible = $bindable() }: { items: LegendItem[]; visible: Visibility } = $props();
</script>

{#snippet sample(swatch: Swatch, on: boolean)}
	{@const color = on && 'color' in swatch ? swatch.color : '#B8C2CC'}
	<svg width="18" height="10" viewBox="0 0 18 10" aria-hidden="true" class="shrink-0">
		{#if swatch.kind === 'line'}
			<line
				x1="0"
				y1="5"
				x2="18"
				y2="5"
				stroke={color}
				stroke-width="2"
				stroke-dasharray={swatch.dash ? '4 2' : undefined}
			/>
			{#if swatch.marker === 'rect'}
				<rect x="6.5" y="2.5" width="5" height="5" fill={color} />
			{:else}
				<path d="M9 1 L13 8 L5 8 Z" fill={color} />
			{/if}
		{:else if swatch.kind === 'reference'}
			<line x1="0" y1="5" x2="18" y2="5" stroke={color} stroke-width="1" stroke-dasharray="2 2" />
		{:else if swatch.kind === 'band'}
			<rect x="0" y="1" width="18" height="8" fill={color} fill-opacity="0.3" />
			<line x1="0" y1="5" x2="18" y2="5" stroke={color} stroke-width="1" stroke-dasharray="2 2" />
		{:else if swatch.kind === 'limits'}
			<line x1="0" y1="1" x2="18" y2="1" stroke={color} stroke-width="1" stroke-dasharray="4 2" />
			<line x1="0" y1="9" x2="18" y2="9" stroke={color} stroke-width="1" stroke-dasharray="4 2" />
		{:else if swatch.kind === 'zones'}
			<rect x="0" y="0" width="18" height="2.5" fill={on ? '#FFCE0A' : color} fill-opacity="0.6" />
			<rect
				x="0"
				y="2.5"
				width="18"
				height="2.5"
				fill={on ? '#0063B0' : color}
				fill-opacity="0.25"
			/>
			<rect x="0" y="5" width="18" height="2.5" fill={on ? '#0063B0' : color} fill-opacity="0.25" />
			<rect
				x="0"
				y="7.5"
				width="18"
				height="2.5"
				fill={on ? '#FFCE0A' : color}
				fill-opacity="0.6"
			/>
		{:else if swatch.kind === 'bar'}
			<rect x="1" y="4" width="4" height="6" fill={color} fill-opacity="0.6" />
			<rect x="7" y="1" width="4" height="9" fill={color} fill-opacity="0.6" />
			<rect x="13" y="5" width="4" height="5" fill={color} fill-opacity="0.6" />
		{:else}
			<rect
				x="0.5"
				y="0.5"
				width="17"
				height="9"
				fill={on ? swatch.color : 'transparent'}
				stroke={on ? swatch.border : color}
			/>
		{/if}
	</svg>
{/snippet}

<div class="flex items-center gap-0.5 bg-surface/90 text-[12px]">
	{#each items as item (item.key)}
		{@const on = visible[item.key]}
		<button
			type="button"
			aria-pressed={on}
			onclick={() => (visible[item.key] = !on)}
			class={[
				'flex h-6 items-center gap-1 px-1.5 hover:bg-surface-2',
				on ? 'text-ink' : 'text-muted line-through'
			]}
		>
			{@render sample(item.swatch, on)}
			{item.label()}
		</button>
	{/each}
</div>
