import createClient from 'openapi-fetch';
import type { components, paths } from './api-schema';

/**
 * Typed client for the Python backend.
 *
 * URLs, parameters and response types come from the backend's OpenAPI spec.
 * After changing an endpoint in the backend, regenerate the types: `make types`.
 *
 * In load functions pass SvelteKit's fetch:  api.GET('/api/imports', { fetch })
 */
export const api = createClient<paths>();

/** Response/request shapes, e.g. `Schemas['ImportBatchOut']`. */
export type Schemas = components['schemas'];

/** Await an api call and return its data; throw the API error (or a network error) otherwise. */
export async function unwrap<T>(request: Promise<{ data?: T; error?: unknown }>): Promise<T> {
	const { data, error } = await request;
	if (data === undefined) throw error ?? new Error('empty response');
	return data;
}
