import type { Schemas } from '#lib/api.ts';
import {
	type Alarm,
	type Finding,
	findingsOf,
	metricText,
	severitySymbol,
	severityTexts,
	statusTexts
} from '#lib/alarms.ts';
import {
	DAY_MS,
	dayStart,
	formatDate,
	formatInt,
	formatNumber,
	formatRate,
	isoWeek
} from '#lib/format.ts';
import { findingKey } from '#lib/findings.ts';
import { m } from '#lib/paraglide/messages.js';
import { getLocale } from '#lib/paraglide/runtime.js';
import { COLORS, type PanelKey, type Visibility } from './series.ts';

/*
 * Builds the ECharts option of the main chart from API data. Display only: every value drawn
 * here comes from the backend (rates, means, medians, n, limits, reference band, alarms). The
 * only arithmetic is for drawing: % = rate × 100, and axis bounds that fit the visible window.
 *
 * Layout: panels stacked on top of each other, each with its own y axis, all sharing one time
 * axis; one zoom (slider, drag, Ctrl + wheel) moves all of them. Every panel has a minimum
 * height: if the screen is too small, the page scrolls instead of squeezing the panels.
 * The legend of a panel is HTML on top of the chart, placed on the panel's title line
 * (see `layout` in the result).
 */

type KpiPoint = Schemas['KpiPoint'];
type KpiValues = Schemas['KpiValues'];
type Process = Schemas['ProcessTimeseries'];
type Segment = Schemas['ProgramSegmentOut'];
type Obj = Record<string, unknown>;

export interface ChartInput {
	/** Pixel height of the chart; the panels are laid out in pixels. */
	height: number;
	/** Full time axis: first to last day with data (ms). */
	extent: [number, number];
	/** Visible part (ms); y axes fit the data inside it. */
	window: [number, number];
	granularity: 'day' | 'week';
	kpi: KpiPoint[] | undefined;
	/** Reference rates (GET /api/kpi → reference) for the dashed reference lines. */
	kpiReference: Pick<KpiValues, 'fttq' | 'rework_rate' | 'final_nok_rate'> | undefined;
	torque: Process | undefined;
	angle: Process | undefined;
	alarms: Alarm[];
	/** All findings of the new data (GET /api/findings), incl. "info" that never becomes an alarm. */
	findings: Schemas['FindingOut'][];
	screwPoint: string | null;
	/** Selection shown in every panel title, e.g. "A-FS-21 · WT 230". */
	scope: string;
	referencePeriod: [number, number] | null;
	visible: Visibility;
	selectedAlarmId: number | null;
	/** Finding chosen in the findings list (findingKey): only it is marked, also inside an alarm. */
	selectedFinding: string | null;
}

/** Share of the free height and minimum height in px per panel. */
const WEIGHT: Record<PanelKey, number> = { quality: 3, torque: 3, angle: 3, volume: 2 };
const MIN_HEIGHT: Record<PanelKey, number> = { quality: 150, torque: 150, angle: 150, volume: 100 };
export const CHART_LEFT = 68;
export const CHART_RIGHT = 68;
const TOP = 30;
const GAP = 34;
const BOTTOM = 76;

/** "alarm:<id>:<finding index>" is the name of a marked area, so a click finds the finding. */
export const ALARM_PREFIX = 'alarm:';

/** Panels with data: quality and volume always, torque and angle for one screw point. */
export function panelsOf(input: Pick<ChartInput, 'kpi' | 'torque' | 'angle'>): PanelKey[] {
	const panels: PanelKey[] = [];
	if (input.kpi?.length) panels.push('quality');
	if (input.torque?.points.length) panels.push('torque');
	if (input.angle?.points.length) panels.push('angle');
	if (input.kpi?.length) panels.push('volume');
	return panels;
}

/** Height the chart needs so that no panel is smaller than its minimum. */
export function minChartHeight(panels: PanelKey[]): number {
	return (
		TOP +
		BOTTOM +
		GAP * Math.max(panels.length - 1, 0) +
		panels.reduce((s, p) => s + MIN_HEIGHT[p], 0)
	);
}

export interface ChartResult {
	option: Obj;
	/** Top edge (px) of each panel, for placing its legend on the title line. */
	layout: { panel: PanelKey; top: number }[];
}

