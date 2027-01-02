// Run against assets extracted from the signed APK.
const {chromium} = require(process.env.COURSE_REVIEW_PLAYWRIGHT ||
  'C:/Program Files/WindowsApps/OpenAI.CodexPrimaryRuntime.v26-1207-868-0_26.1207.868.0_x64__3k8sg7r9htsxt/dependencies/node/node_modules/playwright');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');

const assets = path.resolve(process.argv[2]);
const origin = 'https://appassets.androidplatform.net';
const contentTypes = {
  '.html': 'text/html; charset=utf-8', '.css': 'text/css; charset=utf-8',
  '.js': 'application/javascript; charset=utf-8', '.png': 'image/png',
  '.jpg': 'image/jpeg', '.webp': 'image/webp', '.woff2': 'font/woff2', '.ttf': 'font/ttf',
};
const subjects = [
  {
    name: '生理学', folder: 'physiology', chapters: 12,
    chapter: 'c01', topic: 'k01-01', jump: '.q-jump', target: '生理学题库.html',
  },
  {
    name: '医学心理学', folder: 'medpsych', chapters: 11,
    chapter: 'c08', topic: 'k08d', jump: '.jump', target: 'bank.html',
  },
];

async function testWidth(browser, width) {
  const context = await browser.newContext({
    viewport: {width, height: 760}, isMobile: true, hasTouch: true,
    colorScheme: 'light', deviceScaleFactor: 1,
  });
  const failed = [];
  try {
    await context.route('**/*', async route => {
      const url = new URL(route.request().url());
      const file = path.resolve(assets, decodeURIComponent(url.pathname.slice(1)));
      if (url.origin !== origin || !file.startsWith(assets + path.sep) || !fs.existsSync(file)) {
        if (url.pathname !== '/favicon.ico') failed.push(url.href);
        await route.fulfill({status: 404, body: ''});
        return;
      }
      await route.fulfill({path: file, contentType: contentTypes[path.extname(file)]});
    });
    const page = await context.newPage();
    page.on('pageerror', error => failed.push(error.message));
    page.setDefaultTimeout(10000);
    await page.addInitScript(() => {
      window.CoursePacks = {
        status: id => sessionStorage.getItem(id) || '下载完整包 · 35.4 MB',
        download(id) {
          const retry = sessionStorage.getItem(id);
          sessionStorage.setItem(id, 'downloading:7080000:35400000:1500000');
          setTimeout(() => sessionStorage.setItem(id, retry ? 'ready' : '下载失败，点击重试'), 550);
        }
      };
    });
    for (const id of ['physiology','medpsych']) {
      await page.goto(origin + '/checklist.html');
      const link = page.locator('.course-choices a[href^="/'+id+'/"]');
      await link.getByText(/下载完整包/).waitFor();
      assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
      await link.click();
      await link.getByText(/20% · 7.08 MB \/ 35.40 MB · 1.50 MB\/s/).waitFor();
      assert.equal(await link.locator('progress').evaluate(el => el.position), 0.2);
      assert.ok(await link.evaluate(el => el.scrollWidth <= el.clientWidth));
      await link.getByText(/点击重试/).waitFor();
      await link.click();
      await page.waitForURL(url => url.pathname.startsWith('/'+id+'/'));
    }
    const menu = page.getByRole('navigation', {name: '学习入口'});
    const choices = page.getByRole('navigation', {name: '选择学科'});
    const tabs = page.getByRole('navigation', {name: '应用导航'});
    const tab = label => tabs.getByRole('link', {name: label, exact: true});
    const course = subject => choices.getByRole('link', {name: subject.name, exact: true});
    const location = () => decodeURIComponent(new URL(page.url()).pathname);
    const visibleMap = () => page.locator('.study-map:visible');
    const fit = async () => assert.ok(await page.evaluate(() =>
      document.documentElement.scrollWidth <= innerWidth &&
      [...document.querySelectorAll('.mobile-tabs a, .app-mark')].every(link =>
        !link.offsetWidth || link.scrollWidth <= link.clientWidth + 1)), page.url());
    const select = async (name, url) => {
      await page.getByRole('heading', {name, exact: true}).waitFor();
      assert.equal(location(), url);
      const expected = subjects.map(item => item.name);
      if (['/checklist.html', '/bank.html', '/mistakes.html'].includes(url)) expected.push('医学遗传学');
      assert.deepEqual(await choices.getByRole('link').allTextContents(), expected);
      await fit();
    };
    const checkMap = async subject => {
      await visibleMap().locator('.map-node').first().waitFor();
      assert.equal(await visibleMap().locator('.map-node').count(), subject.chapters);
      assert.ok(location().startsWith('/' + subject.folder + '/'));
      await fit();
    };

    await page.goto(origin + '/index.html');
    await page.getByRole('heading', {name: '课程随身练'}).waitFor();
    assert.deepEqual(await tabs.getByRole('link').allTextContents(), ['首页', '复习清单', '题库', '设置']);
    await fit();
    await menu.getByRole('link', {name: /复习清单/}).click();
    await select('复习清单', '/checklist.html');
    await course({name: '医学遗传学'}).click();
    const touch = await context.newCDPSession(page);
    async function swipe(step, y=295) {
      for(let i=0;i<=6;i++) {
        const x=width*(.5+step*(.31-i*.62/6));
        await touch.send('Input.dispatchTouchEvent',{type:i?'touchMove':'touchStart',touchPoints:[{x,y}]});
      }
      await touch.send('Input.dispatchTouchEvent',{type:'touchEnd',touchPoints:[]});
      await page.evaluate(() => new Promise(done => requestAnimationFrame(() => requestAnimationFrame(() => done()))));
    }
    const bankSwipes = async () => {
      const q = page.locator('.q:visible').first();
      const start = await q.getAttribute('id');
      assert.ok(start);
      await swipe(1);
      await page.locator('#'+start).waitFor({state:'hidden'});
      assert.notEqual(await q.getAttribute('id'), start);
      await swipe(-1);
      await page.locator('#'+start).waitFor();
    };
    const scores = page.locator('.scores');
    await scores.waitFor();
    assert.deepEqual(await scores.locator('b').allTextContents(), ['60','24','16']);
    assert.equal(await page.locator('main > section').count(), 16);
    assert.equal(await page.locator('.reader nav .branches a').count(), 16);
    assert.equal(await page.locator('.reader nav > a[href="recall.html"]:last-child').count(), 1);
    assert.equal(await page.locator('.reader main a[href*="recall.html"]').count(), 0);
    assert.equal(await page.locator('.master, .tools, #training, details[open], .reader aside').count(), 0);
    assert.equal(await page.locator('.practice').count(), 39);
    assert.equal(await page.locator('.quiz:not(.practice)').count(), 0);
    const answers = await page.locator('.practice').evaluateAll(items => items.filter(n =>
      n.firstElementChild.textContent.startsWith('英文')).map(n => n.querySelector('p').textContent));
    assert.equal(answers.length, 6);
    answers.forEach(a => assert.match(a, /[一-龥]{5}/));
    assert.equal(await page.locator('.chapter-title h2').count(), 16);
    assert.equal(await page.locator('.section-number').count(), 74);
    assert.equal(await page.locator('.case > .example-label').count(), 16);
    assert.equal(await page.locator('.case h3').filter({hasText:/^例题/}).count(), 0);
    const showing = page.locator('.reader main > section:visible');
    const showChapter = async id => {
      await page.locator('#' + id + ':visible').waitFor();
      assert.equal(await showing.count(), 1);
      await fit();
    };
    const chapter = async id => {
      if (!await scores.isVisible()) await showing.locator('footer a[href="#top"]').click();
      await page.locator('.reader nav a[href="#'+id+'"]').click();
      await showChapter(id);
    };
    assert.equal(await showing.count(), 0);
    await fit();
    assert.ok(await page.locator('.reader nav .branches a').evaluateAll(items=>items.every((item,i)=> !i ||
      (item.offsetTop+item.parentNode.offsetTop>items[i-1].offsetTop+items[i-1].parentNode.offsetTop &&
       item.getBoundingClientRect().left===items[0].getBoundingClientRect().left))));
    await chapter('s0');
    assert.equal(await page.locator('#s0 [data-quick]').count(), 11);
    await swipe(-1);
    await showChapter('s0');
    await showing.locator('.chapter-map a[href="#s1"]').click();
    await showChapter('s0');
    await showing.locator('footer a[href="#s2"]').click();
    await showChapter('s2');
    await swipe(-1);
    await showChapter('s0');
    await chapter('s12');
    await swipe(1);
    await showChapter('s6');
    await swipe(1);
    await showChapter('s14');
    await chapter('s16');
    await page.locator('#lab17 input').last().fill('0');
    assert.match(await page.locator('#lab17 output').innerText(), /50%/);
    await showing.locator('footer a[href="#s13"]').click();
    await showChapter('s13');
    await showing.locator('footer a[href="#top"]').click();
    await scores.waitFor();
    await chapter('s13');
    await swipe(1);
    await scores.waitFor();
    await chapter('s7');
    await page.locator('#lab8 input').first().fill('20');
    assert.match(await page.locator('#lab8 output').innerText(), /25% \/ 50% \/ 25%/);
    await chapter('s4');
    await page.locator('#cross button').click();
    assert.match(await page.locator('#frac').innerText(), /2\/3/);
    await showing.locator('footer a[href="#top"]').click();
    await page.locator('.reader nav > a[href="recall.html"]').click();
    await page.locator('#Q001:visible').waitFor();
    await page.evaluate(() => { location.hash = 'Q094'; });
    await page.locator('#Q094 [role=img]').waitFor();
    await page.waitForLoadState('load');
    assert.equal(await page.locator('article').count(), 130);
    assert.equal(await page.locator('#Q094 details[open]').count(), 0);
    await page.locator('#Q094 summary').click();
    await fit();
    await swipe(1);
    await page.locator('#Q095:visible').waitFor();
    await swipe(-1);
    await page.locator('#Q094:visible').waitFor();
    assert.equal(await page.locator('#Q094 details[open]').count(), 0);
    await page.getByText('返回讲义',{exact:true}).click();
    await scores.waitFor();
    await chapter('s4');
    await page.locator('#s4 .terms summary').first().click();
    await page.getByText('heterozygote',{exact:true}).waitFor();
    await page.locator('#practice5 summary').click();
    await page.locator('#practice5 p').waitFor();
    await chapter('s3');
    await showing.locator('.illustration > summary').first().click();
    await showing.locator('.illustration[open] .solution summary').click();
    await showing.locator('.illustration[open] .solution p').waitFor();
    await page.locator('.reader img').evaluateAll(images => Promise.all(images.map(img => {
      img.loading = 'eager';
      return img.decode();
    })));
    assert.equal(await page.locator('.reader img').count(), 24);
    assert.equal(await page.locator('.training,.resources,a[href*="figures.html"],footer a[href*=recall]').count(),0);
    await fit();
    await swipe(1);
    await showChapter('s4');
    await showing.locator('footer a[href="#top"]').click();
    await scores.waitFor();
    await page.locator('.course-switch').click();
    await select('复习清单', '/checklist.html');
    for (const subject of subjects) {
      await course(subject).click();
      await checkMap(subject);
      await visibleMap().locator(`a[href="#${subject.chapter}"]`).click();
      const nextChapter = subject.folder === 'physiology' ? 'c02' : 'c09';
      await page.locator('#'+subject.chapter+'.current-chapter').waitFor({state:'attached'});
      await swipe(1);
      await page.locator('#'+nextChapter+'.current-chapter').waitFor({state:'attached'});
      await swipe(-1);
      await page.locator('#'+subject.chapter+'.current-chapter').waitFor({state:'attached'});
      await visibleMap().locator(`a[href="#${subject.topic}"]`).click();
      const detail = page.locator('#' + subject.topic);
      await detail.waitFor();
      const nextTopic = await page.locator('.topic-pages a').last().getAttribute('href');
      assert.ok(nextTopic);
      await swipe(1);
      await page.locator(nextTopic+'.current-topic').waitFor();
      await swipe(-1);
      await detail.locator('input[type=checkbox]').check();
      await fit();
      await detail.locator(subject.jump).click();
      await page.locator('.q:visible').waitFor();
      assert.equal(location(), '/' + subject.folder + '/' + subject.target);
      await fit();
      await page.goBack();
      assert.ok(await detail.locator('input[type=checkbox]').isChecked());
      await page.getByRole('link', {name: '切换学科，当前学科' + subject.name}).click();
      await select('复习清单', '/checklist.html');
    }

    await tab('题库').click();
    await select('题库', '/bank.html');
    await course({name: '医学遗传学'}).click();
    await page.locator('#bank-map .map-node').first().waitFor();
    assert.equal(await page.locator('#bank-map .map-node').count(), 16);
    assert.equal(await page.locator('#bank-map .credit a').count(), 1);
    await page.locator('#bank-map a[href="#s0"]').click();
    await page.locator('#bank-study .choice').nth(1).click();
    await page.locator('#bank-study .bank-position a').click();
    await page.locator('#s1:visible').waitFor();
    await page.locator('footer a:visible').getByText('返回本题').click();
    await page.locator('#bank-study .choice.wrong').waitFor();
    await page.locator('#bank-study button').filter({hasText:'重做本题'}).click();
    await page.locator('#bank-study .choice').nth(2).click();
    await tab('题库').click();
    await select('题库', '/bank.html');
    await course(subjects[0]).click();
    await checkMap(subjects[0]);
    await page.locator('.map-primary').click();
    await bankSwipes();
    await page.locator('#next').click();
    const questionId = await page.locator('#questions .q').getAttribute('id');
    const tag = page.locator('#questions .tags a').first();
    const topicKey = (await tag.innerText()).split(' ')[0];
    await tag.tap();
    await page.locator('#k' + topicKey + '.current-topic').waitFor();
    assert.equal(location(), '/physiology/生理学复习清单.html');
    await page.goBack();
    await page.locator('#questions .q').waitFor();
    assert.equal(await page.locator('#questions .q').getAttribute('id'), questionId);
    await page.locator('.practice-scope a').click();
    await checkMap(subjects[0]);
    await tab('题库').click();
    await select('题库', '/bank.html');
    await course(subjects[1]).click();
    await checkMap(subjects[1]);
    await tab('题库').click();
    await select('题库', '/bank.html');
    assert.equal(await page.locator('a[href*="雨课堂"]').count(), 0);
    await course(subjects[1]).click();
    const summary = page.locator('.bank-map .map-root p');
    assert.equal(await summary.innerText(), '273 道题');
    await page.locator('#source summary').click();
    await page.locator('#source [data-action=none]').click();
    assert.equal(await summary.innerText(), '0 道题');
    await page.locator('#source input[value="雨课堂自主学习作业"]').check();
    assert.equal(await summary.innerText(), '7 道题');
    await page.locator('#type summary').click();
    await page.locator('#type [data-action=none]').click();
    await page.locator('#type input[value="简答题"]').check();
    assert.equal(await summary.innerText(), '4 道题');
    await page.locator('#type input[value="案例分析"]').check();
    await fit();
    await page.getByRole('link', {name: '直接刷题'}).click();
    await page.locator('.q:visible').waitFor();
    assert.match(await page.locator('#status').textContent(), /共 7 题/);
    assert.equal(await page.locator('.practice-pages option').count(), 7);
    await bankSwipes();
    const answer = page.locator('.q .original-answer');
    assert.equal(await answer.evaluate(node => node.open), false);
    await page.locator('.q [data-done]').check();
    assert.equal(await answer.evaluate(node => node.open), true);
    await page.locator('.q [data-done]').uncheck();
    assert.equal(await answer.evaluate(node => node.open), false);
    await page.locator('.practice-filters summary').first().click();
    await fit();
    await page.locator('.practice-scope a').click();
    assert.equal(await summary.innerText(), '7 道题');
    await page.locator('#source summary').click();
    await page.locator('#source [data-action=all]').click();
    assert.equal(await summary.innerText(), '27 道题');
    await page.locator('#type summary').click();
    await page.locator('#type [data-action=all]').click();
    assert.equal(await summary.innerText(), '273 道题');
    await tab('题库').click();

    if (width === 390) {
      // Seed one real wrong answer in each existing bank through its own controls.
      await page.goto(origin + '/physiology/生理学题库.html#q=N6d05871c7444895');
      const physCard = page.locator('#N6d05871c7444895');
      await physCard.locator('.choice-row').first().click();
      assert.equal(await physCard.locator('.practice-result').innerText(), '回答有误');
      await page.getByRole('link', {name: '切换学科，当前学科生理学'}).click();
      await select('题库', '/bank.html');
      await course(subjects[0]).click();
      await page.locator('#source > summary').click();
      await page.locator('#source input[value="G"]').check();
      await page.locator('#source > summary').click();
      await tab('题库').click();
      await course(subjects[1]).click();
      await page.getByRole('link', {name: '直接刷题'}).click();
      const medCard = page.locator('.q');
      await medCard.locator('.choice[data-choice="B"]').click();
      assert.equal(await medCard.locator('.choice[data-choice="B"]').getAttribute('data-result'), 'wrong');
      await page.locator('.practice-scope a').click();

      await tab('复习清单').click();
      await course(subjects[1]).click();
      await visibleMap().locator('a[href="#c09"]').click();
      await visibleMap().locator('a[href="#k09k"]').click();
      await page.locator('#k09k .jump').click();
      await page.locator('#aike-295973-05').waitFor();
      assert.match(await page.locator('#status').textContent(), /共 3 题/);
      await page.locator('#next').click();
      const added = page.locator('#aike-295973-06');
      assert.equal(await added.locator('.choice').count(), 5);
      await fit();
      assert.equal(await added.locator('.mobile-explanation').isVisible(), false);
      await added.locator('.choice[data-choice="D"]').click();
      assert.equal(await added.locator('.attempt-badge').innerText(), '正确');
      assert.match(await added.locator('.mobile-explanation').innerText(), /健康促进/);
      assert.equal(await added.locator('.mobile-explanation[open]').count(), 1);
      await added.locator('.mobile-explanation summary').click();
      assert.equal(await added.locator('.mobile-explanation[open]').count(), 0);
      await page.locator('.practice-scope a').click();
    }

    await tab('首页').click();
    await menu.getByRole('link', {name: /错题集/}).click();
    await select('错题集', '/mistakes.html');
    for (const subject of subjects) {
      await course(subject).click();
      await page.getByRole('link', {name: '重做全部错题'}).waitFor();
      assert.ok(location().startsWith('/' + subject.folder + '/'));
      assert.ok(['wrong', 'mistakes'].includes(new URL(page.url()).searchParams.get('mode')));
      if (width === 390) {
        await page.getByRole('link', {name: '重做全部错题'}).click();
        await page.locator('.q:visible').waitFor();
        assert.equal(await page.locator('.q .mobile-explanation:visible, .q details.answer:visible').count(), 0);
        await page.goBack();
      }
      await page.getByRole('link', {name: '切换学科，当前学科' + subject.name}).click();
      await select('错题集', '/mistakes.html');
    }

    await tab('设置').click();
    await page.getByRole('heading', {name: '设置', exact: true}).waitFor();
    assert.equal(await page.locator('#app-version').innerText(), '2.4.6');
    assert.equal(await page.locator('.settings-contact a[href="mailto:3551384867@qq.com"]').count(), 1);
    assert.equal(await page.getByText('3551384867', {exact: true}).count(), 1);
    assert.equal(await page.locator('#open-support').evaluate(node =>
      getComputedStyle(node).webkitTapHighlightColor), 'rgba(0, 0, 0, 0)');
    await page.locator('#open-support').tap();
    await page.locator('#support-notice button').tap();
    const defaultUrl = 'https://looyeii.github.io/study/latest.json';
    await page.addInitScript(() => {
      window.CourseUpdates = {
        defaultAddress: () => 'https://looyeii.github.io/study/latest.json',
        address() { return localStorage.getItem('update-url') || this.defaultAddress(); },
        addresses: () => localStorage.getItem('custom-urls') || '[]',
        removeCurrent() {
          const other = JSON.parse(this.addresses()).filter(address => address !== this.address());
          localStorage.setItem('custom-urls', JSON.stringify(other));
          localStorage.removeItem('update-url');
        },
        save(value) {
          if (!value.startsWith('https://')) return false;
          const other = new Set(JSON.parse(this.addresses()));
          if (value !== this.defaultAddress()) other.add(value);
          localStorage.setItem('custom-urls', JSON.stringify([...other]));
          localStorage.setItem('update-url', value);
          return true;
        },
        check() { window.checkedAddress = this.address(); },
      };
    });
    await page.reload();
    const input = page.locator('#update-url');
    const address = 'https://updates.example.com/update/latest.json';
    await page.locator('#check-update').click();
    assert.equal(await page.evaluate(() => window.checkedAddress), defaultUrl);
    await page.locator('#update-options summary').click();
    assert.equal(await page.locator('#clear-update').isVisible(), false);
    await input.fill('http://example.com/latest.json');
    await page.locator('#save-update').click();
    assert.match(await page.locator('#update-status').innerText(), /HTTPS/);
    await input.fill(address);
    await fit();
    await page.locator('#save-update').click();
    assert.equal(await page.evaluate(() => window.checkedAddress), address);
    await page.reload();
    await page.locator('#check-update').click();
    assert.equal(await page.evaluate(() => window.checkedAddress), address);
    await page.locator('#update-options summary').click();
    const addresses = page.locator('#update-list input');
    assert.equal(await addresses.count(), 2);
    assert.equal(await page.locator('#update-list :checked').inputValue(), address);
    await addresses.first().check();
    assert.equal(await page.locator('#clear-update').isVisible(), false);
    await addresses.last().check();
    await fit();
    await page.locator('#clear-update').click();
    await page.reload();
    assert.equal(await addresses.count(), 1);
    assert.equal(await page.locator('#update-list :checked').inputValue(), defaultUrl);
    await fit();
    await page.locator('#app-theme').selectOption('dark');
    await tab('复习清单').click();
    await course({name: '医学遗传学'}).click();
    await page.locator('.scores').waitFor();
    assert.equal(await page.locator('html').getAttribute('data-theme'), 'dark');
    await fit();
    await tab('题库').click();
    for (const subject of subjects) {
      await course(subject).click();
      await checkMap(subject);
      assert.equal(await page.locator('html').getAttribute('data-theme'), 'dark');
      await tab('题库').click();
    }
    assert.deepEqual(failed, []);
    console.log(`${width}px: genetics guide, two question banks, wrong-answer entry and shared settings passed`);
  } finally {
    await context.close();
  }
}

(async () => {
  const browser = await chromium.launch({channel: 'msedge', headless: true});
  try {
    for (const width of [320, 360, 390]) await testWidth(browser, width);
  } finally {
    await browser.close();
  }
})().catch(error => {
  console.error(error);
  process.exitCode = 1;
});
