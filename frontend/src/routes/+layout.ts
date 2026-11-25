import { api } from '#lib/api.ts';
import type { LayoutLoad } from './$types';

// Single-page app: pages render in the browser; all data and logic come from the Python API.
export const ssr = false;

export const load: LayoutLoad = async ({ fetch }) => {
	try {
		const { data } = await api.GET('/api/health', { fetch });
		return { health: data ?? null };
	} catch {
		return { health: null }; // backend not reachable; the app bar shows it
	}
};
