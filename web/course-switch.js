'use strict';

(() => {
  const params = new URLSearchParams(location.search);
  const mode = params.get('mode');
  if (mode === 'wrong' || mode === 'mistakes') {
    const switcher = document.querySelector('.app-mark.course-switch');
    if (switcher) switcher.href = '/mistakes.html';
  }

  function readFavs(key) {
    try {
      const parsed = JSON.parse(localStorage.getItem(key) || '{}');
      return parsed && typeof parsed === 'object' ? parsed : {};
    } catch {
      return {};
    }
  }

  function writeFavs(key, data) {
    try { localStorage.setItem(key, JSON.stringify(data)); } catch {}
  }

  function hasFav(data, id) {
    return Boolean(id && data[id]);
  }

  function toggleFav(key, data, id) {
    if (!id) return false;
    if (data[id]) delete data[id];
    else data[id] = 1;
    window.CoursePractice?.favorite(key,id,!!data[id]);
    writeFavs(key, data);
    return Boolean(data[id]);
  }

  function progressMetrics(doneCount, totalCount) {
    const total = Math.max(0, Number(totalCount) || 0);
    const completed = Math.min(total, Math.max(0, Number(doneCount) || 0));
    const ratio = total > 0 ? completed / total : 0;
    let label;
    if (completed === 0 || total === 0) label = '0%';
    else if (completed >= total) label = '100%';
    else if (ratio < 0.01) label = '<1%';
    else label = Math.min(99, Math.round(ratio * 100)) + '%';
    const visual = completed > 0 ? Math.max(0.03, ratio) : 0;
    return { done: completed, total, ratio, visual, label, complete: total > 0 && completed >= total };
  }

  function createPieElement(doneCount, totalCount, extraClass = '') {
    const m = progressMetrics(doneCount, totalCount);
    const dash = (m.visual * 32.987).toFixed(2);
    const title = '已完成 ' + m.done + ' / ' + m.total + ' 题（' + m.label + '）';
    const wrap = document.createElement('span');
    wrap.innerHTML =
      '<span class="bank-pie' + (extraClass ? ' ' + extraClass : '') +
      (m.complete ? ' is-complete' : m.done > 0 ? ' has-progress' : '') +
      '" title="' + title + '" aria-label="' + title + '">' +
      '<svg class="bank-pie-chart" viewBox="0 0 24 24" aria-hidden="true">' +
      '<circle class="bank-pie-bg" cx="12" cy="12" r="10.5"/>' +
      (m.visual > 0
        ? '<circle class="bank-pie-slice" cx="12" cy="12" r="5.25" stroke-width="10.5" transform="rotate(-90 12 12)" stroke-dasharray="' + dash + ' 32.99"/>'
        : '') +
      '<circle class="bank-pie-ring" cx="12" cy="12" r="10.5"/>' +
      '</svg><span class="bank-pie-pct">' + m.label + '</span></span>';
    return wrap.firstElementChild;
  }

  const BANK_META_KEY = 'course-bank-progress-meta-v1';

  function saveBankProgressMeta(slug, storageKey, doneCount, totalCount, scoped = true) {
    if (!slug || (!scoped && !(totalCount > 0))) return;
    const safeTotal = Math.max(0, Number(totalCount) || 0);
    const safeDone = Math.min(safeTotal, Math.max(0, Number(doneCount) || 0));
    try {
      const all = JSON.parse(localStorage.getItem(BANK_META_KEY) || '{}') || {};
      all[slug] = {
        key: storageKey || all[slug]?.key || '',
        done: safeDone,
        total: safeTotal,
        scoped: Boolean(scoped),
        updatedAt: Date.now()
      };
      localStorage.setItem(BANK_META_KEY, JSON.stringify(all));
    } catch {}
  }

  function renderMapProgress(mapRoot, doneCount, totalCount) {
    if (!mapRoot) return;
    const state = doneCount + '/' + totalCount;
    const existingWrap = mapRoot.querySelector('.map-pie-wrap');
    if (existingWrap && existingWrap.dataset.pieState === state) return;
    existingWrap?.remove();
    const wrap = document.createElement('div');
    wrap.className = 'map-pie-wrap';
    wrap.dataset.pieState = state;
    wrap.append(createPieElement(doneCount, totalCount, 'map-pie'));
    mapRoot.append(wrap);
  }

  function renderNodeProgress(nodeEl, doneCount, totalCount) {
    if (!nodeEl) return;
    const state = doneCount + '/' + totalCount;
    const existing = nodeEl.querySelector(':scope > .bank-pie');
    if (existing && existing.dataset.pieState === state) return;
    existing?.remove();
    nodeEl.querySelector('.node-progress')?.remove();
    nodeEl.classList.add('has-pie');
    const pie = createPieElement(doneCount, totalCount, 'node-pie');
    pie.dataset.pieState = state;
    nodeEl.append(pie);
  }

  function makeFavButton() {
    const btn = document.createElement('button');
    btn.type = 'button';
    btn.className = 'fav-toggle';
    btn.id = 'fav-toggle';
    btn.setAttribute('aria-pressed', 'false');
    btn.textContent = '☆ 收藏';
    return btn;
  }

  const SHUFFLE_ICON = '<svg class="map-btn-icon" viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M16 3h5v5M4 20 21 3M21 16v5h-5M15 15l6 6M4 4l5 5"/></svg>';

  function shuffleInPlace(arr) {
    for (let i = arr.length - 1; i > 0; i--) {
      const j = Math.floor(Math.random() * (i + 1));
      [arr[i], arr[j]] = [arr[j], arr[i]];
    }
    return arr;
  }

  function shuffleHrefFrom(rawHref) {
    const target = new URL(rawHref, location.href);
    target.searchParams.set('shuffle', '1');
    return target.pathname + target.search + target.hash;
  }

  function bundlePrimaryShuffle(actionsEl) {
    if (!actionsEl || actionsEl.querySelector('.map-primary-group')) return;
    const primary = actionsEl.querySelector(':scope > .map-primary');
    if (!primary) return;
    const group = document.createElement('div');
    group.className = 'map-primary-group';
    const shuffleLink = document.createElement('a');
    shuffleLink.className = 'map-shuffle';
    shuffleLink.href = shuffleHrefFrom(primary.getAttribute('href') || location.href);
    shuffleLink.title = '打乱题目顺序刷题';
    shuffleLink.innerHTML = SHUFFLE_ICON + '<span>乱序刷题</span>';
    primary.before(group);
    group.append(primary, shuffleLink);
  }

  function mountFavButton(btn) {
    const barInner = document.querySelector('.app-bar-inner');
    if (barInner) {
      if (!barInner.contains(btn)) barInner.append(btn);
      return;
    }
    const scopeBar = document.querySelector('.practice-scope');
    if (scopeBar && !scopeBar.contains(btn)) scopeBar.append(btn);
  }

  function syncFavButton(btn, favs, id) {
    if (!id) {
      btn.hidden = true;
      return;
    }
    btn.hidden = false;
    const active = hasFav(favs, id);
    btn.classList.toggle('is-fav', active);
    btn.setAttribute('aria-pressed', String(active));
    btn.setAttribute('aria-label', active ? '取消收藏本题' : '收藏本题');
    btn.textContent = active ? '★ 已收藏' : '☆ 收藏';
    btn.dataset.qid = id;
  }

  // Physiology question bank (mobile)
  if (document.body.matches('.bank-app') && !document.body.classList.contains('desk-shell') &&
      typeof DATA !== 'undefined' && typeof CHAPTERS !== 'undefined') {
    const FAV_KEY = 'physiology-favorites-v1';
    const favMode = params.get('fav') === '1' && mode !== 'wrong';
    let favs = readFavs(FAV_KEY);

    if (typeof bankMapMode !== 'undefined' && bankMapMode) {
      const origDrawMap = drawBankMap;
      drawBankMap = function() {
        favs = readFavs(FAV_KEY);
        const scoped = DATA.filter(passesScope);
        const favList = scoped.filter(q => hasFav(favs, q.id));
        const map = document.getElementById('bank-map');
        if (!map) return;

        if (favMode) {
          document.title = '生理学收藏集';
          const actions = '<div class="map-actions">' +
            (favList.length
              ? '<div class="map-primary-group"><a class="map-primary" href="生理学题库.html?fav=1&amp;play=1">刷收藏题</a>' +
                '<a class="map-shuffle" href="生理学题库.html?fav=1&amp;play=1&amp;shuffle=1" title="打乱题目顺序刷题">' + SHUFFLE_ICON + '<span>乱序刷题</span></a></div>' +
                (typeof reciteMode !== 'undefined' ? '<a href="生理学题库.html?fav=1&amp;play=1&amp;recite=1">背题模式</a>' : '')
              : '') +
            '<a href="' + bankLink({ map: true }) + '">返回题库</a></div>';
          const nodes = CHAPTERS.map(ch => {
            const total = favList.filter(q => q.chapters.includes(ch.id)).length;
            return total ? {
              id: ch.id,
              label: ch.title,
              meta: total + ' 道题',
              href: '生理学题库.html?fav=1&play=1#c=' + ch.id
            } : null;
          }).filter(Boolean);
          map.innerHTML = studyMap('收藏集', favList.length ? '共 ' + favList.length + ' 道收藏' : '', nodes, actions);
          if (!favList.length) {
            map.querySelector('.map-actions')?.insertAdjacentHTML(
              'afterend',
              '<p class="map-empty">暂无收藏题目，做题时点击「☆ 收藏」即可加入。</p>'
            );
          }
          return;
        }

        origDrawMap();
        bundlePrimaryShuffle(map.querySelector('.map-actions'));
        if (!mapIsWrong) {
          const doneScoped = scoped.filter(q => Boolean(done[q.id])).length;
          saveBankProgressMeta('physiology', typeof progressKey === 'string' ? progressKey : 'physiology-question-bank-v2', doneScoped, scoped.length, true);
          renderMapProgress(map.querySelector('.map-root'), doneScoped, scoped.length);

          const actionsEl = map.querySelector('.map-actions');
          const resetBtn = map.querySelector('#reset-practice');
          if (actionsEl) {
            const link = document.createElement('a');
            link.className = 'fav-entry';
            link.href = '生理学题库.html?fav=1&map=1';
            link.innerHTML = '收藏 <span>' + favList.length + '</span>';
            if (resetBtn) actionsEl.insertBefore(link, resetBtn);
            else actionsEl.append(link);
          }

          const byChapter = new Map();
          for (const ch of CHAPTERS) byChapter.set(ch.id, { total: 0, done: 0 });
          for (const q of scoped) {
            const finished = Boolean(done[q.id]);
            for (const cid of q.chapters) {
              const stat = byChapter.get(cid);
              if (!stat) continue;
              stat.total++;
              if (finished) stat.done++;
            }
          }
          for (const nodeEl of map.querySelectorAll('.branches .map-node')) {
            const id = nodeEl.querySelector('.node-index')?.textContent?.trim();
            const stat = id ? byChapter.get(id) : null;
            if (stat) renderNodeProgress(nodeEl, stat.done, stat.total);
          }
        }
      };

      drawBankMap();
      addEventListener('pageshow', () => {
        try { done = JSON.parse(localStorage.getItem(progressKey) || '{}') || {}; } catch {}
        drawBankMap();
      });
      addEventListener('storage', e => {
        if (e.key === FAV_KEY || e.key === progressKey) {
          if (e.key === progressKey) {
            try { done = JSON.parse(localStorage.getItem(progressKey) || '{}') || {}; } catch {}
          }
          drawBankMap();
        }
      });
    } else if (document.body.matches('.bank-app[data-view="practice"]')) {
      const shuffleMode = params.get('shuffle') === '1';
      if (shuffleMode) shuffleInPlace(DATA);
      const allData = DATA.slice();
      const favSessionIds = new Set(Object.keys(favs).filter(k => favs[k]));
      const favBtn = makeFavButton();
      mountFavButton(favBtn);

      const updateButton = () => {
        const current = list[page];
        syncFavButton(favBtn, favs, current?.id || '');
      };

      favBtn.addEventListener('click', () => {
        const qid = favBtn.dataset.qid;
        if (!qid) return;
        favs = readFavs(FAV_KEY);
        const nowFav = toggleFav(FAV_KEY, favs, qid);
        if (favMode && nowFav) favSessionIds.add(qid);
        syncFavButton(favBtn, favs, qid);
      });

      const physCleared = typeof clearedInSession !== 'undefined' ? clearedInSession : new Set();
      const realIsWrong = typeof isWrongQuestion === 'function' ? isWrongQuestion : () => false;

      function syncPhysKeepButton(card, q) {
        if (!card || !q) return;
        card.querySelectorAll('[data-practice-action="remove"]').forEach(el => el.remove());
        const header = card.querySelector(':scope > header');
        let btn = card.querySelector('[data-mobile-keep-wrong]');
        if (!btn && header) {
          let actions = header.querySelector('.q-head-actions');
          if (!actions) {
            actions = document.createElement('div');
            actions.className = 'q-head-actions';
            const check = header.querySelector('.check');
            if (check) {
              header.insertBefore(actions, check);
              actions.appendChild(check);
            } else {
              header.appendChild(actions);
            }
          }
          btn = document.createElement('button');
          btn.type = 'button';
          btn.className = 'keep-wrong-btn';
          btn.dataset.mobileKeepWrong = '1';
          btn.hidden = true;
          actions.prepend(btn);
        }
        if (!btn) return;
        const isRecite = typeof reciteMode !== 'undefined' && reciteMode;
        const attempt = isRecite ? null : (hideReview(q) || (showingWrong() && retrying.has(q.id)) ? null : savedAttempt(q));
        const verdict = attempt ? attemptVerdict(attempt, answerIndexes(q)) : null;
        const visible = !isRecite && verdict === true && (physCleared.has(q.id) || (showingWrong() && reviewedInSession.has(q.id)));
        const kept = realIsWrong(q);
        btn.hidden = !visible;
        btn.classList.toggle('is-kept', kept);
        btn.setAttribute('aria-pressed', kept ? 'true' : 'false');
        btn.textContent = kept ? '✓ 已保留错题' : '保留错题';
        btn.title = kept ? '已保留在错题集中，点击取消保留' : '答对已默认移出错题集，点击可保留';
      }

      if (typeof setCompleted === 'function') {
        const origSetCompleted = setCompleted;
        setCompleted = function(card, value) {
          const id = card?.id;
          const question = id ? questionById.get(id) : null;
          const wasWrong = question ? realIsWrong(question) : false;
          const verdict = Array.isArray(value) && question ? attemptVerdict(value, answerIndexes(question)) : null;
          origSetCompleted(card, value);
          if (question && Array.isArray(value)) {
            if (verdict === true && (wasWrong || showingWrong())) {
              done[id] = { revision: question.option_revision || 0, indexes: value, wrong: false };
              physCleared.add(id);
              if (showingWrong()) reviewedInSession.add(id);
              saveProgress();
            } else if (verdict === false) {
              physCleared.delete(id);
            }
          } else if (id && !value) {
            physCleared.delete(id);
          }
          if (question) syncPhysKeepButton(card, question);
          if (typeof updateCount === 'function') updateCount();
        };
      }

      if (typeof refreshPractice === 'function') {
        const origRefreshPractice = refreshPractice;
        refreshPractice = function(card, question) {
          origRefreshPractice(card, question);
          syncPhysKeepButton(card, question);
        };
      }

      const origRender = render;
      render = function() {
        isWrongQuestion = q => realIsWrong(q) || reviewedInSession.has(q.id);
        try {
          if (favMode) {
            const pool = allData.filter(q => favSessionIds.has(q.id));
            DATA.length = 0;
            for (let i = 0; i < pool.length; i++) DATA.push(pool[i]);
            try {
              origRender();
            } finally {
              DATA.length = 0;
              for (let i = 0; i < allData.length; i++) DATA.push(allData[i]);
            }
            const backLink = document.querySelector('.practice-scope > a');
            if (backLink) {
              backLink.textContent = '‹ 收藏集';
              backLink.href = '生理学题库.html?fav=1&map=1';
            }
            const ctxEl = document.getElementById('context');
            if (ctxEl) {
              const chObj = CHAPTERS.find(c => c.id === chapter);
              const label = chObj ? '收藏 · ' + chObj.title : '收藏集';
              ctxEl.textContent = shuffleMode ? '乱序 · ' + label : label;
            }
            if (!list.length) {
              const qBox = document.getElementById('questions');
              if (qBox) qBox.innerHTML = '<p class="empty">当前范围没有收藏题目。</p>';
            }
          } else {
            origRender();
            if (shuffleMode) {
              const ctxEl = document.getElementById('context');
              if (ctxEl && !ctxEl.textContent.startsWith('乱序')) {
                ctxEl.textContent = '乱序 · ' + ctxEl.textContent;
              }
            }
          }
        } finally {
          isWrongQuestion = realIsWrong;
        }
        document.querySelectorAll('#questions .q').forEach(card => {
          const q = questionById.get(card.id);
          if (q) syncPhysKeepButton(card, q);
        });
        updateButton();
      };

      if (favMode || shuffleMode) {
        if (favMode) document.title = '生理学收藏集';
        page = 0;
        render();
      } else {
        document.querySelectorAll('#questions .q').forEach(card => {
          const q = questionById.get(card.id);
          if (q) syncPhysKeepButton(card, q);
        });
        updateButton();
      }

      // WebView may rebuild the practice page when returning from a checklist.
      const returnKey = 'course-return-q:' + location.pathname + location.search;
      const isBackForward = (() => {
        try {
          const nav = performance.getEntriesByType && performance.getEntriesByType('navigation')[0];
          return nav ? nav.type === 'back_forward' : false;
        } catch { return false; }
      })();
      const questions = document.getElementById('questions');
      if (questions) {
        questions.addEventListener('click', event => {
          const keepBtn = event.target.closest('[data-mobile-keep-wrong]');
          if (keepBtn) {
            const card = keepBtn.closest('.q');
            const q = card ? questionById.get(card.id) : null;
            if (!q) return;
            const nextWrong = !realIsWrong(q);
            const attempt = savedAttempt(q);
            done[card.id] = { revision: q.option_revision || 0, indexes: attempt || [], wrong: nextWrong };
            if (showingWrong()) reviewedInSession.add(card.id);
            physCleared.add(card.id);
            saveProgress();
            syncPhysKeepButton(card, q);
            if (typeof updateCount === 'function') updateCount();
            return;
          }
          const tag = event.target.closest('.tags a');
          const card = tag?.closest('.q');
          if (!card) return;
          const payload = {
            returnQuestion: card.id,
            returnPage: typeof page === 'number' ? page : 0,
            returnReviewed: typeof reviewedInSession !== 'undefined' ? [...reviewedInSession] : [],
            returnCleared: [...physCleared]
          };
          try { history.replaceState({ ...history.state, ...payload }, ''); } catch {}
          try { sessionStorage.setItem(returnKey, JSON.stringify({ ...payload, ts: Date.now() })); } catch {}
        });
      }
      let ctx = history.state?.returnQuestion ? history.state : null;
      if (!ctx && isBackForward) {
        try {
          const parsed = JSON.parse(sessionStorage.getItem(returnKey) || 'null');
          if (parsed && parsed.returnQuestion && Date.now() - (parsed.ts || 0) < 30 * 60 * 1000) ctx = parsed;
        } catch {}
      }
      if (ctx?.returnQuestion) {
        try { sessionStorage.removeItem(returnKey); } catch {}
        let restoredSession = false;
        if (typeof reviewedInSession !== 'undefined' && Array.isArray(ctx.returnReviewed)) {
          for (const id of ctx.returnReviewed) reviewedInSession.add(id);
          if (ctx.returnReviewed.length) restoredSession = true;
        }
        if (Array.isArray(ctx.returnCleared)) {
          for (const id of ctx.returnCleared) physCleared.add(id);
        }
        if (restoredSession) render();
        const position = list.findIndex(question => question.id === ctx.returnQuestion);
        if (position >= 0 && position !== page) {
          page = position;
          render();
        } else if (position < 0 && typeof ctx.returnPage === 'number' && list.length) {
          page = Math.max(0, Math.min(ctx.returnPage, list.length - 1));
          render();
        }
      }

      addEventListener('pageshow', () => {
        favs = readFavs(FAV_KEY);
        updateButton();
      });
      addEventListener('storage', e => {
        if (e.key !== FAV_KEY) return;
        favs = readFavs(FAV_KEY);
        updateButton();
      });
    }
    return;
  }

  // Medical Psychology question bank (mobile)
  if (document.body.dataset.screen === 'bank' && !document.body.classList.contains('bank-app') &&
      !document.body.classList.contains('desk-shell') && typeof qs !== 'undefined' && typeof chapterNames !== 'undefined') {
    const FAV_KEY = 'medpsych-favorites-v1';
    const favMode = params.get('fav') === '1' && !mistakesOnly;
    let favs = readFavs(FAV_KEY);

    if (typeof mobileMap !== 'undefined' && mobileMap) {
      const origRenderBankMap = renderBankMap;
      renderBankMap = function() {
        favs = readFavs(FAV_KEY);
        const scoped = qs.filter(questionScope.matches);
        const favList = scoped.filter(q => hasFav(favs, q.id));

        if (favMode) {
          document.title = '医学心理学收藏集';
          const nodes = Object.entries(chapterNames)
            .sort(([a], [b]) => a.localeCompare(b))
            .map(([id, title]) => {
              const total = favList.filter(q => linkedTopics(q).some(t => t.startsWith(id))).length;
              return total ? {
                href: bankLink({ fav: '1', chapter: id }),
                label: title,
                meta: total + ' 道题',
                id
              } : null;
            })
            .filter(Boolean);
          const actions = '<nav class="map-actions" aria-label="收藏刷题入口">' +
            (favList.length
              ? '<div class="map-primary-group"><a class="map-primary" href="' + bankLink({ fav: '1', play: '1' }) + '">刷收藏题</a>' +
                '<a class="map-shuffle" href="' + bankLink({ fav: '1', play: '1', shuffle: '1' }) + '" title="打乱题目顺序刷题">' + SHUFFLE_ICON + '<span>乱序刷题</span></a></div>' +
                (typeof reciteMode !== 'undefined' ? '<a href="' + bankLink({ fav: '1', play: '1', recite: '1' }) + '">背题模式</a>' : '')
              : '') +
            '<a href="bank.html">返回题库</a></nav>';
          bankMap.innerHTML = mindMap('收藏集', favList.length ? '共 ' + favList.length + ' 道收藏' : '', nodes, actions) +
            (!favList.length ? '<p class="map-empty">暂无收藏题目，做题时点击「☆ 收藏」即可加入。</p>' : '');
          return;
        }

        origRenderBankMap();
        bundlePrimaryShuffle(bankMap.querySelector('.map-actions'));
        if (!mistakesOnly) {
          const doneScoped = scoped.filter(q => Boolean(done[q.id])).length;
          saveBankProgressMeta('medpsych', typeof progressKey === 'string' ? progressKey : 'medpsych-bank-v1', doneScoped, scoped.length, true);
          const mapRoot = bankMap.querySelector('.map-root');
          if (mapRoot) {
            const sub = mapRoot.querySelector('p');
            if (sub) sub.remove();
            renderMapProgress(mapRoot, doneScoped, scoped.length);
          }

          const actionsEl = bankMap.querySelector('.map-actions');
          const resetBtn = bankMap.querySelector('[data-reset-practice]');
          if (actionsEl) {
            const link = document.createElement('a');
            link.className = 'fav-entry';
            link.href = 'bank.html?fav=1';
            link.innerHTML = '收藏 <span class="fav-count">' + favList.length + '</span>';
            if (resetBtn) actionsEl.insertBefore(link, resetBtn);
            else actionsEl.append(link);
          }

          for (const nodeEl of bankMap.querySelectorAll('.branches .map-node')) {
            const id = nodeEl.dataset.chapterId || nodeEl.querySelector('.node-index')?.textContent?.trim();
            if (!id) continue;
            const chQuestions = id === 'exam'
              ? scoped.filter(q => q.topic === 'exam')
              : scoped.filter(q => linkedTopics(q).some(t => t.startsWith(id)));
            const chDone = chQuestions.filter(q => Boolean(done[q.id])).length;
            renderNodeProgress(nodeEl, chDone, chQuestions.length);
          }
        }
      };

      renderBankMap();
      addEventListener('pageshow', () => {
        done = readStore(progressKey);
        renderBankMap();
      });
      addEventListener('storage', e => {
        if (e.key === FAV_KEY || e.key === progressKey) {
          if (e.key === progressKey) done = readStore(progressKey);
          renderBankMap();
        }
      });
    } else if (typeof mobileMap !== 'undefined' && !mobileMap) {
      const shuffleMode = params.get('shuffle') === '1';
      const shuffleRank = new Map();
      if (shuffleMode) {
        shuffleInPlace(qs.map(q => q.id)).forEach((id, i) => shuffleRank.set(id, i));
      }
      const favSessionIds = new Set(Object.keys(favs).filter(k => favs[k]));
      const favBtn = makeFavButton();
      mountFavButton(favBtn);

      favBtn.addEventListener('click', () => {
        const qid = favBtn.dataset.qid;
        if (!qid) return;
        favs = readFavs(FAV_KEY);
        const nowFav = toggleFav(FAV_KEY, favs, qid);
        if (favMode && nowFav) favSessionIds.add(qid);
        syncFavButton(favBtn, favs, qid);
      });

      const mpReviewed = typeof reviewedInSession !== 'undefined' ? reviewedInSession : new Set();
      const mpCleared = typeof clearedInSession !== 'undefined' ? clearedInSession : new Set();
      const realIsMistake = typeof isMistake === 'function' ? isMistake : () => false;
      const selfMarkBefore = new Map();

      function syncMpKeepButton(article, q, answeredCorrect) {
        if (!article || !q) return;
        article.querySelectorAll('[data-remove-mistake]').forEach(el => { el.hidden = true; });
        const header = article.querySelector(':scope > header.head');
        let btn = article.querySelector('[data-mobile-keep-mistake]');
        if (!btn && header) {
          let actions = header.querySelector('.q-head-actions');
          if (!actions) {
            actions = document.createElement('div');
            actions.className = 'q-head-actions';
            const tail = header.querySelector('.completed-label, label');
            if (tail) {
              header.insertBefore(actions, tail);
              actions.appendChild(tail);
            } else {
              header.appendChild(actions);
            }
          }
          btn = document.createElement('button');
          btn.type = 'button';
          btn.className = 'keep-wrong-btn';
          btn.dataset.mobileKeepMistake = '1';
          btn.hidden = true;
          actions.prepend(btn);
        }
        if (!btn) return;
        const isRecite = typeof reciteMode !== 'undefined' && reciteMode;
        const show = !isRecite && answeredCorrect && (mpCleared.has(q.id) || (mistakesOnly && mpReviewed.has(q.id)));
        const kept = realIsMistake(q);
        btn.hidden = !show;
        btn.classList.toggle('is-kept', kept);
        btn.setAttribute('aria-pressed', kept ? 'true' : 'false');
        btn.textContent = kept ? '✓ 已保留错题' : '保留错题';
        btn.title = kept ? '已保留在错题集中，点击取消保留' : '答对已默认移出错题集，点击可保留';
      }

      if (favMode) document.title = '医学心理学收藏集';
      const origVisible = visible;
      visible = function() {
        isMistake = q => realIsMistake(q) || mpReviewed.has(q.id);
        let results;
        try {
          results = origVisible();
        } finally {
          isMistake = realIsMistake;
        }
        if (favMode) results = results.filter(q => favSessionIds.has(q.id));
        if (shuffleMode) results = results.slice().sort((a, b) => (shuffleRank.get(a.id) ?? 0) - (shuffleRank.get(b.id) ?? 0));
        return results;
      };

      if (typeof grade === 'function') {
        const origGrade = grade;
        grade = function(article, q, selection) {
          const wasMistake = realIsMistake(q);
          const correct = isCorrect(q, selection);
          origGrade(article, q, selection);
          if (mistakesOnly) {
            mpReviewed.add(q.id);
            if (correct) {
              saveProgress(q, { selection: mainAttempt(q) || selection, outcome: done[q.id]?.outcome, mistake: false });
              mpCleared.add(q.id);
            } else {
              if (!wasMistake) saveProgress(q, { selection: mainAttempt(q) || selection, outcome: done[q.id]?.outcome, mistake: true });
              mpCleared.delete(q.id);
            }
          } else {
            if (correct && wasMistake) mpCleared.add(q.id);
            else if (!correct) mpCleared.delete(q.id);
          }
          syncMpKeepButton(article, q, correct);
          if (typeof updateStatus === 'function') updateStatus();
        };
      }

      if (typeof updateChoices === 'function') {
        const origUpdateChoices = updateChoices;
        updateChoices = function(article, q) {
          origUpdateChoices(article, q);
          const attempt = attemptFor(q);
          syncMpKeepButton(article, q, Boolean(attempt && isCorrect(q, attempt)));
        };
      }

      if (typeof updateSelfMark === 'function') {
        const origUpdateSelfMark = updateSelfMark;
        updateSelfMark = function(article, q) {
          origUpdateSelfMark(article, q);
          const outcome = mistakesOnly ? reviews.get(q.id) : done[q.id]?.outcome;
          if (selfMarkBefore.has(q.id)) {
            const wasMistake = selfMarkBefore.get(q.id);
            selfMarkBefore.delete(q.id);
            if (mistakesOnly) {
              mpReviewed.add(q.id);
              if (outcome === 'correct') {
                saveProgress(q, { selection: mainAttempt(q), outcome: done[q.id]?.outcome, mistake: false });
                mpCleared.add(q.id);
              } else {
                if (!wasMistake) saveProgress(q, { selection: mainAttempt(q), outcome: done[q.id]?.outcome, mistake: true });
                mpCleared.delete(q.id);
              }
            } else {
              if (outcome === 'correct' && wasMistake) mpCleared.add(q.id);
              else if (outcome === 'wrong') mpCleared.delete(q.id);
            }
            if (typeof updateStatus === 'function') updateStatus();
          }
          syncMpKeepButton(article, q, outcome === 'correct');
        };
      }

      const origDraw = draw;
      draw = function() {
        origDraw();
        if (favMode && practiceScope) {
          const scope = chapter ? chapterNames[chapter] : source.value || '全部章节';
          practiceScope.innerHTML = '<a href="bank.html?fav=1">‹ 收藏集</a><span>' + text((shuffleMode ? '乱序 · ' : '') + '收藏 · ' + scope) + '</span>';
          const emptyEl = root.querySelector('.empty');
          if (emptyEl) emptyEl.textContent = '当前筛选没有收藏题目。';
        } else if (shuffleMode && practiceScope) {
          const labelEl = practiceScope.querySelector('span');
          if (labelEl && !labelEl.textContent.startsWith('乱序')) {
            labelEl.textContent = '乱序 · ' + labelEl.textContent;
          }
        }
        mountFavButton(favBtn);
        const article = root.querySelector('.q');
        syncFavButton(favBtn, favs, article?.id || '');
      };

      if (favMode || shuffleMode) page = 0;

      // Return to the exact question (including wrong-question review) after opening a checklist knowledge point.
      const mpReturnKey = 'course-return-q:' + location.pathname + location.search;
      const mpBackForward = (() => {
        try {
          const nav = performance.getEntriesByType && performance.getEntriesByType('navigation')[0];
          return nav ? nav.type === 'back_forward' : false;
        } catch { return false; }
      })();
      if (root) {
        root.addEventListener('click', event => {
          const selfBtn = event.target.closest('[data-self-mark]');
          if (selfBtn) {
            const card = selfBtn.closest('.q');
            const q = card ? byId[card.id] : null;
            if (q) selfMarkBefore.set(q.id, realIsMistake(q));
          }
        }, true);

        root.addEventListener('click', event => {
          const keepBtn = event.target.closest('[data-mobile-keep-mistake]');
          if (keepBtn) {
            const card = keepBtn.closest('.q');
            const q = card ? byId[card.id] : null;
            if (!q) return;
            const nextMistake = !realIsMistake(q);
            saveProgress(q, { selection: mainAttempt(q), outcome: done[q.id]?.outcome, mistake: nextMistake });
            if (mistakesOnly) mpReviewed.add(q.id);
            mpCleared.add(q.id);
            syncMpKeepButton(card, q, true);
            if (typeof updateStatus === 'function') updateStatus();
            return;
          }
          const link = event.target.closest('.topic-links a, .topic-jump-chip, .qsource a[href*="checklist.html"]');
          const card = link?.closest('.q');
          if (!card) return;
          const payload = {
            returnQuestion: card.id,
            returnPage: typeof page === 'number' ? page : 0,
            returnReviewed: [...mpReviewed],
            returnCleared: [...mpCleared],
            returnReviews: typeof reviews !== 'undefined' ? [...reviews.entries()] : []
          };
          try { history.replaceState({ ...history.state, ...payload }, ''); } catch {}
          try { sessionStorage.setItem(mpReturnKey, JSON.stringify({ ...payload, ts: Date.now() })); } catch {}
        });
      }
      let mpCtx = history.state?.returnQuestion ? history.state : null;
      if (!mpCtx && mpBackForward) {
        try {
          const parsed = JSON.parse(sessionStorage.getItem(mpReturnKey) || 'null');
          if (parsed && parsed.returnQuestion && Date.now() - (parsed.ts || 0) < 30 * 60 * 1000) mpCtx = parsed;
        } catch {}
      }
      if (mpCtx?.returnQuestion) {
        try { sessionStorage.removeItem(mpReturnKey); } catch {}
        if (Array.isArray(mpCtx.returnReviewed)) {
          for (const id of mpCtx.returnReviewed) mpReviewed.add(id);
        }
        if (Array.isArray(mpCtx.returnCleared)) {
          for (const id of mpCtx.returnCleared) mpCleared.add(id);
        }
        if (typeof reviews !== 'undefined' && Array.isArray(mpCtx.returnReviews)) {
          for (const [k, v] of mpCtx.returnReviews) reviews.set(k, v);
        }
        const filtered = visible();
        const pageSize = typeof size === 'number' && size > 0 ? size : 1;
        const pos = filtered.findIndex(q => q.id === mpCtx.returnQuestion);
        if (pos >= 0) page = Math.floor(pos / pageSize);
        else if (typeof mpCtx.returnPage === 'number' && filtered.length) {
          page = Math.max(0, Math.min(mpCtx.returnPage, Math.max(0, Math.ceil(filtered.length / pageSize) - 1)));
        }
      }

      draw();
      addEventListener('pageshow', () => {
        favs = readFavs(FAV_KEY);
        const article = root.querySelector('.q');
        syncFavButton(favBtn, favs, article?.id || '');
      });
      addEventListener('storage', e => {
        if (e.key !== FAV_KEY) return;
        favs = readFavs(FAV_KEY);
        const article = root.querySelector('.q');
        syncFavButton(favBtn, favs, article?.id || '');
      });
    }
    return;
  }

  // Universal automatic bank map progress for any current or future mobile question bank
  if (!document.body.classList.contains('desk-shell')) {
    const genericMap = document.querySelector('#bank-map, .study-map[data-bank-progress], [data-screen="bank"] .study-map');
    if (genericMap) {
      let painting = false;
      const readNumber = (el, attr) => {
        if (!el || !el.hasAttribute(attr)) return null;
        const n = Number(el.getAttribute(attr));
        return Number.isFinite(n) ? n : null;
      };
      const observeOpts = {
        subtree: true,
        childList: true,
        attributes: true,
        attributeFilter: ['data-progress-done', 'data-progress-total', 'data-overall-done', 'data-overall-total', 'data-progress-disabled']
      };
      const observer = new MutationObserver(() => {
        if (!painting) paintGeneric();
      });
      const paintGeneric = () => {
        if (painting) return;
        painting = true;
        observer.disconnect();
        try {
          const currentMode = new URLSearchParams(location.search).get('mode');
          if (currentMode === 'wrong' || currentMode === 'mistakes' || genericMap.dataset.progressDisabled === 'true') {
            genericMap.querySelectorAll('.map-pie-wrap, .bank-pie').forEach(el => el.remove());
            genericMap.querySelectorAll('.has-pie').forEach(el => el.classList.remove('has-pie'));
            return;
          }
          const mapRoot = genericMap.querySelector('.map-root');
          const rootDone = readNumber(mapRoot, 'data-progress-done') ?? readNumber(genericMap, 'data-progress-done');
          const rootTotal = readNumber(mapRoot, 'data-progress-total') ?? readNumber(genericMap, 'data-progress-total');
          const overallDone = readNumber(genericMap, 'data-overall-done') ?? rootDone;
          const overallTotal = readNumber(genericMap, 'data-overall-total') ?? rootTotal;
          const slug = document.body.dataset.bankSlug || genericMap.dataset.bankSlug || location.pathname.split('/')[1] || '';
          const bankKey = document.body.dataset.bankKey || genericMap.dataset.bankKey || '';

          if (mapRoot && rootDone !== null && rootTotal !== null) {
            renderMapProgress(mapRoot, rootDone, rootTotal);
          }
          if (slug && rootTotal !== null) {
            saveBankProgressMeta(slug, bankKey, rootDone ?? 0, rootTotal, true);
          } else if (slug && overallTotal !== null && overallTotal > 0) {
            saveBankProgressMeta(slug, bankKey, overallDone ?? 0, overallTotal, false);
          }

          for (const nodeEl of genericMap.querySelectorAll('.branches .map-node')) {
            const nDone = readNumber(nodeEl, 'data-progress-done');
            const nTotal = readNumber(nodeEl, 'data-progress-total');
            if (nDone !== null && nTotal !== null) {
              renderNodeProgress(nodeEl, nDone, nTotal);
            }
          }
        } finally {
          observer.takeRecords();
          observer.observe(genericMap, observeOpts);
          painting = false;
        }
      };

      paintGeneric();
      addEventListener('pageshow', paintGeneric);
      addEventListener('storage', paintGeneric);
      addEventListener('course-practice-updated', paintGeneric);
    }
  }
})();
