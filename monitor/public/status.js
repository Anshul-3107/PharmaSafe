const state = document.querySelector('#state');
const detail = document.querySelector('#detail');
fetch('/api/status', { cache: 'no-store' })
  .then(response => response.json())
  .then(({ configured }) => {
    state.textContent = configured ? 'Endpoint configured' : 'Setup pending';
    if (configured) state.classList.add('ready');
    detail.textContent = configured
      ? 'Ready for scheduled requests. Confirm the five-minute job is enabled in your scheduler.'
      : 'Set the backend URL and scheduler secret on Vercel, then redeploy.';
  })
  .catch(() => {
    state.textContent = 'Configuration unavailable';
    detail.textContent = 'Unable to reach the monitor. Reload to try again.';
  });
