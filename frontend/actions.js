// ينفذ data-onclick / data-onchange بدون أوامر مضمنة (متوافق مع CSP)
function openDetectionFile() { document.getElementById('detectionFile').click(); }
(() => {
  const run = (event, attribute) => {
    const element = event.target.closest(`[${attribute}]`);
    if (!element) return;
    const match = element.getAttribute(attribute).match(/^(\w+)\((?:'([^']*)'|(\d+))?\)$/);
    if (!match || typeof window[match[1]] !== 'function') return;
    const [, name, text, number] = match;
    if (text !== undefined) window[name](text);
    else if (number !== undefined) window[name](Number(number));
    else window[name]();
  };
  document.addEventListener('click', (event) => run(event, 'data-onclick'));
  document.addEventListener('change', (event) => run(event, 'data-onchange'));
})();
