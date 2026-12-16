"""코디 후보 (노멀코어 · 남성 170/66 · M). 기온대별로 고르고 최근 3일과 겹치지 않게 돌린다. 브랜드명 없음."""
C = dict(navy='#2B3247', charcoal='#45474B', khaki='#7B7553', offwhite='#F1EFE8', indigo='#34425E', brown='#4A3125',
         black='#242424', grey='#A9A9A6', beige='#C8B79A', white='#ECEBE6', olive='#5E6146', camel='#A88456',
         lightblue='#B9C7D8', darkgrey='#5A5B5E', cream='#E8E1D0', denim='#55698A', blackdenim='#2F3134', stone='#9C9B97',
         # 2026-12-14 추가 (색 조합 다양화)
         burgundy='#6B2A35', forest='#2F4A3A', mustard='#C49A3A', rust='#9A4A2C', sky='#9FB8D6', sage='#9AA58C',
         slate='#4F6275', oatmeal='#D9CDB8', ecru='#E6DCC6', chocolate='#3E2A20', lightdenim='#8FA6C4',
         # 2026-12-14 사용자 보유 색: 파랑·밝은 파랑·연두·오렌지·라이트브라운·청바지 여러 톤
         blue='#2F5DA8', brightblue='#4F8FD8', lime='#A9C76A', orange='#D9772E', lightbrown='#A47A55', midwash='#5B76A0')
KO = dict(navy='네이비', charcoal='차콜', khaki='카키', offwhite='오프화이트', indigo='인디고', brown='다크브라운', black='블랙',
          grey='그레이', beige='베이지', white='화이트', olive='올리브', camel='카멜', lightblue='라이트블루', darkgrey='다크그레이',
          cream='크림', denim='데님', blackdenim='흑청', stone='스톤', burgundy='버건디', forest='포레스트그린', mustard='머스터드',
          rust='러스트', sky='스카이블루', sage='세이지', slate='슬레이트블루', oatmeal='오트밀', ecru='에크루', chocolate='초콜릿',
          lightdenim='연청', blue='블루', brightblue='밝은 블루', lime='연두', orange='오렌지', lightbrown='라이트브라운', midwash='중청')


def it(name, color, role):
    return dict(name=name, color=C[color], role=role)


