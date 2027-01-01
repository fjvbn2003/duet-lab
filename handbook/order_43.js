(() => {
  'use strict';
  const codes = /*OBSERVED*/{};
  const params = new URLSearchParams(location.search);
  const langs = ['ko', 'en'];
  const pick = (q, list, fallback) => list.includes(q) ? q : fallback;
  let locale = pick(location.hash.slice(1), langs, pick(params.get('lang'), langs,
      navigator.language.toLowerCase().startsWith('ko') ? 'ko' : 'en'));
  let edition = pick(params.get('edition'), Object.keys(codes), 'earlier');
  let reversed = params.get('last') === 'restore';
  let separate = params.get('runs') === 'two';
  const articles = Array.from(document.querySelectorAll('.lab'));
  const T = (ko,en) => locale === 'ko' ? ko : en;
  const names = ['b.after', 'b.at-close'];
  const update = () => {
    const qp = new URLSearchParams({lang: locale, edition});
    if (reversed) qp.set('last', 'restore');
    if (separate) qp.set('runs', 'two');
    try { history.replaceState(null, '', '?' + qp); } catch {}
  };
  const line = (name, content, cls) => {
    const node = document.createElement(name);
    node.textContent = content;
    if (cls) node.className = cls;
    return node;
  };
  const render = (announce = false) => {
    document.documentElement.lang = locale;
    const a = document.getElementById(locale);
    articles.forEach(item => { item.hidden = item !== a; });
    document.title = a.querySelector('h1').textContent + ' · Duet Lab';
    a.querySelector('input[value='+edition+']').checked = true;
    a.dataset.order = reversed ? 'restore' : 'close';
    a.dataset.mode = separate ? 'separate' : 'both';
    a.dataset.edition = edition;
    const values = reversed ? [...names].reverse() : names;
    const index = reversed ? 3 : 2;
    const value = codes[edition][index];
    a.querySelector('.args').replaceChildren(...values.map((file,i) => {
      const unit = line('span','');
      if (separate) unit.append(line('span', T((i+1)+'회', 'Run '+(i+1)), 'count'));
      unit.append(line('code','--b '+file));
      if (!separate && i === 1 && value !== 2) unit.classList.add('used');
      return unit;
    }));
    a.querySelectorAll('.slip').forEach(slip => {
      const first = values[0] === slip.dataset.file;
      const read = separate || (!first && value !== 2);
      slip.dataset.first = String(first);
      slip.dataset.read = String(read);
      slip.querySelector('.state').textContent = separate ?
        T((first?'1':'2')+'회차에 읽음','Read in run '+(first?'1':'2')) :
        read ? T('이 파일만 읽음','Only file read') : T('읽지 않음','Not read');
    });
    const b = a.querySelector('[data-act=split]');
    b.textContent = separate ? T('한 번에 넣기','Use a single run') : T('한 파일씩 대조','Check one at a time');
    const status = a.querySelector('.reading');
    const rows = a.querySelectorAll('.log tbody tr');
    rows.forEach((r,i) => r.classList.toggle('run',separate ? i < 2 : i === index));
    const lead = line('h2','');
    const msg = line('p','');
    const result = separate ? 'split' : String(value);
    status.dataset.exit = result;
    if (separate) {
      lead.textContent = T('복원한 B에서만 43번이 빠졌습니다.','Only the restored B is missing 43.');
      const fragments = values.map(file => {
        const n = codes[edition][file === names[0] ? 1 : 0];
        const part = line('span','', 'one rc'+n);
        part.append(line('code', file),line('b',T('종료 '+n,'Exit '+n)));
        return part;
      });
      msg.append(...fragments);
    } else {
      const prefix = T('종료 '+value, 'Exit '+value);
      const statement = [
        T('마감본과 일치','The closing file matches'),
        T('복원본에서 43번 누락','43 missing from the restore'),
        T('두 파일 모두 읽기 전 중단','Stopped before reading either file')
      ][value];
      lead.append(line('span',prefix,'number'),document.createTextNode(' '+statement));
      msg.textContent = [
        T('마지막에 넣은 마감본만 읽었습니다. 복원한 B에는 여전히 42번만 있습니다.',
          'Only the closing file was read. The restored B still holds just order 42.'),
        T('복원본을 마지막에 넣었습니다. 달라진 건 두 파일의 순서뿐입니다.',
          'The restored copy came last. Only the order of the two files changed.'),
        T('두 번째 --b를 받으면 Lab이 멈춥니다. 한 파일씩 대조해 두 결과를 확인하세요.',
          'A second --b stops the command. Run each file separately to see both results.')
      ][value];
    }
    const intro = line('span', T('입력 순서 ', 'Argument order ') + values.join(', ') + '. ', 'sr-only');
    status.replaceChildren(intro,lead,msg);
    if (announce) update();
  };
  for (const a of articles) {
    a.querySelector('.language').addEventListener('click', e => {
      if (e.ctrlKey || e.metaKey || e.shiftKey || e.altKey) return;
      e.preventDefault();
      locale = locale === 'ko' ? 'en' : 'ko';
      render(true);
      document.querySelector('.lab:not([hidden]) .language').focus({preventScroll:true});
    });
    a.querySelector('.print').addEventListener('click', () => window.print());
    a.querySelectorAll('input[type=radio]').forEach(el => el.addEventListener('change', () => {
      if (el.checked) { edition = el.value; render(true); }
    }));
    a.querySelector('[data-act=swap]').addEventListener('click', () => { reversed = !reversed; render(true); });
    a.querySelector('[data-act=split]').addEventListener('click', () => { separate = !separate; render(true); });
  }
  window.addEventListener('hashchange', () => {
    const next = location.hash.slice(1);
    if (langs.includes(next)) { locale = next; render(); }
  });
  render();
  document.documentElement.classList.add('ready');
})();
