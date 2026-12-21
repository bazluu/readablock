<script>
	import { goto } from '$app/navigation';
	import { RotateCcw, ArrowLeft } from 'lucide-svelte';

	const sections = [
		{
			title: 'Cancelling Your Subscription',
			items: [
				'You can cancel at any time, right from the app: log in and go to Account → Billing → Cancel subscription.',
				'Prefer email? Write to support@readablock.com from your account address and we will cancel for you within 2 business days.',
				'Cancellation takes effect at the end of your current billing period. You keep full access to all features until then.',
				'Cancelling stops future charges. It does not automatically refund past payments — see the guarantee above for that.'
			]
		},
		{
			title: 'Monthly Plans',
			items: [
				'Billed monthly and renewed automatically each month until you cancel.',
				'Cancel anytime. Your plan stays active until the end of the month you already paid for, and you will not be charged again.',
				'After the 30-day guarantee window, we do not refund partial months, since your access continues to the end of the period you paid for.'
			]
		},
		{
			title: 'Annual Plans',
			items: [
				'Billed once per year and renewed automatically until you cancel.',
				'Cancel anytime. If you cancel within 30 days of any annual payment, you get a full refund.',
				'After that, your plan stays active until the end of the paid year and simply does not renew. We do not pro-rate refunds for unused months.'
			]
		},
		{
			title: 'Downgrades & Plan Changes',
			items: [
				'Switching from annual to monthly, or to a smaller plan, takes effect at your next renewal date.',
				'We do not pro-rate mid-cycle plan changes.'
			]
		},
		{
			title: 'Refund Timing & Method',
			items: [
				'Approved refunds are processed through our payment provider and returned to your original payment method within 3–10 business days.',
				'We can only refund the same card or account used for the payment.'
			]
		},
		{
			title: 'Billing Errors',
			items: [
				'If you are ever charged after cancelling, or charged twice by mistake, tell us and we will refund it in full, immediately.'
			]
		},
		{
			title: 'Chargebacks',
			items: [
				'Please contact us before filing a chargeback. We respond to all refund requests within 2 business days and we always honour this policy.'
			]
		}
	];
</script>

<svelte:head>
	<title>Refund & Cancellation Policy — readablock</title>
</svelte:head>

<div class="w-full min-h-screen bg-base-100 text-base-content font-serif overflow-x-hidden">
	<div class="max-w-3xl mx-auto px-4 sm:px-8 py-12 sm:py-20">
		<button
			onclick={() => goto('/')}
			class="btn btn-ghost btn-sm gap-2 mb-12 -ml-2 text-base-content/60"
		>
			<ArrowLeft class="w-4 h-4" />
			Back to home
		</button>

		<h1 class="font-display text-4xl sm:text-5xl md:text-6xl font-bold leading-tight mb-4">
			Refund & Cancellation Policy
		</h1>
		<p class="text-base-content/50 text-lg mb-12">Last updated: December 21, 2026</p>

		<div class="card bg-base-200 border-4 border-primary mb-16 animate-fadeInUp">
			<div class="card-body p-6 sm:p-10 flex-col sm:flex-row items-start gap-4 sm:gap-6">
				<RotateCcw class="w-10 h-10 sm:w-12 sm:h-12 text-primary shrink-0" />
				<div>
					<h2 class="font-display text-2xl md:text-3xl font-bold mb-3">
						30-Day Money-Back Guarantee
					</h2>
					<p class="text-lg leading-relaxed text-base-content/70">
						If readablock isn't right for you, contact us within
						<span class="font-bold text-primary">30 days of your payment</span> and we'll give you a
						<span class="font-bold text-primary">full refund</span>
						— no questions asked. This applies to your first payment and to any renewal payment.
						Just cancel in the app and request a refund, or email
						<a href="mailto:support@readablock.com" class="link link-primary"
							>support@readablock.com</a
						>.
					</p>
				</div>
			</div>
		</div>

		<div class="flex flex-col gap-10">
			{#each sections as section}
				<section class="card bg-base-200 border-4 border-base-300">
					<div class="card-body p-6 sm:p-10">
						<h3 class="font-display text-2xl font-bold mb-5">{section.title}</h3>
						<ul class="flex flex-col gap-3">
							{#each section.items as item}
								<li class="flex gap-3 text-base-content/70 leading-relaxed">
									<span class="text-primary font-bold shrink-0">•</span>
									<span>{item}</span>
								</li>
							{/each}
						</ul>
					</div>
				</section>
			{/each}

			<section class="card bg-base-200 border-4 border-base-300">
				<div class="card-body p-6 sm:p-10">
					<h3 class="font-display text-2xl font-bold mb-5">Contact</h3>
					<p class="text-base-content/70 leading-relaxed">
						Questions about a refund or your subscription? Contact us at
						<a href="mailto:support@readablock.com" class="link link-primary"
							>support@readablock.com</a
						> and we'll get back to you.
					</p>
				</div>
			</section>
		</div>
	</div>

	<footer class="footer p-10 bg-base-200 text-base-content border-t-4 border-base-300">
		<aside class="flex-1">
			<h3 class="font-display text-2xl font-bold">readablock</h3>
			<p class="text-base-content/50">Language immersion through literature</p>
		</aside>
		<nav>
			<a href="/" class="link link-hover">Home</a>
			<a href="/privacy" class="link link-hover">Privacy</a>
			<a href="/refunds" class="link link-hover">Refunds</a>
		</nav>
	</footer>
	<div class="footer-center p-4 bg-base-200 text-base-content/50 text-center text-base">
		<p>&copy; 2026 readablock. All rights reserved.</p>
	</div>
</div>

<style>
	@keyframes fadeInUp {
		from {
			opacity: 0;
			transform: translateY(40px);
		}
		to {
			opacity: 1;
			transform: translateY(0);
		}
	}

	.animate-fadeInUp {
		animation: fadeInUp 0.8s ease backwards;
	}
</style>
