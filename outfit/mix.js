/* 내 옷으로 코디 (2026-12-07). 입력한 아이템 1~2개를 고정하고, 오늘 날씨(window.W: tmin,tmax,rain)에 맞춰
   나머지(상의·하의·겉옷·신발)를 색 궁합 규칙으로 채워 3벌 추천. 서버 없이 페이지 안에서만 동작. */
(function () {
  const W = window.W || { tmin: 10, tmax: 15, rain: false };
  const BAND = W.tmax >= 28 ? 'hot' : W.tmax >= 23 ? 'warm' : W.tmax >= 17 ? 'mild' : W.tmax >= 10 ? 'cool' : W.tmax >= 4 ? 'cold' : 'freezing';
  const BI = ['hot', 'warm', 'mild', 'cool', 'cold', 'freezing'].indexOf(BAND);
  const SEASON = ['summer', 'summer', 'spring', 'fall', 'winter', 'winter'][BI];

  // ---- 색: [이름, hex, 영어, 별칭들, 종류(n=무채·기본색, a=포인트색), 어두운가]
  const COLORS = [
    ['블랙', '#242424', 'black', ['검정', '검은', '블랙'], 'n', 1], ['화이트', '#ECEBE6', 'white', ['흰', '하양', '화이트'], 'n', 0],
    ['오프화이트', '#F1EFE8', 'off white', ['오프화이트'], 'n', 0], ['크림', '#E8E1D0', 'cream', ['크림', '아이보리'], 'n', 0],
    ['베이지', '#C8B79A', 'beige', ['베이지'], 'n', 0], ['카멜', '#A88456', 'camel', ['카멜'], 'n', 0],
    ['브라운', '#4A3125', 'brown', ['브라운', '갈색', '밤색'], 'n', 1], ['그레이', '#A9A9A6', 'grey', ['그레이', '회색', '멜란지'], 'n', 0],
    ['차콜', '#45474B', 'charcoal', ['차콜', '진회색'], 'n', 1], ['네이비', '#2B3247', 'navy', ['네이비', '남색', '곤색'], 'n', 1],
    ['인디고', '#34425E', 'indigo', ['인디고', '진청'], 'n', 1], ['연청', '#7E95B5', 'light wash', ['연청'], 'n', 0],
    ['흑청', '#2F3134', 'black', ['흑청'], 'n', 1], ['카키', '#7B7553', 'khaki', ['카키'], 'n', 1], ['올리브', '#5E6146', 'olive', ['올리브'], 'n', 1],
    ['라이트블루', '#B9C7D8', 'light blue', ['라이트블루', '하늘', '스카이'], 'n', 0],
    ['오렌지', '#D9733A', 'orange', ['오렌지', '주황'], 'a', 0], ['레드', '#B53A33', 'red', ['레드', '빨간', '빨강'], 'a', 1],
    ['버건디', '#6B2A35', 'burgundy', ['버건디', '와인', '자주'], 'a', 1], ['그린', '#3F6B4E', 'green', ['그린', '초록', '녹색'], 'a', 1],
    ['머스타드', '#C9A23A', 'mustard', ['머스타드', '노란', '노랑', '옐로'], 'a', 0], ['핑크', '#E3A9B4', 'pink', ['핑크', '분홍'], 'a', 0],
    ['퍼플', '#6C5A8C', 'purple', ['퍼플', '보라'], 'a', 1], ['민트', '#A8D5C2', 'mint', ['민트'], 'a', 0],
    ['블루', '#2F5FA8', 'blue', ['블루', '파란', '파랑'], 'a', 1], ['브릭', '#9C4A32', 'rust', ['브릭', '테라코타', '벽돌'], 'a', 1],
  ];
  const CI = {}; COLORS.forEach(c => CI[c[0]] = { name: c[0], hex: c[1], en: c[2], kind: c[4], dark: !!c[5] });
  // 포인트색과 어울리는 색 (앞일수록 잘 어울림)
  const PAIR = {
    '오렌지': ['네이비', '크림', '인디고', '차콜', '화이트', '베이지', '블랙'], '레드': ['네이비', '블랙', '크림', '그레이', '인디고', '차콜'],
    '버건디': ['네이비', '그레이', '크림', '차콜', '베이지', '카멜'], '그린': ['베이지', '크림', '네이비', '화이트', '브라운', '인디고'],
    '머스타드': ['네이비', '차콜', '크림', '인디고', '브라운', '그레이'], '핑크': ['그레이', '네이비', '화이트', '베이지', '인디고'],
    '퍼플': ['그레이', '블랙', '크림', '차콜', '화이트'], '민트': ['화이트', '베이지', '네이비', '그레이', '연청'],
    '블루': ['화이트', '베이지', '크림', '그레이', '차콜'], '브릭': ['크림', '네이비', '베이지', '올리브', '인디고'],
  };
  // 기본색끼리 잘 어울리는 짝
  const GOOD = {
    '블랙': ['화이트', '그레이', '카멜', '크림', '차콜', '베이지'], '화이트': ['네이비', '블랙', '인디고', '베이지', '차콜', '올리브'],
    '오프화이트': ['네이비', '인디고', '차콜', '카키', '브라운', '올리브'], '크림': ['브라운', '네이비', '차콜', '인디고', '올리브', '카멜'],
    '베이지': ['네이비', '화이트', '브라운', '인디고', '블랙', '올리브'], '카멜': ['블랙', '네이비', '크림', '차콜', '그레이'],
    '브라운': ['크림', '베이지', '인디고', '오프화이트', '네이비'], '그레이': ['네이비', '블랙', '화이트', '차콜', '카멜'],
    '차콜': ['크림', '화이트', '그레이', '카멜', '라이트블루'], '네이비': ['화이트', '베이지', '그레이', '크림', '카멜', '라이트블루'],
    '인디고': ['화이트', '크림', '그레이', '브라운', '베이지'], '연청': ['화이트', '네이비', '베이지', '블랙', '크림'],
    '흑청': ['화이트', '그레이', '카멜', '크림'], '카키': ['화이트', '네이비', '블랙', '크림'], '올리브': ['크림', '화이트', '베이지', '블랙', '네이비'],
    '라이트블루': ['네이비', '베이지', '차콜', '화이트', '그레이'],
  };

  // ---- 옷: [이름, 역할, 입는 기온대(0=hot..5=freezing), 영어, 별칭(위에서부터 먼저 맞음), 스타일 a단정 b캐주얼 c편안, 기본색들]
  const G = [
    ['데님 재킷', 'outer', [2, 3], 'denim jacket', ['청자켓', '청재킷', '데님 자켓', '데님 재킷', '트러커'], 'b', ['인디고', '연청']],
    ['셔츠 재킷', 'outer', [2, 3], 'overshirt', ['셔츠 자켓', '셔츠 재킷', '오버셔츠'], 'c', ['카키', '차콜', '네이비']],
    ['니트 가디건', 'outer', [2, 3], 'cardigan', ['가디건'], 'c', ['네이비', '차콜', '그레이', '크림']],
    ['코치 재킷', 'outer', [2, 3], 'coach jacket', ['코치'], 'b', ['블랙', '네이비']],
    ['언컨 블레이저', 'outer', [2, 3, 4], 'blazer', ['블레이저', '자켓 정장', '수트'], 'a', ['네이비', '차콜', '그레이']],
    ['트렌치코트', 'outer', [3], 'trench coat', ['트렌치'], 'a', ['베이지', '카키', '네이비']],
    ['필드 재킷', 'outer', [3, 4], 'field jacket', ['필드', '야상'], 'b', ['카키', '올리브', '네이비']],
    ['해링턴 재킷', 'outer', [3], 'harrington jacket', ['해링턴'], 'c', ['네이비', '베이지', '블랙']],
    ['스웨이드 재킷', 'outer', [3], 'suede jacket', ['스웨이드'], 'c', ['브라운', '카멜']],
    ['레더 재킷', 'outer', [3, 4], 'leather jacket', ['가죽', '레더', '라이더'], 'b', ['블랙', '브라운']],
    ['봄버 재킷', 'outer', [3, 4], 'bomber jacket', ['봄버', 'ma-1', 'ma1'], 'b', ['올리브', '블랙', '네이비']],
    ['울 코트', 'outer', [4, 5], 'wool overcoat', ['울 코트', '울코트', '코트'], 'a', ['카멜', '차콜', '네이비', '블랙']],
    ['피코트', 'outer', [4], 'peacoat', ['피코트'], 'a', ['네이비', '블랙']],
    ['경량 패딩', 'outer', [4], 'light down jacket', ['경량'], 'c', ['네이비', '블랙', '베이지']],
    ['보아 플리스 재킷', 'outer', [4], 'sherpa fleece jacket', ['플리스', '후리스', '보아'], 'c', ['크림', '브라운', '네이비']],
    ['숏 패딩', 'outer', [4, 5], 'short puffer jacket', ['숏패딩', '숏 패딩', '패딩'], 'b', ['블랙', '네이비', '크림', '올리브']],
    ['롱 패딩', 'outer', [5], 'long puffer coat', ['롱패딩', '롱 패딩'], 'c', ['블랙', '네이비']],
    ['다운 파카', 'outer', [5], 'down parka', ['파카'], 'b', ['네이비', '카키', '블랙']],
    ['무스탕', 'outer', [5], 'shearling jacket', ['무스탕'], 'b', ['브라운', '블랙']],
    ['재킷', 'outer', [2, 3, 4], 'jacket', ['자켓', '재킷', '점퍼', '아우터'], 'b', ['네이비', '블랙', '카키']],
    ['반팔 티', 'top', [0, 1], 't-shirt', ['반팔'], 'b', ['화이트', '블랙', '그레이', '네이비']],
    ['린넨 셔츠', 'top', [0, 1], 'linen shirt', ['린넨'], 'a', ['오프화이트', '라이트블루', '베이지']],
    ['피케 폴로', 'top', [0, 1], 'polo shirt', ['피케', '폴로'], 'a', ['네이비', '화이트', '블랙']],
    ['니트 폴로', 'top', [1, 2], 'knit polo', ['니트 폴로', '니트폴로', '카라 니트'], 'a', ['네이비', '크림', '차콜']],
    ['터틀넥 니트', 'top', [3, 4, 5], 'turtleneck', ['터틀넥', '폴라', '목폴라'], 'a', ['블랙', '크림', '그레이', '차콜']],
    ['후드 스웻셔츠', 'top', [2, 3, 4, 5], 'hoodie', ['후드', '후디'], 'b', ['그레이', '차콜', '네이비']],
    ['맨투맨', 'top', [2, 3, 4], 'sweatshirt', ['맨투맨', '스웻'], 'b', ['그레이', '네이비', '차콜', '크림']],
    ['크루넥 니트', 'top', [3, 4, 5], 'crewneck sweater', ['니트', '스웨터', '라운드 니트'], 'c', ['크림', '네이비', '그레이', '차콜']],
    ['옥스퍼드 셔츠', 'top', [1, 2, 3, 4], 'oxford shirt', ['셔츠', '남방'], 'a', ['오프화이트', '라이트블루', '화이트']],
    ['긴팔 티', 'top', [1, 2, 3], 'long sleeve tee', ['긴팔', '롱슬리브', '티셔츠', '티'], 'c', ['화이트', '그레이', '네이비', '블랙']],
    ['치노 숏츠', 'bottom', [0], 'shorts', ['반바지', '숏츠', '쇼츠'], 'b', ['베이지', '네이비', '카키']],
    ['스트레이트 데님', 'bottom', [0, 1, 2, 3, 4, 5], 'jeans', ['청바지', '데님', '진', '청'], 'b', ['인디고', '흑청', '연청']],
    ['와이드 슬랙스', 'bottom', [1, 2, 3, 4, 5], 'trousers', ['슬랙스', '정장 바지', '정장바지'], 'a', ['차콜', '그레이', '블랙', '네이비']],
    ['치노 팬츠', 'bottom', [1, 2, 3, 4], 'chinos', ['치노', '면바지'], 'c', ['베이지', '네이비', '올리브', '차콜']],
    ['와이드 이지팬츠', 'bottom', [0, 1, 2], 'relaxed pants', ['이지팬츠', '조거', '트레이닝', '츄리닝'], 'c', ['그레이', '블랙', '차콜']],
    ['코듀로이 팬츠', 'bottom', [3, 4, 5], 'corduroy pants', ['코듀로이', '골덴'], 'c', ['브라운', '베이지', '크림', '올리브']],
    ['로퍼', 'shoes', [0, 1, 2, 3, 4], 'loafers', ['로퍼'], 'a', ['브라운', '블랙']],
    ['더비 슈즈', 'shoes', [3, 4, 5], 'derby shoes', ['더비', '구두'], 'a', ['블랙', '브라운']],
    ['부츠', 'shoes', [4, 5], 'boots', ['부츠', '첼시'], 'b', ['블랙', '브라운']],
    ['캔버스 스니커즈', 'shoes', [0, 1, 2], 'canvas sneakers', ['캔버스'], 'b', ['화이트', '블랙']],
    ['레더 스니커즈', 'shoes', [0, 1, 2, 3, 4, 5], 'sneakers', ['스니커즈', '운동화', '신발'], 'c', ['화이트', '블랙', '그레이']],
  ].map(g => ({ name: g[0], role: g[1], bands: g[2], en: g[3], alias: g[4], style: g[5], colors: g[6] }));
  const ROLE_KO = { outer: '겉옷', top: '상의', bottom: '하의', shoes: '신발' };

  // ---- 입력 해석: "오렌지 니트, 연청 데님" → [{g, color}]
  function parse(text) {
    const out = [], miss = [];
    text.split(/[,\n+/·]|그리고|하고|랑/).map(s => s.trim()).filter(Boolean).forEach(s => {
      const low = s.toLowerCase();
      let color = null, best = 0;
      COLORS.forEach(c => c[3].forEach(a => { if (low.includes(a) && a.length > best) { color = c[0]; best = a.length; } }));
      let g = null, gl = 0;
      G.forEach(x => x.alias.forEach(a => { if (low.includes(a) && a.length > gl) { g = x; gl = a.length; } }));
      if (!g) { miss.push(s); return; }
      if (g.name === '스트레이트 데님' && /자켓|재킷|셔츠/.test(low)) return;   // 위에서 걸러짐(안전장치)
      out.push({ g, color, raw: s });
    });
    return { items: out, miss };
  }

  // ---- 색 점수: 고정된 색들과 얼마나 어울리나
  function score(c, others, role) {
    let s = 0;
    const ci = CI[c];
    const acc = others.filter(o => CI[o].kind === 'a');
    if (ci.kind === 'a') s -= acc.length ? 100 : 30;   // 포인트색은 한 곳만, 채우는 쪽에선 되도록 기본색
    acc.forEach(a => { const i = (PAIR[a] || []).indexOf(c); s += i < 0 ? -20 : 12 - i * 2; });
    others.filter(o => CI[o].kind === 'n').forEach(o => {
      const i = (GOOD[o] || []).indexOf(c); if (i >= 0) s += 6 - i;
      if (o === c) s -= 8;   // 같은 색 겹침 줄이기
    });
    if (W.rain && (role === 'bottom' || role === 'shoes') && !ci.dark) s -= 15;
    return s;
  }

  const STYLES = [
    { key: 'a', label: '단정하게', pref: { outer: ['언컨 블레이저', '트렌치코트', '울 코트', '피코트', '니트 가디건', '롱 패딩'], top: ['옥스퍼드 셔츠', '터틀넥 니트', '니트 폴로', '린넨 셔츠', '크루넥 니트'], bottom: ['와이드 슬랙스', '치노 팬츠'], shoes: ['로퍼', '더비 슈즈'] } },
    { key: 'b', label: '캐주얼하게', pref: { outer: ['데님 재킷', '필드 재킷', '봄버 재킷', '숏 패딩', '다운 파카', '코치 재킷'], top: ['맨투맨', '후드 스웻셔츠', '반팔 티', '긴팔 티', '크루넥 니트'], bottom: ['스트레이트 데님', '치노 숏츠'], shoes: ['레더 스니커즈', '캔버스 스니커즈', '부츠'] } },
    { key: 'c', label: '편안하게', pref: { outer: ['니트 가디건', '셔츠 재킷', '해링턴 재킷', '경량 패딩', '보아 플리스 재킷', '롱 패딩'], top: ['크루넥 니트', '긴팔 티', '맨투맨', '반팔 티', '피케 폴로'], bottom: ['치노 팬츠', '코듀로이 팬츠', '와이드 이지팬츠', '치노 숏츠'], shoes: ['레더 스니커즈', '로퍼'] } },
  ];
  const byName = n => G.find(g => g.name === n);
  const ok = g => g.bands.includes(BI);
  const needOuter = BI >= 3 || (BI === 2 && W.tmin < 12);

  function build(fixed) {
    const looks = [], seen = new Set();
    STYLES.forEach((st, si) => {
      const pick = {}; fixed.forEach(f => { (pick[f.g.role] = pick[f.g.role] || []).push(f); });
      const roles = ['outer', 'top', 'bottom', 'shoes'].filter(r => r !== 'outer' || needOuter || pick.outer);
      const items = [];
      // 고정 아이템 (색 없으면 나중에 정함)
      roles.forEach(r => (pick[r] || []).forEach(f => items.push({ g: f.g, color: f.color, fixed: true, role: r })));
      roles.forEach(r => {
        if (pick[r]) return;
        let cands = st.pref[r].map(byName).filter(g => g && ok(g));
        if (!cands.length) cands = G.filter(g => g.role === r && ok(g) && g.name !== '재킷');
        // 이미 다른 스타일에서 쓴 옷은 뒤로
        cands.sort((x, y) => seen.has(x.name) - seen.has(y.name));
        items.push({ g: cands[0], color: null, fixed: false, role: r });
      });
      // 색 정하기: 고정 색 → 겉옷 → 상의 → 하의 → 신발 순서
      const order = { top: 1, outer: 2, bottom: 3, shoes: 4 };
      items.sort((a, b) => (b.color ? 1 : 0) - (a.color ? 1 : 0) || order[a.role] - order[b.role]);
      items.forEach(it => {
        if (it.color) return;
        const others = items.filter(o => o !== it && o.color).map(o => o.color);
        const denim = /데님/.test(it.g.name), DEN = ['인디고', '연청', '흑청'];
        const pool = it.g.colors.concat(it.role === 'shoes' || denim ? [] : Object.keys(GOOD).filter(c => !it.g.colors.includes(c) && !DEN.includes(c)));
        const ranked = pool.map((c, i) => [c, score(c, others, it.role) - i * 0.5 + (it.g.colors.includes(c) ? 3 : 0)]).sort((a, b) => b[1] - a[1]);
        // 스타일마다 조금씩 다른 색 (동점 근처면 si 번째)
        const top = ranked.filter(x => x[1] >= ranked[0][1] - 3);
        it.color = top[si % top.length][0];
      });
      items.sort((a, b) => ({ outer: 0, top: 1, bottom: 2, shoes: 3 })[a.role] - ({ outer: 0, top: 1, bottom: 2, shoes: 3 })[b.role]);
      items.forEach(it => seen.add(it.g.name));
      looks.push({ style: st.label, items });
    });
    return looks;
  }

  function tip(lk) {
    const t = [];
    const acc = lk.items.filter(i => CI[i.color].kind === 'a');
    if (acc.length) t.push(`포인트는 ${acc[0].color} 한 곳만 — 나머지는 차분하게.`);
    if (lk.items.some(i => i.role === 'outer') && W.tmax - W.tmin >= 8) t.push('일교차가 커서 겉옷은 벗기 쉽게.');
    if (W.rain) t.push('비 소식 — 어두운 하의·신발, 우산 챙기기.');
    if (!t.length) t.push('톤을 맞춰 깔끔하게.');
    return t.join(' ');
  }
  const pin = lk => 'https://www.pinterest.co.kr/search/pins/?q=' + encodeURIComponent(
    lk.items.filter(i => i.role !== 'shoes').map(i => CI[i.color].en + ' ' + i.g.en).join(' ') + ' men ' + SEASON + ' outfit');
  const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]);

  function render() {
    const box = document.getElementById('mixOut'), txt = document.getElementById('mixIn').value;
    localStorage.setItem('mixIn', txt);
    const { items, miss } = parse(txt);
    if (!items.length) { box.innerHTML = `<p class="mx-warn">옷 종류를 못 알아봤어요. 예: <b>오렌지 니트</b>, <b>연청 데님</b>, <b>네이비 코트</b></p>`; return; }
    const looks = build(items);
    const w = `<p class="mx-w">오늘 ${W.tmin}°/${W.tmax}°${W.rain ? ' · 비' : ''} 기준${needOuter ? ' · 겉옷 포함' : ''}${miss.length ? ` · 못 알아본 것: ${esc(miss.join(', '))}` : ''}</p>`;
    box.innerHTML = w + looks.map((lk, i) => `<div class="mx-card"><div class="mx-k">MY LOOK ${'ABC'[i]} · ${lk.style}</div>
      <div class="mx-t">${esc(lk.items.filter(x => x.role !== 'shoes').slice(0, 2).map(x => x.color + ' ' + x.g.name).join(' + '))}</div>
      ${lk.items.map(x => `<div class="mx-i"><span class="mx-s" style="background:${CI[x.color].hex}"></span><span class="mx-r">${ROLE_KO[x.role]}</span>${esc(x.g.name)} · ${esc(x.color)}${x.fixed ? ' <em>내 옷</em>' : ''}</div>`).join('')}
      <div class="mx-tip">💡 ${esc(tip(lk))}</div>
      <a class="btn" href="${pin(lk)}" target="_blank" rel="noopener">📌 비슷한 실제 착용 사진 보기</a>
      <a class="btn mx-save" href="${saveUrl(lk)}" target="_blank" rel="noopener">💾 이 코디 저장 → 매일 추천 후보에 추가</a></div>`).join('');
  }

  // 2026-12-07 사용자: 내가 가진 옷으로 만든 코디를 매일 추천 후보(looks.py)에 넣기.
  // 정적 페이지라 직접 못 씀 → GitHub '새 파일' 화면을 내용 채워 열고, 'Commit changes' 누르면 outfit/my_looks/ 에 저장.
  const BANDS = ['hot', 'warm', 'mild', 'cool', 'cold', 'freezing'];
  function saveUrl(lk) {
    let bs = [0, 1, 2, 3, 4, 5].filter(b => lk.items.every(i => i.g.bands.includes(b)));
    if (!bs.length) bs = [BI];
    const top = lk.items.find(i => i.role === 'top');
    const kind = top && /셔츠/.test(top.g.name) ? 'shirt' : top && /폴로/.test(top.g.name) ? 'polo' : 'tee';
    const now = new Date(), p = n => String(n).padStart(2, '0');
    const stamp = `${now.getFullYear()}${p(now.getMonth() + 1)}${p(now.getDate())}-${p(now.getHours())}${p(now.getMinutes())}${p(now.getSeconds())}`;
    const rec = {
      title: lk.items.filter(x => x.role !== 'shoes').slice(0, 2).map(x => x.color + ' ' + x.g.name).join(' + '),
      kind, bands: bs.map(b => BANDS[b]), saved: stamp.slice(0, 8),
      items: lk.items.map(x => ({ name: x.g.name + ' · ' + x.color, color: CI[x.color].hex, role: x.role })),
      tip: tip(lk).replace(/ ?비 소식 — [^.]*\./, '').trim() || '내 옷으로 만든 코디.',
      pin: decodeURIComponent(pin(lk).split('q=')[1]),
    };
    return 'https://github.com/wpaud16/ML-private/new/main?filename=' + encodeURIComponent(`outfit/my_looks/${stamp}.json`)
      + '&value=' + encodeURIComponent(JSON.stringify(rec, null, 1)) + '&message=' + encodeURIComponent('내 코디 저장: ' + rec.title);
  }

  window.mixInit = function () {
    const i = document.getElementById('mixIn');
    i.value = localStorage.getItem('mixIn') || '';
    document.getElementById('mixGo').onclick = render;
    i.addEventListener('keydown', e => { if (e.key === 'Enter') render(); });
    document.querySelectorAll('.mx-ex').forEach(b => b.onclick = () => { i.value = b.textContent; render(); });
    if (i.value) render();
  };
})();