export function buildChartOption(input: ChartInput): ChartResult {
	const panels = panelsOf(input);
	const free = Math.max(input.height, minChartHeight(panels)) - minChartHeight(panels);
	const totalWeight = panels.reduce((sum, p) => sum + WEIGHT[p], 0);

	const grids: Obj[] = [];
	const xAxes: Obj[] = [];
	const yAxes: Obj[] = [];
	const series: Obj[] = [];
	const graphic: Obj[] = [];
	const layout: ChartResult['layout'] = [];
	/** Unit and decimals per series id, for the tooltip. */
	const units: Record<string, { unit: string; digits: number }> = {};

	let top = TOP;
	panels.forEach((panel, index) => {
		const height = MIN_HEIGHT[panel] + Math.floor((free * WEIGHT[panel]) / totalWeight);
		const last = index === panels.length - 1;
		grids.push({ id: `grid-${panel}`, left: CHART_LEFT, right: CHART_RIGHT, top, height });
		xAxes.push(timeAxis(index, input.extent, last));
		layout.push({ panel, top });
		const ctx: PanelContext = { input, index, yAxes, series, units };

		if (panel === 'quality') addQuality(ctx);
		else if (panel === 'torque') addProcess(ctx, input.torque!, 'torque');
		else if (panel === 'angle') addProcess(ctx, input.angle!, 'angle');
		else addVolume(ctx);

		graphic.push(panelTitle(panel, input, top));
		top += height + GAP;
	});

	const axisIndexes = panels.map((_, i) => i);
	const option = {
		animation: false,
		textStyle: { fontFamily: 'Inter, Verdana, Arial, sans-serif' },
		grid: grids,
		xAxis: xAxes,
		yAxis: yAxes,
		series,
		graphic,
		axisPointer: { link: [{ xAxisIndex: 'all' }], lineStyle: { color: COLORS.muted } },
		tooltip: {
			trigger: 'axis',
			axisPointer: { type: 'line' },
			backgroundColor: '#FFFFFF',
			borderColor: COLORS.line,
			borderWidth: 1,
			padding: [6, 8],
			textStyle: { color: COLORS.ink, fontSize: 12 },
			extraCssText: 'border-radius:0;box-shadow:none;',
			formatter: (params: unknown) => tooltip(params, input.granularity, units)
		},
		dataZoom: panels.length
			? [
					{
						id: 'zoom-inside',
						type: 'inside',
						xAxisIndex: axisIndexes,
						filterMode: 'none',
						minValueSpan: 3 * DAY_MS,
						// The wheel scrolls the page; Ctrl + wheel zooms, dragging moves the window.
						zoomOnMouseWheel: 'ctrl',
						moveOnMouseWheel: false,
						moveOnMouseMove: true
					},
					{
						id: 'zoom-slider',
						type: 'slider',
						xAxisIndex: axisIndexes,
						filterMode: 'none',
						minValueSpan: 3 * DAY_MS,
						left: CHART_LEFT,
						right: CHART_RIGHT,
						bottom: 8,
						height: 22,
						brushSelect: false,
						borderColor: COLORS.line,
						backgroundColor: COLORS.surface2,
						fillerColor: 'rgba(246, 169, 0, 0.18)',
						handleStyle: { color: COLORS.brand, borderColor: COLORS.ink },
						moveHandleStyle: { color: COLORS.brand },
						dataBackground: {
							lineStyle: { color: COLORS.muted, width: 1 },
							areaStyle: { color: COLORS.line }
						},
						textStyle: { color: COLORS.ink2, fontSize: 11 },
						labelFormatter: (value: number) => formatDate(value)
					}
				]
			: []
	};
	return { option, layout };
}

// --- Panels -----------------------------------------------------------------------------------

interface PanelContext {
	input: ChartInput;
	index: number;
	yAxes: Obj[];
	series: Obj[];
	units: Record<string, { unit: string; digits: number }>;
}

const pct = (rate: number | null | undefined) => (rate == null ? null : rate * 100);

/** FTTQ (left axis, close to 100 %) and rework rate (right axis, close to 0 %). */
function addQuality(ctx: PanelContext) {
	const { input, index } = ctx;
	const v = input.visible;
	const kpi = input.kpi!;
	const ref = v.quality_ref ? input.kpiReference : undefined;

	const left = ctx.yAxes.length;
	const right = left + 1;
	const leftValues = inWindow(kpi, input.window, (p) => [v.fttq ? pct(p.fttq) : null]);
	if (ref && v.fttq) leftValues.push(pct(ref.fttq));
	const rightValues = inWindow(kpi, input.window, (p) => [v.rework ? pct(p.rework_rate) : null]);
	if (ref && v.rework) rightValues.push(pct(ref.rework_rate));
	ctx.yAxes.push(
		valueAxis(index, m.chart_axis_fttq(), niceBounds(leftValues, { max: 100 }), 'left', true),
		valueAxis(index, m.chart_axis_rework(), niceBounds(rightValues, { min: 0 }), 'right', false)
	);

	const shown = countInWindow(kpi, input.window);
	const at = (p: KpiPoint, value: number | null) => [dayStart(p.period_start), value, p.n];
	if (v.fttq)
		ctx.series.push(
			lineSeries(
				'fttq',
				m.legend_fttq(),
				index,
				left,
				kpi.map((p) => at(p, pct(p.fttq))),
				{
					color: COLORS.ink,
					symbol: 'rect',
					shown,
					maxGap: maxGapOf(input.granularity)
				}
			)
		);
	if (v.rework)
		ctx.series.push(
			lineSeries(
				'rework',
				m.legend_rework(),
				index,
				right,
				kpi.map((p) => at(p, pct(p.rework_rate))),
				{
					color: COLORS.brand,
					width: 2,
					symbol: 'rect',
					shown,
					maxGap: maxGapOf(input.granularity)
				}
			)
		);
	ctx.units.fttq = { unit: '%', digits: 2 };
	ctx.units.rework = { unit: '%', digits: 2 };

	if (ref && v.fttq && ref.fttq != null)
		ctx.series.push(
			helperSeries('ref-fttq', index, left, {
				markLine: refLine(pct(ref.fttq)!, COLORS.ink, formatRate(ref.fttq), 'insideStartBottom')
			})
		);
	if (ref && v.rework && ref.rework_rate != null)
		ctx.series.push(
			helperSeries('ref-rework', index, right, {
				markLine: refLine(
					pct(ref.rework_rate)!,
					COLORS.brand,
					formatRate(ref.rework_rate),
					'insideEndTop'
				)
			})
		);

	// Without a selected screw point the quality panel is the overview: it also marks the active
	// torque/angle alarms of all screw points (their own panels need a screw point).
	addContextAreas(ctx, right, (finding) => finding.metric === 'rework', input.screwPoint === null);
}

