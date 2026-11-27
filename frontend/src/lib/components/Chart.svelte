<script lang="ts">
	import { BarChart, LineChart } from 'echarts/charts';
	import {
		AxisPointerComponent,
		DataZoomComponent,
		GraphicComponent,
		GridComponent,
		MarkAreaComponent,
		MarkLineComponent,
		TooltipComponent
	} from 'echarts/components';
	import { init, use, type EChartsType } from 'echarts/core';
	import { CanvasRenderer } from 'echarts/renderers';
	import type { Attachment } from 'svelte/attachments';

	// Only the ECharts parts we use (keeps the bundle small).
	use([
		LineChart,
		BarChart,
		GridComponent,
		TooltipComponent,
		DataZoomComponent,
		MarkAreaComponent,
		MarkLineComponent,
		GraphicComponent,
		AxisPointerComponent,
		CanvasRenderer
	]);

	/**
	 * Thin wrapper around one ECharts instance. It draws `option` and reports the user's actions:
	 * moving the visible time window (`onzoom`) and clicking a marked area (`onareaclick`).
	 * `visibleRange` sets the visible time window from outside (presets, date fields, alarm click).
	 */
	let {
		option,
		visibleRange,
		label,
		onzoom,
		onareaclick
	}: {
		option: Record<string, unknown>;
		visibleRange: [number, number] | null;
		label: string;
		onzoom?: (range: [number, number]) => void;
		onareaclick?: (name: string) => void;
	} = $props();

	function currentWindow(chart: EChartsType): [number, number] | null {
		const zoom = (chart.getOption() as { dataZoom?: { startValue?: number; endValue?: number }[] })
			.dataZoom?.[0];
		return zoom?.startValue != null && zoom.endValue != null
			? [zoom.startValue, zoom.endValue]
			: null;
	}

	const mount: Attachment<HTMLDivElement> = (node) => {
		const chart = init(node, null, { renderer: 'canvas' });

		// Draw from scratch (merging would keep panels at their old positions when panels come
		// and go), then set the visible window again (it lives in the page's state).
		$effect(() => {
			chart.setOption(option, { notMerge: true });
			const target = visibleRange;
			if (target)
				chart.dispatchAction({ type: 'dataZoom', startValue: target[0], endValue: target[1] });
		});

		chart.on('datazoom', () => {
			const current = currentWindow(chart);
			if (current) onzoom?.(current);
		});
		chart.on('click', (params) => {
			if (typeof params.name === 'string') onareaclick?.(params.name);
		});

		const observer = new ResizeObserver(() => chart.resize());
		observer.observe(node);
		return () => {
			observer.disconnect();
			chart.dispose();
		};
	};
</script>

<div {@attach mount} role="img" aria-label={label} class="absolute inset-0"></div>
