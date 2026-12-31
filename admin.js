'use strict';

const $ = selector => document.querySelector(selector);

function bindHelper(){
  const form = $('#movieHelper');
  const output = $('#record');
  const today = new Date();
  form.elements.watched_date.value = new Date(today - today.getTimezoneOffset()*60000).toISOString().slice(0,10);
  form.oninput = () => { $('#submission').hidden = true; };
  form.onsubmit = async event => {
    event.preventDefault();
    const movie = {};
    for(const [name, raw] of new FormData(form)){
      const value = raw.trim();
      if(!value || name === 'blog') continue;
      if(['year','rating'].includes(name)) movie[name] = Number(value);
      else if(['director','genres','tags'].includes(name)) movie[name] = value.split(',').map(item => item.trim()).filter(Boolean);
      else movie[name] = value;
    }
    if(form.elements.blog.checked) movie.blog = {enabled:true, body:movie.notes || ''};
    output.value = JSON.stringify(movie);
    $('#submission').hidden = false;
    try {
      await navigator.clipboard.writeText(output.value);
      $('#copyStatus').textContent = 'Movie copied. Open GitHub to finish.';
    } catch {
      output.select();
      $('#copyStatus').textContent = 'Copy the selected movie before opening GitHub.';
    }
    $('#submission').scrollIntoView({block:'nearest'});
  };
}

bindHelper();