function addProcess(ctx: PanelContext, data: Process, metric: 'torque' | 'angle') {
	const { input, index } = ctx;
	const v = input.visible;
	const showMean = v[`${metric}_mean`];
	const showMedian = v[`${metric}_median`];
	const showBand = v[`${metric}_band`];
	const showSpread = v[`${metric}_spread`];
	const showLimits = v[`${metric}_limits`];
	const showZones = v[`${metric}_zones`];
	const y = ctx.yAxes.length;

	// Every program run has its own limits, zones and reference (backend: segments); after a
	// program change (A-FS-7/8 on 07.10.) the lines continue with the new program's values.
	// Cut to the visible window: ECharts drops a marked line with an end outside the axis range.
	const segments = segmentsOf(data, input.extent)
		.filter((seg) => seg.to >= input.window[0] && seg.from <= input.window[1])
		.map((seg) => ({
			...seg,
			from: Math.max(seg.from, input.window[0]),
			to: Math.min(seg.to, input.window[1])
		}));
	// Torque and angle are never negative; mean − 2 s below 0 only says the values are not
	// normally distributed (a few very high values raise s), so the band stops at 0.
	const spreadOf = (p: Process['points'][number]) =>
		p.mean != null && p.stddev != null
			? [Math.max(p.mean - 2 * p.stddev, 0), p.mean + 2 * p.stddev]
			: [null, null];
	const values = inWindow(data.points, input.window, (p) => [
		showMean ? p.mean : null,
		showMedian ? p.median : null,
		...(showSpread ? spreadOf(p) : [])
	]);
	for (const { segment } of segments) {
		if (showBand && segment.band) values.push(Math.max(segment.band.lower, 0), segment.band.upper);
		if (showBand) values.push(segment.reference.mean);
		if (showLimits) values.push(segment.limits.min, segment.limits.max);
		if (showZones) values.push(segment.zones.info_low, segment.zones.info_high);
	}
	const name = metric === 'torque' ? m.chart_axis_torque() : m.chart_axis_angle();
	ctx.yAxes.push(valueAxis(index, name, niceBounds(values), 'left', true));

	const shown = countInWindow(data.points, input.window);
	const at = (p: Process['points'][number], value: number | null) => [
		dayStart(p.period_start),
		value,
		p.n
	];
	if (showMean)
		ctx.series.push(
			lineSeries(
				`${metric}-mean`,
				m.legend_mean(),
				index,
				y,
				data.points.map((p) => at(p, p.mean)),
				{
					color: COLORS.brand,
					width: 2,
					symbol: 'rect',
					shown,
					maxGap: maxGapOf(input.granularity)
				}
			)
		);
	if (showMedian)
		ctx.series.push(
			lineSeries(
				`${metric}-median`,
				m.legend_median(),
				index,
				y,
				data.points.map((p) => at(p, p.median)),
				{
					color: COLORS.ink,
					dash: true,
					symbol: 'rect',
					shown,
					maxGap: maxGapOf(input.granularity)
				}
			)
		);
	if (showSpread) {
		// Mean ± 2 s of each day as a band (two stacked lines: lower edge, then the width), to
		// compare with the grey reference band ± 2 s. The tooltip shows s of the day.
		const stack = {
			stack: `${metric}-spread`,
			symbol: 'none',
			silent: true,
			emphasis: { disabled: true }
		};
		ctx.series.push(
			{
				id: `${metric}-spread-low`,
				type: 'line',
				xAxisIndex: index,
				yAxisIndex: y,
				data: withGaps(
					data.points.map((p) => [dayStart(p.period_start), spreadOf(p)[0], p.n]),
					maxGapOf(input.granularity)
				),
				lineStyle: { opacity: 0 },
				...stack
			},
			{
				id: `${metric}-spread`,
				name: m.chart_spread_s(),
				type: 'line',
				xAxisIndex: index,
				yAxisIndex: y,
				data: withGaps(
					data.points.map((p) => {
						const [low, high] = spreadOf(p);
						return [
							dayStart(p.period_start),
							low == null || high == null ? null : high - low,
							p.n,
							p.stddev
						];
					}),
					maxGapOf(input.granularity)
				),
				lineStyle: { opacity: 0 },
				areaStyle: { color: hexAlpha(COLORS.brand, 0.22) },
				itemStyle: { color: COLORS.brand },
				...stack
			}
		);
		ctx.units[`${metric}-spread`] = { unit: data.unit, digits: 2 };
	}
	ctx.units[`${metric}-mean`] = { unit: data.unit, digits: 2 };
	ctx.units[`${metric}-median`] = { unit: data.unit, digits: 2 };

	const area = (seg: SegmentSpan, low: number, high: number, color?: string) => [
		{ xAxis: seg.from, yAxis: low, ...(color ? { itemStyle: { color } } : {}) },
		{ xAxis: seg.to, yAxis: high }
	];
	const line = (seg: SegmentSpan, value: number, label: Obj) => [
		{ xAxis: seg.from, yAxis: value, label },
		{ xAxis: seg.to, yAxis: value }
	];

	if (showBand) {
		const color = COLORS.muted;
		ctx.series.push(
			helperSeries(`${metric}-band`, index, y, {
				markArea: {
					silent: true,
					itemStyle: { color: 'rgba(106, 120, 132, 0.14)' },
					data: segments
						.filter(({ segment }) => segment.band)
						// Like the daily band: below 0 only means skewed values (A-FS-7 August: −6,97°).
						.map((seg) => area(seg, Math.max(seg.segment.band!.lower, 0), seg.segment.band!.upper))
				},
				markLine: {
					silent: true,
					symbol: 'none',
					lineStyle: { type: [3, 3], width: 1, color },
					data: segments
						.filter(({ segment }) => segment.reference.mean != null)
						.map((seg) =>
							line(seg, seg.segment.reference.mean!, {
								position: 'insideStartTop',
								fontSize: 11,
								color,
								formatter: m.chart_reference_value({
									value: `${formatNumber(seg.segment.reference.mean)} ${data.unit}`
								})
							})
						)
				}
			})
		);
	}

	if (showLimits) {
		const label = (text: string, value: number, position: string) => ({
			position,
			color: COLORS.ink,
			fontSize: 11,
			formatter: `${text} ${formatNumber(value, 1)} ${data.unit}`
		});
		ctx.series.push(
			helperSeries(`${metric}-limits`, index, y, {
				markLine: {
					silent: true,
					symbol: 'none',
					lineStyle: { color: COLORS.ink, type: [6, 3], width: 1 },
					data: segments.flatMap((seg) => [
						line(
							seg,
							seg.segment.limits.min,
							label(m.chart_limit_min(), seg.segment.limits.min, 'insideEndBottom')
						),
						line(
							seg,
							seg.segment.limits.max,
							label(m.chart_limit_max(), seg.segment.limits.max, 'insideEndTop')
						)
					])
				}
			})
		);
	}

	if (showZones) {
		// Zones between the limits (backend: app/services/zones.py): from the centre, info from
		// info_pct and warning from warning_pct of the way to the limit; beyond the limit critical.
		// Drawn in the status colours they stand for (info blue, warning yellow), very light.
		const info = 'rgba(0, 99, 176, 0.07)';
		const warning = 'rgba(255, 206, 10, 0.16)';
		ctx.series.push(
			helperSeries(`${metric}-zones`, index, y, {
				markArea: {
					silent: true,
					data: segments.flatMap((seg) => {
						const z = seg.segment.zones;
						return [
							area(seg, z.limit_low, z.warning_low, warning),
							area(seg, z.warning_low, z.info_low, info),
							area(seg, z.info_high, z.warning_high, info),
							area(seg, z.warning_high, z.limit_high, warning)
						];
					})
				}
			})
		);
	}

	addContextAreas(ctx, y, (finding) => finding.metric === metric);
}

