<script>
	import { baseURL } from '$lib/state.svelte.js';

	let { email = '', onsuccess } = $props();

	const PIN_LENGTH = 6;
	let digits = $state(Array(PIN_LENGTH).fill(''));
	let cells = [];

	let pin = $derived(digits.join(''));
	let errorMessage = $state('');
	let successMessage = $state('');
	let isLoading = $state(false);

	function focusCell(index, select = true) {
		const cell = cells[Math.max(0, Math.min(index, PIN_LENGTH - 1))];
		cell?.focus();
		if (select) cell?.select();
	}

	function handleCellInput(index, e) {
		const chars = e.target.value.replace(/\D/g, '').split('');
		if (chars.length === 0) {
			digits[index] = '';
			cells[index].value = '';
			return;
		}
		for (let i = 0; i < chars.length && index + i < PIN_LENGTH; i++) {
			digits[index + i] = chars[i];
			cells[index + i].value = chars[i];
		}
		focusCell(index + chars.length);
	}

	function handleCellKeydown(index, e) {
		if (e.key === 'Backspace') {
			e.preventDefault();
			const target = digits[index] ? index : index - 1;
			if (target >= 0) {
				digits[target] = '';
				cells[target].value = '';
				focusCell(target, false);
			}
		} else if (e.key === 'ArrowLeft') {
			e.preventDefault();
			focusCell(index - 1);
		} else if (e.key === 'ArrowRight') {
			e.preventDefault();
			focusCell(index + 1);
		}
	}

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
		return sendCode(true);
	}

	async function sendCode(isResend = false) {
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

	// First visit in this tab session requests a code — covers arrivals that
	// skipped login/signup (e.g. an old session), where none was emailed.
	// Login/signup mark the flag themselves (they already sent one), and
	// sessionStorage survives reloads, so every path stays at one email.
	$effect(() => {
		if (!email || sessionStorage.getItem('verificationEmailSent')) {
			return;
		}

		sessionStorage.setItem('verificationEmailSent', '1');
		sendCode(false);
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
		<div class="flex justify-center gap-2">
			{#each digits as _, i}
				<input
					id={`pin-${i}`}
					bind:this={cells[i]}
					type="text"
					inputmode="numeric"
					autocomplete={i === 0 ? 'one-time-code' : 'off'}
					placeholder="0"
					aria-label={`Digit ${i + 1} of ${PIN_LENGTH}`}
					class="input input-bordered h-12 w-12 px-0 text-center text-2xl focus:placeholder:opacity-0"
					disabled={isLoading}
					on:input={(e) => handleCellInput(i, e)}
					on:keydown={(e) => handleCellKeydown(i, e)}
				/>
			{/each}
		</div>
	</div>

	<div class="form-control mt-6">
		<button type="submit" class="btn btn-primary w-full" disabled={isLoading || pin.length !== 6}>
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
