document.querySelectorAll('img[data-fallback]').forEach((image) => {
  const fallback = () => {
    image.removeEventListener('error', fallback);
    image.src = image.dataset.fallback;
  };
  image.addEventListener('error', fallback);
  if (image.complete && image.naturalWidth === 0) fallback();
});

document.querySelectorAll('form[data-confirm]').forEach((form) => {
  form.addEventListener('submit', (event) => {
    if (!window.confirm(form.dataset.confirm)) event.preventDefault();
  });
});