/** Number of cases (bars, left axis) and final NOK rate (line, right axis, own scale). */
function addVolume(ctx: PanelContext) {
	const { input, index } = ctx;
	const v = input.visible;
	const kpi = input.kpi!;
	const ref = v.quality_ref ? input.kpiReference : undefined;
	const left = ctx.yAxes.length;
	const right = left + 1;

	const counts = inWindow(kpi, input.window, (p) => [v.n ? p.n : null]);
	const rates = inWindow(kpi, input.window, (p) => [v.nok ? pct(p.final_nok_rate) : null]);
	if (ref && v.nok) rates.push(pct(ref.final_nok_rate));
	ctx.yAxes.push(
		valueAxis(index, m.chart_axis_n(), niceBounds(counts, { min: 0 }), 'left', true),
		valueAxis(
			index,
			m.chart_axis_nok(),
			niceBounds(rates, { min: 0, minSpan: 0.5 }),
			'right',
			false
		)
	);

	if (v.n)
		ctx.series.push({
			id: 'n',
			name: m.legend_n(),
			type: 'bar',
			xAxisIndex: index,
			yAxisIndex: left,
			barMaxWidth: 22,
			barMinWidth: 2,
			itemStyle: { color: 'rgba(66, 80, 92, 0.45)' },
			emphasis: { disabled: true },
			data: kpi.map((p) => [dayStart(p.period_start), p.n, p.n])
		});
	if (v.nok)
		ctx.series.push(
			lineSeries(
				'nok',
				m.legend_nok(),
				index,
				right,
				kpi.map((p) => [dayStart(p.period_start), pct(p.final_nok_rate), p.n]),
				{
					color: COLORS.ink,
					width: 2,
					dash: true,
					symbol: 'triangle',
					shown: countInWindow(kpi, input.window),
					maxGap: maxGapOf(input.granularity)
				}
			)
		);
	ctx.units.n = { unit: '', digits: 0 };
	ctx.units.nok = { unit: '%', digits: 2 };

	if (ref && v.nok && ref.final_nok_rate != null)
		ctx.series.push(
			helperSeries('ref-nok', index, right, {
				markLine: refLine(
					pct(ref.final_nok_rate)!,
					COLORS.ink,
					formatRate(ref.final_nok_rate),
					'insideEndTop'
				)
			})
		);

	addContextAreas(ctx, left, () => false);
}

