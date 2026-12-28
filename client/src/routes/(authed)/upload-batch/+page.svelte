<script>
	import { onMount, onDestroy } from 'svelte';
	import { baseURL } from '$lib/state.svelte.js';
	import PageHeader from '$lib/components/PageHeader.svelte';

	const ALLOWED_EXTENSIONS = ['.txt', '.epub', '.kepub'];
	const MAX_FILE_SIZE_MB = 50;
	const MAX_FILE_SIZE = MAX_FILE_SIZE_MB * 1024 * 1024;

	let language = '';
	let bookFiles = [];
	let manifestEntries = [];
	let isSuperuser = false;
	let languages = [];

	let errorMessage = '';
	let successMessage = '';
	let results = null;
	let isLoading = false;
	let translatingFilenames = [];
	let uploadBatches = null;
	let loadingBatches = false;
	let pollTimer = null;
	let togglingFlags = [];
	let deletingFlags = [];
	let deleteDialog;
	let deleteTarget = null;
	let deleteError = '';

	const POLL_INTERVAL_MS = 5000;

	$: fileNames = new Set(bookFiles.map((f) => f.name));
	$: matchedCount = manifestEntries.filter((entry) => fileNames.has(entry.filename)).length;
	$: unmatchedFiles = bookFiles.filter((f) => !manifestEntries.some((e) => e.filename === f.name));
	$: rowsValid = manifestEntries.every((e) => e.name?.trim() && e.name_eng?.trim());

	// On hover, scroll truncated (overflowing) text back and forth like a sign.
	// The distance depends on the text, so it is measured in JS and animated
	// on the inner span (transforming the clipped span itself would let the
	// text escape its container).
	function marqueeOnHover(node) {
		let anim = null;

		function start() {
			const inner = node.firstElementChild;
			const distance = node.scrollWidth - node.clientWidth;
			if (!inner || distance <= 0) return;
			const travel = Math.max(600, (distance / 40) * 1000); // ~40 px/s
			const lead = 500;
			const hold = 1200;
			const total = travel * 2 + lead + hold;
			anim = inner.animate(
				[
					{ transform: 'translateX(0)', easing: 'ease-in-out' },
					{ transform: 'translateX(0)', offset: lead / total, easing: 'ease-in-out' },
					{
						transform: `translateX(${-distance}px)`,
						offset: (lead + travel) / total,
						easing: 'ease-in-out'
					},
					{
						transform: `translateX(${-distance}px)`,
						offset: (lead + travel + hold) / total,
						easing: 'ease-in-out'
					},
					{ transform: 'translateX(0)' }
				],
				{ duration: total, iterations: Infinity }
			);
			node.classList.add('marqueeing');
		}

		function stop() {
			anim?.cancel();
			anim = null;
			node.classList.remove('marqueeing');
		}

		node.addEventListener('mouseenter', start);
		node.addEventListener('mouseleave', stop);

		return {
			destroy() {
				stop();
				node.removeEventListener('mouseenter', start);
				node.removeEventListener('mouseleave', stop);
			}
		};
	}

	onMount(async () => {
		try {
			const response = await fetch(`${baseURL}/app/supported-languages`, {
				credentials: 'include'
			});
			const data = await response.json();
			languages = data.languages;
		} catch (error) {
			console.error('Failed to load languages:', error);
		}

		try {
			const userResponse = await fetch(`${baseURL}/app/user`, {
				credentials: 'include'
			});
			if (userResponse.ok) {
				const userData = await userResponse.json();
				isSuperuser = userData.is_superuser || false;
			}
		} catch (error) {
			console.error('Failed to load user data:', error);
		}

		if (isSuperuser) {
			await loadBatches();
		}
	});

	async function handleManifestChange(e) {
		errorMessage = '';
		successMessage = '';
		results = null;

		const selected = e.target.files?.[0];
		if (!selected) {
			manifestEntries = [];
			return;
		}

		if (!selected.name.toLowerCase().endsWith('.json')) {
			errorMessage = 'Manifest must be a .json file';
			e.target.value = '';
			return;
		}

		try {
			const parsed = JSON.parse(await selected.text());
			// Accept a bare array of entries or the object shape with a books array.
			const entries = Array.isArray(parsed) ? parsed : parsed?.books;
			if (!Array.isArray(entries) || entries.length === 0) {
				errorMessage =
					'Manifest must be a non-empty JSON array of books or an object with a books array';
				e.target.value = '';
				return;
			}
			manifestEntries = entries;
		} catch (error) {
			errorMessage = 'Manifest is not valid JSON';
			e.target.value = '';
		}
	}

	function handleBooksChange(e) {
		errorMessage = '';
		successMessage = '';
		results = null;

		const selected = Array.from(e.target.files ?? []);
		if (selected.length === 0) {
			bookFiles = [];
			return;
		}

		const tooBig = selected.find((f) => f.size > MAX_FILE_SIZE);
		if (tooBig) {
			errorMessage = `${tooBig.name} exceeds the ${MAX_FILE_SIZE_MB} MB size limit`;
			e.target.value = '';
			return;
		}

		const wrongType = selected.find(
			(f) => !ALLOWED_EXTENSIONS.includes('.' + f.name.split('.').pop().toLowerCase())
		);
		if (wrongType) {
			errorMessage = `Invalid file type: ${wrongType.name}. Allowed types: ${ALLOWED_EXTENSIONS.join(', ')}`;
			e.target.value = '';
			return;
		}

		bookFiles = selected;
	}

	function addEntry(filename) {
		const stem = filename.replace(/\.[^.]+$/, '');
		manifestEntries = [
			...manifestEntries,
			{ filename, name: stem, name_eng: '', author: '', year: '' }
		];
	}

	function removeEntry(filename) {
		manifestEntries = manifestEntries.filter((e) => e.filename !== filename);
	}

	async function translateTitle(entry) {
		errorMessage = '';
		translatingFilenames = [...translatingFilenames, entry.filename];
		try {
			const response = await fetch(`${baseURL}/app/books/translate-title`, {
				method: 'POST',
				credentials: 'include',
				headers: { 'Content-Type': 'application/json' },
				body: JSON.stringify({ text: entry.name, source: language })
			});
			const data = await response.json();
			if (response.ok) {
				entry.name_eng = data.translated;
				manifestEntries = manifestEntries; // invalidate for re-render
			} else {
				errorMessage = data.error || 'Translation failed.';
			}
		} catch (error) {
			console.error('Translation error:', error);
			errorMessage = 'Translation failed. Please try again.';
		} finally {
			translatingFilenames = translatingFilenames.filter((f) => f !== entry.filename);
		}
	}

	function clearManifest() {
		manifestEntries = [];
		// The input only exists while no entries are loaded; when entries were
		// just cleared it remounts empty on the next tick anyway.
		const input = document.getElementById('manifest-input');
		if (input) input.value = '';
	}

	function clearBooks() {
		bookFiles = [];
		const input = document.getElementById('books-input');
		if (input) input.value = '';
	}

	async function loadBatches() {
		loadingBatches = true;
		try {
			const response = await fetch(`${baseURL}/app/books/upload-batches`, {
				credentials: 'include'
			});
			if (response.ok) {
				uploadBatches = await response.json();
			}
		} catch (error) {
			console.error('Failed to load upload batches:', error);
		} finally {
			loadingBatches = false;
		}
	}

	// Keeps the panel live after a submit; never runs before the upload
	// button is pressed, and stops when the page is left.
	function startPolling() {
		if (pollTimer) return;
		pollTimer = setInterval(loadBatches, POLL_INTERVAL_MS);
	}

	function countBooks(folders) {
		return Object.values(folders).reduce((n, books) => n + Object.keys(books).length, 0);
	}

	async function toggleBookFlag(lang, folder, filename, current) {
		const key = `${folder}/${filename}`;
		if (togglingFlags.includes(key)) return;

		errorMessage = '';
		togglingFlags = [...togglingFlags, key];
		try {
			const response = await fetch(`${baseURL}/app/books/upload-batch/flag`, {
				method: 'POST',
				credentials: 'include',
				headers: { 'Content-Type': 'application/json' },
				body: JSON.stringify({
					language: lang,
					upload_id: folder,
					filename,
					to_upload: !current
				})
			});
			if (response.ok) {
				await loadBatches();
			} else {
				const data = await response.json().catch(() => ({}));
				errorMessage = data.error || 'Failed to update the flag.';
			}
		} catch (error) {
			console.error('Flag toggle error:', error);
			errorMessage = 'Failed to update the flag. Please try again.';
		} finally {
			togglingFlags = togglingFlags.filter((k) => k !== key);
		}
	}

	onDestroy(() => {
		if (pollTimer) clearInterval(pollTimer);
	});

	async function deleteBookFlag(lang, folder, filename) {
		const key = `${folder}/${filename}`;
		if (deletingFlags.includes(key)) return false;

		errorMessage = '';
		deletingFlags = [...deletingFlags, key];
		try {
			const response = await fetch(`${baseURL}/app/books/upload-batch/flag`, {
				method: 'DELETE',
				credentials: 'include',
				headers: { 'Content-Type': 'application/json' },
				body: JSON.stringify({ language: lang, upload_id: folder, filename })
			});
			if (response.ok) {
				await loadBatches();
				return true;
			} else {
				const data = await response.json().catch(() => ({}));
				errorMessage = data.error || 'Failed to delete the flag.';
			}
		} catch (error) {
			console.error('Flag delete error:', error);
			errorMessage = 'Failed to delete the flag. Please try again.';
		} finally {
			deletingFlags = deletingFlags.filter((k) => k !== key);
		}
		return false;
	}

	async function confirmDelete() {
		if (!deleteTarget) return;
		const ok = await deleteBookFlag(deleteTarget.lang, deleteTarget.folder, deleteTarget.filename);
		if (ok) {
			deleteDialog?.close();
			deleteTarget = null;
			deleteError = '';
		} else {
			deleteError = errorMessage || 'Failed to delete the flag.';
		}
	}

	async function handleSubmit(e) {
		e.preventDefault();
		errorMessage = '';
		successMessage = '';
		results = null;

		if (manifestEntries.length === 0) {
			errorMessage = 'Please select and fill in a manifest';
			return;
		}
		if (bookFiles.length === 0) {
			errorMessage = 'Please select the book files';
			return;
		}
		if (!language) {
			errorMessage = 'Please select a language';
			return;
		}
		if (!rowsValid) {
			errorMessage = 'Every manifest entry needs a name and an English name';
			return;
		}

		isLoading = true;
		startPolling();

		try {
			// The edited entries become the manifest that lands in the bucket;
			// the pipeline records the ingested book id on each entry in it.
			const editedManifest = JSON.stringify({
				books: manifestEntries.map((entry) => {
					const cleaned = { filename: entry.filename, name: entry.name, name_eng: entry.name_eng };
					if (entry.author) cleaned.author = entry.author;
					if (entry.year) cleaned.year = Number(entry.year);
					if (entry.description) cleaned.description = entry.description;
					return cleaned;
				})
			});
			const manifestFile = new File([editedManifest], 'manifest.json', {
				type: 'application/json'
			});

			const formData = new FormData();
			formData.append('language', language);
			formData.append('manifest', manifestFile);
			for (const file of bookFiles) {
				formData.append('files', file, file.name);
			}

			const response = await fetch(`${baseURL}/app/books/upload-batch`, {
				method: 'POST',
				credentials: 'include',
				body: formData
			});

			const data = await response.json();

			if (response.ok) {
				successMessage = `Stored ${data.stored.length} books in uploads/${data.language}/${data.id}/ — queued for ingestion`;
				results = data;
				clearManifest();
				clearBooks();
				loadBatches();
			} else {
				errorMessage = data.error || 'Batch upload failed. Please try again.';
			}
		} catch (error) {
			console.error('Batch upload error:', error);
			errorMessage = 'An error occurred during upload. Please try again.';
		} finally {
			isLoading = false;
		}
	}
