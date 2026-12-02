(function () {
  const FLOOR_SCALES = ['1.05em', '0.98em', '0.94em', '0.92em'];
  const EMERGENCY_FLOOR_SCALES = ['0.88em', '0.85em', '0.82em'];

  function isBreakBoundaryBase(baseEl) {
    const children = baseEl.children;
    for (let i = children.length - 1; i >= 0; i--) {
      const c = children[i];
      if (c.classList.contains('mspace') || c.classList.contains('katex-strut')) continue;
      return c.classList.contains('mrel');
    }
    return false;
  }

  function groupMathSegments(container) {
    const katexHtml = container.querySelector('.katex-html');
    if (!katexHtml) return;
    const bases = Array.from(katexHtml.children).filter(
      el => el.classList.contains('katex-base') || el.classList.contains('base')
    );
    if (bases.length <= 1) return;

    const frag = document.createDocumentFragment();
    let seg = document.createElement('span');
    seg.className = 'math-seg';

    bases.forEach((b, idx) => {
      seg.appendChild(b);
      if (isBreakBoundaryBase(b) && idx < bases.length - 1) {
        frag.appendChild(seg);
        seg = document.createElement('span');
        seg.className = 'math-seg';
      }
    });
    if (seg.childNodes.length > 0) {
      frag.appendChild(seg);
    }
    katexHtml.innerHTML = '';
    katexHtml.appendChild(frag);
  }

  function collectMathNodes(root) {
    const scope = root && typeof root.querySelectorAll === 'function' ? root : document;
    const found = [];
    if (scope !== document && typeof scope.matches === 'function' && scope.matches('.tex, .tex-block')) {
      found.push(scope);
    }
    scope.querySelectorAll('.tex, .tex-block').forEach(el => {
      if (!el.closest('.katex')) found.push(el);
    });
    return found;
  }

  function renderMath(root, opts) {
    const options = opts || {};
    let renderedCount = 0;
    collectMathNodes(root).forEach(el => {
      if (el.dataset.rendered && el.querySelector('.katex')) return;
      const raw = el.textContent.trim();
      el.dataset.latex = raw;
      const tex = el.classList.contains('tex-block') ? '\\displaystyle ' + raw : raw;
      try {
        katex.render(tex, el, { displayMode: false, throwOnError: false, strict: false });
        groupMathSegments(el);
        el.dataset.rendered = '1';
        renderedCount += 1;
      } catch (err) {
        console.error('KaTeX error:', raw, err);
      }
    });
    if (options.reflow) reflowMath(root);
    return renderedCount;
  }

  function findConstrainingContainer(el) {
    if (el.classList.contains('formula-block') || el.classList.contains('tex-block')) {
      const ownStyle = getComputedStyle(el);
      if (ownStyle.display !== 'inline' && el.clientWidth > 0) return el;
    }
    let cur = el.parentElement;
    while (cur && cur !== document.documentElement) {
      const st = getComputedStyle(cur);
      if (st.display !== 'inline' && cur.clientWidth > 0) return cur;
      cur = cur.parentElement;
    }
    return el.parentElement;
  }

  function reflowMath(root) {
    const targets = collectMathNodes(root);
    const scrollHosts = new Set();
    const overflowingHosts = new Set();

    targets.forEach(el => {
      const scrollHost = el.closest('.formula-block') || (el.classList.contains('tex-block') ? el : null);
      if (scrollHost) scrollHosts.add(scrollHost);
    });
    scrollHosts.forEach(host => host.classList.remove('math-overflow-x'));

    targets.forEach(el => {
      if (el.offsetParent === null) return;

      el.style.fontSize = '';
      el.querySelectorAll('.math-seg').forEach(s => s.classList.remove('allow-bin-break'));
      const scrollHost = el.closest('.formula-block') || (el.classList.contains('tex-block') ? el : null);

      const parent = findConstrainingContainer(el);
      if (!parent) return;

      const style = getComputedStyle(parent);
      const avail = parent.clientWidth - parseFloat(style.paddingLeft || 0) - parseFloat(style.paddingRight || 0) - 4;
      if (avail <= 0) return;

      const checkOverflow = () => {
        const segs = Array.from(el.querySelectorAll('.math-seg'));
        if (segs.length === 0) return el.getBoundingClientRect().width > avail;
        return segs.some(s => s.getBoundingClientRect().width > avail);
      };

      const stepDown = scales => {
        if (!checkOverflow()) return;
        for (const sc of scales) {
          el.style.fontSize = sc;
          if (!checkOverflow()) break;
        }
      };

      // Stage A: bounded font-size step-down with primary 0.92em readability floor
      stepDown(FLOOR_SCALES);

      // Stage B: targeted binary-operator wrapping only on segments still wider than avail
      el.querySelectorAll('.math-seg').forEach(seg => {
        if (seg.getBoundingClientRect().width > avail) {
          seg.classList.add('allow-bin-break');
        }
      });

      // Stage C: emergency step-down to 0.82em strictly when indivisible math still overflows after Stage B
      stepDown(EMERGENCY_FLOOR_SCALES);

      // Stage D: last-resort visible horizontal scroll strictly when 0.82em still overflows
      if (scrollHost && checkOverflow()) {
        overflowingHosts.add(scrollHost);
      }
    });

    overflowingHosts.forEach(host => host.classList.add('math-overflow-x'));
  }

  function updateQuizScore() {
    const scoreEl = document.getElementById('quizScore');
    if (!scoreEl) return;
    const items = document.querySelectorAll('.qa-item, .flashcard');
    const mastered = document.querySelectorAll('.qa-item.mastered, .flashcard.mastered').length;
    const label = scoreEl.dataset.label || 'Recall';
    scoreEl.textContent = label + ': ' + mastered + ' / ' + items.length;
  }

  function getDefaultAnswerLabels() {
    const primary = (document.documentElement.lang || '').split('-')[0].toLowerCase();
    if (primary === 'fa') {
      return { show: 'نمایش پاسخ', hide: 'پنهان کردن پاسخ' };
    }
    return { show: 'Show Answer', hide: 'Hide Answer' };
  }

  window.toggleAnswer = function (btn) {
    const ans = btn.nextElementSibling;
    if (!ans) return;
    const isHidden = ans.classList.toggle('ans-hidden');
    const defaults = getDefaultAnswerLabels();
    btn.classList.toggle('open', !isHidden);
    btn.textContent = isHidden
      ? (btn.dataset.showLabel || defaults.show)
      : (btn.dataset.hideLabel || defaults.hide);
    if (!isHidden) requestAnimationFrame(() => reflowMath());
  };

  window.toggleAllAnswers = function (show) {
    const defaults = getDefaultAnswerLabels();
    document.querySelectorAll('.qa-a').forEach(ans => {
      ans.classList.toggle('ans-hidden', !show);
    });
    document.querySelectorAll('.toggle-ans-btn').forEach(btn => {
      btn.classList.toggle('open', show);
      btn.textContent = show
        ? (btn.dataset.hideLabel || defaults.hide)
        : (btn.dataset.showLabel || defaults.show);
    });
    document.querySelectorAll('details.solution').forEach(d => {
      d.open = show;
    });
    if (show) requestAnimationFrame(() => reflowMath());
  };

  window.markQuizItem = function (btn, state) {
    const card = btn.closest('.qa-item, .flashcard');
    if (!card) return;
    card.classList.remove('mastered', 'needs-review');
    card.querySelectorAll('.quiz-mark-btn').forEach(b => b.classList.remove('selected'));
    if (state === 'mastered') {
      card.classList.add('mastered');
      btn.classList.add('selected');
    } else if (state === 'review') {
      card.classList.add('needs-review');
      btn.classList.add('selected');
    }
    updateQuizScore();
  };

  function getTheme() {
    return document.documentElement.getAttribute('data-theme') === 'dark' ? 'dark' : 'light';
  }

  function setTheme(theme) {
    if (theme !== 'light' && theme !== 'dark') return getTheme();
    const prev = getTheme();
    const root = document.documentElement;
    root.setAttribute('data-theme', theme);
    const btn = document.getElementById('themeToggle');
    if (btn) {
      btn.textContent = theme === 'dark'
        ? (btn.dataset.lightLabel || '☀️')
        : (btn.dataset.darkLabel || '🌙');
    }
    if (theme !== prev) {
      document.dispatchEvent(new CustomEvent('study-theme-change', { detail: { theme } }));
    }
    return theme;
  }

  function toggleTheme() {
    return setTheme(getTheme() === 'dark' ? 'light' : 'dark');
  }

  window.toggleTheme = toggleTheme;

  window.StudyEngine = Object.freeze({
    renderMath,
    reflowMath,
    getTheme,
    setTheme,
    toggleTheme,
  });

  document.addEventListener('DOMContentLoaded', () => {
    const tabBtns = Array.from(document.querySelectorAll('header .tab-btn[data-tab]'));
    const tabPanels = tabBtns
      .map(b => document.getElementById('tab-' + b.dataset.tab))
      .filter(Boolean);
    if (tabBtns.length > 0 && tabPanels.length > 0 && !tabPanels.some(p => p.classList.contains('active'))) {
      const activeBtn = tabBtns.find(b => b.classList.contains('active')) || tabBtns[0];
      tabBtns.forEach(b => b.classList.toggle('active', b === activeBtn));
      const initialPanel = document.getElementById('tab-' + activeBtn.dataset.tab) || tabPanels[0];
      if (initialPanel) initialPanel.classList.add('active');
    }

    renderMath();
    reflowMath();
    updateQuizScore();

    tabBtns.forEach(btn => {
      btn.addEventListener('click', () => {
        tabBtns.forEach(b => b.classList.remove('active'));
        tabPanels.forEach(p => p.classList.remove('active'));
        btn.classList.add('active');
        const target = document.getElementById('tab-' + btn.dataset.tab);
        if (target) target.classList.add('active');
        requestAnimationFrame(() => reflowMath());
      });
    });

    const filterBtns = document.querySelectorAll('.filter-btn[data-qfilter]');
    filterBtns.forEach(btn => {
      btn.addEventListener('click', () => {
        filterBtns.forEach(b => b.classList.remove('active'));
        btn.classList.add('active');
        const mode = btn.dataset.qfilter;
        document.querySelectorAll('.qa-section').forEach(sec => {
          if (mode === 'all' || mode === 'needs-review' || sec.dataset.qtype === mode) {
            sec.classList.remove('hidden-by-filter');
          } else {
            sec.classList.add('hidden-by-filter');
          }
        });
        document.querySelectorAll('.qa-item, .flashcard').forEach(item => {
          if (mode === 'needs-review') {
            item.classList.toggle('hidden-by-filter', !item.classList.contains('needs-review'));
          } else {
            item.classList.remove('hidden-by-filter');
          }
        });
        requestAnimationFrame(() => reflowMath());
      });
    });

    const searchInput = document.getElementById('searchInput');
    if (searchInput) {
      searchInput.addEventListener('input', e => {
        const q = e.target.value.trim().toLowerCase();
        document.querySelectorAll('.searchable').forEach(el => {
          if (!q || el.textContent.toLowerCase().includes(q)) {
            el.classList.remove('hidden-by-search');
          } else {
            el.classList.add('hidden-by-search');
          }
        });
        requestAnimationFrame(() => reflowMath());
      });
    }

    document.querySelectorAll('.flashcard').forEach(card => {
      card.addEventListener('click', e => {
        if (e.target.closest('button')) return;
        const back = card.querySelector('.flashcard-back');
        if (back) {
          back.classList.toggle('ans-hidden');
          requestAnimationFrame(() => reflowMath());
        }
      });
    });

    document.querySelectorAll('details.solution').forEach(d => {
      d.addEventListener('toggle', () => {
        if (d.open) requestAnimationFrame(() => reflowMath());
      });
    });
  });

  window.addEventListener('resize', () => requestAnimationFrame(() => reflowMath()));
  window.addEventListener('beforeprint', () => {
    document.querySelectorAll('details.solution').forEach(d => { d.open = true; });
  });
})();
