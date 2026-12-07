<script>
	import { onMount } from 'svelte';
	import { goto } from '$app/navigation';
	import { page } from '$app/stores';
	import { baseURL, selectedLanguage, wordGoal } from '$lib/state.svelte.js';
	import { ChevronDown, LayoutDashboard, Library, Upload, Languages, MessageSquare, LogOut, Goal, User, Menu, Layers, FileUp } from 'lucide-svelte';
	import WordGoalModal from '$lib/components/WordGoalModal.svelte';

	let languages = $state([]);
	let langDropdownOpen = $state(false);
	let userDropdownOpen = $state(false);
	let showGoalModal = $state(false);
	let currentGoal = $state(0);
	let drawerOpen = $state(false);

	$effect(() => {
		$page.url.pathname;
		drawerOpen = false;
	});

	onMount(async () => {
		const response = await fetch(`${baseURL}/app/supported-languages`, {
			credentials: 'include'
		});
		if (response.ok) {
			const data = await response.json();
			languages = data.languages;
		}
	});

	function clickOutside(node, callback) {
		const handleClick = (event) => {
			if (!node.contains(event.target)) {
				callback();
			}
		};
		document.addEventListener('click', handleClick, true);
		return {
			destroy() {
				document.removeEventListener('click', handleClick, true);
			}
		};
	}

	function selectLanguage(code) {
		selectedLanguage.value = code;
		langDropdownOpen = false;
	}

	async function logout() {
		await fetch(`${baseURL}/app/logout/`, {
			method: 'POST',
			credentials: 'include'
		});
		goto('/login');
	}

	function navigate(path) {
		drawerOpen = false;
		goto(path);
	}

	async function openUserMenu() {
		userDropdownOpen = !userDropdownOpen;
		if (userDropdownOpen) {
			try {
				const response = await fetch(`${baseURL}/app/reading-log/today`, {
					credentials: 'include'
				});
				if (response.ok) {
					const data = await response.json();
					currentGoal = data.word_goal ?? 0;
				}
			} catch (err) {
				console.error('Error fetching reading log:', err);
			}
		}
	}

	function openGoalModal() {
		userDropdownOpen = false;
		showGoalModal = true;
	}

	function currentLanguageName() {
		if (!selectedLanguage.value) return 'Language';
		const lang = languages.find((l) => l.code === selectedLanguage.value);
		return lang ? lang.name : 'Language';
	}
</script>

