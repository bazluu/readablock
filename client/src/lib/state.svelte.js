export const baseURL = import.meta.env.PROD
	? 'https://api.readablock.com'
	: 'http://127.0.0.1:8000';

// Reads the Django csrftoken cookie; the billing API requires it as the
// X-CSRFToken header on POST requests.
export function csrfToken() {
	const match = document.cookie.match(/(?:^|;\s*)csrftoken=([^;]*)/);
	return match ? decodeURIComponent(match[1]) : '';
}

function parseMaybeJson(text) {
	try {
		return JSON.parse(text);
	} catch {
		// Server errors can be plain-text tracebacks rather than JSON.
		return {};
	}
}

// POST with CSRF token attached. If the check fails (cookie missing or
// stale, e.g. a tab open since before login), refresh the cookie via a
// cheap GET and retry once before surfacing the error.
export async function csrfFetch(url, init = {}) {
	const doFetch = () =>
		fetch(url, {
			...init,
			credentials: 'include',
			headers: { ...(init.headers || {}), 'X-CSRFToken': csrfToken() }
		});

	let response = await doFetch();
	let data = parseMaybeJson(await response.text());

	if (response.status === 403 && data.error === 'CSRF check failed') {
		await fetch(`${baseURL}/billing/status`, { credentials: 'include' });
		response = await doFetch();
		data = parseMaybeJson(await response.text());
	}

	return { response, data };
}

export const user = $state({ value: null });

export const wordGoal = $state({ value: null });

export const selectedBookId = $state({ value: null });

let _ttsSpeed = $state(1.0);

// Guard against server-side rendering (Node has no localStorage). If we're in a browser, localStorage exists; otherwise we skip.
if (typeof localStorage !== 'undefined') {
	const raw = localStorage.getItem('ttsSpeed');
	if (raw !== null) {
		const stored = Number(raw);
		if (Number.isFinite(stored)) {
			_ttsSpeed = Math.min(1.5, Math.max(0.4, stored));
		}
	}
}

export const ttsSpeed = {
	get value() {
		return _ttsSpeed;
	},
	set value(v) {
		_ttsSpeed = Math.min(1.5, Math.max(0.4, v));
		if (typeof localStorage !== 'undefined') {
			localStorage.setItem('ttsSpeed', String(_ttsSpeed));
		}
	}
};

let _lastReadBookId = $state(null);

if (typeof sessionStorage !== 'undefined') {
	const stored = sessionStorage.getItem('lastReadBookId');
	if (stored) _lastReadBookId = Number(stored);
}

export const lastReadBookId = {
	get value() {
		return _lastReadBookId;
	},
	set value(v) {
		_lastReadBookId = v;
		if (typeof sessionStorage !== 'undefined') {
			if (v != null) {
				sessionStorage.setItem('lastReadBookId', String(v));
			} else {
				sessionStorage.removeItem('lastReadBookId');
			}
		}
	}
};

let _selectedLanguage = $state(null);

// Guard against server-side rendering (Node has no localStorage). If we're in a browser, localStorage exists; otherwise we skip.
if (typeof localStorage !== 'undefined') {
	const stored = localStorage.getItem('selectedLanguage');
	if (stored) _selectedLanguage = stored;
}

export const selectedLanguage = {
	get value() {
		return _selectedLanguage;
	},
	set value(v) {
		_selectedLanguage = v;
		if (typeof localStorage !== 'undefined') {
			if (v) {
				localStorage.setItem('selectedLanguage', v);
			} else {
				localStorage.removeItem('selectedLanguage');
			}
		}
	}
};
