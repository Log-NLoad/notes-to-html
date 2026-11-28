(function () {
  const FLOOR_SCALES = ['1.05em', '0.98em', '0.94em', '0.92em'];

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

  function renderAllMath() {
    document.querySelectorAll('.tex, .tex-block').forEach(el => {
      if (el.dataset.rendered) return;
      const raw = el.textContent.trim();
      el.dataset.latex = raw;
      const tex = el.classList.contains('tex-block') ? '\\displaystyle ' + raw : raw;
      try {
        katex.render(tex, el, { displayMode: false, throwOnError: false, strict: false });
        groupMathSegments(el);
        el.dataset.rendered = '1';
      } catch (err) {
        console.error('KaTeX error:', raw, err);
      }
    });
  }

  function reflowVisibleMath() {
    const targets = document.querySelectorAll(
      '.formula-block, .tex-block, .formula-row .tex, td .tex, li .tex, p .tex'
    );
    targets.forEach(el => {
      if (el.offsetParent === null) return;

      el.style.fontSize = '';
      el.querySelectorAll('.math-seg').forEach(s => s.classList.remove('allow-bin-break'));

      const parent = el.classList.contains('formula-block')
        ? el
        : el.closest('td, li, .formula-row, .solution-body, .qa-a, .def-box, .note-box, .tip-box, .trap-box, p') || el.parentElement;
      if (!parent) return;

      const style = getComputedStyle(parent);
      const avail = parent.clientWidth - parseFloat(style.paddingLeft || 0) - parseFloat(style.paddingRight || 0) - 4;
      if (avail <= 0) return;

      const checkOverflow = () => {
        const segs = Array.from(el.querySelectorAll('.math-seg'));
        if (segs.length === 0) return el.getBoundingClientRect().width > avail;
        return segs.some(s => s.getBoundingClientRect().width > avail);
      };

      // Stage A: bounded font-size step-down with hard 0.92em readability floor
      if (checkOverflow()) {
        for (const sc of FLOOR_SCALES) {
          el.style.fontSize = sc;
          if (!checkOverflow()) break;
        }
      }

      // Stage B: targeted binary-operator wrapping only on segments still wider than avail
      el.querySelectorAll('.math-seg').forEach(seg => {
        if (seg.getBoundingClientRect().width > avail) {
          seg.classList.add('allow-bin-break');
        }
      });
    });
  }

  function updateQuizScore() {
    const scoreEl = document.getElementById('quizScore');
    if (!scoreEl) return;
    const items = document.querySelectorAll('.qa-item, .flashcard');
    const mastered = document.querySelectorAll('.qa-item.mastered, .flashcard.mastered').length;
    const label = scoreEl.dataset.label || 'Recall';
    scoreEl.textContent = label + ': ' + mastered + ' / ' + items.length;
  }

  window.toggleAnswer = function (btn) {
    const ans = btn.nextElementSibling;
    if (!ans) return;
    const isHidden = ans.classList.toggle('ans-hidden');
    btn.classList.toggle('open', !isHidden);
    btn.textContent = isHidden
      ? (btn.dataset.showLabel || 'نمایش پاسخ')
      : (btn.dataset.hideLabel || 'پنهان کردن پاسخ');
    if (!isHidden) requestAnimationFrame(reflowVisibleMath);
  };

  window.toggleAllAnswers = function (show) {
    document.querySelectorAll('.qa-a').forEach(ans => {
      ans.classList.toggle('ans-hidden', !show);
    });
    document.querySelectorAll('.toggle-ans-btn').forEach(btn => {
      btn.classList.toggle('open', show);
      btn.textContent = show
        ? (btn.dataset.hideLabel || 'پنهان کردن پاسخ')
        : (btn.dataset.showLabel || 'نمایش پاسخ');
    });
    document.querySelectorAll('details.solution').forEach(d => {
      d.open = show;
    });
    if (show) requestAnimationFrame(reflowVisibleMath);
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

  window.toggleTheme = function () {
    const root = document.documentElement;
    const next = root.getAttribute('data-theme') === 'dark' ? 'light' : 'dark';
    root.setAttribute('data-theme', next);
    const btn = document.getElementById('themeToggle');
    if (btn) {
      btn.textContent = next === 'dark'
        ? (btn.dataset.lightLabel || '☀️')
        : (btn.dataset.darkLabel || '🌙');
    }
  };

  document.addEventListener('DOMContentLoaded', () => {
    renderAllMath();
    reflowVisibleMath();
    updateQuizScore();

    const tabBtns = document.querySelectorAll('.tab-btn');
    const tabPanels = document.querySelectorAll('.tab-panel');
    tabBtns.forEach(btn => {
      btn.addEventListener('click', () => {
        tabBtns.forEach(b => b.classList.remove('active'));
        tabPanels.forEach(p => p.classList.remove('active'));
        btn.classList.add('active');
        const target = document.getElementById('tab-' + btn.dataset.tab);
        if (target) target.classList.add('active');
        requestAnimationFrame(reflowVisibleMath);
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
            sec.classList.remove('hidden');
          } else {
            sec.classList.add('hidden');
          }
        });
        document.querySelectorAll('.qa-item, .flashcard').forEach(item => {
          if (mode === 'needs-review') {
            item.classList.toggle('hidden', !item.classList.contains('needs-review'));
          } else {
            item.classList.remove('hidden');
          }
        });
        requestAnimationFrame(reflowVisibleMath);
      });
    });

    const searchInput = document.getElementById('searchInput');
    if (searchInput) {
      searchInput.addEventListener('input', e => {
        const q = e.target.value.trim().toLowerCase();
        document.querySelectorAll('.searchable').forEach(el => {
          if (!q || el.textContent.toLowerCase().includes(q)) {
            el.classList.remove('hidden');
          } else {
            el.classList.add('hidden');
          }
        });
        requestAnimationFrame(reflowVisibleMath);
      });
    }

    document.querySelectorAll('.flashcard').forEach(card => {
      card.addEventListener('click', e => {
        if (e.target.closest('button')) return;
        const back = card.querySelector('.flashcard-back');
        if (back) {
          back.classList.toggle('ans-hidden');
          requestAnimationFrame(reflowVisibleMath);
        }
      });
    });

    document.querySelectorAll('details.solution').forEach(d => {
      d.addEventListener('toggle', () => {
        if (d.open) requestAnimationFrame(reflowVisibleMath);
      });
    });
  });

  window.addEventListener('resize', () => requestAnimationFrame(reflowVisibleMath));
  window.addEventListener('beforeprint', () => {
    document.querySelectorAll('details.solution').forEach(d => { d.open = true; });
  });
})();