<div class="drawer">
	<input id="nav-drawer" type="checkbox" class="drawer-toggle" bind:checked={drawerOpen} />

	<div class="drawer-content">
		<div
			class="flex items-center py-1 sm:py-2 bg-base-200 border-b border-base-300 text-neutral-100 gap-1 sm:gap-2"
		>
			<div class="flex items-center flex-1 gap-1 sm:gap-2">
				<button
					onclick={() => (drawerOpen = true)}
					class="btn md:hidden px-2 rounded-lg"
					aria-label="Open menu"
				>
					<Menu class="h-5 w-5" />
				</button>
				<button
					onclick={() => goto('/dashboard')}
					class="btn font-display text-base sm:text-lg md:text-2xl font-bold text-primary transition-colors"
				>
					Readablock
				</button>

				<div class="relative shrink-0" use:clickOutside={() => (langDropdownOpen = false)}>
					<button
						onclick={() => (langDropdownOpen = !langDropdownOpen)}
						class="btn inline-flex items-center gap-1 sm:gap-1.5 px-2 sm:px-2.5 md:px-3 py-1.5 sm:py-2 rounded-lg"
					>
						<Languages class="h-4 w-4 sm:h-5 sm:w-5" />
						<span class="sm:hidden">{selectedLanguage.value || 'Lang'}</span>
						<span class="hidden sm:inline">{currentLanguageName()}</span>
						<ChevronDown class="h-4 w-4 opacity-60" />
					</button>
					{#if langDropdownOpen}
						<div
							class="absolute top-full left-0 mt-1 bg-base-200 border border-base-300 rounded-lg shadow-lg z-50 w-52 overflow-y-auto max-h-64"
						>
							{#each languages as lang}
								<button
									class="w-full text-left px-4 py-2 btn {selectedLanguage.value === lang.code
										? 'btn-neutral'
										: ''}"
									onclick={() => selectLanguage(lang.code)}
								>
									{lang.name}
								</button>
							{/each}
						</div>
					{/if}
				</div>
			</div>

			<div class="hidden md:flex items-center justify-center">
				<div class="flex gap-0.5 sm:gap-1">
					<button
						onclick={() => goto('/dashboard')}
						class="btn inline-flex items-center gap-1 sm:gap-1.5 px-2 sm:px-2.5 md:px-4 py-1.5 sm:py-2 rounded-lg {$page
							.url.pathname === '/dashboard'
							? 'btn-neutral'
							: ''}"
					>
						<LayoutDashboard class="h-4 w-4 sm:h-5 sm:w-5" />
						<span class="hidden sm:inline">Dashboard</span>
					</button>
					<button
						onclick={() => goto('/library')}
						class="btn inline-flex items-center gap-1 sm:gap-1.5 px-2 sm:px-2.5 md:px-4 py-1.5 sm:py-2 rounded-lg {$page
							.url.pathname === '/library'
							? 'btn-neutral'
							: ''}"
					>
						<Library class="h-4 w-4 sm:h-5 sm:w-5" />
						<span class="hidden sm:inline">Library</span>
					</button>
					<button
						onclick={() => goto('/upload')}
						class="btn inline-flex items-center gap-1 sm:gap-1.5 px-2 sm:px-2.5 md:px-4 py-1.5 sm:py-2 rounded-lg {$page
							.url.pathname === '/upload'
							? 'btn-neutral'
							: ''}"
					>
						<Upload class="h-4 w-4 sm:h-5 sm:w-5" />
						<span class="hidden sm:inline">Upload</span>
					</button>
					<button
						onclick={() => goto('/feedback')}
						class="btn inline-flex items-center gap-1 sm:gap-1.5 px-2 sm:px-2.5 md:px-4 py-1.5 sm:py-2 rounded-lg {$page
							.url.pathname === '/feedback'
							? 'btn-neutral'
							: ''}"
					>
						<MessageSquare class="h-4 w-4 sm:h-5 sm:w-5" />
						<span class="hidden sm:inline">Feedback</span>
					</button>
				</div>
			</div>

			<div class="flex items-center justify-end flex-1 gap-1 min-w-0">
				<div class="relative shrink-0" use:clickOutside={() => (userDropdownOpen = false)}>
					<button
						onclick={openUserMenu}
						class="btn inline-flex items-center justify-center gap-1 px-2 py-1.5 sm:py-2 rounded-lg"
						aria-label="User menu"
						title="User menu"
					>
						<User class="h-4 w-4 sm:h-5 sm:w-5" />
					</button>
					{#if userDropdownOpen}
						<div
							class="absolute top-full right-0 mt-1 bg-base-200 border border-base-300 rounded-lg shadow-lg z-50 w-52"
						>
							<button
								class="w-full flex items-center gap-2 text-left px-4 py-2 btn justify-start"
								onclick={openGoalModal}
							>
								<Goal class="h-4 w-4" />
								Change word goal
							</button>
							<button
								class="w-full flex items-center gap-2 text-left px-4 py-2 btn justify-start"
								onclick={logout}
							>
								<LogOut class="h-4 w-4" />
								Log out
							</button>
							<div class="divider my-1 text-xs uppercase opacity-60">Admin</div>
							<button
								class="w-full flex items-center gap-2 text-left px-4 py-2 btn justify-start"
								onclick={() => goto('/batches')}
							>
								<Layers class="h-4 w-4" />
								Batches
							</button>
							<button
								class="w-full flex items-center gap-2 text-left px-4 py-2 btn justify-start"
								onclick={() => goto('/upload-batch')}
							>
								<FileUp class="h-4 w-4" />
								Upload batch
							</button>
						</div>
					{/if}
				</div>
			</div>
		</div>
	</div>

	<div class="drawer-side">
		<label for="nav-drawer" aria-label="Close menu" class="drawer-overlay"></label>
		<nav
			class="bg-base-200 text-neutral-100 min-h-full w-64 p-3 border-r border-base-300 flex flex-col gap-1"
		>
			<button
				onclick={() => navigate('/dashboard')}
				class="btn inline-flex items-center justify-start gap-2 px-4 py-2 rounded-lg {$page
					.url.pathname === '/dashboard'
					? 'btn-neutral'
					: ''}"
			>
				<LayoutDashboard class="h-5 w-5" />
				Dashboard
			</button>
			<button
				onclick={() => navigate('/library')}
				class="btn inline-flex items-center justify-start gap-2 px-4 py-2 rounded-lg {$page
					.url.pathname === '/library'
					? 'btn-neutral'
					: ''}"
			>
				<Library class="h-5 w-5" />
				Library
			</button>
			<button
				onclick={() => navigate('/upload')}
				class="btn inline-flex items-center justify-start gap-2 px-4 py-2 rounded-lg {$page
					.url.pathname === '/upload'
					? 'btn-neutral'
					: ''}"
			>
				<Upload class="h-5 w-5" />
				Upload
			</button>
			<button
				onclick={() => navigate('/feedback')}
				class="btn inline-flex items-center justify-start gap-2 px-4 py-2 rounded-lg {$page
					.url.pathname === '/feedback'
					? 'btn-neutral'
					: ''}"
			>
				<MessageSquare class="h-5 w-5" />
				Feedback
			</button>
		</nav>
	</div>
</div>

<WordGoalModal
	bind:open={showGoalModal}
	currentGoal={currentGoal || null}
	onSetGoal={(goal) => {
		currentGoal = goal;
		wordGoal.value = goal;
	}}
/>
