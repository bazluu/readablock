<script>
	import { baseURL } from '$lib/state.svelte.js';
	import Modal from './Modal.svelte';

	let { open = $bindable(false), onCancelled } = $props();

	let cancelling = $state(false);
	let error = $state(null);

	$effect(() => {
		if (open) {
			cancelling = false;
			error = null;
		}
	});

	async function confirmCancel() {
		cancelling = true;
		error = null;
		try {
			const response = await fetch(`${baseURL}/billing/cancel`, {
				method: 'POST',
				credentials: 'include'
			});
			const text = await response.text();
			let data = {};
			try {
				data = JSON.parse(text);
			} catch {
				// Server errors can be plain-text tracebacks rather than JSON.
			}
			if (!response.ok) {
				throw new Error(data.error || 'Failed to cancel subscription');
			}
			onCancelled?.();
			open = false;
		} catch (err) {
			error = err.message;
			console.error('Error cancelling subscription:', err);
		} finally {
			cancelling = false;
		}
	}
</script>

<Modal bind:open title="Cancel subscription" closable={false}>
	<div class="flex flex-col gap-4">
		<div class="flex flex-col text-base">
			<p>Your subscription will stop renewing and your access will end.</p>
			<p class="text-base-content/60">Past payments are not refunded.</p>
		</div>

		{#if error}
			<div role="alert" class="alert alert-error">
				<span>{error}</span>
			</div>
		{/if}

		<div class="flex w-full gap-2">
			<button class="btn flex-1" onclick={() => (open = false)} disabled={cancelling}>
				Keep subscription
			</button>
			<button class="btn btn-error flex-1" onclick={confirmCancel} disabled={cancelling}>
				{#if cancelling}
					<span class="loading loading-spinner loading-sm"></span>
					Cancelling...
				{:else}
					Cancel subscription
				{/if}
			</button>
		</div>
	</div>
</Modal>
