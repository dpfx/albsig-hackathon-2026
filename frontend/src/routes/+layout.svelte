<script lang="ts">
	import './layout.css';
	import favicon from '#lib/assets/favicon.svg';
	import HealthStatus from '#lib/components/HealthStatus.svelte';
	import { m } from '#lib/paraglide/messages.js';
	import { getLocale } from '#lib/paraglide/runtime.js';
	import { resolve } from '$app/paths';
	import { page } from '$app/state';
	import type { LayoutProps } from './$types';

	// The layout wraps every page: a dark app bar with the navigation on top, the page below.
	let { data, children }: LayoutProps = $props();

	document.documentElement.lang = getLocale();

	const navigation = [
		{ href: resolve('/'), label: m.nav_monitoring() },
		{ href: resolve('/daten'), label: m.nav_data() },
		{ href: resolve('/einstellungen'), label: m.nav_settings() },
		{ href: resolve('/api-docs'), label: m.nav_api_docs() }
	];

	function isActive(href: string): boolean {
		const path = page.url.pathname;
		return href === resolve('/') ? path === href : path.startsWith(href);
	}
</script>

<svelte:head>
	<link rel="icon" href={favicon} />
</svelte:head>

<div class="flex h-screen flex-col">
	<header
		class="flex h-11 shrink-0 items-stretch gap-6 border-b-2 border-brand bg-ink px-4 text-white"
	>
		<strong class="flex items-center gap-2 text-body">
			<span class="size-3 bg-brand" aria-hidden="true"></span>
			{m.app_name()}
		</strong>

		<nav aria-label={m.nav_main_label()} class="flex items-stretch">
			{#each navigation as item (item.href)}
				{@const active = isActive(item.href)}
				<a
					href={item.href}
					aria-current={active ? 'page' : undefined}
					class={[
						'flex items-center border-b-2 px-3 text-table',
						active
							? '-mb-0.5 border-brand font-semibold text-white'
							: 'border-transparent text-line hover:text-white'
					]}
				>
					{item.label}
				</a>
			{/each}
		</nav>

		<span class="ml-auto flex items-center"><HealthStatus health={data.health} /></span>
	</header>

	<main class="min-h-0 flex-1 overflow-auto">
		{@render children()}
	</main>
</div>
