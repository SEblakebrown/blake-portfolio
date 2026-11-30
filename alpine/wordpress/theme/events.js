document.addEventListener('click', event => {
  const link = event.target.closest('.single_add_to_cart_button,.add_to_cart_button,.hero .button');
  if (link) (window.dataLayer ||= []).push({event: 'alpine_cta_click', label: link.textContent.trim()});
});
if (document.body.classList.contains('woocommerce-order-received')) (window.dataLayer ||= []).push({event:'alpine_test_checkout_view'});
