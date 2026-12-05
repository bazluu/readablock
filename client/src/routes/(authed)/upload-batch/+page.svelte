<script>
	import { onMount } from 'svelte';
	import { baseURL, selectedLanguage } from '$lib/state.svelte.js';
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

	$: fileNames = new Set(bookFiles.map((f) => f.name));
	$: matchedCount = manifestEntries.filter((entry) => fileNames.has(entry.filename)).length;
	$: unmatchedFiles = bookFiles.filter((f) => !manifestEntries.some((e) => e.filename === f.name));
	$: rowsValid = manifestEntries.every((e) => e.name?.trim() && e.name_eng?.trim());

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
			manifestEntries = parsed;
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

	function clearManifest() {
		manifestEntries = [];
		document.getElementById('manifest-input').value = '';
	}

	function clearBooks() {
		bookFiles = [];
		document.getElementById('books-input').value = '';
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

		try {
			// The edited entries become the manifest that lands in the bucket.
			const editedManifest = JSON.stringify(
				manifestEntries.map((entry) => {
					const cleaned = { filename: entry.filename, name: entry.name, name_eng: entry.name_eng };
					if (entry.author) cleaned.author = entry.author;
					if (entry.year) cleaned.year = Number(entry.year);
					if (entry.description) cleaned.description = entry.description;
					return cleaned;
				})
			);
			const manifestFile = new File([editedManifest], 'manifest.json', { type: 'application/json' });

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
				successMessage = `Stored ${data.stored.length} books in ${data.language}/${data.id}/`;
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

<div class="min-h-screen bg-base-100 pb-8">
	<PageHeader
		title="Batch Upload Books"
		subtitle="Upload many books at once with a JSON manifest (superuser only)"
	/>

	<div class="flex items-center justify-center p-4">
		<div class="card w-full max-w-3xl bg-base-200 border border-base-300">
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

						<!-- Editable manifest -->
						{#if manifestEntries.length > 0}
							<div class="overflow-x-auto">
								<table class="table table-sm">
									<thead>
										<tr>
											<th>Filename</th>
											<th>Name *</th>
											<th>Name (EN) *</th>
											<th>Author</th>
											<th>Year</th>
											<th></th>
										</tr>
									</thead>
									<tbody>
										{#each manifestEntries as entry (entry.filename)}
											<tr class={fileNames.has(entry.filename) ? '' : 'bg-warning/10'}>
												<td class="max-w-[180px] truncate align-middle" title={entry.filename}>
													{entry.filename}
													{#if !fileNames.has(entry.filename)}
														<span class="badge badge-warning badge-sm">no file selected</span>
													{/if}
												</td>
												<td class="align-middle">
													<input
														type="text"
														class="input input-bordered input-xs w-full min-w-[120px]"
														bind:value={entry.name}
														disabled={isLoading}
													/>
												</td>
												<td class="align-middle">
													<input
														type="text"
														class="input input-bordered input-xs w-full min-w-[120px]"
														bind:value={entry.name_eng}
														disabled={isLoading}
													/>
												</td>
												<td class="align-middle">
													<input
														type="text"
														class="input input-bordered input-xs w-full min-w-[90px]"
														bind:value={entry.author}
														disabled={isLoading}
													/>
												</td>
												<td class="align-middle">
													<input
														type="number"
														class="input input-bordered input-xs w-20"
														bind:value={entry.year}
														disabled={isLoading}
													/>
												</td>
												<td class="align-middle">
													<button
														type="button"
														class="btn btn-ghost btn-xs btn-circle"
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
												</td>
											</tr>
										{/each}
									</tbody>
								</table>

								{#if unmatchedFiles.length > 0}
									<div class="mt-2">
										<p class="text-sm text-base-content/60 mb-1">
											Files without a manifest entry:
										</p>
										{#each unmatchedFiles as file (file.name)}
											<div class="flex items-center gap-2 mb-1">
												<span class="text-sm truncate max-w-[300px]" title={file.name}>
													{file.name}
												</span>
												<button
													type="button"
													class="btn btn-outline btn-xs"
													on:click={() => addEntry(file.name)}
													disabled={isLoading}
												>
													+ Add entry
												</button>
											</div>
										{/each}
									</div>
								{/if}

								<p class="text-sm mt-2" class:text-warning={matchedCount < manifestEntries.length}>
									{matchedCount} of {manifestEntries.length} entries have a matching file —
									{bookFiles.length} files selected. Entries are edited before upload.
									{#if matchedCount < manifestEntries.length}
										<span class="font-semibold">
											{manifestEntries.length - matchedCount}
											{manifestEntries.length - matchedCount === 1 ? 'entry has' : 'entries have'} no
											file and {manifestEntries.length - matchedCount === 1 ? 'will be' : 'will all be'}
											uploaded as warnings.
										</span>
									{/if}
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
				{/if}
			</div>
		</div>
	</div>
</div>
