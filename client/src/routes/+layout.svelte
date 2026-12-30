<script module>
	import { csrfToken } from '$lib/state.svelte.js';

	// Attach the Django CSRF token to every state-changing API call so the
	// server's CSRF middleware accepts them.
	const originalFetch = window.fetch;
	window.fetch = function (input, init = {}) {
		const method = (init.method || (input instanceof Request ? input.method : 'GET')).toUpperCase();
		if (['POST', 'PUT', 'PATCH', 'DELETE'].includes(method)) {
			const headers = new Headers(init.headers || (input instanceof Request ? input.headers : {}));
			if (!headers.has('X-CSRFToken')) {
				headers.set('X-CSRFToken', csrfToken());
			}
			init = { ...init, headers };
		}
		return originalFetch.call(this, input, init);
	};
</script>

<script>
</script>

<slot />

<style global>
	@import '../app.css';
</style>
