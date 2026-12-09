const authForm = document.querySelector('#authForm');
if (authForm) authForm.addEventListener('submit', async event => {
  event.preventDefault();
  const form = new FormData(authForm);
  const isRegister = location.pathname === '/register';
  const payload = Object.fromEntries(form.entries());
  const message = document.querySelector('#authMessage');
  const button = authForm.querySelector('button[type="submit"]');
  button.disabled = true; button.textContent = 'One moment…'; message.textContent = '';
  try {
    const response = await fetch(isRegister ? '/api/auth/register' : '/api/auth/login', {
      method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify(payload)
    });
    const result = await response.json();
    if (!response.ok) throw new Error(result.error || 'Something went wrong. Please try again.');
    const next = new URLSearchParams(location.search).get('next');
    location.href = next || result.redirect || '/';
  } catch (error) {
    message.textContent = error.message;
    button.disabled = false;
    button.innerHTML = isRegister ? 'Create my account <span>↗</span>' : 'Sign in <span>↗</span>';
  }
});
