'use strict';

/**
 * Zero-dependency offline DOM harness for testing bundled Study Shell HTML
 * (real katex.min.js + real study-engine.js + relocated fragment <script> blocks).
 */
const fs = require('fs');
const vm = require('vm');

const VOID_TAGS = new Set([
  'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input',
  'link', 'meta', 'param', 'source', 'track', 'wbr',
]);
const INLINE_TAGS = new Set(['SPAN', 'STRONG', 'EM', 'A', 'CODE', 'LABEL', 'B', 'I']);

function isInlineElement(el) {
  return (
    INLINE_TAGS.has(el.tagName) &&
    !el.classList.contains('tex-block') &&
    !el.classList.contains('math-overflow-x')
  );
}

function decodeEntities(str) {
  return str
    .replace(/&lt;/g, '<')
    .replace(/&gt;/g, '>')
    .replace(/&quot;/g, '"')
    .replace(/&#39;/g, "'")
    .replace(/&amp;/g, '&');
}

function camelToKebab(prop) {
  return prop.replace(/[A-Z]/g, m => '-' + m.toLowerCase());
}

function matchesSimple(el, simple) {
  if (!el || el.nodeType !== 1) return false;
  let rest = simple.trim();
  if (!rest) return false;

  // Attribute selectors [name] or [name="val"] or [name^="val"]
  const attrRe = /\[([a-zA-Z0-9_-]+)(?:(\^?=)["']?([^"'\]]*)["']?)?\]/g;
  const attrChecks = [];
  rest = rest.replace(attrRe, (_, name, op, val) => {
    attrChecks.push({ name: name.toLowerCase(), op, val });
    return '';
  });

  // Pseudo :not(...)
  const notRe = /:not\(([^)]+)\)/g;
  const notChecks = [];
  rest = rest.replace(notRe, (_, inner) => {
    notChecks.push(inner);
    return '';
  });

  // Parse tag, #id, .class tokens
  const tokens = rest.match(/(?:^[a-zA-Z0-9_-]+|[#.][a-zA-Z0-9_-]+)/g) || [];
  for (const tok of tokens) {
    if (tok.startsWith('#')) {
      if (el.id !== tok.slice(1)) return false;
    } else if (tok.startsWith('.')) {
      if (!el.classList.contains(tok.slice(1))) return false;
    } else {
      if (el.tagName !== tok.toUpperCase()) return false;
    }
  }

  for (const chk of attrChecks) {
    const raw = el.getAttribute(chk.name);
    if (raw === null) return false;
    if (chk.op === '=' && raw !== chk.val) return false;
    if (chk.op === '^=' && !raw.startsWith(chk.val)) return false;
  }

  for (const inner of notChecks) {
    if (matchesSimple(el, inner)) return false;
  }

  return true;
}

function matchesSelector(el, selector) {
  const groups = selector.split(',').map(s => s.trim()).filter(Boolean);
  for (const group of groups) {
    const parts = group.split(/\s+/).filter(Boolean);
    if (parts.length === 0) continue;
    let cur = el;
    let idx = parts.length - 1;
    if (!matchesSimple(cur, parts[idx])) continue;
    idx -= 1;
    let ok = true;
    while (idx >= 0) {
      if (parts[idx] === '>') {
        idx -= 1;
        cur = cur.parentElement;
        if (!cur || !matchesSimple(cur, parts[idx])) {
          ok = false;
          break;
        }
        idx -= 1;
      } else {
        let p = cur.parentElement;
        while (p && !matchesSimple(p, parts[idx])) {
          p = p.parentElement;
        }
        if (!p) {
          ok = false;
          break;
        }
        cur = p;
        idx -= 1;
      }
    }
    if (ok) return true;
  }
  return false;
}

class FakeClassList {
  constructor(el) {
    this._el = el;
  }
  _list() {
    const raw = this._el._attrs.get('class') || '';
    return raw.trim() ? raw.trim().split(/\s+/) : [];
  }
  _save(arr) {
    this._el._attrs.set('class', arr.join(' '));
  }
  contains(cls) {
    return this._list().includes(cls);
  }
  add(...names) {
    const arr = this._list();
    for (const n of names) {
      if (n && !arr.includes(n)) arr.push(n);
    }
    this._save(arr);
  }
  remove(...names) {
    const removeSet = new Set(names);
    this._save(this._list().filter(c => !removeSet.has(c)));
  }
  toggle(name, force) {
    const has = this.contains(name);
    const shouldHave = force !== undefined ? Boolean(force) : !has;
    if (shouldHave && !has) this.add(name);
    if (!shouldHave && has) this.remove(name);
    return shouldHave;
  }
}

class FakeNode {
  constructor(nodeType) {
    this.nodeType = nodeType;
    this.parentNode = null;
    this.childNodes = [];
  }
  get parentElement() {
    return this.parentNode && this.parentNode.nodeType === 1 ? this.parentNode : null;
  }
  get children() {
    return this.childNodes.filter(n => n.nodeType === 1);
  }
  get nextElementSibling() {
    if (!this.parentNode) return null;
    const sibs = this.parentNode.children;
    const i = sibs.indexOf(this);
    return i >= 0 && i + 1 < sibs.length ? sibs[i + 1] : null;
  }
  appendChild(node) {
    if (node.nodeType === 11) {
      const kids = node.childNodes.slice();
      for (const k of kids) this.appendChild(k);
      return node;
    }
    if (node.parentNode) {
      const i = node.parentNode.childNodes.indexOf(node);
      if (i >= 0) node.parentNode.childNodes.splice(i, 1);
    }
    node.parentNode = this;
    this.childNodes.push(node);
    return node;
  }
  removeChild(node) {
    const i = this.childNodes.indexOf(node);
    if (i >= 0) {
      this.childNodes.splice(i, 1);
      node.parentNode = null;
    }
    return node;
  }
}

class FakeText extends FakeNode {
  constructor(text) {
    super(3);
    this.nodeValue = String(text);
  }
  get textContent() {
    return this.nodeValue;
  }
  set textContent(v) {
    this.nodeValue = String(v);
  }
}

class FakeFragment extends FakeNode {
  constructor() {
    super(11);
  }
}

class FakeElement extends FakeNode {
  constructor(tagName, ownerDocument) {
    super(1);
    this.tagName = tagName.toUpperCase();
    this.ownerDocument = ownerDocument;
    this._attrs = new Map();
    this._listeners = new Map();
    this.style = { fontSize: '' };
    this.open = false;
    this.value = '';
    this.classList = new FakeClassList(this);
    const self = this;
    this.dataset = new Proxy({}, {
      get(_, prop) {
        if (typeof prop !== 'string') return undefined;
        const val = self._attrs.get('data-' + camelToKebab(prop));
        return val === undefined ? undefined : val;
      },
      set(_, prop, val) {
        self._attrs.set('data-' + camelToKebab(prop), String(val));
        return true;
      },
      deleteProperty(_, prop) {
        self._attrs.delete('data-' + camelToKebab(prop));
        return true;
      },
    });
  }
  get id() {
    return this._attrs.get('id') || '';
  }
  set id(v) {
    this._attrs.set('id', String(v));
  }
  get className() {
    return this._attrs.get('class') || '';
  }
  set className(v) {
    this._attrs.set('class', String(v));
  }
  get lang() {
    return this._attrs.get('lang') || '';
  }
  set lang(v) {
    this._attrs.set('lang', String(v));
  }
  getAttribute(name) {
    const v = this._attrs.get(name.toLowerCase());
    return v === undefined ? null : v;
  }
  setAttribute(name, val) {
    this._attrs.set(name.toLowerCase(), String(val));
  }
  hasAttribute(name) {
    return this._attrs.has(name.toLowerCase());
  }
  get textContent() {
    return this.childNodes.map(n => n.textContent).join('');
  }
  set textContent(val) {
    this.childNodes = [];
    if (val !== '' && val !== null && val !== undefined) {
      this.appendChild(new FakeText(String(val)));
    }
  }
  get innerHTML() {
    return this.childNodes.map(serializeNode).join('');
  }
  set innerHTML(markup) {
    this.childNodes = [];
    if (markup) {
      parseHtmlInto(String(markup), this, this.ownerDocument);
    }
  }
  matches(selector) {
    return matchesSelector(this, selector);
  }
  closest(selector) {
    let cur = this;
    while (cur && cur.nodeType === 1) {
      if (matchesSelector(cur, selector)) return cur;
      cur = cur.parentElement;
    }
    return null;
  }
  querySelectorAll(selector) {
    const out = [];
    const walk = node => {
      for (const child of node.children) {
        if (matchesSelector(child, selector)) out.push(child);
        walk(child);
      }
    };
    walk(this);
    return out;
  }
  querySelector(selector) {
    return this.querySelectorAll(selector)[0] || null;
  }
  addEventListener(type, fn) {
    if (!this._listeners.has(type)) this._listeners.set(type, []);
    this._listeners.get(type).push(fn);
  }
  dispatchEvent(ev) {
    const fns = this._listeners.get(ev.type) || [];
    for (const fn of fns) fn(ev);
    return true;
  }
  click() {
    const onclick = this.getAttribute('onclick');
    if (onclick && this.ownerDocument._window) {
      const fn = vm.runInContext(
        `(function () { ${onclick} })`,
        this.ownerDocument._window
      );
      fn.call(this);
    }
    this.dispatchEvent({ type: 'click', target: this });
  }
  get offsetParent() {
    let cur = this;
    while (cur && cur.nodeType === 1) {
      if (
        cur.classList.contains('hidden') ||
        cur.classList.contains('hidden-by-search') ||
        cur.classList.contains('hidden-by-filter') ||
        cur.classList.contains('ans-hidden') ||
        (cur.classList.contains('tab-panel') && !cur.classList.contains('active'))
      ) {
        return null;
      }
      cur = cur.parentElement;
    }
    return this.ownerDocument.body;
  }
  get clientWidth() {
    if (typeof this._mockClientWidth === 'number') return this._mockClientWidth;
    if (this.ownerDocument._layoutHook) {
      const w = this.ownerDocument._layoutHook.clientWidth(this);
      if (typeof w === 'number') return w;
    }
    if (isInlineElement(this)) return 0;
    return 320;
  }
  getBoundingClientRect() {
    if (this.ownerDocument._layoutHook) {
      const w = this.ownerDocument._layoutHook.rectWidth(this);
      if (typeof w === 'number') return { width: w, height: 24, top: 0, left: 0 };
    }
    return { width: 100, height: 24, top: 0, left: 0 };
  }
}

function serializeNode(node) {
  if (node.nodeType === 3) return node.nodeValue;
  if (node.nodeType === 1) {
    const tag = node.tagName.toLowerCase();
    let attrs = '';
    for (const [k, v] of node._attrs.entries()) {
      attrs += ` ${k}="${v.replace(/"/g, '&quot;')}"`;
    }
    if (VOID_TAGS.has(tag)) return `<${tag}${attrs}>`;
    return `<${tag}${attrs}>${node.innerHTML}</${tag}>`;
  }
  return '';
}

function parseAttributes(attrStr) {
  const attrs = [];
  const re = /([a-zA-Z0-9_:-]+)(?:\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s"'=<>`]+)))?/g;
  let m;
  while ((m = re.exec(attrStr)) !== null) {
    const val = m[2] !== undefined ? m[2] : m[3] !== undefined ? m[3] : m[4] !== undefined ? m[4] : '';
    attrs.push([m[1].toLowerCase(), decodeEntities(val)]);
  }
  return attrs;
}

function parseHtmlInto(markup, root, doc) {
  const stack = [root];
  const tokenRe = /<!--[\s\S]*?-->|<\/([a-zA-Z0-9-]+)\s*>|<([a-zA-Z0-9-]+)((?:\s+[^<>]*?)?)\s*(\/?)>|([^<]+)/g;
  let m;
  let i = 0;
  while (i < markup.length) {
    tokenRe.lastIndex = i;
    m = tokenRe.exec(markup);
    if (!m || m.index !== i) {
      stack[stack.length - 1].appendChild(new FakeText(markup[i]));
      i += 1;
      continue;
    }
    i = tokenRe.lastIndex;
    const [full, closeTag, openTag, attrStr, selfClose, text] = m;
    if (full.startsWith('<!--')) continue;
    if (text !== undefined) {
      stack[stack.length - 1].appendChild(new FakeText(decodeEntities(text)));
      continue;
    }
    if (closeTag) {
      const target = closeTag.toUpperCase();
      for (let k = stack.length - 1; k >= 1; k--) {
        if (stack[k].tagName === target) {
          stack.length = k;
          break;
        }
      }
      continue;
    }
    if (openTag) {
      const tagLower = openTag.toLowerCase();
      const el = new FakeElement(tagLower, doc);
      for (const [k, v] of parseAttributes(attrStr || '')) {
        el.setAttribute(k, v);
      }
      stack[stack.length - 1].appendChild(el);
      if (tagLower === 'script' || tagLower === 'style') {
        const closeRe = new RegExp(`</${tagLower}\\s*>`, 'i');
        const tail = markup.slice(i);
        const cm = closeRe.exec(tail);
        if (cm) {
          el.appendChild(new FakeText(tail.slice(0, cm.index)));
          i += cm.index + cm[0].length;
        }
        continue;
      }
      if (!selfClose && !VOID_TAGS.has(tagLower)) {
        stack.push(el);
      }
    }
  }
}

function loadBuiltHtml(htmlPath, options = {}) {
  const rawHtml = fs.readFileSync(htmlPath, 'utf8');
  const htmlMatch = rawHtml.match(/<html\b([^>]*)>/i);
  const bodyMatch = rawHtml.match(/<body\b[^>]*>([\s\S]*?)<\/body>/i);

  const doc = {
    compatMode: 'CSS1Compat',
    _listeners: new Map(),
    _layoutHook: options.layoutHook || null,
    _window: null,
    documentElement: null,
    body: null,
    createElement(tag) {
      return new FakeElement(tag, doc);
    },
    createElementNS(_ns, tag) {
      return new FakeElement(tag, doc);
    },
    createTextNode(t) {
      return new FakeText(t);
    },
    createDocumentFragment() {
      return new FakeFragment();
    },
    getElementById(id) {
      return doc.body.querySelector('#' + id);
    },
    querySelector(sel) {
      return doc.body.querySelector(sel);
    },
    querySelectorAll(sel) {
      return doc.body.querySelectorAll(sel);
    },
    addEventListener(type, fn) {
      if (!doc._listeners.has(type)) doc._listeners.set(type, []);
      doc._listeners.get(type).push(fn);
    },
    dispatchEvent(ev) {
      const fns = doc._listeners.get(ev.type) || [];
      for (const fn of fns) fn(ev);
      return true;
    },
  };

  doc.documentElement = new FakeElement('html', doc);
  if (htmlMatch) {
    for (const [k, v] of parseAttributes(htmlMatch[1])) {
      doc.documentElement.setAttribute(k, v);
    }
  }
  doc.body = new FakeElement('body', doc);
  doc.documentElement.appendChild(doc.body);
  if (bodyMatch) {
    parseHtmlInto(bodyMatch[1], doc.body, doc);
  }

  class FakeCustomEvent {
    constructor(type, init = {}) {
      this.type = type;
      this.detail = init.detail !== undefined ? init.detail : null;
    }
  }

  const sandbox = {
    console,
    document: doc,
    CustomEvent: FakeCustomEvent,
    requestAnimationFrame(cb) {
      cb(0);
      return 1;
    },
    getComputedStyle(el) {
      return {
        display: isInlineElement(el) ? 'inline' : 'block',
        paddingLeft: '0px',
        paddingRight: '0px',
      };
    },
    addEventListener() {},
    print() {},
  };
  sandbox.window = sandbox;
  sandbox.self = sandbox;
  sandbox.globalThis = sandbox;
  const ctx = vm.createContext(sandbox);
  doc._window = ctx;

  const execTypes = new Set([
    '',
    'text/javascript',
    'application/javascript',
    'text/ecmascript',
    'application/ecmascript',
    'module',
  ]);
  const scripts = doc.body.querySelectorAll('script');
  for (const s of scripts) {
    const type = (s.getAttribute('type') || '').split(';')[0].trim().toLowerCase();
    if (!execTypes.has(type)) continue;
    vm.runInContext(s.textContent, ctx);
  }

  doc.dispatchEvent({ type: 'DOMContentLoaded' });
  return { window: ctx, document: doc };
}

module.exports = { loadBuiltHtml };