/**
 * Reference period (light grey) and the alarm findings of this panel. An alarm bundles all
 * findings of a station (management change T+5:00); each finding is marked in the panel of its
 * metric, for the selected screw point (or all screw points for the rework rate), in the colour
 * of its own severity with symbol and text. The area's name carries alarm id and finding index.
 */
function addContextAreas(
	ctx: PanelContext,
	y: number,
	ofPanel: (finding: Finding) => boolean,
	overview = false
) {
	const { input, index } = ctx;
	if (input.visible.reference_period && input.referencePeriod) {
		ctx.series.push(
			helperSeries(`refperiod-${index}`, index, y, {
				markArea: {
					silent: true,
					itemStyle: { color: 'rgba(106, 120, 132, 0.08)' },
					data: [[{ xAxis: input.referencePeriod[0] }, { xAxis: input.referencePeriod[1] }]]
				}
			})
		);
	}

	addFindingAreas(ctx, y, ofPanel);

	if (!input.visible.alarms) return;
	const areas: Obj[][] = [];
	for (const alarm of input.alarms) {
		findingsOf(alarm).forEach((finding, i) => {
			if (!finding.onset_started) return;
			const selected = alarm.id === input.selectedAlarmId;
			if (overview && finding.metric !== 'rework' && alarm.status !== 'resolved') {
				// e.g. "▲ #4 Kritisch · A-FS-7 Drehmoment": where to look, a click opens it
				const where = `${finding.screw_point_ids.join(', ')} ${metricText(finding.metric)}`;
				areas.push(alarmArea(alarm, finding, i, selected, where));
				return;
			}
			const forPoint =
				input.screwPoint === null
					? finding.metric === 'rework'
					: finding.screw_point_ids.includes(input.screwPoint);
			if (ofPanel(finding) && forPoint) areas.push(alarmArea(alarm, finding, i, selected));
		});
	}
	if (!areas.length) return;
	ctx.series.push(
		helperSeries(`alarms-${index}`, index, y, { markArea: { silent: false, data: areas } })
	);
}

/**
 * Findings that are not (yet) part of an alarm, e.g. "info" (a level between the info and the
 * warning line) or a warning seen on one day only: drawn like alarms but lighter, in the colour
 * of their severity, labelled "Befund". Not clickable (there is no alarm to open).
 * A finding chosen in the findings list is the only one drawn, with a solid border, even if it
 * belongs to an alarm. Program changes are marked in the torque and angle panels, contradictory
 * OKs in the quality panel.
 */
