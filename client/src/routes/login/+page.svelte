<script>
	import { baseURL } from '$lib/state.svelte.js';

	let isLogin = true;

	let loginData = {
		email: '',
		password: ''
	};

	let signupData = {
		email: '',
		password: '',
		confirmPassword: ''
	};

	let errorMessage = '';
	let successMessage = '';
	let isLoading = false;

	let awaitingPin = false;
	let pin = '';
	let pinEmail = '';

	function toggleForm() {
		isLogin = !isLogin;
		errorMessage = '';
		successMessage = '';
	}

	function handleAuthSuccess(data, email) {
		if (data.email_verified === false) {
			awaitingPin = true;
			pinEmail = email;
			successMessage = `We sent a 6-digit code to ${email}. Enter it below to continue.`;
		} else {
			successMessage = data.message;
			setTimeout(() => {
				window.location.href = '/dashboard';
			}, 1000);
		}
	}

	async function handleLogin(e) {
		e.preventDefault();
		errorMessage = '';
		successMessage = '';
		isLoading = true;

		try {
			const response = await fetch(`${baseURL}/app/login/`, {
				method: 'POST',
				headers: {
					'Content-Type': 'application/json'
				},
				credentials: 'include',
				body: JSON.stringify({
					email: loginData.email,
					password: loginData.password
				})
			});

			const data = await response.json();

			if (response.ok) {
				handleAuthSuccess(data, loginData.email);
			} else {
				errorMessage = data.message;
			}
		} catch (error) {
			console.error('Login error:', error);
			errorMessage = 'An error occurred during login. Please try again.';
		} finally {
			isLoading = false;
		}
	}

	async function handleSignup(e) {
		e.preventDefault();
		errorMessage = '';
		successMessage = '';

		if (signupData.password !== signupData.confirmPassword) {
			errorMessage = 'Passwords do not match!';
			return;
		}

		isLoading = true;

		try {
			const response = await fetch(`${baseURL}/app/signup/`, {
				method: 'POST',
				headers: {
					'Content-Type': 'application/json'
				},
				credentials: 'include',
				body: JSON.stringify({
					email: signupData.email,
					password: signupData.password
				})
			});

			const data = await response.json();

			if (response.ok) {
				handleAuthSuccess(data, signupData.email);
			} else {
				errorMessage = data.message;
			}
		} catch (error) {
			console.error('Signup error:', error);
			errorMessage = 'An error occurred during signup. Please try again.';
		} finally {
			isLoading = false;
		}
	}

	async function handleVerifyPin(e) {
		e.preventDefault();
		errorMessage = '';
		isLoading = true;

		try {
			const response = await fetch(`${baseURL}/app/verify-email/`, {
				method: 'POST',
				headers: {
					'Content-Type': 'application/json'
				},
				credentials: 'include',
				body: JSON.stringify({ pin })
			});

			const data = await response.json();

			if (response.ok) {
				window.location.href = '/dashboard';
			} else {
				errorMessage = data.error;
			}
		} catch (error) {
			console.error('Verification error:', error);
			errorMessage = 'An error occurred. Please try again.';
		} finally {
			isLoading = false;
		}
	}

	async function handleResendPin() {
		errorMessage = '';
		isLoading = true;

		try {
			const response = await fetch(`${baseURL}/app/resend-email-pin/`, {
				method: 'POST',
				credentials: 'include'
			});

			const data = await response.json();

			if (response.ok) {
				errorMessage = '';
				successMessage = `We sent a new code to ${pinEmail}.`;
			} else {
				errorMessage = data.error;
			}
		} catch (error) {
			console.error('Resend error:', error);
			errorMessage = 'An error occurred. Please try again.';
		} finally {
			isLoading = false;
		}
	}
</script>

<svelte:head>
	<title>Login — readablock</title>
</svelte:head>

