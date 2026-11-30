const bag = document.querySelector('[data-cart]');
bag.addEventListener('click', async event => {
  if (event.ctrlKey || event.metaKey) return;
  event.preventDefault();
  try {
    const response = await fetch(bag.href + '.js');
    if (!response.ok) throw Error();
    const cart = await response.json();
    const list = document.querySelector('#bag-items');
    list.replaceChildren();
    for (const item of cart.items) {
      const row = document.createElement('p');
      row.textContent = item.quantity + ' × ' + item.title;
      list.append(row);
    }
    if (!cart.items.length) list.textContent = 'Your bag is empty.';
    document.querySelector('#drawer').showModal();
  } catch { location.assign(bag.href); }
});
