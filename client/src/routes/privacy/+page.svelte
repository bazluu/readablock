<script>
	import { goto } from '$app/navigation';
	import { ShieldCheck, ArrowLeft } from 'lucide-svelte';

	const sections = [
		{
			title: 'What We Collect',
			items: [
				'Account information: your email address and password.',
				'Learning data: your reading progress, saved words, translations, and daily word goals.',
				'Uploaded books: texts you upload for your own personal reading.',
				'Feedback: messages and suggestions you send us.',
				'Payment status: your subscription status, processed by our payment provider.'
			]
		},
		{
			title: 'How We Use Your Data',
			items: [
				'To provide the service: translations, progress tracking, and your library.',
				'To operate your account: authentication and email verification.',
				'To manage subscriptions and entitlements.',
				'To respond to your feedback and support requests.'
			]
		},
		{
			title: 'Sharing',
			items: [
				'We never sell your personal data. Period.',
				'We do not run ads and we do not share your data with advertisers or data brokers.',
				'We share only what is necessary with the service providers that operate the product.'
			]
		},
		{
			title: 'Cookies',
			items: [
				'We use a single session cookie to keep you logged in. No tracking, analytics, or advertising cookies.'
			]
		},
		{
			title: 'Retention & Deletion',
			items: [
				'We keep your data only as long as your account is active.',
				'You can request deletion of your account and data at any time; we will remove it from our systems.'
			]
		}
	];
</script>

<svelte:head>
	<title>Privacy Policy — readablock</title>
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
			Privacy Policy
		</h1>
		<p class="text-base-content/50 text-lg mb-12">Last updated: December 17, 2026</p>

		<div class="card bg-base-200 border-4 border-primary mb-16 animate-fadeInUp">
			<div class="card-body p-6 sm:p-10 flex-col sm:flex-row items-start gap-4 sm:gap-6">
				<ShieldCheck class="w-10 h-10 sm:w-12 sm:h-12 text-primary shrink-0" />
				<div>
					<h2 class="font-display text-2xl md:text-3xl font-bold mb-3">Our Promise</h2>
					<p class="text-lg leading-relaxed text-base-content/70">
						We will <span class="font-bold text-primary">never sell your personal data</span>. Your
						reading, your words, and your progress belong to you. We collect only what we need to
						run readablock, and we don't use it for anything else.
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
						Questions about this policy or your data? Contact us at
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