</script>

<svelte:head>
	<title>Batch Upload — readablock</title>
</svelte:head>

<div class="min-h-screen bg-base-100 pb-8">
	<PageHeader
		title="Batch Upload Books"
		subtitle="Upload many books at once with a JSON manifest (superuser only)"
	/>

	<div class="flex items-center justify-center p-4">
		<div class="card w-full max-w-[1800px] bg-base-200 border border-base-300">
			<div class="card-body p-6 sm:p-8 grid! gap-6! xl:grid-cols-3! items-start!">
				{#if !isSuperuser}
					<div class="alert alert-warning">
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
								d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z"
							/>
						</svg>
						<span>Only superusers can batch upload books.</span>
						<a href="/upload" class="btn btn-sm btn-ghost">Single upload</a>
					</div>
				{:else}
					<!-- Error Message -->
					{#if errorMessage}
						<div class="alert alert-error mb-4 xl:col-span-3">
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

					<!-- Success Message -->
					{#if successMessage}
						<div class="alert alert-success mb-4 xl:col-span-3">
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

					<form on:submit={handleSubmit} class="space-y-4 xl:col-span-2">
						<!-- Language -->
						<div class="form-control">
							<label class="label" for="batch-language">
								<span class="label-text">Language (applies to every book in this batch)</span>
							</label>
							<select
								id="batch-language"
								class="select select-bordered w-full"
								bind:value={language}
								disabled={isLoading}
							>
								{#each languages as lang}
									<option value={lang.code}>
										{lang.name} ({lang.code})
									</option>
								{/each}
							</select>
						</div>

						<!-- Manifest -->
						<div class="form-control">
							<label class="label" for="manifest-input">
								<span class="label-text">Manifest</span>
								<span class="label-text-alt text-base-content/50">
									One .json file · editable below
								</span>
							</label>

							{#if manifestEntries.length > 0}
								<div class="flex items-center gap-3 p-4 bg-base-200 rounded-lg">
									<svg
										xmlns="http://www.w3.org/2000/svg"
										class="h-8 w-8 text-primary shrink-0"
										fill="none"
										viewBox="0 0 24 24"
										stroke="currentColor"
									>
										<path
											stroke-linecap="round"
											stroke-linejoin="round"
											stroke-width="2"
											d="M7 21h10a2 2 0 002-2V9.414a1 1 0 00-.293-.707l-5.414-5.414A1 1 0 0012.586 3H7a2 2 0 00-2 2v14a2 2 0 002 2z"
										/>
									</svg>
									<span class="text-sm flex-1">
										{manifestEntries.length} manifest entries loaded
									</span>
									<button
										type="button"
										class="btn btn-ghost btn-sm btn-circle"
										on:click={clearManifest}
										disabled={isLoading}
									>
										<svg
											xmlns="http://www.w3.org/2000/svg"
											class="h-4 w-4"
											fill="none"
											viewBox="0 0 24 24"
											stroke="currentColor"
										>
											<path
												stroke-linecap="round"
												stroke-linejoin="round"
												stroke-width="2"
												d="M6 18L18 6M6 6l12 12"
											/>
										</svg>
									</button>
								</div>
							{:else}
								<!-- svelte-ignore a11y-no-static-element-interactions -->
								<div
									class="border-2 border-dashed border-base-content/20 rounded-lg p-6 text-center cursor-pointer hover:border-primary hover:bg-base-200 transition-colors"
									on:dragover={(e) => e.preventDefault()}
									on:drop={(e) => {
										e.preventDefault();
										const input = document.getElementById('manifest-input');
										if (e.dataTransfer?.files?.length) {
											input.files = e.dataTransfer.files;
											input.dispatchEvent(new Event('change', { bubbles: true }));
										}
									}}
								>
									<p class="text-base-content/60 mb-2">Drag and drop the manifest here, or</p>
									<label class="btn btn-outline btn-sm btn-primary" for="manifest-input">
										Browse Files
									</label>
									<input
										id="manifest-input"
										type="file"
										accept=".json"
										class="hidden"
										on:change={handleManifestChange}
										disabled={isLoading}
									/>
								</div>
							{/if}
						</div>

						<!-- Book files -->
						<div class="form-control">
							<label class="label" for="books-input">
								<span class="label-text">Book files</span>
								<span class="label-text-alt text-base-content/50">
									.txt, .epub or .kepub · max {MAX_FILE_SIZE_MB} MB each
								</span>
							</label>

							{#if bookFiles.length > 0}
								<div class="flex items-center gap-3 p-4 bg-base-200 rounded-lg">
									<svg
										xmlns="http://www.w3.org/2000/svg"
										class="h-8 w-8 text-primary shrink-0"
										fill="none"
										viewBox="0 0 24 24"
										stroke="currentColor"
									>
										<path
											stroke-linecap="round"
											stroke-linejoin="round"
											stroke-width="2"
											d="M7 21h10a2 2 0 002-2V9.414a1 1 0 00-.293-.707l-5.414-5.414A1 1 0 0012.586 3H7a2 2 0 00-2 2v14a2 2 0 002 2z"
										/>
									</svg>
									<span class="text-sm flex-1">{bookFiles.length} files selected</span>
									<button
										type="button"
										class="btn btn-ghost btn-sm btn-circle"
										on:click={clearBooks}
										disabled={isLoading}
									>
										<svg
											xmlns="http://www.w3.org/2000/svg"
											class="h-4 w-4"
											fill="none"
											viewBox="0 0 24 24"
											stroke="currentColor"
										>
											<path
												stroke-linecap="round"
												stroke-linejoin="round"
												stroke-width="2"
												d="M6 18L18 6M6 6l12 12"
											/>
										</svg>
									</button>
								</div>
							{:else}
								<!-- svelte-ignore a11y-no-static-element-interactions -->
								<div
									class="border-2 border-dashed border-base-content/20 rounded-lg p-6 text-center cursor-pointer hover:border-primary hover:bg-base-200 transition-colors"
									on:dragover={(e) => e.preventDefault()}
									on:drop={(e) => {
										e.preventDefault();
										const input = document.getElementById('books-input');
										if (e.dataTransfer?.files?.length) {
											input.files = e.dataTransfer.files;
											input.dispatchEvent(new Event('change', { bubbles: true }));
										}
									}}
								>
									<p class="text-base-content/60 mb-2">Drag and drop the book files here, or</p>
									<label class="btn btn-outline btn-sm btn-primary" for="books-input">
										Browse Files
									</label>
									<input
										id="books-input"
										type="file"
										multiple
										accept=".txt,.epub,.kepub"
										class="hidden"
										on:change={handleBooksChange}
										disabled={isLoading}
									/>
								</div>
							{/if}
						</div>

						<!-- Editable manifest -->
						{#if manifestEntries.length > 0}
							<div class="overflow-x-auto">
								<div class="min-w-[860px]">
									<div class="flex gap-2 px-2 pb-1 text-xs font-semibold text-base-content/70">
										<span class="flex-1 min-w-0">Filename</span>
										<span class="w-[21%] shrink-0">Title *</span>
										<span class="w-[28%] shrink-0">Title (EN) *</span>
										<span class="w-[12%] shrink-0">Author</span>
										<span class="w-[5%] shrink-0">Year</span>
										<span class="w-6 shrink-0"></span>
									</div>

									{#each manifestEntries as entry (entry.filename)}
										<div
											class="flex gap-2 items-center px-2 py-1 border-b border-base-300/40 {fileNames.has(
												entry.filename
											)
												? ''
												: 'bg-warning/10'}"
										>
											<div class="flex items-center gap-1 min-w-0 flex-1">
												<span class="truncate text-sm" title={entry.filename}>{entry.filename}</span
												>
												{#if !fileNames.has(entry.filename)}
													<span class="badge badge-warning badge-xs shrink-0">no file</span>
												{/if}
											</div>
											<input
												type="text"
												class="input input-bordered input-xs h-7 px-2 w-[25%] shrink-0"
												bind:value={entry.name}
												disabled={isLoading}
											/>
											<div class="flex items-center gap-1 w-[25%] shrink-0">
												<input
													type="text"
													class="input input-bordered input-xs h-7 px-2 w-full"
													bind:value={entry.name_eng}
													disabled={isLoading}
												/>
												{#if !entry.name_eng}
													<button
														type="button"
														class="btn btn-ghost btn-xs shrink-0"
														title="Auto-translate from {language || 'detected language'}"
														on:click={() => translateTitle(entry)}
														disabled={isLoading || !entry.name?.trim()}
													>
														{#if translatingFilenames.includes(entry.filename)}
															<span class="loading loading-spinner loading-xs"></span>
														{:else}
															<svg
																xmlns="http://www.w3.org/2000/svg"
																class="h-3 w-3"
																fill="none"
																viewBox="0 0 24 24"
																stroke="currentColor"
															>
																<path
																	stroke-linecap="round"
																	stroke-linejoin="round"
																	stroke-width="2"
																	d="M3 5h12M9 3v2m1.048 9.5A18.022 18.022 0 016.412 9m6.088 9h7M11 21l5-10 5 10M12.751 5C11.783 10.77 8.07 15.61 3 18.489"
																/>
															</svg>
														{/if}
													</button>
												{/if}
											</div>
											<input
												type="text"
												class="input input-bordered input-xs h-7 px-2 w-[12%] shrink-0"
												bind:value={entry.author}
												disabled={isLoading}
											/>
											<input
												type="number"
												class="input input-bordered input-xs h-7 px-2 w-[5%] shrink-0"
												bind:value={entry.year}
												disabled={isLoading}
											/>
											<button
												type="button"
												class="btn btn-ghost btn-xs btn-circle w-6 shrink-0 justify-center"
												on:click={() => removeEntry(entry.filename)}
												disabled={isLoading}
											>
												<svg
													xmlns="http://www.w3.org/2000/svg"
													class="h-3 w-3"
													fill="none"
													viewBox="0 0 24 24"
													stroke="currentColor"
												>
													<path
														stroke-linecap="round"
														stroke-linejoin="round"
														stroke-width="2"
														d="M6 18L18 6M6 6l12 12"
													/>
												</svg>
											</button>
										</div>
									{/each}
								</div>

								<p
									class="text-sm mt-2 px-2"
									class:text-warning={matchedCount < manifestEntries.length}
								>
									{matchedCount} of {manifestEntries.length} entries have a matching file —
									{bookFiles.length} files selected. Entries are edited before upload.
									{#if matchedCount < manifestEntries.length}
										<span class="font-semibold">
											{manifestEntries.length - matchedCount}
											{manifestEntries.length - matchedCount === 1 ? 'entry has' : 'entries have'} no
											file and will be uploaded as warnings.
										</span>
									{/if}
								</p>
							</div>
						{/if}

						<!-- Results -->
						<!-- Results -->
						{#if results}
							<div class="overflow-x-auto">
								<table class="table table-sm">
									<thead>
										<tr>
											<th>Filename</th>
											<th>Result</th>
										</tr>
									</thead>
									<tbody>
										{#each results.stored as filename}
											<tr>
												<td class="max-w-[300px] truncate">{filename}</td>
												<td><span class="badge badge-success badge-sm">stored</span></td>
											</tr>
										{/each}
										{#each results.errors as item}
											<tr>
												<td class="max-w-[300px] truncate">{item.filename}</td>
												<td>
													<span class="badge badge-error badge-sm">{item.error}</span>
												</td>
											</tr>
										{/each}
									</tbody>
								</table>
								{#if results.warnings.length > 0}
									<div class="alert alert-warning mt-2 text-sm">
										<div>
											{#each results.warnings as warning}
												<div>{warning}</div>
											{/each}
										</div>
									</div>
								{/if}
							</div>
						{/if}

						<!-- Submit -->
						<div class="form-control mt-6">
							<button
								type="submit"
								class="btn btn-primary w-full"
								disabled={isLoading ||
									manifestEntries.length === 0 ||
									bookFiles.length === 0 ||
									!rowsValid}
							>
								{#if isLoading}
									<span class="loading loading-spinner"></span>
									Uploading...
								{:else}
									Upload {manifestEntries.length || ''} Books
								{/if}
							</button>
						</div>
					</form>

					<!-- Pending batches -->
					<div class="card bg-base-100 border border-base-300 self-start min-w-0">
						<div class="card-body p-4 gap-3">
							<div class="flex items-center justify-between">
								<h2 class="text-base font-semibold">Pending batches</h2>
								<button
									type="button"
									class="btn btn-ghost btn-sm btn-circle"
									on:click={loadBatches}
									title="Refresh"
									aria-label="Refresh pending batches"
									disabled={loadingBatches}
								>
									{#if loadingBatches}
										<span class="loading loading-spinner loading-xs"></span>
									{:else}
										<svg
											xmlns="http://www.w3.org/2000/svg"
											class="h-4 w-4"
											fill="none"
											viewBox="0 0 24 24"
											stroke="currentColor"
										>
											<path
												stroke-linecap="round"
												stroke-linejoin="round"
												stroke-width="2"
												d="M4 4v5h.582m15.356 2A8.001 8.001 0 004.582 9m0 0H9m11 11v-5h-.581m0 0a8.003 8.003 0 01-15.357-2m15.357 2H15"
											/>
										</svg>
									{/if}
								</button>
							</div>

							{#if uploadBatches && Object.keys(uploadBatches).length > 0}
								{#each Object.entries(uploadBatches) as [lang, folders]}
									<div class="collapse pend-collapse rounded-lg bg-base-200/50">
										<input type="checkbox" checked />
										<div
											class="collapse-title box-border min-h-0 px-3 py-1 text-xs font-semibold uppercase tracking-wider text-base-content/60"
										>
											<div class="flex items-center gap-1.5">
												<svg
													xmlns="http://www.w3.org/2000/svg"
													class="chevron h-3 w-3 shrink-0"
													fill="none"
													viewBox="0 0 24 24"
													stroke="currentColor"
												>
													<path
														stroke-linecap="round"
														stroke-linejoin="round"
														stroke-width="2"
														d="M19 9l-7 7-7-7"
													/>
												</svg>
												{lang}
												<span class="ml-auto text-[10px] font-normal normal-case tracking-normal">
													{countBooks(folders)}
													{countBooks(folders) === 1 ? 'book' : 'books'}
												</span>
											</div>
										</div>
										<div class="collapse-content px-3 pb-3">
											{#each Object.entries(folders) as [folder, books]}
												<div
													class="collapse pend-collapse box-border mt-1 rounded-lg border border-base-300 bg-base-100"
												>
													<input type="checkbox" checked />
													<div class="collapse-title box-border min-h-0 px-3 py-1.5">
														<div
															class="flex items-center justify-between gap-2 text-xs text-base-content/60"
														>
															<span class="flex min-w-0 items-center gap-1.5">
																<svg
																	xmlns="http://www.w3.org/2000/svg"
																	class="chevron h-3 w-3 shrink-0"
																	fill="none"
																	viewBox="0 0 24 24"
																	stroke="currentColor"
																>
																	<path
																		stroke-linecap="round"
																		stroke-linejoin="round"
																		stroke-width="2"
																		d="M19 9l-7 7-7-7"
																	/>
																</svg>
																<span class="truncate" title={folder}>{folder}</span>
															</span>
															<span class="shrink-0">
																{Object.values(books).filter(Boolean).length} pending
															</span>
														</div>
													</div>
													<div class="collapse-content divide-y divide-base-300/40 px-3 pb-1 pt-0">
														{#each Object.entries(books) as [filename, pending]}
															<div
																class="flex items-center justify-between gap-2 py-1.5 pl-[18px] pr-0.5"
															>
																<span
																class="trunc-scroll text-sm truncate"
																title={filename}
																use:marqueeOnHover
															>
																<span class="trunc-scroll-inner">{filename}</span>
															</span>
																{#if togglingFlags.includes(`${folder}/${filename}`)}
																	<span class="loading loading-spinner loading-xs ml-auto shrink-0"></span>
																{:else}
																	<button
																		type="button"
																		class="badge {pending
																			? 'badge-success'
																			: 'badge-warning'} badge-xs ml-auto shrink-0 cursor-pointer hover:opacity-80"
																		title="Click to mark as {pending ? 'stopped' : 'pending'}"
																		on:click={() => toggleBookFlag(lang, folder, filename, pending)}
																	>
																		{pending ? 'pending' : 'stopped'}
																	</button>
																{/if}
																{#if deletingFlags.includes(`${folder}/${filename}`)}
																	<span class="loading loading-spinner loading-xs shrink-0"></span>
																{:else}
																	<button
																		type="button"
																		class="btn btn-ghost btn-xs btn-circle shrink-0"
																		title="Delete this flag"
																		aria-label="Delete flag for {filename}"
																		on:click={() => {
																			deleteTarget = { lang, folder, filename };
																			deleteError = '';
																			deleteDialog?.showModal();
																		}}
																	>
																		<svg
																			xmlns="http://www.w3.org/2000/svg"
																			class="h-3 w-3"
																			fill="none"
																			viewBox="0 0 24 24"
																			stroke="currentColor"
																		>
																			<path
																				stroke-linecap="round"
																				stroke-linejoin="round"
																				stroke-width="2"
																				d="M6 18L18 6M6 6l12 12"
																			/>
																		</svg>
																	</button>
																{/if}
															</div>
														{/each}
													</div>
												</div>
											{/each}
										</div>
									</div>
								{/each}
							{:else}
								<p class="py-4 text-center text-sm text-base-content/60">
									{loadingBatches ? 'Loading…' : 'No pending batch uploads.'}
								</p>
							{/if}
						</div>
					</div>
				{/if}
			</div>
		</div>
	</div>

	<!-- Delete flag confirmation -->
	<dialog class="modal" bind:this={deleteDialog} on:close={() => (deleteTarget = null)}>
		<div class="modal-box max-w-sm">
			<h3 class="text-lg font-semibold">Delete flag?</h3>
			<p class="py-2 text-sm text-base-content/80">
				Delete the flag for
				<span class="font-semibold" title={deleteTarget?.filename}>{deleteTarget?.filename}</span>
				in <span class="font-semibold">{deleteTarget?.lang}/{deleteTarget?.folder}</span>? The file
				stays in the bucket but won't be queued for ingestion.
			</p>
			{#if deleteError}
				<p class="text-sm text-error">{deleteError}</p>
			{/if}
			<div class="modal-action">
				<form method="dialog">
					<button class="btn btn-ghost">Cancel</button>
				</form>
				<button class="btn btn-error" disabled={deletingFlags.length > 0} on:click={confirmDelete}>
					{#if deletingFlags.length > 0}
						<span class="loading loading-spinner loading-xs"></span>
						Deleting...
					{:else}
						Delete
					{/if}
				</button>
			</div>
		</div>
		<form method="dialog" class="modal-backdrop">
			<button>close</button>
		</form>
	</dialog>
</div>

<style>
	/* Collapsed items point right; open ones point down. */
	.pend-collapse .chevron {
		transform: rotate(-90deg);
		transition: transform 150ms ease;
	}

	/* .collapse lays its children in an implicit auto-sized grid column that
	   refuses to shrink below the nowrap filenames, so long names overflow
	   (clipped) instead of truncating. Let the column shrink. */
	.pend-collapse {
		grid-template-columns: minmax(0, 1fr);
	}

	/* The marquee action translates the inner span; the ellipsis would sit on
	   top of the scrolling text, so drop it while scrolling. */
	.trunc-scroll-inner {
		display: inline-block;
	}

	.trunc-scroll.marqueeing {
		text-overflow: clip;
	}

	.pend-collapse > input:checked ~ .collapse-title .chevron {
		transform: rotate(0deg);
	}

	/* daisyUI hides a closed collapse with `visibility: hidden` on
	   .collapse-content, but a nested .collapse sets `visibility: visible`
	   on itself, so its top edge still pokes out. Hide the closed content's
	   children explicitly. */
	.pend-collapse > input:not(:checked) ~ .collapse-content * {
		visibility: hidden;
	}

	/* Tailwind's preflight (button { background: transparent }) isn't applying
	   in this app, so the native grey button face of the modal-backdrop's
	   stretched close button paints an opaque sheet over the page. */
	.modal-backdrop button {
		background-color: transparent;
		border: none;
	}
</style>
