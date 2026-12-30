<script>
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import { page } from '$app/stores';
	import { baseURL } from '$lib/state.svelte.js';
	import Navbar from '$lib/components/Navbar.svelte';

	let authed = $state(null);
	let entitled = $state(null);

	onMount(async () => {
		try {
			const response = await fetch(`${baseURL}/app/user`, {
				credentials: 'include'
			});
			if (response.ok) {
				const data = await response.json();

				if (data.email_verified === false) {
					goto('/verify');
					return;
				}

				authed = true;

				const status = await fetch(`${baseURL}/billing/status`, {
					credentials: 'include'
				});
				entitled = status.ok ? (await status.json()).entitled : false;
			} else {
				authed = false;
				goto('/login');
			}
		} catch {
			authed = false;
			goto('/login');
		}
	});

	// Without a subscription the only pages available are billing and the
	// subscription overview.
	$effect(() => {
		if (
			authed &&
			entitled === false &&
			!$page.url.pathname.startsWith('/billing') &&
			!$page.url.pathname.startsWith('/subscription')
		) {
			goto('/billing');
		}
	});
</script>

{#if authed === null || entitled === null}
	<div class="min-h-screen bg-base-100 flex items-center justify-center">
		<span class="loading loading-spinner loading-lg"></span>
	</div>
{:else if authed && (entitled || $page.url.pathname.startsWith('/billing') || $page.url.pathname.startsWith('/subscription'))}
	{#if !$page.url.pathname.startsWith('/read')}
		<Navbar />
	{/if}

	<slot />
{/if}
