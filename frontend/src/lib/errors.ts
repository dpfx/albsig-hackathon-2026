import type { Schemas } from '#lib/api.ts';
import { m } from '#lib/paraglide/messages.js';

// The backend sends error codes, not text; all user-facing error text lives here.

type ErrorCode = Schemas['ErrorCode'];
type ErrorParams = NonNullable<Schemas['ApiErrorDetail']['params']>;

/** One text per backend ErrorCode. A new code without an entry here fails `make check`. */
const errorTexts: Record<ErrorCode, (params: ErrorParams) => string> = {
	alarm_already_resolved: () => m.error_alarm_already_resolved(),
	alarm_not_found: () => m.error_alarm_not_found(),
	channel_not_found: () => m.error_channel_not_found(),
	example_not_found: () => m.error_example_not_found(),
	import_file_not_found: (params) =>
		m.error_import_file_not_found({ file_name: String(params.file_name) }),
	import_run_not_found: () => m.error_import_run_not_found(),
	notification_failed: () => m.error_notification_failed(),
	screw_point_not_found: () => m.error_screw_point_not_found()
};

/**
 * Pydantic validation errors (HTTP 422). Pydantic guarantees that `type` stays stable (its English
 * `msg` may change), so we translate by `type`. Unknown types get a generic German text.
 */
function validationText(error: Schemas['ValidationError']): string {
	const ctx = (error.ctx ?? {}) as Record<string, string | number>;
	switch (error.type) {
		case 'missing':
			return m.validation_missing();
		case 'string_too_short':
			return m.validation_string_too_short({ min: ctx.min_length });
		case 'string_too_long':
			return m.validation_string_too_long({ max: ctx.max_length });
		case 'float_parsing':
		case 'float_type':
		case 'int_parsing':
		case 'int_type':
			return m.validation_number();
		case 'greater_than_equal':
			return m.validation_greater_than_equal({ min: ctx.ge });
		case 'less_than_equal':
			return m.validation_less_than_equal({ max: ctx.le });
		default:
			return m.validation_invalid();
	}
}

/**
 * Text for an error body returned by the API (`error` from api.GET/POST/…).
 * `fieldLabels` maps field names to the labels shown in the form, e.g. `{ name: m.examples_name() }`.
 */
export function errorMessage(
	body: Schemas['ApiError'] | Schemas['HTTPValidationError'] | undefined,
	fieldLabels: Record<string, string> = {}
): string {
	const detail = body?.detail;
	if (Array.isArray(detail)) {
		return detail
			.map((error) => {
				const field = String(error.loc.at(-1));
				return m.validation_field({
					field: fieldLabels[field] ?? field,
					message: validationText(error)
				});
			})
			.join(', ');
	}
	// `?.`: a code the frontend types don't know yet (run `make types`) gets the generic text.
	return (detail && errorTexts[detail.code]?.(detail.params ?? {})) || m.error_unknown();
}