# (최저 기온대 기준) band: hot(최고 28+), warm(23~27), mild(17~22), cool(10~16), cold(4~9), freezing(~3)
LOOKS = {
    'hot': [
        ('화이트 티 + 베이지 치노', 'tee', [it('오버핏 반팔 티 · 화이트', 'white', 'top'), it('와이드 치노 반바지 · 베이지', 'beige', 'bottom'), it('캔버스 스니커즈 · 화이트', 'white', 'shoes')], '반팔은 어깨선 살짝 내려오는 M. 반바지는 무릎 위 3cm.'),
        ('린넨 셔츠 + 네이비 숏츠', 'shirt', [it('린넨 반팔 셔츠 · 오프화이트', 'offwhite', 'top'), it('치노 숏츠 · 네이비', 'navy', 'bottom'), it('스니커즈 · 그레이', 'stone', 'shoes')], '단추 2개 풀고 밑단은 빼서 시원하게.'),
        ('블랙 티 + 그레이 와이드', 'tee', [it('반팔 티 · 블랙', 'black', 'top'), it('와이드 이지팬츠 · 그레이', 'grey', 'bottom'), it('스니커즈 · 화이트', 'white', 'shoes')], '이지팬츠는 발목이 살짝 보이게.'),
        ('피케 폴로 + 카키 숏츠', 'polo', [it('피케 폴로 · 네이비', 'navy', 'top'), it('치노 숏츠 · 카키', 'khaki', 'bottom'), it('로퍼 · 다크브라운', 'brown', 'shoes')], '폴로 단추는 하나만 풀기.'),
    ],
    'warm': [
        ('옥스퍼드 셔츠 + 네이비 치노', 'shirt', [it('옥스퍼드 셔츠 · 라이트블루', 'lightblue', 'top'), it('치노 팬츠 · 네이비', 'navy', 'bottom'), it('스니커즈 · 화이트', 'white', 'shoes')], '소매 두 번 롤업, 밑단은 반만 넣기.'),
        ('헤비 티 + 인디고 데님', 'tee', [it('헤비 반팔 티 · 오프화이트', 'offwhite', 'top'), it('스트레이트 데님 · 인디고', 'indigo', 'bottom'), it('스니커즈 · 블랙', 'black', 'shoes')], '두께감 있는 티라 혼자 입어도 단정.'),
        ('니트 폴로 + 차콜 슬랙스', 'polo', [it('반팔 니트 폴로 · 네이비', 'navy', 'top'), it('와이드 슬랙스 · 차콜', 'charcoal', 'bottom'), it('로퍼 · 다크브라운', 'brown', 'shoes')], '니트 폴로는 레귤러핏 M.'),
        ('스트라이프 티 + 베이지 치노', 'tee', [it('긴팔 티 · 그레이', 'grey', 'top'), it('치노 팬츠 · 베이지', 'beige', 'bottom'), it('스니커즈 · 화이트', 'white', 'shoes')], '소매는 팔꿈치까지 걷어서.'),
    ],
    'mild': [
        ('셔츠 재킷 레이어드', 'tee', [it('크루넥 티셔츠 · 그레이', 'grey', 'top'), it('셔츠 재킷 · 카키', 'khaki', 'outer'), it('스트레이트 데님 · 블랙', 'blackdenim', 'bottom'), it('스니커즈 · 블랙', 'black', 'shoes')], '셔츠 재킷은 단추 열고 걸치듯. 낮에 더우면 손에.'),
        ('차분한 니트 폴로', 'polo', [it('니트 폴로 · 네이비', 'navy', 'top'), it('와이드 슬랙스 · 차콜', 'charcoal', 'bottom'), it('로퍼 · 다크브라운', 'brown', 'shoes')], '단추 하나 풀고 소매는 그대로.'),
        ('깔끔한 옥스퍼드 셔츠', 'shirt', [it('옥스퍼드 셔츠 · 화이트', 'offwhite', 'top'), it('치노 팬츠 · 네이비', 'navy', 'bottom'), it('스니커즈 · 그레이', 'stone', 'shoes')], '밑단은 반만 넣어 깔끔하게.'),
        ('데님 재킷 + 화이트 티', 'tee', [it('트러커 데님 재킷 · 인디고', 'indigo', 'outer'), it('헤비 크루넥 티 · 오프화이트', 'offwhite', 'top'), it('치노 팬츠 · 베이지', 'beige', 'bottom'), it('캔버스 스니커즈 · 화이트', 'white', 'shoes')], '데님 재킷은 단추 열고. 낮엔 어깨에 걸쳐도 OK.'),
        ('맨투맨 + 올리브 치노', 'tee', [it('맨투맨 · 차콜', 'charcoal', 'top'), it('치노 팬츠 · 올리브', 'olive', 'bottom'), it('스니커즈 · 화이트', 'white', 'shoes')], '맨투맨은 밑단 고무가 골반에 걸리는 길이.'),
        # 2026-11-19 추가
        ('네이비 가디건 + 셔츠', 'shirt', [it('옥스퍼드 셔츠 · 화이트', 'offwhite', 'top'), it('니트 가디건 · 네이비', 'navy', 'outer'), it('치노 팬츠 · 베이지', 'beige', 'bottom'), it('로퍼 · 다크브라운', 'brown', 'shoes')], '가디건 단추는 아래 하나만 잠그기.'),
        ('코치재킷 + 화이트 티', 'tee', [it('크루넥 티셔츠 · 화이트', 'white', 'top'), it('코치 재킷 · 블랙', 'black', 'outer'), it('와이드 이지팬츠 · 그레이', 'grey', 'bottom'), it('스니커즈 · 화이트', 'white', 'shoes')], '코치재킷은 지퍼·단추 열고 가볍게.'),
    ],
    'cool': [
        ('네이비 블레이저 + 화이트 셔츠', 'shirt', [it('옥스퍼드 셔츠 · 화이트', 'offwhite', 'top'), it('언컨 블레이저 · 네이비', 'navy', 'outer'), it('와이드 슬랙스 · 그레이', 'grey', 'bottom'), it('로퍼 · 다크브라운', 'brown', 'shoes')], '블레이저 단추는 열고, 셔츠 단추 하나 풀기.'),
        ('크루넥 니트 + 셔츠 깃', 'shirt', [it('크루넥 니트 · 네이비', 'navy', 'top'), it('옥스퍼드 셔츠 · 라이트블루', 'lightblue', 'top'), it('치노 팬츠 · 베이지', 'beige', 'bottom'), it('스니커즈 · 화이트', 'white', 'shoes')], '니트 위로 셔츠 깃만 살짝, 밑단도 2cm.'),
        ('카키 필드재킷', 'tee', [it('헤비 크루넥 티 · 오프화이트', 'offwhite', 'top'), it('필드 재킷 · 카키', 'khaki', 'outer'), it('스트레이트 데님 · 인디고', 'indigo', 'bottom'), it('스니커즈 · 블랙', 'black', 'shoes')], '재킷은 허리 스트링 살짝 조여서.'),
        ('차콜 가디건 레이어드', 'tee', [it('크루넥 티 · 화이트', 'white', 'top'), it('니트 가디건 · 차콜', 'charcoal', 'outer'), it('와이드 슬랙스 · 블랙', 'black', 'bottom'), it('로퍼 · 블랙', 'black', 'shoes')], '가디건 단추 모두 풀고 티가 보이게.'),
        ('스웻 후드 + 코치재킷', 'tee', [it('후드 스웻셔츠 · 그레이', 'grey', 'top'), it('코치 재킷 · 네이비', 'navy', 'outer'), it('스트레이트 데님 · 블랙', 'blackdenim', 'bottom'), it('스니커즈 · 화이트', 'white', 'shoes')], '후드는 재킷 밖으로 깔끔하게 꺼내기.'),
        # 2026-11-19 추가 (같은 코디가 2~3일마다 반복되던 문제)
        ('스웨이드 재킷 + 크림 니트', 'tee', [it('크루넥 니트 · 크림', 'cream', 'top'), it('스웨이드 트러커 재킷 · 브라운', 'brown', 'outer'), it('스트레이트 데님 · 인디고', 'indigo', 'bottom'), it('스니커즈 · 화이트', 'white', 'shoes')], '스웨이드는 단추 열고, 니트는 밑단을 접지 않고 그대로.'),
        ('울 오버셔츠 + 터틀넥', 'tee', [it('얇은 터틀넥 니트 · 크림', 'cream', 'top'), it('울 오버셔츠 · 차콜', 'charcoal', 'outer'), it('치노 팬츠 · 베이지', 'beige', 'bottom'), it('로퍼 · 다크브라운', 'brown', 'shoes')], '오버셔츠는 단추 다 열고 재킷처럼.'),
        ('해링턴 재킷 + 옥스퍼드', 'shirt', [it('옥스퍼드 셔츠 · 라이트블루', 'lightblue', 'top'), it('해링턴 재킷 · 네이비', 'navy', 'outer'), it('와이드 슬랙스 · 그레이', 'grey', 'bottom'), it('스니커즈 · 화이트', 'white', 'shoes')], '재킷 지퍼는 가슴 아래까지만.'),
        ('트렌치코트 + 네이비 니트', 'tee', [it('크루넥 니트 · 네이비', 'navy', 'top'), it('트렌치코트 · 베이지', 'beige', 'outer'), it('스트레이트 데님 · 블랙', 'blackdenim', 'bottom'), it('로퍼 · 블랙', 'black', 'shoes')], '트렌치 벨트는 뒤로 묶어 깔끔하게.'),
    ],
    'cold': [
        ('울 코트 + 터틀넥', 'tee', [it('터틀넥 니트 · 블랙', 'black', 'top'), it('싱글 울 코트 · 카멜', 'camel', 'outer'), it('울 슬랙스 · 차콜', 'charcoal', 'bottom'), it('더비 슈즈 · 블랙', 'black', 'shoes')], '코트는 무릎 위 기장, 단추 열고 걸치기.'),
        ('경량 패딩 + 니트', 'tee', [it('크루넥 니트 · 크림', 'cream', 'top'), it('경량 패딩 재킷 · 네이비', 'navy', 'outer'), it('치노 팬츠 · 베이지', 'beige', 'bottom'), it('스니커즈 · 화이트', 'white', 'shoes')], '경량 패딩은 니트 위로 딱 맞게 M.'),
        ('발마칸 코트 + 셔츠', 'shirt', [it('옥스퍼드 셔츠 · 화이트', 'offwhite', 'top'), it('발마칸 코트 · 차콜', 'charcoal', 'outer'), it('스트레이트 데님 · 인디고', 'indigo', 'bottom'), it('로퍼 · 다크브라운', 'brown', 'shoes')], '셔츠 단추 끝까지 잠그고 코트는 열어서.'),
        ('플리스 + 블랙 데님', 'tee', [it('하프집 플리스 · 오프화이트', 'offwhite', 'top'), it('스트레이트 데님 · 블랙', 'blackdenim', 'bottom'), it('스니커즈 · 그레이', 'stone', 'shoes')], '플리스 지퍼는 반쯤 내려서.'),
        ('숏 패딩 + 그레이 니트', 'tee', [it('크루넥 니트 · 그레이', 'grey', 'top'), it('숏 패딩 · 블랙', 'black', 'outer'), it('와이드 슬랙스 · 차콜', 'charcoal', 'bottom'), it('스니커즈 · 화이트', 'white', 'shoes')], '숏 패딩은 엉덩이 위 기장, 바지는 넉넉하게.'),
        # 2026-11-19 추가
        ('더플코트 + 후드', 'tee', [it('후드 스웻셔츠 · 그레이', 'grey', 'top'), it('더플코트 · 네이비', 'navy', 'outer'), it('치노 팬츠 · 베이지', 'beige', 'bottom'), it('스니커즈 · 화이트', 'white', 'shoes')], '후드는 코트 깃 밖으로 꺼내 캐주얼하게.'),
        ('피코트 + 크림 터틀넥', 'tee', [it('터틀넥 니트 · 크림', 'cream', 'top'), it('피코트 · 네이비', 'navy', 'outer'), it('울 슬랙스 · 그레이', 'grey', 'bottom'), it('더비 슈즈 · 블랙', 'black', 'shoes')], '피코트는 단추 잠그면 더 단정해요.'),
        ('울 블레이저 + 니트', 'tee', [it('크루넥 니트 · 그레이', 'grey', 'top'), it('울 블레이저 · 차콜', 'charcoal', 'outer'), it('와이드 슬랙스 · 블랙', 'black', 'bottom'), it('로퍼 · 블랙', 'black', 'shoes')], '두꺼운 니트 위라 블레이저는 한 치수 여유 있게.'),
        ('보아 플리스 재킷 + 맨투맨', 'tee', [it('맨투맨 · 네이비', 'navy', 'top'), it('보아 플리스 재킷 · 크림', 'cream', 'outer'), it('스트레이트 데님 · 인디고', 'indigo', 'bottom'), it('스니커즈 · 블랙', 'black', 'shoes')], '보아 재킷은 지퍼 반쯤 열기.'),
        ('봄버 재킷 + 크림 니트', 'tee', [it('크루넥 니트 · 크림', 'cream', 'top'), it('봄버 재킷 · 올리브', 'olive', 'outer'), it('와이드 슬랙스 · 차콜', 'charcoal', 'bottom'), it('스니커즈 · 화이트', 'white', 'shoes')], '봄버는 허리선 기장, 니트 밑단이 살짝 보이게.'),
    ],
    'freezing': [
        ('롱 패딩 + 터틀넥', 'tee', [it('터틀넥 니트 · 차콜', 'charcoal', 'top'), it('롱 패딩 · 블랙', 'black', 'outer'), it('기모 슬랙스 · 블랙', 'black', 'bottom'), it('부츠 · 블랙', 'black', 'shoes')], '목도리 하나 더하면 체감 온도가 확 달라져요.'),
        ('덕다운 숏패딩 + 니트', 'tee', [it('크루넥 니트 · 네이비', 'navy', 'top'), it('덕다운 숏패딩 · 카키', 'olive', 'outer'), it('기모 데님 · 인디고', 'indigo', 'bottom'), it('스니커즈 · 블랙', 'black', 'shoes')], '안에 히트텍류 이너 필수.'),
        ('울 코트 + 경량 패딩 레이어드', 'tee', [it('터틀넥 니트 · 크림', 'cream', 'top'), it('경량 패딩 조끼 · 블랙', 'black', 'outer'), it('울 코트 · 차콜', 'charcoal', 'outer'), it('울 슬랙스 · 그레이', 'grey', 'bottom'), it('더비 슈즈 · 블랙', 'black', 'shoes')], '코트 안에 패딩 조끼로 보온, 겉은 깔끔하게.'),
        ('후드 + 숏패딩', 'tee', [it('후드 스웻셔츠 · 그레이', 'grey', 'top'), it('숏 패딩 · 네이비', 'navy', 'outer'), it('기모 이지팬츠 · 블랙', 'black', 'bottom'), it('스니커즈 · 화이트', 'white', 'shoes')], '후드는 패딩 밖으로 꺼내 캐주얼하게.'),
        # 2026-11-19 추가
        ('블랙 롱코트 + 그레이 터틀넥', 'tee', [it('터틀넥 니트 · 그레이', 'grey', 'top'), it('롱 울 코트 · 블랙', 'black', 'outer'), it('울 슬랙스 · 차콜', 'charcoal', 'bottom'), it('더비 슈즈 · 블랙', 'black', 'shoes')], '코트 안에 얇은 이너 하나 더 — 목도리는 그레이 톤.'),
        ('다운 파카 + 크림 니트', 'tee', [it('크루넥 니트 · 크림', 'cream', 'top'), it('다운 파카 · 네이비', 'navy', 'outer'), it('기모 데님 · 인디고', 'indigo', 'bottom'), it('부츠 · 다크브라운', 'brown', 'shoes')], '파카 후드는 바람 불 때만 쓰기.'),
        ('크림 숏패딩 + 차콜 후드', 'tee', [it('후드 스웻셔츠 · 차콜', 'charcoal', 'top'), it('숏 패딩 · 크림', 'cream', 'outer'), it('기모 이지팬츠 · 그레이', 'grey', 'bottom'), it('스니커즈 · 블랙', 'black', 'shoes')], '밝은 패딩엔 어두운 하의로 균형.'),
        ('무스탕 + 블랙 터틀넥', 'tee', [it('터틀넥 니트 · 블랙', 'black', 'top'), it('무스탕 재킷 · 브라운', 'brown', 'outer'), it('스트레이트 데님 · 블랙', 'blackdenim', 'bottom'), it('부츠 · 블랙', 'black', 'shoes')], '무스탕은 지퍼 열고, 올블랙 이너로 깔끔하게.'),
        ('카멜 더플코트 + 셔츠 니트', 'shirt', [it('옥스퍼드 셔츠 · 화이트', 'offwhite', 'top'), it('크루넥 니트 · 네이비', 'navy', 'top'), it('더플코트 · 카멜', 'camel', 'outer'), it('울 슬랙스 · 차콜', 'charcoal', 'bottom'), it('로퍼 · 다크브라운', 'brown', 'shoes')], '셔츠 깃만 니트 밖으로.'),
    ],
}

