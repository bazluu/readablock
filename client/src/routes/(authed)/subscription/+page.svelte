<script>
	import { onMount } from 'svelte';
	import { CreditCard } from 'lucide-svelte';
	import { baseURL } from '$lib/state.svelte.js';
	import PageHeader from '$lib/components/PageHeader.svelte';
	import CancelSubscriptionModal from '$lib/components/CancelSubscriptionModal.svelte';

	const STATUS_LABELS = {
		active: { label: 'Active', badge: 'badge-success' },
		inactive: { label: 'Not renewing', badge: 'badge-warning' },
		cancelled: { label: 'Cancelled', badge: 'badge-error' },
		past_due: { label: 'Past due', badge: 'badge-warning' },
		attention: { label: 'Needs attention', badge: 'badge-warning' }
	};

	const CURRENCY_SYMBOLS = { ZAR: 'R', USD: '$', EUR: '€', GBP: '£' };

	let isLoading = $state(true);
	let error = $state(null);
	let subscribed = $state(false);
	let subscription = $state(null);
	let showCancelModal = $state(false);

	function formatAmount(amount, currency) {
		const value = (amount / 100).toFixed(2);
		const symbol = CURRENCY_SYMBOLS[currency] ?? `${currency} `;
		return `${symbol}${value}`;
	}

	function formatDate(value) {
		if (!value) return null;
		return new Date(value).toLocaleDateString('en-GB', {
			day: 'numeric',
			month: 'long',
			year: 'numeric'
		});
	}

	function statusInfo(status) {
		return STATUS_LABELS[status] ?? { label: status, badge: 'badge-ghost' };
	}

	async function fetchSubscription() {
		isLoading = true;
		error = null;
		try {
			const response = await fetch(`${baseURL}/billing/subscription`, {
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
				throw new Error(data.error || 'Failed to load your subscription');
			}

			subscribed = data.subscribed ?? false;
			subscription = data.subscription ?? null;
		} catch (err) {
			error = err.message;
			console.error('Error fetching subscription:', err);
		} finally {
			isLoading = false;
		}
	}

	function onCancelled() {
		fetchSubscription();
	}

	onMount(fetchSubscription);
</script>

<svelte:head>
	<title>My subscription — readablock</title>
</svelte:head>

<div class="min-h-screen bg-base-100">
	<PageHeader title="My subscription" subtitle="Manage your Readablock subscription." />

	<div class="max-w-3xl mx-auto px-8 py-10">
		{#if error}
			<div role="alert" class="alert alert-error mb-8">
				<span>{error}</span>
			</div>
		{/if}

		{#if isLoading}
			<div class="flex justify-center items-center h-64">
				<span class="loading loading-spinner loading-lg text-primary"></span>
			</div>
		{:else if !subscription}
			<!-- No subscription yet -->
			<div class="card bg-base-200 border-4 border-base-300">
				<div class="card-body items-center text-center gap-4">
					<CreditCard class="h-16 w-16 text-base-content/20" />
					<h2 class="text-xl font-bold">No subscription yet</h2>
					<p class="text-base-content/60 max-w-sm">
						Subscribe to a plan to unlock the full library, translations and games.
					</p>
					<a href="/billing" class="btn btn-primary">View plans</a>
				</div>
			</div>
		{:else}
			<div class="card bg-base-200 border-4 border-base-300">
				<div class="card-body gap-6">
					<div class="flex items-start justify-between gap-4">
						<div>
							<h2 class="text-2xl font-bold">{subscription.plan}</h2>
							<p class="text-base-content/60 capitalize">{subscription.interval} billing</p>
						</div>
						<span class="badge badge-lg {statusInfo(subscription.status).badge}">
							{statusInfo(subscription.status).label}
						</span>
					</div>

					<div class="border-b-2 border-base-300"></div>

					<div class="flex items-baseline gap-2">
						<span class="text-4xl font-bold leading-none">
							{formatAmount(subscription.amount, subscription.currency)}
						</span>
					</div>

					{#if subscribed && formatDate(subscription.next_payment_at)}
						<p class="text-base-content/60">
							Next payment on <span class="font-bold text-base-content">
								{formatDate(subscription.next_payment_at)}
							</span>
						</p>
					{/if}

					<div class="card-actions">
						{#if subscribed}
							<button class="btn btn-error btn-outline" onclick={() => (showCancelModal = true)}>
								Cancel subscription
							</button>
						{:else}
							<a href="/billing" class="btn btn-primary">View plans</a>
						{/if}
					</div>
				</div>
			</div>
		{/if}
	</div>
</div>

<CancelSubscriptionModal bind:open={showCancelModal} {onCancelled} />
