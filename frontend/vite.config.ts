import { paraglideVitePlugin } from '@inlang/paraglide-js';
import tailwindcss from '@tailwindcss/vite';
import adapter from '@sveltejs/adapter-static';
import { sveltekit } from '@sveltejs/kit/vite';
import { defineConfig } from 'vite';

// Where /api requests go. Docker sets http://backend:8000; natively the backend runs on localhost.
const apiTarget = process.env.API_PROXY_TARGET ?? 'http://localhost:8000';

export default defineConfig({
	plugins: [
		// UI texts: messages/<locale>.json are compiled to typed functions in src/lib/paraglide
		// (generated, git-ignored): `import { m } from '#lib/paraglide/messages.js'`, then `m.key()`.
		// No URL locales (/de/…): the language comes from a saved choice, the browser, or German.
		paraglideVitePlugin({
			project: './project.inlang',
			outdir: './src/lib/paraglide',
			strategy: ['localStorage', 'preferredLanguage', 'baseLocale'],
			emitTsDeclarations: true
		}),
		tailwindcss(),
		sveltekit({
			compilerOptions: {
				// Force runes mode for the project, except for libraries. Can be removed in svelte 6.
				runes: ({ filename }) =>
					filename.split(/[/\\]/).includes('node_modules') ? undefined : true
			},
			// Single-page app: `npm run build` writes static files plus a fallback page
			// that nginx serves for every route (see nginx.conf).
			adapter: adapter({ fallback: '200.html' })
		})
	],
	server: {
		host: true,
		port: 5173,
		strictPort: true,
		// The browser only talks to this dev server; /api/… is forwarded to FastAPI (no CORS needed).
		// The trailing slash matters: without it, pages like /api-docs would be forwarded too.
		proxy: { '/api/': apiTarget },
		// Set WATCH_POLLING=true in .env if file changes are not picked up (e.g. repo on a Windows drive).
		watch: process.env.WATCH_POLLING === 'true' ? { usePolling: true, interval: 300 } : undefined
	}
});
