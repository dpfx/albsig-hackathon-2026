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