function addFindingAreas(ctx: PanelContext, y: number, ofPanel: (finding: Finding) => boolean) {
	const { input, index } = ctx;
	if (!input.visible.findings) return;
	const inAlarm = (f: Schemas['FindingOut']) =>
		input.alarms.some((alarm) =>
			findingsOf(alarm).some(
				(a) => a.kind === f.kind && a.metric === f.metric && a.screw_point_ids.includes(f.group)
			)
		);
	const panelsOfFinding = (f: Schemas['FindingOut']): Finding['metric'][] =>
		f.metric === 'program'
			? ['torque', 'angle']
			: f.metric === 'measurement'
				? ['rework']
				: [f.metric];
	// Program changes and implausible OKs span weeks or single days: marked only when chosen.
	const onlyWhenSelected = (f: Schemas['FindingOut']) =>
		f.metric === 'program' || f.metric === 'measurement' || f.kind === 'ok_outside_limits';
	const selected = input.selectedFinding;
	const areas = input.findings
		.filter(
			(f) =>
				f.onset && (selected ? findingKey(f) === selected : !inAlarm(f) && !onlyWhenSelected(f))
		)
		.filter((f) =>
			input.screwPoint === null ? f.metric === 'rework' : f.group === input.screwPoint
		)
		.filter((f) => panelsOfFinding(f).some((metric) => ofPanel({ metric } as Finding)))
		.map((f) => {
			const color =
				f.severity === 'info'
					? COLORS.info
					: f.severity === 'critical'
						? COLORS.critical
						: COLORS.warning;
			const text = f.severity === 'info' ? m.zone_info() : severityTexts[f.severity]();
			return [
				{
					xAxis: dayStart(f.onset!.started),
					itemStyle: {
						color: hexAlpha(color, selected ? 0.12 : 0.08),
						borderColor: color,
						borderType: selected ? 'solid' : 'dashed',
						borderWidth: selected ? 2 : 1
					},
					label: {
						show: true,
						// Top right when selected: the label of an alarm on the same days sits top left.
						position: selected ? 'insideTopRight' : 'insideTopLeft',
						formatter: selected
							? m.chart_finding_selected({ severity: text })
							: m.chart_finding_label({ severity: text }),
						color: color === COLORS.warning ? COLORS.ink : '#FFFFFF',
						backgroundColor: color,
						padding: [2, 4],
						fontSize: 11
					}
				},
				{ xAxis: dayStart(f.onset!.detected) + DAY_MS }
			];
		});
	if (!areas.length) return;
	ctx.series.push(
		helperSeries(`findings-${index}`, index, y, { markArea: { silent: true, data: areas } })
	);
}

function alarmArea(
	alarm: Alarm,
	finding: Finding,
	i: number,
	selected: boolean,
	where?: string
): Obj[] {
	const resolved = alarm.status === 'resolved';
	const color = resolved
		? COLORS.muted
		: finding.severity === 'critical'
			? COLORS.critical
			: COLORS.warning;
	const state = resolved ? statusTexts.resolved() : severityTexts[finding.severity]();
	const symbol = severitySymbol({ severity: finding.severity, status: alarm.status });
	// A carrier finding inside an alarm says which carrier (alarm 9: WT 230 on 14.–20.10.).
	const carrier = finding.context?.fixture_carrier;
	const what = [where, carrier && m.compare_carrier({ value: carrier })]
		.filter(Boolean)
		.join(' · ');
	return [
		{
			name: `${ALARM_PREFIX}${alarm.id}:${i}`,
			xAxis: dayStart(finding.onset_started!),
			itemStyle: {
				color: hexAlpha(color, selected ? 0.3 : 0.14),
				borderColor: color,
				borderWidth: selected ? 2 : 1
			},
			label: {
				show: true,
				position: 'insideTopLeft',
				formatter: `${symbol} #${alarm.id} ${state}${what ? ` · ${what}` : ''}`,
				color: color === COLORS.warning ? COLORS.ink : '#FFFFFF',
				backgroundColor: color,
				padding: [2, 4],
				fontSize: 11,
				fontWeight: 600
			}
		},
		{ xAxis: dayStart(finding.onset_detected ?? finding.onset_started!) + DAY_MS }
	];
}

// --- Building blocks --------------------------------------------------------------------------

function timeAxis(gridIndex: number, extent: [number, number], last: boolean): Obj {
	return {
		type: 'time',
		gridIndex,
		min: extent[0],
		max: extent[1],
		name: last ? m.chart_axis_date() : '',
		nameLocation: 'middle',
		nameGap: 24,
		nameTextStyle: { color: COLORS.ink2, fontSize: 12 },
		axisLine: { lineStyle: { color: COLORS.line } },
		axisTick: { show: last, lineStyle: { color: COLORS.line } },
		splitLine: { show: true, lineStyle: { color: COLORS.grid } },
		axisLabel: {
			show: last,
			color: COLORS.ink2,
			fontSize: 11,
			hideOverlap: true,
			formatter: { year: '{yyyy}', month: '{MM}/{yyyy}', day: '{dd}.{MM}.', hour: '{dd}.{MM}.' }
		}
	};
}

const axisNumber = new Intl.NumberFormat(getLocale(), { maximumFractionDigits: 2 });

