<script>
	import { baseURL } from '$lib/state.svelte.js';

	let { email = '', onsuccess } = $props();

	let pin = $state('');
	let errorMessage = $state('');
	let successMessage = $state('');
	let isLoading = $state(false);

	async function handleVerifyPin(e) {
		e.preventDefault();
		errorMessage = '';
		isLoading = true;

		try {
			const response = await fetch(`${baseURL}/app/verify-email/`, {
				method: 'POST',
				headers: {
					'Content-Type': 'application/json'
				},
				credentials: 'include',
				body: JSON.stringify({ pin })
			});

			const data = await response.json();

			if (response.ok) {
				onsuccess?.();
			} else {
				errorMessage = data.error;
			}
		} catch (error) {
			console.error('Verification error:', error);
			errorMessage = 'An error occurred. Please try again.';
		} finally {
			isLoading = false;
		}
	}

	async function handleResendPin() {
		return sendPin(true);
	}

	async function sendPin(isResend = false) {
		errorMessage = '';
		isLoading = true;

		try {
			const response = await fetch(`${baseURL}/app/resend-email-pin/`, {
				method: 'POST',
				credentials: 'include'
			});

			const data = await response.json();

			if (response.ok) {
				successMessage = isResend
					? `We sent a new code to ${email}.`
					: `We sent a code to ${email}.`;
			} else {
				errorMessage = data.error;
			}
		} catch (error) {
			console.error('Resend error:', error);
			errorMessage = 'An error occurred. Please try again.';
		} finally {
			isLoading = false;
		}
	}

	// Arriving at the view does not guarantee a code was sent (e.g. an old
	// session landing here via the redirect, not a fresh login/signup), so
	// request one on load.
	$effect(() => {
		if (email) {
			sendPin(false);
		}
	});

</script>

{#if errorMessage}
	<div class="alert alert-error mb-4">
		<svg
			xmlns="http://www.w3.org/2000/svg"
			class="stroke-current shrink-0 h-6 w-6"
			fill="none"
			viewBox="0 0 24 24"
		>
			<path
				stroke-linecap="round"
				stroke-linejoin="round"
				stroke-width="2"
				d="M10 14l2-2m0 0l2-2m-2 2l-2-2m2 2l2 2m7-2a9 9 0 11-18 0 9 9 0 0118 0z"
			/>
		</svg>
		<span>{errorMessage}</span>
	</div>
{/if}

{#if successMessage}
	<div class="alert alert-success mb-4">
		<svg
			xmlns="http://www.w3.org/2000/svg"
			class="stroke-current shrink-0 h-6 w-6"
			fill="none"
			viewBox="0 0 24 24"
		>
			<path
				stroke-linecap="round"
				stroke-linejoin="round"
				stroke-width="2"
				d="M9 12l2 2 4-4m6 2a9 9 0 11-18 0 9 9 0 0118 0z"
			/>
		</svg>
		<span>{successMessage}</span>
	</div>
{/if}

<form on:submit={handleVerifyPin} class="space-y-4">
	<div class="form-control">
		<label class="label" for="pin">
			<span class="label-text">Verification code</span>
		</label>
		<input
			id="pin"
			type="text"
			inputmode="numeric"
			autocomplete="one-time-code"
			placeholder="000000"
			maxlength="6"
			class="input input-bordered w-full box-border text-center text-2xl tracking-[0.5em]"
			bind:value={pin}
			disabled={isLoading}
			required
		/>
	</div>

	<div class="form-control mt-6">
		<button
			type="submit"
			class="btn btn-primary w-full"
			disabled={isLoading || pin.length !== 6}
		>
			{#if isLoading}
				<span class="loading loading-spinner"></span>
				Verifying...
			{:else}
				Verify
			{/if}
		</button>
	</div>

	<div class="text-center">
		<button
			type="button"
			class="btn btn-ghost btn-sm text-base-content/60"
			on:click={handleResendPin}
			disabled={isLoading}
		>
			Didn't get the code? Resend
		</button>
	</div>
</form>