<div class="fixed inset-0 bg-base-100 flex items-center justify-center p-4">
	<div class="card w-full max-w-md bg-base-200 border border-base-300">
		<div class="card-body p-6 sm:p-8">
			<!-- Header -->
			<div class="text-center mb-6">
				<h2 class="text-3xl font-bold text-primary mb-2">
					{awaitingPin ? 'Verify Your Email' : isLogin ? 'Welcome Back' : 'Create Account'}
				</h2>
				<p class="text-base-content/60">
					{awaitingPin
						? `Enter the 6-digit code we sent to ${pinEmail}`
						: isLogin
							? 'Sign in to continue'
							: 'Sign up to get started'}
				</p>
			</div>

			<!-- Error/Success Messages -->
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

			{#if awaitingPin}
				<!-- Email Verification Form -->
				<form on:submit={handleVerifyPin} class="space-y-4">
					<div class="form-control">
						<label class="label" for="pin">
							<span class="label-text">Verification code</span>
						</label>
						<input
							id="pin"
							type="text"
							inputmode="numeric"
							autocomplete="one-time-code"
							placeholder="000000"
							maxlength="6"
							class="input input-bordered w-full box-border text-center text-2xl tracking-[0.5em]"
							bind:value={pin}
							disabled={isLoading}
							required
						/>
					</div>

					<div class="form-control mt-6">
						<button
							type="submit"
							class="btn btn-primary w-full"
							disabled={isLoading || pin.length !== 6}
						>
							{#if isLoading}
								<span class="loading loading-spinner"></span>
								Verifying...
							{:else}
								Verify
							{/if}
						</button>
					</div>

					<div class="text-center">
						<button
							type="button"
							class="btn btn-ghost btn-sm text-base-content/60"
							on:click={handleResendPin}
							disabled={isLoading}
						>
							Didn't get the code? Resend
						</button>
					</div>
				</form>
			{:else if isLogin}
				<!-- Login Form -->
				<form on:submit={handleLogin} class="space-y-4">
					<div class="form-control">
						<label class="label" for="login-email">
							<span class="label-text">Email</span>
						</label>
						<input
							id="login-email"
							type="email"
							placeholder="your@email.com"
							class="input input-bordered w-full box-border"
							bind:value={loginData.email}
							disabled={isLoading}
							required
						/>
					</div>

					<div class="form-control">
						<label class="label" for="login-password">
							<span class="label-text">Password</span>
						</label>
						<input
							id="login-password"
							type="password"
							placeholder="••••••••"
							class="input input-bordered w-full box-border"
							bind:value={loginData.password}
							disabled={isLoading}
							required
						/>
					</div>

					<div class="form-control mt-6">
						<button type="submit" class="btn btn-primary w-full" disabled={isLoading}>
							{#if isLoading}
								<span class="loading loading-spinner"></span>
								Signing in...
							{:else}
								Sign In
							{/if}
						</button>
					</div>
				</form>
			{:else}
				<!-- Signup Form -->
				<form on:submit={handleSignup} class="space-y-4">
					<div class="form-control">
						<label class="label" for="signup-email">
							<span class="label-text">Email</span>
						</label>
						<input
							id="signup-email"
							type="email"
							placeholder="your@email.com"
							class="input input-bordered w-full box-border"
							bind:value={signupData.email}
							disabled={isLoading}
							required
						/>
					</div>

					<div class="form-control">
						<label class="label" for="signup-password">
							<span class="label-text">Password</span>
						</label>
						<input
							id="signup-password"
							type="password"
							placeholder="••••••••"
							class="input input-bordered w-full box-border"
							bind:value={signupData.password}
							disabled={isLoading}
							required
						/>
					</div>

					<div class="form-control">
						<label class="label" for="signup-confirm">
							<span class="label-text">Confirm Password</span>
						</label>
						<input
							id="signup-confirm"
							type="password"
							placeholder="••••••••"
							class="input input-bordered w-full box-border"
							bind:value={signupData.confirmPassword}
							disabled={isLoading}
							required
						/>
					</div>

					<div class="form-control mt-6">
						<button type="submit" class="btn btn-primary w-full" disabled={isLoading}>
							{#if isLoading}
								<span class="loading loading-spinner"></span>
								Creating Account...
							{:else}
								Create Account
							{/if}
						</button>
					</div>
				</form>
			{/if}

			<!-- Toggle Form -->
			{#if !awaitingPin}
				<div class="text-center mt-6">
					<p class="text-sm text-base-content/60">
						{isLogin ? "Don't have an account?" : 'Already have an account?'}
						<button
							on:click={toggleForm}
							class="btn btn-sm btn-outline text-base-content/60 font-semibold ml-1"
							disabled={isLoading}
						>
							{isLogin ? 'Sign up' : 'Sign in'}
						</button>
					</p>
				</div>
			{/if}
		</div>
	</div>
</div>
