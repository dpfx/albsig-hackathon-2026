<script lang="ts">
	import { api, type Schemas } from '#lib/api.ts';
	import PageShell from '#lib/components/PageShell.svelte';
	import { errorMessage } from '#lib/errors.ts';
	import { formatInt } from '#lib/format.ts';
	import { m } from '#lib/paraglide/messages.js';
	import ChannelsSection from './ChannelsSection.svelte';
	import ZonesSection from './ZonesSection.svelte';

	/*
	 * Settings page: e-mail notification channels (ChannelsSection), zones per screw point
	 * (ZonesSection) and the button that re-evaluates all alarms.
	 * Endpoints: POST /api/alarms/evaluate here; the sections call /api/notification-channels
	 * and /api/zone-settings. All logic stays in the backend; this page only shows and sends.
	 */

	let evaluating = $state(false);
	let result = $state<Schemas['EvaluationOut']>();
	let evaluateError = $state('');

	async function evaluate() {
		evaluating = true;
		evaluateError = '';
		try {
			const { data, error } = await api.POST('/api/alarms/evaluate');
			if (data) result = data;
			else evaluateError = errorMessage(error);
		} catch {
			evaluateError = m.error_backend_unreachable();
		} finally {
			evaluating = false;
		}
	}
</script>

<PageShell title={m.settings_title()} context={m.settings_context()}>
	<div class="flex flex-col gap-6">
		<div class="flex flex-wrap items-center gap-3">
			<button type="button" class="btn-primary" disabled={evaluating} onclick={evaluate}>
				{evaluating ? m.settings_evaluating() : m.settings_evaluate()}
			</button>
			<span class="text-caption text-muted">{m.settings_evaluate_hint()}</span>
			{#if result}
				<span class="text-table tabular-nums" role="status">
					{m.settings_evaluate_result({
						created: formatInt(result.created),
						updated: formatInt(result.updated),
						resolved: formatInt(result.resolved),
						escalated: formatInt(result.escalated),
						active: formatInt(result.active),
						sent: formatInt(result.notifications_sent),
						errors: formatInt(result.notification_errors)
					})}
				</span>
			{/if}
			{#if evaluateError}
				<span class="text-table text-critical" role="alert">{evaluateError}</span>
			{/if}
		</div>

		<ChannelsSection />
		<ZonesSection />
	</div>
</PageShell>
