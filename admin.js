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

const picker = $('#picker');
const source = $('#source');
let selected, localURL;

function picture(url, label){
  const image = new Image();
  image.referrerPolicy = 'no-referrer';
  image.loading = 'lazy';
  image.alt = label;
  image.src = url;
  return image;
}

function preview(url){
  $('#publish').hidden = true;
  $('#prepare').disabled = true;
  const image = $('#preview');
  image.hidden = true;
  image.removeAttribute('src');
  if(!url) return;
  image.onload = () => {
    image.hidden = false;
    $('#prepare').disabled = false;
  };
  image.onerror = () => { $('#hint').textContent = 'Image unavailable. Check the URL or file.'; };
  image.src = url;
}

function releaseFile(){
  if(localURL) URL.revokeObjectURL(localURL);
  localURL = null;
}

function choose(url){
  releaseFile();
  $('#file').value = '';
  source.value = url;
  preview(url);
}

function edit(movie){
  selected = movie;
  choose('');
  $('#picked').textContent = movie.title + (movie.year ? ' · '+movie.year : '');
  $('#lookup').href = 'https://www.themoviedb.org/search/movie?query='+encodeURIComponent(movie.title);
  const options = (movie.poster_options || []).filter(o => o.url !== movie.poster);
  $('#hint').textContent = options.length ? 'Select a cover and check the title and year.' : 'No other cached covers. Search TMDB or supply your own image.';
  const choices = $('#choices');
  choices.replaceChildren();
  if(hasPoster(movie)) choices.append(picture(movie.poster, 'Current poster'));
  for(const option of options){
    const button = document.createElement('button');
    button.append(picture(option.url, ''), option.title+' '+option.year);
    button.onclick = () => {
      choose(option.url);
      source.scrollIntoView({block:'center'});
    };
    choices.append(button);
  }
  picker.showModal();
  picker.scrollTop = 0;
}

$('#closePicker').onclick = () => picker.close();
picker.onclose = releaseFile;
source.oninput = () => {
  releaseFile();
  $('#file').value = '';
  const url = source.value.trim();
  preview(/^(https:\/\/|posters\/)/.test(url) ? url : '');
};
$('#file').onchange = event => {
  releaseFile();
  const file = event.target.files[0];
  if(!file || !/^[\w.-]+\.(jpe?g|png|webp)$/i.test(file.name)){
    choose('');
    $('#hint').textContent = 'Choose a simple filename like film-2025.jpg.';
    return;
  }
  localURL = URL.createObjectURL(file);
  source.value = 'posters/'+file.name;
  preview(localURL);
};
$('#prepare').onclick = async () => {
  const {title, year, watched_date, poster} = selected;
  const output = $('#change');
  output.value = JSON.stringify({title, year, watched_date, poster, replacement:source.value.trim()});
  $('#publish').hidden = false;
  try{
    await navigator.clipboard.writeText(output.value);
    $('#message').textContent = 'Change copied. Confirm on GitHub to publish.';
  }catch{
    output.select();
    $('#message').textContent = 'Copy the selected change before continuing.';
  }
  $('#publish').scrollIntoView({block:'nearest'});
};

function hasPoster(movie){
  return movie.poster && movie.poster !== 'N/A';
}

async function manage(){
  const response = await fetch('data/movies.json',{cache:'no-store'});
  if(!response.ok) throw new Error();
  const films = await response.json();
  const count = films.filter(hasPoster).length;
  $('#coverage').textContent = count+' of '+films.length+' posters · '+(films.length-count)+' missing';
  $('progress').max = films.length || 1;
  $('progress').value = count;
  function render(){
    const gallery = $('#gallery');
    gallery.replaceChildren();
    for(const movie of films){
      if($('#missing').checked && hasPoster(movie)) continue;
      if(!movie.title.toLowerCase().includes($('#find').value.trim().toLowerCase())) continue;
      const button = document.createElement('button');
      const tile = document.createElement('span');
      if(hasPoster(movie)) tile.append(picture(movie.poster,'Current poster'));
      else tile.textContent = '+';
      button.append(tile, movie.title, movie.year ? ' · '+movie.year : '');
      button.onclick = () => edit(movie);
      gallery.append(button);
    }
    if(!gallery.childElementCount) gallery.textContent = 'No films match this filter.';
  }
  $('#find').oninput = $('#missing').onchange = render;
  render();
}
manage().catch(() => { $('#coverage').textContent = 'Unable to load the catalog. Reload to retry.'; });
