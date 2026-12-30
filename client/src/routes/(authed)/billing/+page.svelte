<script>
	import { onMount } from 'svelte';
	import { page } from '$app/stores';
	import { AlertCircle, Check } from 'lucide-svelte';
	import { baseURL } from '$lib/state.svelte.js';
	import PageHeader from '$lib/components/PageHeader.svelte';

	const plans = [
		{
			name: 'Basic Monthly',
			code: 'PLN_2z6q5a6h3x567wk',
			price: 'R120',
			period: 'per month',
			features: [
				'Full library access',
				'Unlimited translations',
				'Unlimited games',
				'Sentence analysis',
				'Progress tracking',
				'Priority support'
			],
			highlighted: false
		},
		{
			name: 'Basic Annually',
			code: 'PLN_uuowdtv63zpwzvw',
			price: 'R1,200',
			period: 'per year',
			note: 'Two months free',
			features: [
				'Full library access',
				'Unlimited translations',
				'Unlimited games',
				'Sentence analysis',
				'Progress tracking',
				'Priority support'
			],
			highlighted: true
		}
	];

	let checkingOut = $state(null);
	let verifying = $state(false);
	let error = $state(null);

	// Server errors can be plain-text tracebacks rather than JSON.
	async function parseJSON(response) {
		const text = await response.text();
		try {
			return JSON.parse(text);
		} catch {
			return {};
		}
	}

	async function subscribe(plan) {
		error = null;
		checkingOut = plan.code;
		try {
			const response = await fetch(`${baseURL}/billing/checkout/`, {
				method: 'POST',
				credentials: 'include',
				headers: { 'Content-Type': 'application/json' },
				body: JSON.stringify({ plan_code: plan.code })
			});
			const data = await parseJSON(response);
			if (!response.ok) {
				throw new Error(data.error || 'Could not start checkout');
			}

			// Paystack hosts the payment page and redirects back to
			// /billing?reference=... when the payment completes.
			window.location.href = data.authorization_url;
		} catch (err) {
			error = err.message;
			checkingOut = null;
		}
	}

	onMount(async () => {
		const reference = $page.url.searchParams.get('reference');
		if (!reference) return;

		verifying = true;
		try {
			const response = await fetch(
				`${baseURL}/billing/verify/?reference=${encodeURIComponent(reference)}`,
				{ credentials: 'include' }
			);
			const data = await parseJSON(response);
			if (!response.ok) {
				throw new Error(data.error || 'Could not verify the payment');
			}

			if (data.entitled) {
				// Full reload so the authed layout re-checks entitlement.
				window.location.href = '/dashboard';
				return;
			}

			if (data.paid) {
				error =
					'Payment received — your subscription will activate shortly. Try again in a moment.';
			}
		} catch (err) {
			error = err.message;
		} finally {
			verifying = false;
		}
	});
</script>

<svelte:head>
	<title>Billing — readablock</title>
</svelte:head>

<div class="min-h-screen bg-base-100">
	<PageHeader title="Billing" subtitle="Choose the plan that fits your reading journey." />

	<div class="max-w-6xl mx-auto px-8 py-10">
		{#if error}
			<div role="alert" class="alert alert-error mb-8">
				<AlertCircle class="h-6 w-6 shrink-0" />
				<span>{error}</span>
			</div>
		{/if}

		{#if verifying}
			<div class="flex justify-center items-center h-64">
				<span class="loading loading-spinner loading-lg text-primary"></span>
			</div>
		{:else}
			<div class="flex flex-wrap justify-center gap-8">
				{#each plans as plan, i}
					<div
						class="card relative w-full max-w-md bg-base-200 border-4 transition-all duration-300 hover:-translate-y-3 {plan.highlighted
							? 'border-primary'
							: 'border-base-300'}"
						style="animation-delay: {i * 0.15}s"
					>
						<div class="card-body p-12">
							{#if plan.highlighted}
								<div class="absolute -top-3 left-1/2 -translate-x-1/2">
									<span class="badge badge-primary badge-lg font-bold uppercase tracking-wider">
										{plan.note}
									</span>
								</div>
							{/if}
							<h3 class="font-display text-3xl font-bold mb-6">{plan.name}</h3>
							<div class="flex items-baseline gap-2 mb-8 pb-8 border-b-2 border-base-300">
								<span class="font-display text-6xl font-bold leading-none">{plan.price}</span>
								<span class="text-base-content/50 text-lg">{plan.period}</span>
							</div>
							<ul class="mb-10 flex flex-col gap-4">
								{#each plan.features as feature}
									<li class="flex items-center gap-3 text-lg text-base-content/60">
										<Check class="w-5 h-5 text-primary shrink-0" />
										{feature}
									</li>
								{/each}
							</ul>
							<button
								onclick={() => subscribe(plan)}
								disabled={checkingOut !== null}
								class="btn {plan.highlighted ? 'btn-primary' : 'btn-outline'} btn-lg w-full"
							>
								{#if checkingOut === plan.code}
									<span class="loading loading-spinner loading-sm"></span>
								{/if}
								Subscribe
							</button>
						</div>
					</div>
				{/each}
			</div>
		{/if}

		<p class="text-center text-base-content/60 mt-10">
			Cancel anytime — see our <a href="/refunds" class="link link-primary">refund policy</a>.
		</p>
	</div>
</div>
