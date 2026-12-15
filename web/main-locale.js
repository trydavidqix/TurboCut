// Translate authored UI copy before inserting variable values such as video titles or creator names.
(() => {
  const language = window.TurboCutLocale?.language === "en" ? "en" : "pt-BR";
  const dictionary = { ...window.TurboCutMessages, ...window.TurboCutMainPT };
  const active = language === "pt-BR";
  const messages = new WeakMap(), templates = new WeakMap();
  const slot = /⟦(\d+)⟧/g;
  const htmlPart = /<(?:[A-Za-z/!][^<>"']*(?:(?:"[^"]*"|'[^']*')[^<>"']*)*)>|[^<]+/gs;
  const attribute = /(\b(?:aria-label|alt|placeholder|title|data-l)=)(["'])(.*?)\2/gs;
  const key = value => value.trim().replace(/\s+/g, " ");
  const encode = value => value.replace(/[&<>"']/g, ch =>
    ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"})[ch]);
  function localize(value, escape = false) {
    const translated = dictionary[key(value)];
    if (typeof translated !== "string") return value;
    return value.replace(/\S(?:[\s\S]*\S)?/, () => escape ? encode(translated) : translated);
  }
  function fill(strings, values, html = false) {
    if (!active) return String.raw({raw: strings}, ...values);
    const cache = html ? templates : messages;
    let translated = cache.get(strings);
    if (translated === undefined) {
      const source = strings.map((s, i) => i ? `⟦${i - 1}⟧${s}` : s).join("");
      translated = html ? source.replace(htmlPart, part => part.startsWith("<")
        ? part.replace(attribute, (_, name, quote, value) => name + quote + localize(value, true) + quote)
        : localize(part, true)) : localize(source);
      if (html && !source.includes("<")) {
        translated = source.replace(attribute, (_, name, quote, value) => name + quote + localize(value, true) + quote);
      }
      cache.set(strings, translated);
    }
    return translated.replace(slot, (_, i) => Number(i) < values.length ? String(values[i]) : _);
  }
  document.documentElement.lang = language;
  if (active) {
    document.querySelectorAll("body [aria-label]").forEach(node => {
      const original = node.getAttribute("aria-label");
      node.setAttribute("aria-label", localize(original));
    });
  }
  window.TurboCutMainLocale = Object.freeze({
    language,
    text: value => active && typeof value === "string" ? localize(value) : value,
    phrase: (strings, ...values) => fill(strings, values),
    html: (strings, ...values) => fill(strings, values, true),
  });
})();
