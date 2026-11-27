/**
 * One API request that is repeated whenever the state it depends on changes (filters, data
 * version). `request` runs inside an effect: every state it reads synchronously is a dependency.
 * It returns the actual call (or null = nothing to load). The last value stays visible while
 * the next one loads, so the chart does not flicker; answers of outdated requests are dropped.
 *
 *   const kpi = new Resource(() => {
 *       const query = { granularity };              // read state here → dependency
 *       return () => unwrap(api.GET('/api/kpi/timeseries', { params: { query } }));
 *   });
 *   kpi.value / kpi.loading / kpi.failed
 */
export class Resource<T> {
	value = $state.raw<T | undefined>(undefined);
	loading = $state(false);
	failed = $state(false);

	constructor(request: () => (() => Promise<T>) | null) {
		$effect(() => {
			const call = request();
			if (!call) {
				this.value = undefined;
				this.failed = false;
				return;
			}
			let current = true;
			this.loading = true;
			call()
				.then((value) => {
					if (current) {
						this.value = value;
						this.failed = false;
					}
				})
				.catch(() => {
					if (current) this.failed = true;
				})
				.finally(() => {
					if (current) this.loading = false;
				});
			return () => {
				current = false;
			};
		});
	}
}
