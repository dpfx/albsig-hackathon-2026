import { m } from '#lib/paraglide/messages.js';

// What the main chart can show, how each value looks, and which panel's legend toggles it.
// The chart (chartOption.ts) and the legend (Legend.svelte) both read from here, so a colour or
// line style is defined in exactly one place.

/** Chart colours: brand and neutral colours of the guideline; status colours only for alarms. */
export const COLORS = {
	brand: '#F6A900',
	ink: '#21282E',
	ink2: '#42505C',
	muted: '#6A7884',
	line: '#D6DCE2',
	grid: '#EEF1F4',
	surface2: '#F3F6FA',
	critical: '#DF0029',
	warning: '#FFCE0A',
	info: '#0063B0'
} as const;

/** The stacked panels of the chart, top to bottom. */
export type PanelKey = 'quality' | 'torque' | 'angle' | 'volume';

export type SeriesKey =
	| 'fttq'
	| 'rework'
	| 'nok'
	| 'quality_ref'
	| 'torque_mean'
	| 'torque_median'
	| 'torque_band'
	| 'torque_spread'
	| 'torque_limits'
	| 'torque_zones'
	| 'angle_mean'
	| 'angle_median'
	| 'angle_band'
	| 'angle_spread'
	| 'angle_limits'
	| 'angle_zones'
	| 'n'
	| 'alarms'
	| 'findings'
	| 'reference_period';

export type Visibility = Record<SeriesKey, boolean>;

/** How the legend draws the sample of a value. */
export type Swatch =
	| { kind: 'line'; color: string; dash?: boolean; marker: 'rect' | 'triangle' }
	| { kind: 'reference'; color: string }
	| { kind: 'band'; color: string }
	| { kind: 'limits'; color: string }
	| { kind: 'zones' }
	| { kind: 'bar'; color: string }
	| { kind: 'area'; color: string; border: string };

export interface LegendItem {
	key: SeriesKey;
	label: () => string;
	swatch: Swatch;
}

const mean: Swatch = { kind: 'line', color: COLORS.brand, marker: 'rect' };
const median: Swatch = { kind: 'line', color: COLORS.ink, dash: true, marker: 'rect' };
const band: Swatch = { kind: 'band', color: COLORS.muted };
const spread: Swatch = { kind: 'band', color: COLORS.brand };
const limits: Swatch = { kind: 'limits', color: COLORS.ink };
const zones: Swatch = { kind: 'zones' };

/** Legend per panel, shown on the panel's title line. Alarms and the reference period apply
 * to all panels and sit in the first legend. */
export const PANEL_LEGEND: Record<PanelKey, LegendItem[]> = {
	quality: [
		{
			key: 'fttq',
			label: m.legend_fttq,
			swatch: { kind: 'line', color: COLORS.ink, marker: 'rect' }
		},
		{ key: 'rework', label: m.legend_rework, swatch: mean },
		{
			key: 'quality_ref',
			label: m.legend_quality_ref,
			swatch: { kind: 'reference', color: COLORS.muted }
		},
		{
			key: 'alarms',
			label: m.legend_alarms,
			swatch: { kind: 'area', color: 'rgba(223, 0, 41, 0.15)', border: COLORS.critical }
		},
		{
			key: 'findings',
			label: m.legend_findings,
			swatch: { kind: 'area', color: 'rgba(0, 99, 176, 0.12)', border: COLORS.info }
		},
		{
			key: 'reference_period',
			label: m.legend_reference_period,
			swatch: { kind: 'area', color: 'rgba(106, 120, 132, 0.15)', border: COLORS.line }
		}
	],
	torque: [
		{ key: 'torque_mean', label: m.legend_mean, swatch: mean },
		{ key: 'torque_median', label: m.legend_median, swatch: median },
		{ key: 'torque_band', label: m.legend_band, swatch: band },
		{ key: 'torque_spread', label: m.legend_spread, swatch: spread },
		{ key: 'torque_limits', label: m.legend_limits, swatch: limits },
		{ key: 'torque_zones', label: m.legend_zones, swatch: zones }
	],
	angle: [
		{ key: 'angle_mean', label: m.legend_mean, swatch: mean },
		{ key: 'angle_median', label: m.legend_median, swatch: median },
		{ key: 'angle_band', label: m.legend_band, swatch: band },
		{ key: 'angle_spread', label: m.legend_spread, swatch: spread },
		{ key: 'angle_limits', label: m.legend_limits, swatch: limits },
		{ key: 'angle_zones', label: m.legend_zones, swatch: zones }
	],
	volume: [
		{ key: 'n', label: m.legend_n, swatch: { kind: 'bar', color: COLORS.ink2 } },
		{
			key: 'nok',
			label: m.legend_nok,
			swatch: { kind: 'line', color: COLORS.ink, dash: true, marker: 'triangle' }
		}
	]
};

/** Start: everything on except the median (it mostly lies on the mean). */
export function defaultVisibility(): Visibility {
	const visible = {} as Visibility;
	for (const items of Object.values(PANEL_LEGEND))
		for (const item of items) visible[item.key] = true;
	visible.torque_median = false;
	visible.angle_median = false;
	visible.torque_spread = false; // switched on for a spread finding
	visible.angle_spread = false;
	return visible;
}
