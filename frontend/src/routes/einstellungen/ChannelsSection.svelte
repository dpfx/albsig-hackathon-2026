<script lang="ts">
	import { api, type Schemas } from '#lib/api.ts';
	import { errorMessage } from '#lib/errors.ts';
	import { m } from '#lib/paraglide/messages.js';

	/*
	 * E-mail notification channels: list, add, test mail, delete.
	 * Endpoints: GET/POST /api/notification-channels, DELETE /api/notification-channels/{id},
	 * POST /api/notification-channels/{id}/test.
	 * The backend has no update endpoint, so there is no "edit": delete and create again.
	 * The password is write-only: the list never contains it.
	 */

	type Channel = Schemas['ChannelOut'];

	let channels = $state<Channel[]>();
	let loadFailed = $state(false);

	async function load() {
		try {
			const { data } = await api.GET('/api/notification-channels');
			channels = data;
			loadFailed = data === undefined;
		} catch {
			loadFailed = true;
		}
	}
	void load();

	// --- test mail and delete (per row) ---
	let testState = $state<Record<number, { text: string; failed: boolean }>>({});
	let confirmingId = $state<number>();
	let rowError = $state('');

	async function sendTest(channel: Channel) {
		testState[channel.id] = { text: m.settings_channel_testing(), failed: false };
		try {
			const { error } = await api.POST('/api/notification-channels/{channel_id}/test', {
				params: { path: { channel_id: channel.id } }
			});
			testState[channel.id] = error
				? { text: errorMessage(error), failed: true }
				: { text: m.settings_channel_test_ok(), failed: false };
		} catch {
			testState[channel.id] = { text: m.error_backend_unreachable(), failed: true };
		}
	}

	async function remove(channel: Channel) {
		rowError = '';
		try {
			const { error } = await api.DELETE('/api/notification-channels/{channel_id}', {
				params: { path: { channel_id: channel.id } }
			});
			if (error) rowError = errorMessage(error);
			confirmingId = undefined;
			await load();
		} catch {
			rowError = m.error_backend_unreachable();
		}
	}

	// --- form for a new channel ---
	const fieldLabels = $derived({
		name: m.settings_field_name(),
		host: m.settings_field_host(),
		port: m.settings_field_port(),
		sender: m.settings_field_sender(),
		recipients: m.settings_field_recipients(),
		body: m.settings_channels_title()
	});

	let formOpen = $state(false);
	let saving = $state(false);
	let formError = $state('');
	let name = $state('');
	let enabled = $state(true);
	let minSeverity = $state<'warning' | 'critical'>('warning');
	let host = $state('');
	let port = $state<number | null>(587);
	let security = $state<'starttls' | 'ssl' | 'none'>('starttls');
	let username = $state('');
	let password = $state('');
	let sender = $state('');
	let recipients = $state('');

	async function save(event: SubmitEvent) {
		event.preventDefault();
		saving = true;
		formError = '';
		try {
			const { error } = await api.POST('/api/notification-channels', {
				body: {
					name,
					type: 'email',
					enabled,
					min_severity: minSeverity,
					config: {
						host,
						port: port ?? 0,
						security,
						username: username || null,
						password: password || null,
						sender,
						// "a@x.de, b@x.de" becomes ["a@x.de", "b@x.de"]
						recipients: recipients
							.split(',')
							.map((r) => r.trim())
							.filter((r) => r !== '')
					}
				}
			});
			if (error) {
				formError = errorMessage(error, fieldLabels);
				return;
			}
			formOpen = false;
			name = host = username = password = sender = recipients = '';
			await load();
		} catch {
			formError = m.error_backend_unreachable();
		} finally {
			saving = false;
		}
	}
</script>

