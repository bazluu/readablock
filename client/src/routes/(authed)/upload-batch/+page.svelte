<script>
	import { onMount } from 'svelte';
	import { baseURL, selectedLanguage } from '$lib/state.svelte.js';
	import PageHeader from '$lib/components/PageHeader.svelte';

	const ALLOWED_EXTENSIONS = ['.txt', '.epub', '.kepub'];
	const MAX_FILE_SIZE_MB = 50;
	const MAX_FILE_SIZE = MAX_FILE_SIZE_MB * 1024 * 1024;

	let language = '';
	let manifestFile = null;
	let bookFiles = [];
	let manifestEntries = [];
	let isSuperuser = false;
	let languages = [];

	let errorMessage = '';
	let successMessage = '';
	let results = null;
	let isLoading = false;

	$: matchedCount = manifestEntries.filter((entry) => entry.matched).length;

	onMount(async () => {
		if (!language && selectedLanguage.value) {
			language = selectedLanguage.value;
		}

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
	});

	async function handleManifestChange(e) {
		errorMessage = '';
		successMessage = '';
		results = null;

		const selected = e.target.files?.[0];
		if (!selected) {
			manifestFile = null;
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
			if (!Array.isArray(parsed) || parsed.length === 0) {
				errorMessage = 'Manifest must be a non-empty JSON array of books';
				e.target.value = '';
				return;
			}
			manifestFile = selected;
			manifestEntries = parsed.map((entry) => ({
				...entry,
				matched: false
			}));
			markMatches();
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
			markMatches();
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
		markMatches();
	}

	function markMatches() {
		const fileNames = new Set(bookFiles.map((f) => f.name));
		manifestEntries = manifestEntries.map((entry) => ({
			...entry,
			matched: fileNames.has(entry.filename)
		}));
	}

	function clearManifest() {
		manifestFile = null;
		manifestEntries = [];
		document.getElementById('manifest-input').value = '';
	}

	function clearBooks() {
		bookFiles = [];
		markMatches();
		document.getElementById('books-input').value = '';
	}

	async function handleSubmit(e) {
		e.preventDefault();
		errorMessage = '';
		successMessage = '';
		results = null;

		if (!manifestFile) {
			errorMessage = 'Please select the manifest JSON';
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
		if (matchedCount !== manifestEntries.length) {
			errorMessage = 'Some manifest entries have no matching file';
			return;
		}

		isLoading = true;

		try {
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

			if (response.ok || data.created?.length) {
				successMessage = `Uploaded ${data.created.length} of ${manifestEntries.length} books`;
				results = data;
				clearManifest();
				clearBooks();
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

<div class="min-h-screen bg-base-100">
	<PageHeader
		title="Batch Upload Books"
		subtitle="Upload many books at once with a JSON manifest (superuser only)"
	/>

	<div class="flex items-center justify-center p-4">
		<div class="card w-full max-w-2xl bg-base-200 border border-base-300">
			<div class="card-body p-6 sm:p-8">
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

					<!-- Success Message -->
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

					<form on:submit={handleSubmit} class="space-y-4">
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
								<span class="label-text-alt text-base-content/50">One .json file</span>
							</label>

							{#if manifestFile}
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
									<span class="text-sm truncate flex-1">{manifestFile.name}</span>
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
									<p class="text-base-content/60 mb-2">
										Drag and drop the book files here, or
									</p>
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

						<!-- Preview -->
						{#if manifestEntries.length > 0}
							<div class="overflow-x-auto">
								<table class="table table-sm">
									<thead>
										<tr>
											<th>Filename</th>
											<th>Name</th>
											<th>Name (EN)</th>
											<th>File</th>
										</tr>
									</thead>
									<tbody>
										{#each manifestEntries as entry}
											<tr>
												<td class="max-w-[200px] truncate">{entry.filename}</td>
												<td>{entry.name}</td>
												<td>{entry.name_eng}</td>
												<td>
													{#if entry.matched}
														<span class="badge badge-success badge-sm">matched</span>
													{:else}
														<span class="badge badge-error badge-sm">missing</span>
													{/if}
												</td>
											</tr>
										{/each}
									</tbody>
								</table>
								<p class="text-sm text-base-content/60 mt-2">
									{matchedCount} of {manifestEntries.length} books matched —
									{bookFiles.length} files selected
								</p>
							</div>
						{/if}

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
										{#each results.created as item}
											<tr>
												<td class="max-w-[300px] truncate">{item.filename}</td>
												<td><span class="badge badge-success badge-sm">uploaded</span></td>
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
										{#each results.unmatched_files as filename}
											<tr>
												<td class="max-w-[300px] truncate">{filename}</td>
												<td>
													<span class="badge badge-warning badge-sm">not in manifest</span>
												</td>
											</tr>
										{/each}
									</tbody>
								</table>
							</div>
						{/if}

						<!-- Submit -->
						<div class="form-control mt-6">
							<button
								type="submit"
								class="btn btn-primary w-full"
								disabled={isLoading || !manifestFile || matchedCount !== manifestEntries.length}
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
				{/if}
			</div>
		</div>
	</div>
</div>
