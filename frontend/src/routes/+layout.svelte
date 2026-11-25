<script lang="ts">
	import './layout.css';
	import favicon from '#lib/assets/favicon.svg';
	import HealthStatus from '#lib/components/HealthStatus.svelte';
	import { resolve } from '$app/paths';
	import { page } from '$app/state';
	import type { LayoutProps } from './$types';

	// The layout wraps every page. `data` comes from +layout.ts, the page itself is `children`.
	let { data, children }: LayoutProps = $props();

	const links = [
		{ href: resolve('/'), label: 'Start' },
		{ href: resolve('/examples'), label: 'Beispiel' }
	];
</script>

<svelte:head>
	<link rel="icon" href={favicon} />
</svelte:head>

<header class="flex items-center gap-6 border-b border-gray-300 bg-white px-6 py-3">
	<strong>Hackathon</strong>
	<nav class="flex gap-4">
		{#each links as link (link.href)}
			<a
				href={link.href}
				aria-current={page.url.pathname === link.href ? 'page' : undefined}
				class="text-gray-600 hover:text-gray-900 aria-[current=page]:font-semibold aria-[current=page]:text-gray-900"
			>
				{link.label}
			</a>
		{/each}
	</nav>
	<span class="ml-auto"><HealthStatus health={data.health} /></span>
</header>

<main class="mx-auto max-w-4xl p-6">
	{@render children()}
</main>
