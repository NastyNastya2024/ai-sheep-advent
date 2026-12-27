let count = 0;
let total = 0;

const form = document.getElementById('form');
const book = document.getElementById('book');
const quantityInput = document.getElementById('quantity');
const error = document.getElementById('error');

function render() {
  document.getElementById('count').textContent = String(count);
  document.getElementById('total').textContent = String(total);
}

form.addEventListener('submit', function (event) {
  event.preventDefault();
  const quantity = quantityInput.value;
  const price = Number(book.value);

  if (!Number.isInteger(Number(quantity)) || Number(quantity) < 1) {
    error.textContent = 'Введите целое количество от 1.';
    return;
  }

  error.textContent = '';
  count = count + quantity;
  total = total + price * Number(quantity);
  render();
});

document.getElementById('reset').addEventListener('click', function () {
  count = 0;
  total = 0;
  error.textContent = '';
  render();
});
