import { error } from '@sveltejs/kit';
import { api } from '#lib/api.ts';
import { m } from '#lib/paraglide/messages.js';
import type { PageLoad } from './$types';

// EXAMPLE: load data before the page renders; the page receives the returned object as `data`.
export const load: PageLoad = async ({ fetch }) => {
	const [list, summary] = await Promise.all([
		api.GET('/api/examples', { fetch }),
		api.GET('/api/examples/summary', { fetch })
	]);
	if (!list.data || !summary.data) error(502, m.examples_load_failed());
	return { examples: list.data, summary: summary.data };
};