RAIN_SHOES = it('레더 스니커즈 · 블랙', 'black', 'shoes')
LIGHT = {'white', 'offwhite', 'beige', 'cream', 'stone', 'grey'}


def band(tmin, tmax):
    if tmax >= 28: return 'hot'
    if tmax >= 23: return 'warm'
    if tmax >= 17: return 'mild'
    if tmax >= 10: return 'cool'
    if tmax >= 4: return 'cold'
    return 'freezing'


# ---- 핀터레스트 검색어 (2026-11-19): 한국어 긴 검색어는 엉뚱한 결과가 많아 영어 핵심 단어로 ----
COLOR_EN = {'오프화이트': 'off white', '화이트': 'white', '베이지': 'beige', '네이비': 'navy', '그레이': 'grey', '블랙': 'black',
            '다크브라운': 'dark brown', '브라운': 'brown', '카키': 'khaki', '라이트블루': 'light blue', '인디고': 'indigo',
            '차콜': 'charcoal', '올리브': 'olive', '카멜': 'camel', '크림': 'cream',
            '버건디': 'burgundy', '포레스트그린': 'forest green', '머스터드': 'mustard', '러스트': 'rust', '스카이블루': 'sky blue',
            '세이지': 'sage green', '슬레이트블루': 'slate blue', '오트밀': 'oatmeal', '에크루': 'ecru', '초콜릿': 'chocolate brown',
            '연청': 'light wash', '중청': 'medium wash', '블루': 'blue', '밝은 블루': 'bright blue', '연두': 'lime green', '오렌지': 'orange', '라이트브라운': 'light brown', '흑청': 'black', '스톤': 'stone', '다크그레이': 'dark grey'}
