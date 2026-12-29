<script>
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import { baseURL } from '$lib/state.svelte.js';
	import VerifyEmailForm from '$lib/components/VerifyEmailForm.svelte';

	let email = $state(null);

	onMount(async () => {
		try {
			const response = await fetch(`${baseURL}/app/user`, {
				credentials: 'include'
			});

			if (!response.ok) {
				goto('/login');
				return;
			}

			const data = await response.json();

			if (data.email_verified) {
				goto('/dashboard');
				return;
			}

			email = data.email;
		} catch {
			goto('/login');
		}
	});
</script>

<svelte:head>
	<title>Verify Email — readablock</title>
</svelte:head>

<div class="fixed inset-0 bg-base-100 flex items-center justify-center p-4">
	<div class="card w-full max-w-md bg-base-200 border border-base-300">
		<div class="card-body p-6 sm:p-8">
			<div class="text-center mb-6">
				<h2 class="text-3xl font-bold text-primary mb-2">Verify Your Email</h2>
				<p class="text-base-content/60">
					{email ? `Enter the 6-digit code we sent to ${email}` : 'Enter the 6-digit code we sent you'}
				</p>
			</div>

			{#if email}
				<VerifyEmailForm {email} onsuccess={() => (window.location.href = '/dashboard')} />
			{:else}
				<div class="flex items-center justify-center py-8">
					<span class="loading loading-spinner loading-lg"></span>
				</div>
			{/if}
		</div>
	</div>
</div>
