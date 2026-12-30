<script>
	import { Check } from 'lucide-svelte';
	import PageHeader from '$lib/components/PageHeader.svelte';

	const plans = [
		{
			name: 'Basic Monthly',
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
</script>

<svelte:head>
	<title>Billing — readablock</title>
</svelte:head>

<div class="min-h-screen bg-base-100">
	<PageHeader title="Billing" subtitle="Choose the plan that fits your reading journey." />

	<div class="max-w-6xl mx-auto px-8 py-10">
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
							disabled
							title="Checkout coming soon"
							class="btn {plan.highlighted ? 'btn-primary' : 'btn-outline'} btn-lg w-full"
						>
							Subscribe
						</button>
					</div>
				</div>
			{/each}
		</div>

		<p class="text-center text-base-content/60 mt-10">
			Cancel anytime — see our <a href="/refunds" class="link link-primary">refund policy</a>.
		</p>
	</div>
</div>