GARMENT_EN = [  # (정규식, 영어) 위에서부터 먼저 맞는 것
    (r'스트라이프 셔츠', 'striped shirt'), (r'스트라이프', 'striped tee'), (r'와이드 데님', 'wide jeans'), (r'플란넬', 'flannel shirt'), (r'럭비', 'rugby shirt'), (r'헨리넥', 'henley'), (r'와플', 'waffle knit tee'),
    (r'케이블', 'cable knit sweater'), (r'하프집 니트', 'half zip sweater'), (r'초어', 'chore jacket'),
    (r'바시티', 'varsity jacket'), (r'퀼팅', 'quilted jacket'), (r'데님 재킷', 'denim jacket'), (r'코듀로이', 'corduroy pants'),
    (r'카고', 'cargo pants'), (r'린넨 팬츠', 'linen pants'),
    (r'반팔 니트 폴로|니트 폴로', 'knit polo'), (r'피케 폴로', 'polo shirt'), (r'린넨', 'linen shirt'),
    (r'옥스퍼드', 'oxford shirt'), (r'터틀넥', 'turtleneck'), (r'크루넥 니트', 'crewneck sweater'),
    (r'가디건', 'cardigan'), (r'후드', 'hoodie'), (r'맨투맨', 'sweatshirt'), (r'하프집 플리스', 'half zip fleece'),
    (r'보아 플리스', 'sherpa fleece jacket'), (r'긴팔 티', 'long sleeve tee'), (r'반팔|티셔츠|티$', 't-shirt'),
    (r'숏 ?패딩', 'short puffer jacket'), (r'롱 패딩', 'long puffer coat'), (r'경량 패딩 조끼', 'puffer vest'),
    (r'경량 패딩', 'light down jacket'), (r'다운 파카', 'down parka'), (r'더플', 'duffle coat'), (r'피코트', 'peacoat'),
    (r'트렌치', 'trench coat'), (r'발마칸', 'balmacaan coat'), (r'코트', 'wool overcoat'), (r'블레이저', 'blazer'),
    (r'셔츠 재킷|오버셔츠', 'overshirt'), (r'트러커 데님', 'denim jacket'), (r'스웨이드', 'suede jacket'),
    (r'필드', 'field jacket'), (r'코치', 'coach jacket'), (r'해링턴', 'harrington jacket'), (r'봄버', 'bomber jacket'),
    (r'무스탕', 'shearling jacket'), (r'반바지|숏츠', 'shorts'), (r'데님', 'jeans'), (r'치노', 'chinos'),
    (r'슬랙스', 'trousers'), (r'이지팬츠', 'relaxed pants'),
]
SEASON_EN = {'hot': 'summer', 'warm': 'summer', 'mild': 'spring', 'cool': 'fall', 'cold': 'winter', 'freezing': 'winter'}
STYLE_EN = ['minimal', 'casual', 'street style', 'korean style', 'smart casual', 'clean']


def en_item(name):
    import re
    g, _, c = name.partition(' · ')
    for pat, e in GARMENT_EN:
        if re.search(pat, g):
            return f"{COLOR_EN.get(c.strip(), '')} {e}".strip()
    return None


def pin_query(items, b, n):
    """outer → top → bottom 핵심 3개 + 계절 + (날마다 바뀌는) 스타일 단어."""
    order = {'outer': 0, 'top': 1, 'bottom': 2}
    xs = sorted((x for x in items if x['role'] in order), key=lambda x: order[x['role']])
    words = [w for w in (en_item(x['name']) for x in xs) if w][:3]
    return ' '.join(words + ['men', SEASON_EN[b], 'outfit', STYLE_EN[n % len(STYLE_EN)]])


