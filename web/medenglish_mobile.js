(() => {
  'use strict';
  const $ = id => document.getElementById(id);
  const esc = value => String(value ?? '').replace(/[&<>"']/g, ch => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
  }[ch]));

  const UNIT_SHORT = {
    1: '基础',
    2: '内科',
    3: '外科',
    4: '护理',
    6: '康复',
    7: '公卫'
  };

  const REL_LABEL_RE = /^((?:同根|同源|同构|对照辨析词|对照|反义同根|反义|易混辨析|易混|辨析|超赞医学同源词|同前缀)[：:])/;

  function splitEtymClauses(text) {
    const clauses = [];
    let depth = 0;
    let start = 0;
    for (let i = 0; i < text.length; i++) {
      const ch = text[i];
      if (ch === '（' || ch === '(') depth++;
      else if (ch === '）' || ch === ')') depth = Math.max(0, depth - 1);
      else if (depth === 0 && (ch === '。' || ch === '；')) {
        const rest = text.slice(i + 1).trimStart();
        if (REL_LABEL_RE.test(rest)) {
          clauses.push(text.slice(start, i + 1).trim());
          start = text.length - rest.length;
        }
      }
    }
    const tail = text.slice(start).trim();
    if (tail) clauses.push(tail);
    return clauses;
  }

  function highlightArrows(text) {
    return esc(text).replace(/→/g, '<span class="m-arrow">→</span>');
  }

  function formatEtym(raw, defaultLabel = '构词记忆') {
    if (!raw) return '';
    let text = String(raw).trim();
    let tag = defaultLabel;
    const tagMatch = text.match(/^【([^】]+)】\s*/);
    if (tagMatch) {
      tag = tagMatch[1];
      text = text.slice(tagMatch[0].length);
    }
    const parts = splitEtymClauses(text);
    const mainText = parts.shift() || '';
    const relHtml = parts.length
      ? `<div class="m-etym-rel">${parts.map(part => {
          const m = part.match(REL_LABEL_RE);
          if (m) {
            return `<div class="m-etym-rel-row"><span class="m-etym-rel-key">${esc(m[1])}</span>${highlightArrows(part.slice(m[1].length))}</div>`;
          }
          return `<div class="m-etym-rel-row">${highlightArrows(part)}</div>`;
        }).join('')}</div>`
      : '';
    return `<div class="m-etym">
      <div class="m-etym-body"><span class="m-etym-tag">${esc(tag)}</span>${highlightArrows(mainText)}</div>
      ${relHtml}
    </div>`;
  }

  function init(data) {
    const units = data.units || [];
    const vocab = data.vocab || [];
    const synonyms = data.synonyms || [];
    const phrases = data.phrases || [];
    const morph = data.morph || [];

    const unitChoices = [
      { id: 'all', short: '全部', title: '全部单元' },
      ...units.map(u => ({
        id: String(u.id),
        short: `U${u.id} ${UNIT_SHORT[u.id] || u.title}`,
        title: `U${u.id} · ${u.title}`
      }))
    ];
    const morphChoices = [
      { id: 'all', short: '全部', title: '全部构词表' },
      ...morph.map(m => ({ id: m.id, short: m.title, title: m.title }))
    ];
    const firstUnit = String(units[0].id);

    const state = {
      tab: 'words',
      searchOpen: false,
      words: { selected: firstUnit, filter: 'all', q: '', concealed: false, revealed: new Set() },
      synonyms: { selected: firstUnit, q: '', concealed: false, revealed: new Set() },
      phrases: { selected: firstUnit, q: '', hideMode: 'none', revealed: new Set() },
      morph: { selected: morph[0].id, q: '', concealed: false, revealed: new Set() }
    };

    const byUnit = (list, id) => id === 'all' ? list : list.filter(item => String(item.u) === id);
    const vocabById = new Map(vocab.map(item => [item.id, item]));
    const synById = new Map(synonyms.map(item => [item.id, item]));
    const phraseById = new Map(phrases.map(item => [item.id, item]));
    const morphById = new Map(morph.map(table => [table.id, table]));
    const match = (q, fields) => !q || fields.some(value => String(value ?? '').toLowerCase().includes(q));
    const markDot = item => item.mark ? '<span class="m-mark">重点</span>' : '';

    $('m-word-count').textContent = vocab.length;
    $('m-syn-count').textContent = synonyms.length;
    $('m-phr-count').textContent = phrases.length;
    $('m-morph-count').textContent = morph.length;

    function groupBySection(list) {
      const order = [];
      const map = new Map();
      for (const item of list) {
        const key = item.sec || '单元词汇';
        if (!map.has(key)) {
          map.set(key, []);
          order.push(key);
        }
        map.get(key).push(item);
      }
      return order.map(title => ({ title, items: map.get(title) }));
    }

    function syncTopControls() {
      const mod = state.tab;
      const searchBtn = $('m-search-toggle');
      const searchWrap = $('m-search-wrap');
      const searchInput = $('m-search-input');
      const clearBtn = $('m-search-clear');
      const maskBtn = $('m-mask-toggle');

      const placeholders = {
        words: '搜索单词、音标、释义、搭配或构词词根…',
        synonyms: '搜索原句表达、同义替换、说明或词根…',
        phrases: '搜索中文短语、英文表达或词根…',
        morph: '搜索全部构词表：词根、词缀或例词…'
      };
      if (searchInput && searchWrap && searchBtn && clearBtn) {
        searchInput.placeholder = placeholders[mod];
        if (searchInput.value !== state[mod].q) {
          searchInput.value = state[mod].q;
        }
        const hasQ = Boolean(state[mod].q);
        clearBtn.hidden = !hasQ;
        searchWrap.hidden = !state.searchOpen && !hasQ;
        searchBtn.setAttribute('aria-pressed', String(!searchWrap.hidden));
      }

      if (mod === 'phrases') {
        const active = state.phrases.hideMode !== 'none';
        maskBtn.setAttribute('aria-pressed', String(active));
        maskBtn.textContent = state.phrases.hideMode === 'en' ? '已遮英'
          : state.phrases.hideMode === 'cn' ? '已遮中' : '自测';
      } else {
        const active = state[mod].concealed;
        maskBtn.setAttribute('aria-pressed', String(active));
        maskBtn.textContent = active ? '显示全解' : '遮义自测';
      }
    }

    function renderPills(choices, activeId, countFn) {
      const strip = $('m-unit-strip');
      strip.innerHTML = choices.map(choice => {
        const active = choice.id === activeId;
        const count = countFn ? countFn(choice.id) : '';
        return `<button type="button" class="m-pill" data-choice="${esc(choice.id)}" aria-pressed="${active}"><span>${esc(choice.short)}</span>${count !== '' ? `<em>${esc(count)}</em>` : ''}</button>`;
      }).join('');
      const activeBtn = strip.querySelector('[aria-pressed="true"]');
      if (activeBtn) {
        const targetLeft = activeBtn.offsetLeft - (strip.clientWidth - activeBtn.offsetWidth) / 2;
        strip.scrollLeft = Math.max(0, targetLeft);
      }
    }

    function renderSubBar(html) {
      const bar = $('m-sub-bar');
      bar.hidden = !html;
      bar.innerHTML = html || '';
    }

    function renderFooterNav(choices, currentId, labelUnit) {
      const nav = $('m-footer-nav');
      const idx = choices.findIndex(c => String(c.id) === String(currentId));
      if (idx < 0 || currentId === 'all') {
        nav.hidden = true;
        return;
      }
      const prev = idx > 0 ? choices[idx - 1] : null;
      const next = idx < choices.length - 1 ? choices[idx + 1] : null;
      nav.hidden = false;
      nav.innerHTML = `
        <button type="button" class="m-nav-btn" data-jump="${prev ? esc(prev.id) : ''}" ${prev ? '' : 'disabled'}>
          <small>上一${labelUnit}</small>
          <strong>${prev ? esc(prev.title || `U${prev.id} ${prev.title}`) : '已是第一个'}</strong>
        </button>
        <button type="button" class="m-nav-btn is-next" data-jump="${next ? esc(next.id) : ''}" ${next ? '' : 'disabled'}>
          <small>下一${labelUnit}</small>
          <strong>${next ? esc(next.title || `U${next.id} ${next.title}`) : '已是最后一个'}</strong>
        </button>`;
    }

    /* ---------------- 1. Words ---------------- */
    function buildWordFilters(unitSource, selected) {
      const chips = [{ id: 'all', label: '全部', count: unitSource.length }];
      if (selected === 'all') {
        const fillCount = unitSource.filter(i => i.g === 'fill').length;
        const readCount = unitSource.filter(i => i.g === 'reading').length;
        if (fillCount) chips.push({ id: 'g:fill', label: '释义与填空', count: fillCount });
        if (readCount) chips.push({ id: 'g:reading', label: '阅读与辨析', count: readCount });
      } else {
        const sections = groupBySection(unitSource);
        if (sections.length > 1) {
          for (const sec of sections) chips.push({ id: `sec:${sec.title}`, label: sec.title, count: sec.items.length });
        }
      }
      const marked = unitSource.filter(i => i.mark).length;
      if (marked) chips.push({ id: 'mark', label: '重点', count: marked });
      return chips;
    }

    function wordCard(w) {
      const concealed = state.words.concealed;
      const revealed = state.words.revealed.has(w.id);
      const masked = concealed && !revealed;
      const ctxHtml = w.ctx
        ? `<div class="m-ctx">${w.ctxLabel ? `<span class="m-ctx-lbl">${esc(w.ctxLabel)}</span>` : ''}${esc(w.ctx)}</div>`
        : '';
      const bodyHtml = masked
        ? `<div class="m-mask-box"><span>轻触卡片查看释义与构词记忆</span></div>`
        : `<div class="m-meaning">${esc(w.cn)}</div>${ctxHtml}${formatEtym(w.etym)}`;

      return `<article class="m-card${w.mark ? ' is-marked' : ''}${concealed ? ' is-interactive' : ''}${masked ? ' is-masked' : ''}" data-toggle-id="${esc(w.id)}">
        <div class="m-word-head">
          <div class="m-word-main">
            <h3 class="m-word-title">${esc(w.w)}${markDot(w)}</h3>
            ${w.ipa ? `<div class="m-ipa">${esc(w.ipa)}</div>` : ''}
          </div>
          ${w.pos ? `<span class="m-pos">${esc(w.pos)}</span>` : ''}
        </div>
        <div class="m-card-body">${bodyHtml}</div>
      </article>`;
    }

    function renderWords() {
      const selected = state.words.selected;
      const unitSource = byUnit(vocab, selected);
      renderPills(unitChoices, selected, id => byUnit(vocab, id).length);

      const chips = buildWordFilters(unitSource, selected);
      if (!chips.some(c => c.id === state.words.filter)) state.words.filter = 'all';

      const f = state.words.filter;
      let filtered = unitSource;
      if (f === 'mark') filtered = unitSource.filter(i => i.mark);
      else if (f.startsWith('g:')) filtered = unitSource.filter(i => i.g === f.slice(2));
      else if (f.startsWith('sec:')) filtered = unitSource.filter(i => i.sec === f.slice(4));

      const q = state.words.q.trim().toLowerCase();
      const matches = filtered.filter(w => match(q, [w.w, w.cn, w.ipa, w.pos, w.ctx, w.sec, w.etym]));

      const chipHtml = chips.length > 1
        ? `<div class="m-chip-row">${chips.map(c => `<button type="button" class="m-chip${c.id === 'mark' ? ' is-mark' : ''}" data-word-filter="${esc(c.id)}" aria-pressed="${state.words.filter === c.id}">${esc(c.label)} <span>${c.count}</span></button>`).join('')}</div>`
        : '';
      const statusText = q || f !== 'all'
        ? `显示 ${matches.length} / ${unitSource.length} 词`
        : `${unitChoices.find(c => c.id === selected).title} · ${unitSource.length} 词`;
      const hintText = state.words.concealed ? '轻触任意卡片显示释义' : '全条目含构词与词源记忆';
      renderSubBar(`${chipHtml}<div class="m-meta-row"><span>${esc(statusText)}</span><span>${esc(hintText)}</span></div>`);

      const stream = $('m-stream');
      if (!matches.length) {
        stream.innerHTML = '<div class="m-empty">没有找到匹配的词汇，换个关键词试试吧。</div>';
      } else if (selected === 'all') {
        stream.innerHTML = units.map(u => {
          const items = matches.filter(w => w.u === u.id);
          if (!items.length) return '';
          const secs = groupBySection(items);
          return `<section class="m-unit-group">
            <h2 class="m-unit-title">U${u.id} · ${esc(u.title)}<span>${items.length} 词</span></h2>
            ${secs.map(s => `<div class="m-sec-group"><h3 class="m-sec-title">${esc(s.title)}<span>${s.items.length}</span></h3><div class="m-cards">${s.items.map(wordCard).join('')}</div></div>`).join('')}
          </section>`;
        }).join('');
      } else {
        const secs = groupBySection(matches);
        stream.innerHTML = secs.map(s => `<section class="m-sec-group">
          <h3 class="m-sec-title">${esc(s.title)}<span>${s.items.length} 词</span></h3>
          <div class="m-cards">${s.items.map(wordCard).join('')}</div>
        </section>`).join('');
      }

      renderFooterNav(units.map(u => ({ id: String(u.id), title: `U${u.id} ${u.title}` })), selected, '单元');
    }

    /* ---------------- 2. Synonyms ---------------- */
    function synonymCard(item) {
      const concealed = state.synonyms.concealed;
      const revealed = state.synonyms.revealed.has(item.id);
      const masked = concealed && !revealed;

      return `<article class="m-card${item.mark ? ' is-marked' : ''}${concealed ? ' is-interactive' : ''}${masked ? ' is-masked' : ''}" data-toggle-id="${esc(item.id)}">
        <div class="m-syn-expr">${esc(item.expr)}${markDot(item)}</div>
        ${masked
          ? `<div class="m-syn-cue">${esc(item.cn)}</div><div class="m-mask-box"><span>轻触卡片查看同义替换与构词</span></div>`
          : `<div class="m-syn-ans-box">
               <span class="m-syn-ans-lbl">同义替换</span>
               <strong class="m-syn-ans">${esc(item.ans)}</strong>
               <div class="m-syn-cn">${esc(item.cn)}</div>
             </div>
             ${formatEtym(item.etym)}`
        }
      </article>`;
    }

    function renderSynonyms() {
      const selected = state.synonyms.selected;
      const source = byUnit(synonyms, selected);
      renderPills(unitChoices, selected, id => byUnit(synonyms, id).length);

      const q = state.synonyms.q.trim().toLowerCase();
      const matches = source.filter(i => match(q, [i.expr, i.ans, i.cn, i.etym]));

      const statusText = q ? `找到 ${matches.length} / ${source.length} 组` : `${unitChoices.find(c => c.id === selected).title} · ${source.length} 组替换`;
      const hintText = state.synonyms.concealed ? '轻触卡片显示替换答案' : '均含构词与词源记忆';
      renderSubBar(`<div class="m-meta-row"><span>${esc(statusText)}</span><span>${esc(hintText)}</span></div>`);

      const stream = $('m-stream');
      if (!matches.length) {
        stream.innerHTML = '<div class="m-empty">没有找到匹配的词义替换。</div>';
      } else if (selected === 'all') {
        stream.innerHTML = units.map(u => {
          const items = matches.filter(i => i.u === u.id);
          if (!items.length) return '';
          return `<section class="m-sec-group">
            <h3 class="m-sec-title">U${u.id} · ${esc(u.title)}<span>${items.length} 组</span></h3>
            <div class="m-cards">${items.map(synonymCard).join('')}</div>
          </section>`;
        }).join('');
      } else {
        stream.innerHTML = `<div class="m-cards">${matches.map(synonymCard).join('')}</div>`;
      }

      renderFooterNav(units.map(u => ({ id: String(u.id), title: `U${u.id} ${u.title}` })), selected, '单元');
    }

    /* ---------------- 3. Phrases ---------------- */
    function phraseCard(item) {
      const mode = state.phrases.hideMode;
      const revealed = state.phrases.revealed.has(item.id);
      const masked = mode !== 'none' && !revealed;

      let content;
      if (mode === 'en' && masked) {
        content = `<div class="m-phr-cn">${esc(item.cn)}</div>
          <div class="m-mask-box"><span>轻触卡片查看英文表达与构词</span></div>`;
      } else if (mode === 'cn' && masked) {
        content = `<div class="m-phr-en">${esc(item.en)}${markDot(item)}</div>
          <div class="m-mask-box"><span>轻触卡片查看中文短语与构词</span></div>`;
      } else {
        content = `<div class="m-phr-cn">${esc(item.cn)}</div>
          <div class="m-phr-en">${esc(item.en)}${markDot(item)}</div>
          ${formatEtym(item.etym)}`;
      }

      return `<article class="m-card${item.mark ? ' is-marked' : ''}${mode !== 'none' ? ' is-interactive' : ''}${masked ? ' is-masked' : ''}" data-toggle-id="${esc(item.id)}">${content}</article>`;
    }

    function renderPhrases() {
      const selected = state.phrases.selected;
      const source = byUnit(phrases, selected);
      renderPills(unitChoices, selected, id => byUnit(phrases, id).length);

      const q = state.phrases.q.trim().toLowerCase();
      const matches = source.filter(i => match(q, [i.cn, i.en, i.etym]));

      const mode = state.phrases.hideMode;
      const modeBar = `<div class="m-chip-row">
        <button type="button" class="m-chip" data-phrase-mode="none" aria-pressed="${mode === 'none'}">中英对照</button>
        <button type="button" class="m-chip" data-phrase-mode="en" aria-pressed="${mode === 'en'}">遮住英文</button>
        <button type="button" class="m-chip" data-phrase-mode="cn" aria-pressed="${mode === 'cn'}">遮住中文</button>
      </div>`;
      const statusText = q ? `找到 ${matches.length} / ${source.length} 组` : `${unitChoices.find(c => c.id === selected).title} · ${source.length} 组短语`;
      renderSubBar(`${modeBar}<div class="m-meta-row"><span>${esc(statusText)}</span><span>${mode === 'none' ? '均含构词与词源记忆' : '轻触卡片显示答案'}</span></div>`);

      const stream = $('m-stream');
      if (!matches.length) {
        stream.innerHTML = '<div class="m-empty">没有找到匹配的中英短语。</div>';
      } else if (selected === 'all') {
        stream.innerHTML = units.map(u => {
          const items = matches.filter(i => i.u === u.id);
          if (!items.length) return '';
          return `<section class="m-sec-group">
            <h3 class="m-sec-title">U${u.id} · ${esc(u.title)}<span>${items.length} 组</span></h3>
            <div class="m-cards">${items.map(phraseCard).join('')}</div>
          </section>`;
        }).join('');
      } else {
        stream.innerHTML = `<div class="m-cards">${matches.map(phraseCard).join('')}</div>`;
      }

      renderFooterNav(units.map(u => ({ id: String(u.id), title: `U${u.id} ${u.title}` })), selected, '单元');
    }

    /* ---------------- 4. Morphology ---------------- */
    function morphCard(table, row, index) {
      const head = table.rows[0];
      const rowId = `${table.id}:${index}`;
      const concealed = state.morph.concealed;
      const revealed = state.morph.revealed.has(rowId);
      const masked = concealed && !revealed;
      const is4Col = head.length >= 4;

      let bodyHtml;
      if (masked) {
        bodyHtml = `<div class="m-mask-box"><span>轻触卡片查看释义与例词</span></div>`;
      } else if (is4Col) {
        bodyHtml = `<div class="m-morph-mean">${esc(row[1])}</div>
          <div class="m-ctx"><span class="m-ctx-lbl">${esc(head[2])}</span>${esc(row[2])}</div>
          ${formatEtym(row[3])}`;
      } else {
        bodyHtml = `<div class="m-morph-mean"><span class="m-inline-lbl">${esc(head[1])}</span>${esc(row[1])}</div>
          ${row[2] ? `<div class="m-ctx"><span class="m-ctx-lbl">${esc(head[2])}</span>${esc(row[2])}</div>` : ''}`;
      }

      return `<article class="m-card${concealed ? ' is-interactive' : ''}${masked ? ' is-masked' : ''}" data-toggle-id="${esc(rowId)}">
        <div class="m-morph-term">${esc(row[0])}</div>
        <div class="m-card-body">${bodyHtml}</div>
      </article>`;
    }

    function renderMorph() {
      const selected = state.morph.selected;
      const q = state.morph.q.trim().toLowerCase();
      renderPills(morphChoices, q ? '' : selected, id => {
        if (id === 'all') return morph.length;
        const t = morph.find(m => m.id === id);
        return t ? t.rows.length - 1 : '';
      });

      const available = q || selected === 'all' ? morph : morph.filter(t => t.id === selected);
      const tables = available
        .map(t => ({
          ...t,
          matches: t.rows.slice(1).map((row, index) => ({ row, index })).filter(({ row }) => match(q, [t.title, ...row]))
        }))
        .filter(t => t.matches.length);
      const total = tables.reduce((s, t) => s + t.matches.length, 0);

      const statusText = q ? `搜索到 ${total} 条记录` : selected === 'all' ? `${tables.length} 张构词表 · ${total} 条` : `${tables[0]?.title || ''} · ${total} 条`;
      renderSubBar(`<div class="m-meta-row"><span>${esc(statusText)}</span><span>${state.morph.concealed ? '轻触卡片显示答案' : '教材构词表与速查'}</span></div>`);

      const stream = $('m-stream');
      if (!tables.length) {
        stream.innerHTML = '<div class="m-empty">未找到匹配的词根、词缀或例词。</div>';
      } else {
        stream.innerHTML = tables.map(t => {
          const showHeading = Boolean(q || selected === 'all');
          const sourceHtml = t.source ? `<p class="m-table-source">${esc(t.source)}</p>` : '';
          const notesHtml = t.notes?.length && !q && !state.morph.concealed
            ? `<aside class="m-note-card"><strong>复习提示</strong>${t.notes.map(n => `<p>${esc(n)}</p>`).join('')}</aside>`
            : '';
          return `<section class="m-sec-group">
            ${showHeading ? `<h3 class="m-sec-title">${esc(t.title)}<span>${t.matches.length} 条</span></h3>` : ''}
            ${sourceHtml}
            <div class="m-cards">${t.matches.map(({ row, index }) => morphCard(t, row, index)).join('')}</div>
            ${notesHtml}
          </section>`;
        }).join('');
      }

      renderFooterNav(morph.map(m => ({ id: m.id, title: m.title })), q ? 'all' : selected, '主题');
    }

    const RENDERERS = {
      words: renderWords,
      synonyms: renderSynonyms,
      phrases: renderPhrases,
      morph: renderMorph
    };

    function renderCurrent() {
      document.querySelectorAll('[data-tab]').forEach(btn => {
        btn.setAttribute('aria-pressed', String(btn.dataset.tab === state.tab));
      });
      syncTopControls();
      RENDERERS[state.tab]();
    }

    function navigate(tab, selected) {
      const hash = `#${tab}/${selected}`;
      if (location.hash === hash) {
        renderCurrent();
        return;
      }
      location.hash = hash;
    }

    function restoreLocation() {
      const [requested, selected] = location.hash.slice(1).split('/');
      const tab = RENDERERS[requested] ? requested : 'words';
      state.tab = tab;
      const choices = tab === 'morph' ? morphChoices : unitChoices;
      if (selected && choices.some(c => c.id === selected) && state[tab].selected !== selected) {
        state[tab].selected = selected;
        if (tab === 'words') state.words.filter = 'all';
        state[tab].revealed.clear();
      }
      renderCurrent();
      window.scrollTo({ top: 0, behavior: 'instant' });
    }

    /* Event bindings */
    $('m-tabs').addEventListener('click', e => {
      const btn = e.target.closest('[data-tab]');
      if (!btn) return;
      const tab = btn.dataset.tab;
      navigate(tab, state[tab].selected);
    });

    $('m-unit-strip').addEventListener('click', e => {
      const btn = e.target.closest('[data-choice]');
      if (!btn) return;
      const tab = state.tab;
      if (tab === 'morph' && state.morph.q) state.morph.q = '';
      navigate(tab, btn.dataset.choice);
    });

    $('m-sub-bar').addEventListener('click', e => {
      const filterBtn = e.target.closest('[data-word-filter]');
      if (filterBtn) {
        state.words.filter = filterBtn.dataset.wordFilter;
        renderWords();
        return;
      }
      const phraseMode = e.target.closest('[data-phrase-mode]');
      if (phraseMode) {
        state.phrases.hideMode = phraseMode.dataset.phraseMode;
        state.phrases.revealed.clear();
        syncTopControls();
        renderPhrases();
      }
    });

    $('m-search-toggle')?.addEventListener('click', () => {
      state.searchOpen = !state.searchOpen;
      if (!state.searchOpen && state[state.tab].q) {
        state[state.tab].q = '';
        renderCurrent();
      } else {
        syncTopControls();
        if (state.searchOpen) $('m-search-input')?.focus();
      }
    });

    $('m-search-input')?.addEventListener('input', e => {
      state[state.tab].q = e.target.value;
      if ($('m-search-clear')) $('m-search-clear').hidden = !e.target.value;
      RENDERERS[state.tab]();
    });

    $('m-search-clear')?.addEventListener('click', () => {
      state[state.tab].q = '';
      if ($('m-search-input')) $('m-search-input').value = '';
      if ($('m-search-clear')) $('m-search-clear').hidden = true;
      RENDERERS[state.tab]();
      $('m-search-input')?.focus();
    });

    $('m-mask-toggle').addEventListener('click', () => {
      const mod = state.tab;
      if (mod === 'phrases') {
        const order = ['none', 'en', 'cn'];
        const next = order[(order.indexOf(state.phrases.hideMode) + 1) % order.length];
        state.phrases.hideMode = next;
        state.phrases.revealed.clear();
      } else {
        state[mod].concealed = !state[mod].concealed;
        state[mod].revealed.clear();
      }
      renderCurrent();
    });

    function renderSingleCardHtml(mod, id) {
      if (mod === 'words') {
        const item = vocabById.get(id);
        return item ? wordCard(item) : '';
      }
      if (mod === 'synonyms') {
        const item = synById.get(id);
        return item ? synonymCard(item) : '';
      }
      if (mod === 'phrases') {
        const item = phraseById.get(id);
        return item ? phraseCard(item) : '';
      }
      if (mod === 'morph') {
        const sep = id.lastIndexOf(':');
        if (sep < 0) return '';
        const table = morphById.get(id.slice(0, sep));
        const rowIndex = Number(id.slice(sep + 1));
        if (!table || !Number.isInteger(rowIndex) || !table.rows[rowIndex + 1]) return '';
        return morphCard(table, table.rows[rowIndex + 1], rowIndex);
      }
      return '';
    }

    $('m-stream').addEventListener('click', e => {
      const card = e.target.closest('.m-card.is-interactive');
      if (!card) return;
      const id = card.dataset.toggleId;
      const mod = state.tab;
      if (state[mod].revealed.has(id)) state[mod].revealed.delete(id);
      else state[mod].revealed.add(id);
      const html = renderSingleCardHtml(mod, id);
      if (html) {
        const tpl = document.createElement('template');
        tpl.innerHTML = html.trim();
        const nextCard = tpl.content.firstElementChild;
        if (nextCard) {
          card.className = nextCard.className;
          card.innerHTML = nextCard.innerHTML;
          return;
        }
      }
      RENDERERS[mod]();
    });

    $('m-footer-nav').addEventListener('click', e => {
      const btn = e.target.closest('[data-jump]');
      if (!btn || btn.disabled || !btn.dataset.jump) return;
      navigate(state.tab, btn.dataset.jump);
    });

    const topBtn = $('m-back-top');
    let topVisible = false;
    window.addEventListener('scroll', () => {
      const show = window.scrollY >= 420;
      if (show !== topVisible) {
        topVisible = show;
        topBtn.hidden = !show;
      }
    }, { passive: true });
    topBtn.addEventListener('click', () => {
      window.scrollTo({ top: 0, behavior: 'smooth' });
    });

    window.turnEnglishPage = step => {
      const mod = state.tab;
      if (mod === 'morph' && state.morph.q) return;
      const list = mod === 'morph' ? morph.map(m => ({ id: m.id })) : units.map(u => ({ id: String(u.id) }));
      const idx = list.findIndex(item => item.id === state[mod].selected);
      if (idx < 0) return;
      const next = list[idx + (step > 0 ? 1 : -1)];
      if (next) navigate(mod, next.id);
    };

    window.addEventListener('hashchange', restoreLocation);

    $('load-status').hidden = true;
    $('m-workspace').hidden = false;
    restoreLocation();
  }

  fetch('/medenglish/data.json').then(r => {
    if (!r.ok) throw new Error(`HTTP ${r.status}`);
    return r.json();
  }).then(init).catch(err => {
    $('load-status').hidden = false;
    $('load-status').textContent = '医学英语资料载入失败，请重新打开本页。';
    console.error(err);
  });
})();