<section class="border border-line bg-surface" aria-labelledby="channels-title">
	<header class="border-b border-line bg-brand px-3 py-2 text-ink">
		<h2 id="channels-title" class="text-table font-semibold">{m.settings_channels_title()}</h2>
	</header>

	<p class="border-b border-line px-3 py-2 text-caption text-muted">
		{m.settings_channels_hint()}
		<a href="http://localhost:8025" rel="external" target="_blank" class="text-info underline">
			{m.settings_channels_mailpit()}
		</a>
		· {m.settings_channels_no_edit()}
	</p>

	{#if loadFailed}
		<p class="px-3 py-4 text-table text-critical" role="alert">{m.settings_load_error()}</p>
	{:else if !channels}
		<p class="px-3 py-4 text-table text-muted" role="status">{m.settings_loading()}</p>
	{:else if channels.length === 0}
		<p class="px-3 py-4 text-table text-muted">{m.settings_channels_empty()}</p>
	{:else}
		<div class="overflow-x-auto">
			<table class="w-full border-collapse text-table">
				<caption class="sr-only">{m.settings_channels_title()}</caption>
				<thead class="bg-surface-2 text-caption text-ink-2">
					<tr>
						<th scope="col" class="px-3 py-1.5 text-left font-semibold">{m.settings_col_name()}</th>
						<th scope="col" class="px-3 py-1.5 text-left font-semibold">
							{m.settings_col_active()}
						</th>
						<th scope="col" class="px-3 py-1.5 text-left font-semibold">
							{m.settings_col_min_severity()}
						</th>
						<th scope="col" class="px-3 py-1.5 text-left font-semibold">
							{m.settings_col_server()}
						</th>
						<th scope="col" class="px-3 py-1.5 text-left font-semibold">
							{m.settings_col_sender()}
						</th>
						<th scope="col" class="px-3 py-1.5 text-left font-semibold">
							{m.settings_col_recipients()}
						</th>
						<th scope="col" class="px-3 py-1.5 text-left font-semibold">{m.settings_actions()}</th>
					</tr>
				</thead>
				<tbody>
					{#each channels as channel (channel.id)}
						<tr class="border-b border-line align-top">
							<th scope="row" class="px-3 py-1 text-left font-semibold">{channel.name}</th>
							<td class="px-3 py-1">{channel.enabled ? m.settings_yes() : m.settings_no()}</td>
							<td class="px-3 py-1">
								{channel.min_severity === 'critical' ? m.severity_critical() : m.severity_warning()}
							</td>
							<td class="px-3 py-1 whitespace-nowrap tabular-nums">
								{channel.config.host}:{channel.config.port}
							</td>
							<td class="px-3 py-1">{channel.config.sender}</td>
							<td class="px-3 py-1">{channel.config.recipients.join(', ')}</td>
							<td class="px-3 py-1">
								<div class="flex flex-wrap items-center gap-2">
									{#if confirmingId === channel.id}
										<span class="text-caption">
											{m.settings_channel_delete_confirm({ name: channel.name })}
										</span>
										<button
											type="button"
											class="h-8 bg-critical px-3 text-table font-semibold text-white"
											onclick={() => remove(channel)}
										>
											{m.settings_channel_delete_yes()}
										</button>
										<button
											type="button"
											class="btn-secondary"
											onclick={() => (confirmingId = undefined)}
										>
											{m.settings_channel_cancel()}
										</button>
									{:else}
										<button type="button" class="btn-secondary" onclick={() => sendTest(channel)}>
											{m.settings_channel_test()}
										</button>
										<button
											type="button"
											class="h-8 bg-critical px-3 text-table font-semibold text-white"
											onclick={() => (confirmingId = channel.id)}
										>
											{m.settings_channel_delete()}
										</button>
									{/if}
								</div>
								{#if testState[channel.id]}
									<p
										class={[
											'mt-1 text-caption',
											testState[channel.id].failed ? 'text-critical' : 'text-ink-2'
										]}
										role={testState[channel.id].failed ? 'alert' : 'status'}
									>
										{testState[channel.id].text}
									</p>
								{/if}
							</td>
						</tr>
					{/each}
				</tbody>
			</table>
		</div>
		{#if rowError}
			<p class="px-3 py-2 text-table text-critical" role="alert">{rowError}</p>
		{/if}
	{/if}

	<div class="border-t border-line px-3 py-3">
		{#if !formOpen}
			<button type="button" class="btn-secondary" onclick={() => (formOpen = true)}>
				{m.settings_channel_add()}
			</button>
		{:else}
			<form class="grid max-w-3xl grid-cols-1 gap-3 sm:grid-cols-2" onsubmit={save}>
				<label class="flex flex-col gap-1 text-caption text-ink-2">
					{m.settings_field_name()}
					<input class="control" type="text" bind:value={name} required maxlength="100" />
				</label>
				<label class="flex items-center gap-2 text-table sm:pt-5">
					<input type="checkbox" bind:checked={enabled} />
					{m.settings_field_enabled()}
				</label>
				<label class="flex flex-col gap-1 text-caption text-ink-2">
					{m.settings_field_min_severity()}
					<select class="control" bind:value={minSeverity}>
						<option value="warning">{m.severity_warning()}</option>
						<option value="critical">{m.severity_critical()}</option>
					</select>
				</label>
				<label class="flex flex-col gap-1 text-caption text-ink-2">
					{m.settings_field_security()}
					<select class="control" bind:value={security}>
						<option value="starttls">{m.settings_security_starttls()}</option>
						<option value="ssl">{m.settings_security_ssl()}</option>
						<option value="none">{m.settings_security_none()}</option>
					</select>
				</label>
				<label class="flex flex-col gap-1 text-caption text-ink-2">
					{m.settings_field_host()}
					<input class="control" type="text" bind:value={host} required />
				</label>
				<label class="flex flex-col gap-1 text-caption text-ink-2">
					{m.settings_field_port()}
					<input
						class="control tabular-nums"
						type="number"
						bind:value={port}
						min="1"
						max="65535"
						required
					/>
				</label>
				<label class="flex flex-col gap-1 text-caption text-ink-2">
					{m.settings_field_username()}
					<input class="control" type="text" bind:value={username} autocomplete="off" />
				</label>
				<label class="flex flex-col gap-1 text-caption text-ink-2">
					{m.settings_field_password()}
					<input
						class="control"
						type="password"
						bind:value={password}
						autocomplete="new-password"
					/>
				</label>
				<label class="flex flex-col gap-1 text-caption text-ink-2">
					{m.settings_field_sender()}
					<input class="control" type="text" bind:value={sender} required minlength="3" />
				</label>
				<label class="flex flex-col gap-1 text-caption text-ink-2">
					{m.settings_field_recipients()}
					<input class="control" type="text" bind:value={recipients} required />
				</label>
				{#if formError}
					<p class="text-table text-critical sm:col-span-2" role="alert">{formError}</p>
				{/if}
				<div class="flex gap-2 sm:col-span-2">
					<button type="submit" class="btn-primary" disabled={saving}>
						{m.settings_channel_save()}
					</button>
					<button
						type="button"
						class="btn-secondary"
						onclick={() => {
							formOpen = false;
							formError = '';
						}}
					>
						{m.settings_channel_cancel()}
					</button>
				</div>
			</form>
		{/if}
	</div>
</section>
