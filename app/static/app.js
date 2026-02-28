(function () {
  function getCookie(name) {
    const value = `; ${document.cookie}`;
    const parts = value.split(`; ${name}=`);
    if (parts.length === 2) return parts.pop().split(';').shift();
    return null;
  }

  const cookieToken = getCookie('cachelens_token');
  const localToken = window.localStorage.getItem('cachelens_token');

  if (cookieToken && !localToken) {
    window.localStorage.setItem('cachelens_token', cookieToken);
  }
  if (!cookieToken && localToken) {
    document.cookie = `cachelens_token=${localToken}; path=/; max-age=31536000; samesite=lax`;
  }
})();