function valueAxis(
	gridIndex: number,
	name: string,
	bounds: { min?: number; max?: number },
	position: 'left' | 'right',
	splitLine: boolean
): Obj {
	return {
		type: 'value',
		gridIndex,
		position,
		name,
		nameLocation: 'middle',
		nameGap: 48,
		nameTextStyle: { color: COLORS.ink2, fontSize: 12 },
		...bounds,
		splitNumber: 4,
		axisLine: { show: true, lineStyle: { color: COLORS.line } },
		axisTick: { show: true, lineStyle: { color: COLORS.line } },
		axisLabel: {
			color: COLORS.muted,
			fontSize: 11,
			formatter: (value: number) => axisNumber.format(value)
		},
		splitLine: { show: splitLine, lineStyle: { color: COLORS.grid } }
	};
}

function lineSeries(
	id: string,
	name: string,
	xAxisIndex: number,
	yAxisIndex: number,
	data: (number | null)[][],
	style: {
		color: string;
		width?: number;
		dash?: boolean;
		symbol: 'rect' | 'triangle';
		shown: number;
		maxGap: number;
	}
): Obj {
	return {
		id,
		name,
		type: 'line',
		xAxisIndex,
		yAxisIndex,
		data: withGaps(data, style.maxGap),
		connectNulls: false,
		symbol: style.symbol,
		symbolSize: style.symbol === 'triangle' ? 7 : 5,
		// Markers only when they can be told apart; with many points the line says enough.
		showSymbol: style.shown <= 120,
		lineStyle: {
			color: style.color,
			width: style.width ?? 1.5,
			type: style.dash ? [5, 3] : 'solid'
		},
		itemStyle: { color: style.color },
		emphasis: { disabled: true }
	};
}

/** Longest distance between two points that a line still connects: in the day view Saturday →
 * Monday (no production on Sundays), in the week view one week. */
function maxGapOf(granularity: 'day' | 'week'): number {
	return (granularity === 'week' ? 7 : 2) * DAY_MS;
}

/** Breaks a line where no data exists (real data: A-FS-8 has none on 02.–03.09. and 05.–07.09.):
 * a straight line across those days would suggest values that were never measured. */
function withGaps(rows: (number | null)[][], maxGap: number): (number | null)[][] {
	const result: (number | null)[][] = [];
	rows.forEach((row, i) => {
		const previous = rows[i - 1];
		if (previous && (row[0] as number) - (previous[0] as number) > maxGap)
			result.push([((row[0] as number) + (previous[0] as number)) / 2, null]);
		result.push(row);
	});
	return result;
}

interface SegmentSpan {
	segment: Segment;
	from: number;
	to: number;
}

/** The program runs of a process series as time spans (ms); each one reaches to the start of
 * the next, the last one to the end of the axis. */
function segmentsOf(data: Process, extent: [number, number]): SegmentSpan[] {
	const segments = data.segments ?? [];
	return segments.map((segment, i) => ({
		segment,
		from: dayStart(segment.period_from),
		to:
			i === segments.length - 1
				? Math.max(extent[1], dayStart(segment.period_to) + DAY_MS)
				: dayStart(segments[i + 1].period_from)
	}));
}

/** The program run at time t (the latest one that started before t). */
function segmentAt(data: Process, extent: [number, number], t: number): Segment | undefined {
	const spans = segmentsOf(data, extent);
	return (spans.findLast((span) => span.from <= t) ?? spans[0])?.segment;
}

/** A series without data that only carries marked lines/areas (reference, limits, alarms). */
function helperSeries(id: string, xAxisIndex: number, yAxisIndex: number, extra: Obj): Obj {
	return { id, type: 'line', xAxisIndex, yAxisIndex, data: [], symbol: 'none', ...extra };
}

/** Dashed reference line with the label "Ref. <value>". */
function refLine(value: number, color: string, text: string, position: string): Obj {
	return {
		silent: true,
		symbol: 'none',
		lineStyle: { type: [3, 3], width: 1, color },
		label: {
			position,
			fontSize: 11,
			color,
			formatter: m.chart_reference_value({ value: text })
		},
		data: [{ yAxis: value }]
	};
}