def my_looks(b):
    """2026-12-07 사용자: 코디 페이지 '내 옷으로 코디'에서 저장한 코디(outfit/my_looks/*.json) — 내 옷이라 확실 → 후보에 추가.
    저장 때 정한 기온대(bands)에 맞는 날만. 제목은 그대로 (사용자: '내 옷' 표시 빼기)."""
    import glob, json, os
    out = []
    for f in sorted(glob.glob(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'my_looks', '*.json'))):
        try:
            r = json.load(open(f, encoding='utf-8'))
            if b in (r.get('bands') or []) and r.get('items'):
                out.append((r['title'], r.get('kind', 'tee'), r['items'], r.get('tip', ''), r.get('pin')))
        except Exception as e:
            print('my_looks', f, e)
    return out


# ---- 조합형 코디 (2026-12-14 사용자: '맨날 똑같다' → 색·아이템 다양하게) ----
# 고정 코디(LOOKS)는 하루 1벌만, 나머지 2벌은 아래 아이템 목록에서 날짜 시드로 새로 조합한다.
# (이름, 역할, 기온대, 격식 범위(lo,hi), 색들, 그림 type 또는 None, 입는 법)
#   격식 0=캐주얼 1=중간 2=단정 — 모든 아이템의 범위가 겹쳐야 같이 입힌다 (후드+블레이저 같은 조합 방지)
H, W, M, CO, CD, F = 'hot', 'warm', 'mild', 'cool', 'cold', 'freezing'
# 포인트 색 (한 벌에 하나). 카키·올리브·카멜·브라운 계열과 연한 파랑은 기본색처럼 섞어 쓴다.
ACCENT = {'burgundy', 'forest', 'mustard', 'rust', 'sage', 'slate', 'blue', 'brightblue', 'lime', 'orange'}
DENIMS = {'indigo', 'lightdenim', 'blackdenim', 'midwash'}
PATTERN = {'스트라이프 티', '스트라이프 긴팔 티', '스트라이프 셔츠'}   # 줄무늬도 포인트 하나로 친다
_W = {'white', 'offwhite', 'ecru', 'cream', 'oatmeal'}
ACCENT_OK = {   # 포인트 색과 같이 입을 수 있는 색 (청바지는 항상 OK)
    'orange': _W | {'navy', 'grey', 'charcoal', 'black', 'beige', 'khaki', 'olive', 'stone'},
    'lime': _W | {'navy', 'grey', 'charcoal', 'black', 'beige', 'stone'},
    'blue': _W | {'beige', 'khaki', 'grey', 'charcoal', 'black', 'lightbrown', 'camel', 'brown', 'chocolate', 'stone'},
    'brightblue': _W | {'beige', 'khaki', 'grey', 'black', 'lightbrown', 'camel', 'stone', 'navy'},
    'burgundy': _W | {'navy', 'grey', 'charcoal', 'beige', 'khaki', 'black', 'stone'},
    'forest': _W | {'beige', 'khaki', 'navy', 'grey', 'camel', 'lightbrown', 'chocolate', 'brown', 'stone'},
    'mustard': _W | {'navy', 'grey', 'charcoal', 'chocolate', 'brown', 'olive'},
    'rust': _W | {'navy', 'beige', 'olive', 'khaki', 'chocolate', 'charcoal'},
    'sage': _W | {'beige', 'navy', 'grey', 'chocolate', 'lightbrown', 'stone'},
    'slate': _W | {'grey', 'charcoal', 'beige', 'navy', 'black'},
}
CAT = [
    # 상의
    ('반팔 티', 'top', {H, W}, (0, 1), ['white', 'black', 'offwhite', 'navy', 'grey', 'sage', 'sky', 'ecru', 'blue', 'brightblue', 'lime', 'orange'], None, '어깨선 살짝 내려오는 M.'),
    ('스트라이프 티', 'top', {H, W, M}, (0, 1), ['navy', 'black', 'blue', 'orange', 'brightblue'], None, '흰 바탕 줄무늬 — 나머지는 단색으로.'),
    ('스트라이프 긴팔 티', 'top', {M, CO}, (0, 1), ['navy', 'black', 'blue', 'orange', 'forest'], None, '줄무늬 하나면 충분 — 겉옷·바지는 단색.'),
    ('스트라이프 셔츠', 'top', {W, M, CO, CD}, (1, 2), ['blue', 'sky', 'navy', 'brightblue'], None, '얇은 줄무늬 셔츠는 단추 하나 풀고 소매 롤업.'),
    ('헤비 반팔 티', 'top', {H, W}, (0, 1), ['offwhite', 'black', 'charcoal', 'oatmeal', 'forest', 'navy', 'orange', 'khaki', 'lightbrown'], None, '두께감 있는 티라 혼자 입어도 단정.'),
    ('린넨 반팔 셔츠', 'top', {H}, (0, 1), ['offwhite', 'sky', 'beige', 'sage', 'navy'], None, '단추 2개 풀고 밑단은 빼서.'),
    ('피케 폴로', 'top', {H, W}, (0, 1), ['navy', 'white', 'forest', 'burgundy', 'ecru', 'black', 'sky', 'lime', 'orange'], None, '폴로 단추는 하나만 풀기.'),
    ('니트 폴로', 'top', {W, M}, (1, 2), ['navy', 'ecru', 'rust', 'sage', 'black', 'camel'], None, '니트 폴로는 레귤러핏 M.'),
    ('옥스퍼드 셔츠', 'top', {W, M, CO, CD}, (1, 2), ['offwhite', 'lightblue', 'sky', 'white', 'blue'], None, '밑단은 반만 넣어 깔끔하게.'),
    ('긴팔 티', 'top', {W, M}, (0, 1), ['grey', 'offwhite', 'navy', 'ecru', 'forest', 'brightblue', 'lime', 'orange'], None, '소매는 팔꿈치까지 걷어서.'),
    ('헨리넥 티', 'top', {M, CO}, (0, 1), ['oatmeal', 'charcoal', 'navy', 'rust', 'ecru'], None, '단추는 위 하나만 풀기.'),
    ('와플 긴팔 티', 'top', {M, CO}, (0, 1), ['ecru', 'grey', 'sage', 'navy', 'chocolate'], None, '와플 조직이라 혼자 입어도 심심하지 않아요.'),
    ('맨투맨', 'top', {M, CO, CD}, (0, 1), ['grey', 'navy', 'oatmeal', 'forest', 'burgundy', 'charcoal', 'blue', 'lime', 'orange', 'sky', 'lightbrown'], None, '밑단 고무가 골반에 걸리는 길이.'),
    ('후드 스웻셔츠', 'top', {CO, CD, F}, (0, 1), ['grey', 'charcoal', 'navy', 'oatmeal', 'forest', 'black', 'blue', 'orange', 'lime', 'lightbrown', 'khaki', 'sky'], None, '후드는 겉옷 깃 밖으로 꺼내기.'),
    ('플란넬 셔츠', 'top', {CO, CD}, (0, 1), ['burgundy', 'forest', 'navy', 'charcoal', 'rust'], None, '단추는 위 하나만 풀기.'),
    ('럭비 셔츠', 'top', {M, CO}, (0, 1), ['navy', 'forest', 'burgundy', 'ecru'], None, '깃은 세우지 말고 눕혀서.'),
    ('크루넥 니트', 'top', {CO, CD, F}, (0, 2), ['navy', 'grey', 'oatmeal', 'burgundy', 'forest', 'mustard', 'camel', 'charcoal', 'ecru', 'slate', 'orange', 'blue', 'brightblue', 'lime', 'lightbrown', 'sky'], None, '니트 밑단은 접지 않고 그대로.'),
    ('케이블 니트', 'top', {CD, F}, (0, 1), ['ecru', 'oatmeal', 'navy', 'forest', 'burgundy', 'grey'], None, '두꺼운 니트라 바지는 슬림하게.'),
    ('터틀넥 니트', 'top', {CD, F}, (1, 2), ['black', 'cream', 'charcoal', 'grey', 'camel', 'chocolate', 'navy'], None, '목이 접히는 부분이 한 번만 겹치게.'),
    ('하프집 니트', 'top', {CO, CD}, (1, 2), ['navy', 'oatmeal', 'grey', 'forest', 'chocolate'], None, '지퍼는 쇄골까지만 내려서.'),
    ('하프집 플리스', 'top', {CD}, (0, 0), ['offwhite', 'navy', 'olive', 'chocolate', 'black'], None, '플리스 지퍼는 반쯤 내려서.'),
    # 겉옷
    ('셔츠 재킷', 'outer', {M, CO}, (0, 1), ['khaki', 'olive', 'navy', 'beige', 'chocolate', 'rust', 'lightbrown', 'brown'], None, '단추 열고 걸치듯.'),
    ('데님 재킷', 'outer', {M, CO}, (0, 1), ['indigo', 'lightdenim', 'blackdenim', 'midwash'], 'blazer', '단추 열고, 바지는 다른 톤으로.'),
    ('코치 재킷', 'outer', {M, CO}, (0, 0), ['black', 'navy', 'olive', 'forest', 'blue', 'khaki'], None, '지퍼·단추 열고 가볍게.'),
    ('니트 가디건', 'outer', {M, CO}, (1, 2), ['navy', 'charcoal', 'oatmeal', 'camel', 'forest', 'burgundy', 'lightbrown', 'sky', 'brightblue'], None, '단추는 아래 하나만 잠그기.'),
    ('초어 재킷', 'outer', {M, CO}, (0, 1), ['navy', 'ecru', 'olive', 'chocolate', 'rust'], 'shirt_jacket', '주머니에 손 넣기 좋은 박시핏.'),
    ('언컨 블레이저', 'outer', {M, CO}, (1, 2), ['navy', 'charcoal', 'beige', 'chocolate'], None, '블레이저 단추는 열고.'),
    ('해링턴 재킷', 'outer', {M, CO}, (0, 1), ['navy', 'beige', 'forest', 'black'], None, '지퍼는 가슴 아래까지만.'),
    ('필드 재킷', 'outer', {CO}, (0, 1), ['khaki', 'olive', 'navy', 'beige'], None, '허리 스트링 살짝 조여서.'),
    ('스웨이드 재킷', 'outer', {CO}, (0, 1), ['brown', 'camel', 'chocolate', 'lightbrown'], None, '스웨이드는 단추 열고.'),
    ('트렌치코트', 'outer', {CO}, (1, 2), ['beige', 'navy', 'black'], 'coat', '벨트는 뒤로 묶어 깔끔하게.'),
    ('바시티 재킷', 'outer', {CO, CD}, (0, 0), ['navy', 'forest', 'burgundy', 'black'], None, '하의는 무채색으로 차분하게.'),
    ('퀼팅 재킷', 'outer', {CO, CD}, (0, 1), ['olive', 'navy', 'black', 'chocolate'], None, '단추 열고 안쪽 상의가 보이게.'),
    ('봄버 재킷', 'outer', {CO, CD}, (0, 1), ['olive', 'black', 'navy', 'chocolate', 'khaki', 'lightbrown'], None, '허리선 기장, 안쪽 밑단이 살짝 보이게.'),
    ('울 오버셔츠', 'outer', {CO, CD}, (0, 1), ['charcoal', 'camel', 'navy', 'oatmeal', 'olive'], None, '단추 다 열고 재킷처럼.'),
    ('싱글 울 코트', 'outer', {CD, F}, (1, 2), ['camel', 'charcoal', 'navy', 'black', 'oatmeal'], None, '무릎 위 기장, 단추 열고 걸치기.'),
    ('발마칸 코트', 'outer', {CD}, (1, 2), ['charcoal', 'beige', 'navy', 'chocolate'], None, '어깨가 둥근 코트라 안은 얇게.'),
    ('피코트', 'outer', {CD}, (1, 2), ['navy', 'black', 'camel'], None, '단추 잠그면 더 단정해요.'),
    ('더플코트', 'outer', {CD, F}, (0, 1), ['navy', 'camel', 'oatmeal', 'forest'], None, '토글은 위 하나만 풀기.'),
    ('숏 패딩', 'outer', {CD, F}, (0, 1), ['black', 'navy', 'cream', 'olive', 'chocolate', 'burgundy', 'orange', 'khaki', 'brightblue'], None, '엉덩이 위 기장, 바지는 넉넉하게.'),
    ('경량 패딩 재킷', 'outer', {CD}, (0, 1), ['navy', 'black', 'olive', 'camel'], None, '안 니트 위로 딱 맞게 M.'),
    ('보아 플리스 재킷', 'outer', {CD}, (0, 0), ['cream', 'chocolate', 'navy', 'oatmeal'], None, '지퍼 반쯤 열기.'),
    ('롱 패딩', 'outer', {F}, (0, 1), ['black', 'navy', 'charcoal', 'chocolate'], 'coat', '목도리 하나 더하면 체감 온도가 확 달라져요.'),
    ('다운 파카', 'outer', {F}, (0, 1), ['navy', 'olive', 'black', 'cream'], 'coat', '후드는 바람 불 때만 쓰기.'),
    ('무스탕 재킷', 'outer', {F}, (0, 1), ['brown', 'black', 'chocolate'], None, '지퍼 열고, 이너는 단색으로.'),
    # 하의
    ('치노 반바지', 'bottom', {H}, (0, 1), ['beige', 'navy', 'khaki', 'olive', 'stone', 'lightbrown'], None, '무릎 위 3cm 기장.'),
    ('이지 반바지', 'bottom', {H}, (0, 0), ['black', 'grey', 'navy', 'sage'], None, '허리 끈은 안으로 넣기.'),
    ('린넨 팬츠', 'bottom', {H, W}, (0, 1), ['beige', 'ecru', 'navy', 'olive'], None, '발목이 살짝 보이게.'),
    ('치노 팬츠', 'bottom', {W, M, CO, CD}, (0, 2), ['beige', 'navy', 'olive', 'khaki', 'stone', 'chocolate', 'cream', 'lightbrown', 'brown'], None, '밑단은 한 번만 접기.'),
    ('와이드 슬랙스', 'bottom', {W, M, CO, CD}, (1, 2), ['charcoal', 'grey', 'black', 'navy', 'beige', 'chocolate'], None, '슬랙스는 신발 위에서 살짝 꺾이게.'),
    ('스트레이트 데님', 'bottom', {W, M, CO, CD}, (0, 1), ['indigo', 'lightdenim', 'blackdenim', 'midwash'], None, '밑단은 한 번 접어 발목 위로.'),
    ('와이드 데님', 'bottom', {W, M, CO, CD}, (0, 1), ['indigo', 'lightdenim', 'midwash', 'blackdenim'], None, '와이드 데님은 신발을 반쯤 덮게.'),
    ('와이드 이지팬츠', 'bottom', {H, W, M}, (0, 0), ['grey', 'black', 'beige', 'navy'], None, '발목이 살짝 보이게.'),
    ('코듀로이 팬츠', 'bottom', {CO, CD}, (0, 1), ['chocolate', 'beige', 'olive', 'navy', 'cream', 'lightbrown', 'khaki'], None, '코듀로이는 골이 굵을수록 캐주얼.'),
    ('카고 팬츠', 'bottom', {M, CO, CD}, (0, 0), ['olive', 'khaki', 'black', 'beige', 'lightbrown'], None, '주머니는 비워서 깔끔하게.'),
    ('울 슬랙스', 'bottom', {CD, F}, (1, 2), ['charcoal', 'grey', 'navy', 'black', 'chocolate'], None, '두꺼운 울이라 주름선이 살아요.'),
    ('기모 데님', 'bottom', {F}, (0, 1), ['indigo', 'blackdenim', 'midwash', 'lightdenim'], None, '안에 히트텍류 이너 필수.'),
    ('기모 이지팬츠', 'bottom', {F}, (0, 0), ['black', 'grey', 'charcoal'], None, '발목 밴딩이 신발 위로.'),
    ('기모 슬랙스', 'bottom', {F}, (1, 2), ['black', 'charcoal', 'navy'], None, '기모라 한겨울에도 얇아 보여요.'),
    # 신발
    ('캔버스 스니커즈', 'shoes', {H, W, M}, (0, 0), ['white', 'offwhite', 'black', 'navy'], None, ''),
    ('스니커즈', 'shoes', {H, W, M, CO, CD, F}, (0, 1), ['white', 'black', 'grey', 'stone'], None, ''),
    ('레더 스니커즈', 'shoes', {W, M, CO, CD, F}, (0, 2), ['white', 'black'], None, ''),
    ('러닝화', 'shoes', {H, W, M, CO, CD}, (0, 0), ['grey', 'navy', 'stone', 'black'], None, ''),
    ('로퍼', 'shoes', {H, W, M, CO, CD}, (1, 2), ['brown', 'black'], None, ''),
    ('더비 슈즈', 'shoes', {CO, CD, F}, (1, 2), ['black', 'brown'], None, ''),
    ('첼시 부츠', 'shoes', {CO, CD, F}, (1, 2), ['black', 'chocolate'], None, ''),
    ('워커 부츠', 'shoes', {CD, F}, (0, 1), ['brown', 'black'], 'boots', ''),
]
# 사용자가 많이 가진 색 (2026-12-14) — 조합할 때 3배 자주 뽑는다
OWNED = {'blue', 'brightblue', 'lightblue', 'sky', 'lime', 'orange', 'khaki', 'brown', 'lightbrown', 'camel',
         'indigo', 'lightdenim', 'midwash', 'blackdenim'}
