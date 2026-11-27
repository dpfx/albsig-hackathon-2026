<script lang="ts">
	import './layout.css';
	import favicon from '#lib/assets/favicon.svg';
	import HealthStatus from '#lib/components/HealthStatus.svelte';
	import { m } from '#lib/paraglide/messages.js';
	import { getLocale } from '#lib/paraglide/runtime.js';
	import { resolve } from '$app/paths';
	import { page } from '$app/state';
	import type { LayoutProps } from './$types';

	// The layout wraps every page: app bar on top, navigation on the left, the page itself
	// (`children`, usually a PageShell) on the right. `data` comes from +layout.ts.
	let { data, children }: LayoutProps = $props();

	// Tell the browser (screen readers, hyphenation) which language the page is in. Changing the
	// language reloads the page, so setting it once is enough.
	document.documentElement.lang = getLocale();

	type NavItem = { href: string; label: string };

	// Main navigation: the analysis areas of DG §6 (label text in messages/de.json). The alarm
	// detail has no entry: it is reached from the alarm list (/alarms/[id]).
	const navigation: NavItem[] = [
		{ href: resolve('/'), label: m.nav_overview() },
		{ href: resolve('/screw-points'), label: m.nav_screw_points() },
		{ href: resolve('/trends'), label: m.nav_trends() },
		{ href: resolve('/groups'), label: m.nav_groups() },
		{ href: resolve('/alarms'), label: m.nav_alarms() },
		{ href: resolve('/imports'), label: m.nav_imports() }
	];

	// Technical pages, shown separately at the bottom of the sidebar.
	const systemNavigation: NavItem[] = [
		{ href: resolve('/api-docs'), label: m.nav_api_docs() },
		{ href: resolve('/examples'), label: m.nav_examples() }
	];

	function isActive(href: string): boolean {
		const path = page.url.pathname;
		return href === resolve('/') ? path === href : path === href || path.startsWith(`${href}/`);
	}
</script>

<svelte:head>
	<link rel="icon" href={favicon} />
</svelte:head>

<div class="flex h-screen flex-col">
	<header class="flex h-12 shrink-0 items-center gap-4 border-b border-line bg-surface px-4">
		<strong>{m.app_name()}</strong>
		<span class="ml-auto"><HealthStatus health={data.health} /></span>
	</header>

	<div class="flex min-h-0 flex-1">
		<!-- A snippet is a reusable piece of markup inside this file (like a small Blade partial). -->
		{#snippet navLink(item: NavItem)}
			{@const active = isActive(item.href)}
			<li>
				<a
					href={item.href}
					aria-current={active ? 'page' : undefined}
					class={[
						'block border-l-4 px-4 py-2',
						// Active page: orange marker (brand = "aktive Elemente", DG §2) plus bold text,
						// so it isn't recognisable by colour alone.
						active
							? 'border-brand bg-surface-alt font-semibold'
							: 'border-transparent text-ink-soft hover:bg-surface-alt hover:text-ink'
					]}
				>
					{item.label}
				</a>
			</li>
		{/snippet}

		<nav
			aria-label={m.nav_main_label()}
			class="flex w-56 shrink-0 flex-col overflow-y-auto border-r border-line bg-surface py-3"
		>
			<ul>
				{#each navigation as item (item.href)}
					{@render navLink(item)}
				{/each}
			</ul>

			<div class="mt-auto border-t border-line pt-3">
				<p class="px-5 pb-1 text-caption font-semibold tracking-wide text-muted uppercase">
					{m.nav_system()}
				</p>
				<ul>
					{#each systemNavigation as item (item.href)}
						{@render navLink(item)}
					{/each}
				</ul>
			</div>
		</nav>

		<main class="min-w-0 flex-1 overflow-y-auto">
			{@render children()}
		</main>
	</div>
</div>