function panelTitle(panel: PanelKey, input: ChartInput, gridTop: number): Obj {
	const scope = input.scope;
	let title: string;
	let detail = scope;
	if (panel === 'quality') {
		title = m.chart_panel_quality();
	} else if (panel === 'volume') {
		title = input.granularity === 'week' ? m.chart_panel_volume_week() : m.chart_panel_volume_day();
	} else {
		const data = (panel === 'torque' ? input.torque : input.angle)!;
		title = panel === 'torque' ? m.chart_panel_torque() : m.chart_panel_angle();
		const current = segmentAt(data, input.extent, input.window[1]);
		const ref = current?.reference ?? data.reference;
		const stats =
			current?.reference_kind === 'program_start'
				? m.chart_program_start_stats
				: m.chart_reference_stats;
		detail = `${scope} · ${stats({
			mean: formatNumber(ref.mean),
			s: formatNumber(ref.stddev),
			unit: data.unit,
			n: formatInt(ref.n)
		})}`;
		if (data.hidden_n) detail += ` · ${m.chart_other_programs({ n: formatInt(data.hidden_n) })}`;
	}
	return {
		type: 'text',
		left: CHART_LEFT,
		top: gridTop - 22,
		silent: true,
		style: {
			text: `{t|${title}}  {d|${detail}}`,
			rich: {
				t: { fill: COLORS.ink, fontSize: 13, fontWeight: 600 },
				d: { fill: COLORS.muted, fontSize: 12 }
			}
		}
	};
}

function tooltip(
	params: unknown,
	granularity: 'day' | 'week',
	units: Record<string, { unit: string; digits: number }>
): string {
	const list = (Array.isArray(params) ? params : [params]) as {
		seriesId: string;
		seriesName: string;
		marker: string;
		value: (number | null)[];
	}[];
	const points = list.filter(
		(p) => Array.isArray(p.value) && p.value[1] != null && !p.seriesId.endsWith('-spread-low')
	);
	if (!points.length) return '';
	const t = points[0].value[0] as number;
	const header =
		granularity === 'week'
			? m.chart_week({ week: isoWeek(t), date: formatDate(t) })
			: formatDate(t);
	const rows = points.map((p) => {
		const unit = units[p.seriesId] ?? { unit: '', digits: 2 };
		// The spread band carries s of the day as the fourth value (its second is the band width).
		const shown = p.seriesId.endsWith('-spread') ? p.value[3] : p.value[1];
		const value = `${formatNumber(shown, unit.digits)}${unit.unit ? ` ${unit.unit}` : ''}`;
		return (
			`<div style="display:flex;gap:12px;justify-content:space-between">` +
			`<span>${p.marker}${p.seriesName}</span>` +
			`<span style="font-variant-numeric:tabular-nums"><b>${value}</b> · n ${formatInt(p.value[2])}</span></div>`
		);
	});
	return `<div style="font-weight:600;margin-bottom:4px">${header}</div>${rows.join('')}`;
}

// --- Small helpers ----------------------------------------------------------------------------

function inWindow<P extends { period_start: string }>(
	points: P[],
	window: [number, number],
	pick: (p: P) => (number | null)[]
): (number | null)[] {
	const values: (number | null)[] = [];
	for (const p of points) {
		const t = dayStart(p.period_start);
		if (t < window[0] - 7 * DAY_MS || t > window[1]) continue;
		values.push(...pick(p));
	}
	return values;
}

function countInWindow(points: { period_start: string }[], window: [number, number]): number {
	return points.filter((p) => {
		const t = dayStart(p.period_start);
		return t >= window[0] && t <= window[1];
	}).length;
}

/** Axis bounds around the given values, rounded to a readable step (e.g. 99,8 … 100,8). */
function niceBounds(
	values: (number | null)[],
	clamp: { min?: number; max?: number; minSpan?: number } = {}
): { min?: number; max?: number } {
	const finite = values.filter((v): v is number => v != null && Number.isFinite(v));
	if (!finite.length) return {};
	let low = Math.min(...finite);
	let high = Math.max(...finite);
	const nonNegative = low >= 0;
	// A flat line (e.g. final NOK always 0 %) still gets a readable axis.
	if (clamp.minSpan !== undefined && high - low < clamp.minSpan) high = low + clamp.minSpan;
	const pad = (high - low) * 0.08 || Math.max(Math.abs(high) * 0.02, 0.5);
	low -= pad;
	high += pad;
	const step = niceStep((high - low) / 6);
	let min = Math.floor(low / step) * step;
	let max = Math.ceil(high / step) * step;
	// Measured values and rates are never negative: the axis does not go below 0 either.
	if (nonNegative) min = Math.max(min, 0);
	if (clamp.min !== undefined) min = Math.max(min, clamp.min);
	if (clamp.max !== undefined) max = Math.min(max, clamp.max);
	return { min: Number(min.toPrecision(12)), max: Number(max.toPrecision(12)) };
}

function niceStep(raw: number): number {
	const power = 10 ** Math.floor(Math.log10(raw));
	const fraction = raw / power;
	return (
		(fraction <= 1 ? 1 : fraction <= 2 ? 2 : fraction <= 2.5 ? 2.5 : fraction <= 5 ? 5 : 10) * power
	);
}

function hexAlpha(hex: string, alpha: number): string {
	const n = parseInt(hex.slice(1), 16);
	return `rgba(${(n >> 16) & 255}, ${(n >> 8) & 255}, ${n & 255}, ${alpha})`;
}