NEED_OUTER = {H: 0, W: 0, M: 0.5, CO: 1, CD: 1, F: 1}
FREEZE_INNER = {'후드 스웻셔츠', '크루넥 니트', '케이블 니트', '터틀넥 니트'}


def _lum(c):
    h = C[c].lstrip('#'); r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return (0.299 * r + 0.587 * g + 0.114 * b) / 255


def _gen_one(b, rain, rng):
    """한 벌 조합. 규칙 안 맞으면 None."""
    pick_ = lambda role: rng.choice([g for g in CAT if g[1] == role and b in g[2]])
    top, bot, sh = pick_('top'), pick_('bottom'), pick_('shoes')
    outer = pick_('outer') if rng.random() < NEED_OUTER[b] else None
    if b == F and top[0] not in FREEZE_INNER:
        return None
    gs = [g for g in (top, outer, bot, sh) if g]
    if max(g[3][0] for g in gs) > min(g[3][1] for g in gs):   # 격식 범위가 안 겹침
        return None
    cols = {}
    for g in gs:
        cs = list(g[4])
        if rain and g[1] in ('bottom', 'shoes'):
            cs = [c for c in cs if c not in LIGHT | {'ecru', 'oatmeal', 'white', 'offwhite', 'lightdenim'}] or cs
        cols[g[1]] = rng.choices(cs, [3 if c in OWNED else 1 for c in cs])[0]
    if rain and (sh[0] == '캔버스 스니커즈' or (outer and outer[0] == '스웨이드 재킷')):
        return None
    ct, cb, cs_ = cols['top'], cols['bottom'], cols['shoes']
    co = cols.get('outer')
    used = [ct, cb] + ([co] if co else [])
    if len(set(used)) < len(used):                       # 같은 색 반복 금지
        return None
    mains = [(g, cols[g[1]]) for g in (top, outer, bot) if g]
    accs = [(g, c) for g, c in mains if c in ACCENT or g[0] in PATTERN]
    if len(accs) > 1:                                    # 포인트(색 또는 줄무늬)는 한 벌에 하나
        return None
    if accs and accs[0][1] in ACCENT_OK:                 # 포인트 색과 어울리는 색만
        ok = ACCENT_OK[accs[0][1]] | DENIMS
        if any(c not in ok for g, c in mains if g is not accs[0][0]):
            return None
    if co in DENIMS and cb in DENIMS:                    # 청청 금지
        return None
    if abs(_lum(ct) - _lum(cb)) < 0.15 and not (co and abs(_lum(co) - _lum(cb)) >= 0.15):   # 위아래 대비
        return None
    if co and abs(_lum(co) - _lum(ct)) < 0.08:           # 겉옷·안옷 구분
        return None
    if cs_ == 'brown' and cb in ('black', 'blackdenim'):
        return None
    if cs_ == cb and cs_ not in ('black',):
        return None
    if bot[0] in ('카고 팬츠', '와이드 이지팬츠', '기모 이지팬츠', '이지 반바지') and sh[0] in ('로퍼', '더비 슈즈', '첼시 부츠'):
        return None
    hero = outer or top
    hc = cols[hero[1]]
    items = []
    for g in (top, outer, bot, sh):
        if g:
            d = dict(name=f'{g[0]} · {KO[cols[g[1]]]}', color=C[cols[g[1]]], role=g[1])
            if g[5]: d['type'] = g[5]
            items.append(d)
    short = lambda g: g[0].replace('스트레이트 ', '').replace('와이드 ', '').replace(' 스웻셔츠', '').replace('싱글 ', '')
    title = f'{KO[hc]} {short(hero)} + {KO[cb]} {short(bot)}'
    tips = [hero[6]] + ([top[6]] if outer and top[6] else [])
    if top[0] == '후드 스웻셔츠' and outer and outer[3][1] == 2:
        tips.append('후드+코트·블레이저는 후드를 깃 밖으로 — 하의는 단정하게 잡아 주기.')
    acc = [c for g, c in accs if c in ACCENT]
    if acc:
        tips.append(f'포인트 색은 {KO[acc[0]]} 하나 — 나머지는 차분하게.')
    elif _lum(ct) < 0.3 and _lum(cb) < 0.3 and (not co or _lum(co) < 0.3):
        tips.append('어두운 톤 위주라 신발이나 양말에서 밝게 끊어 주기.')
    kind = 'shirt' if '셔츠' in top[0] and '스웻' not in top[0] else 'polo' if '폴로' in top[0] else 'tee'
    return dict(title=title, kind=kind, items=items, tip=' '.join(tips),
                _key=(top[0], outer[0] if outer else '', bot[0], hc))


