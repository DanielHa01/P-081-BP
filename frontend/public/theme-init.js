(function () {
  var preference = 'system';
  try {
    var saved = localStorage.getItem('gsm08.theme');
    if (saved === 'light' || saved === 'dark' || saved === 'system') preference = saved;
  } catch { /* Storage can be disabled. */ }
  var dark = preference === 'dark' || (preference === 'system' && window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches);
  document.documentElement.dataset.theme = dark ? 'dark' : 'light';
})();
