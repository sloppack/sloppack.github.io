'use strict';
const search = document.querySelector('input[type=search]');
const category = document.querySelector('#category');
if (search && category) {
  const filter = () => {
    let count = 0;
    for (const card of document.querySelectorAll('article')) {
      card.hidden = (category.value !== 'all' && !card.dataset.categories.split(' ').includes(category.value))
        || !card.textContent.toLowerCase().includes(search.value.trim().toLowerCase());
      if (!card.hidden) count++;
    }
    document.querySelector('small').textContent = count;
    document.querySelector('#empty').hidden = count !== 0;
  };
  const restore = () => {
    const key = location.hash.slice(1);
    category.value = Array.from(category.options).some(o => o.value === key) ? key : 'all';
    filter();
  };
  search.oninput = filter;
  category.onchange = () => {
    history.replaceState(null, '', location.pathname + (category.value === 'all' ? '' : '#' + category.value));
    filter();
  };
  window.addEventListener('hashchange', restore);
  restore();
}
document.querySelector('#language').onchange = event => {
  const url = new URL(event.target.value, location.origin);
  if (url.origin === location.origin) {
    if (category && category.value !== 'all') url.hash = category.value;
    location.assign(url.href);
  }
};
for (const frame of document.querySelectorAll('.frame')) {
  const dialog = frame.nextElementSibling;
  frame.onclick = () => dialog.showModal();
  dialog.onclick = () => dialog.close();
}
// Screenshots: drag the strip sideways with the mouse (touch and wheels scroll it already).
// A drag of more than a few pixels does not open the screenshot.
for (const shots of document.querySelectorAll('.carousel .shots')) {
  let start = null, dragged = false;
  shots.addEventListener('pointerdown', event => {
    dragged = false;
    if (event.pointerType === 'mouse' && event.button === 0) start = {x: event.clientX, left: shots.scrollLeft, id: event.pointerId};
  });
  shots.addEventListener('pointermove', event => {
    if (!start || event.pointerId !== start.id) return;
    const dx = event.clientX - start.x;
    if (!dragged && Math.abs(dx) < 6) return;
    if (!dragged) {
      dragged = true;
      shots.setPointerCapture(start.id);
      shots.classList.add('dragging');
    }
    shots.scrollLeft = start.left - dx;
  });
  const stop = () => {
    if (!start) return;
    start = null;
    shots.classList.remove('dragging');
  };
  shots.addEventListener('pointerup', stop);
  shots.addEventListener('pointercancel', stop);
  shots.addEventListener('lostpointercapture', stop);
  shots.addEventListener('click', event => {
    if (dragged) {
      event.preventDefault();
      event.stopPropagation();
      dragged = false;
    }
  }, true);
  shots.addEventListener('dragstart', event => event.preventDefault());
}
for (const button of document.querySelectorAll('[data-copy]')) {
  const label = button.textContent;
  button.onclick = async () => {
    try {
      await navigator.clipboard.writeText(button.dataset.copy);
      button.textContent = document.body.dataset.copied + ' ✓';
      setTimeout(() => button.textContent = label, 1800);
    } catch {
      prompt(label, button.dataset.copy);
    }
  };
}
const commands = document.querySelector('.commands');
if (commands) {
  document.addEventListener('click', event => {
    if (!commands.contains(event.target)) commands.open = false;
  });
  document.addEventListener('keydown', event => {
    if (commands.open && event.key === 'Escape') {
      commands.open = false;
      commands.querySelector('summary').focus();
    }
  });
}