def generate(b, rain, seed, n, avoid_titles=(), avoid=()):
    """조합형 n벌. 서로 상의·겉옷·하의·대표색이 겹치지 않게."""
    import random
    rng = random.Random(seed * 7919 + 13)
    out, keys = [], [tuple(a) for a in avoid]
    for _ in range(4000):
        lk = _gen_one(b, rain, rng)
        if not lk or lk['title'] in avoid_titles:
            continue
        k = lk['_key']
        if any(k[0] == x[0] or (k[1] and k[1] == x[1]) or k[2] == x[2] or k[3] == x[3] for x in keys):
            continue
        keys.append(k); out.append(lk)
        if len(out) == n:
            break
    return out


def _key_of(items):
    by = {x['role']: x['name'].split(' · ')[0] for x in items}
    hero = next((x for x in items if x['role'] == 'outer'), None) or next((x for x in items if x['role'] == 'top'), {})
    col = next((k for k, v in C.items() if v == hero.get('color')), '')
    return (by.get('top', ''), by.get('outer', ''), by.get('bottom', ''), col)


def pick(tmin, tmax, rain, recent_titles, seed):
    """recent_titles: {제목: 며칠 전} (또는 옛 형식 set).
    2026-12-14: 고정 코디·내 옷 코디에서 가장 오래 안 보여준 1벌 + 조합형 2벌 (같은 3벌 묶음이 며칠마다 반복되던 문제)."""
    b = band(tmin, tmax)
    mine = my_looks(b)
    pool = LOOKS[b] + mine
    if not isinstance(recent_titles, dict):
        recent_titles = {t: 1 for t in recent_titles}
    order = sorted(range(len(pool)), key=lambda i: ((i - seed) % len(pool)))
    use = sorted(order, key=lambda i: -recent_titles.get(pool[i][0], 999))[:1]   # 안 보여준 것(999) → 오래전 것 순
    out = []
    for i in use:
        title, kind, items, tip = pool[i][:4]
        items = [dict(x) for x in items]
        if len(pool[i]) > 4:   # 내 옷 코디: 가진 옷 그대로 (비 와도 색 바꾸지 않고 안내만)
            if rain:
                tip = tip + ' 비 소식 — 우산 챙기기.'
            out.append(dict(title=title, kind=kind, items=items, tip=tip, pin=pool[i][4] or pin_query(items, b, seed + i)))
            continue
        if rain:
            items = [RAIN_SHOES if x['role'] == 'shoes' and x['color'] in [C[c] for c in LIGHT | {'brown'}] else x for x in items]
            for x in items:
                if x['role'] == 'bottom' and x['color'] in [C[c] for c in LIGHT]:
                    x.update(name=x['name'].split(' · ')[0] + ' · 차콜', color=C['charcoal'])
            tip = tip + ' 비 소식 — 어두운 하의·우산 챙기기.'
        pin = pin_query(items, b, seed + i)
        out.append(dict(title=title, kind=kind, items=items, tip=tip, pin=pin))
    recent7 = {t for t, d in recent_titles.items() if d <= 7}
    for j, lk in enumerate(generate(b, rain, seed, 3 - len(out), recent7, [_key_of(x['items']) for x in out])):
        lk.pop('_key')
        if rain:
            lk['tip'] += ' 비 소식 — 우산 챙기기.'
        lk['pin'] = pin_query(lk['items'], b, seed + 10 + j)
        out.append(lk)
    return out
