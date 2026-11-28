"""Simplified Chinese / Korean / English UI strings for VitaMatch AU."""
from __future__ import annotations

from typing import Any

LANG_ZH = "zh"
LANG_KO = "ko"
LANG_EN = "en"
DEFAULT_LANG = LANG_EN
# Display order for language controls: English → 简体中文 → 한국어
SUPPORTED_LANGS = (LANG_EN, LANG_ZH, LANG_KO)

UI: dict[str, dict[str, str]] = {
 'tagline': {
     'zh': '智能匹配 · 澳洲最低价',
     'en': 'Match smarter. Pay less in AU.',
     'ko': '맞춤 추천 · 호주 최저가',
 },
 'symptom_feedback_tiredness': {
     'zh': '能量点 → 先看 B12、铁、辅酶 Q10。',
     'en': 'Energy cue → B12, Iron, CoQ10 often come first.',
     'ko': '활력 포인트 → B12 · 철분 · CoQ10을 먼저 봐요.',
 },
 'symptom_feedback_immunity': {
     'zh': '免疫点 → C、D、锌是常见起步组合。',
     'en': 'Immunity cue → C, D, and Zinc are common starters.',
     'ko': '면역 포인트 → C · D · 아연이 자주 나와요.',
 },
 'symptom_feedback_bone_joint': {
     'zh': '关节点 → D、钙、镁、葡萄糖胺常一起看。',
     'en': 'Mobility cue → D, Calcium, Magnesium, Glucosamine.',
     'ko': '관절 포인트 → D · 칼슘 · 마그네슘 · 글루코사민.',
 },
 'symptom_feedback_sleep_stress': {
     'zh': '放松点 → 镁与 B 族常被优先考虑。',
     'en': 'Rest cue → Magnesium and B-complex often lead.',
     'ko': '휴식 포인트 → 마그네슘 · B군이 먼저예요.',
 },
 'symptom_feedback_focus': {
     'zh': '专注点 → Omega-3 与 B12 常被提及。',
     'en': 'Focus cue → Omega-3 and B12 come up often.',
     'ko': '집중 포인트 → 오메가3 · B12를 먼저 봐요.',
 },
 'symptom_feedback_other': {
     'zh': '自定义 → 用一句话描述，我们再匹配营养方向。',
     'en': 'Custom → add one line and we’ll map nutrient angles.',
     'ko': '직접 입력 → 한 줄만 적어 주시면 영양 방향을 맞춰요.',
 },
 'symptom_feedback_removed': {
     'zh': '已取消选择。',
     'en': 'Removed — keep tapping to refine.',
     'ko': '선택 해제했어요. 계속 골라 보세요.',
 },
 'inapp_short': {
     'zh': '相机打不开？复制链接到 Safari / Chrome。',
     'en': 'Camera blocked? Copy link → Safari / Chrome.',
     'ko': '카메라가 막히나요? 링크 복사 → Safari/Chrome.',
 },
 'scan_snap_title': {
     'zh': '拍摄瓶身',
     'en': 'Snap the bottle',
     'ko': '병 촬영하기',
 },
 'scan_snap_hint': {
     'zh': '对准瓶身标签后拍摄；上传前会自动压缩。',
     'en': 'Frame the label, then snap — we compress before upload.',
     'ko': '라벨을 프레임에 맞춘 뒤 촬영하세요. 업로드 전 자동 압축됩니다.',
 },
 'compress_camera': {'zh': '拍照', 'en': 'Camera', 'ko': '카메라'},
 'compress_gallery': {'zh': '相册', 'en': 'Gallery', 'ko': '갤러리'},
 'compress_guide': {
     'zh': '将瓶身标签对准框内',
     'en': 'Align the label inside the frame',
     'ko': '라벨을 가이드 프레임 안에 맞춰 주세요',
 },
 'compress_progress': {
     'zh': '正在压缩照片…',
     'en': 'Compressing photo…',
     'ko': '사진 압축 중…',
 },
 'compress_ready': {
     'zh': '已压缩，可快速上传',
     'en': 'Ready · compressed for fast upload',
     'ko': '압축 완료 · 빠르게 업로드됩니다',
 },
 'compress_error': {
     'zh': '压缩失败，请重试',
     'en': 'Could not compress this photo. Try again.',
     'ko': '압축에 실패했습니다. 다시 시도해 주세요.',
 },
 'compress_clear': {
     'zh': '重新拍摄',
     'en': 'Retake',
     'ko': '다시 촬영',
 },
 'mode_guide': {'zh': '症状匹配', 'en': 'Symptoms Guide', 'ko': '증상 매칭'},
 'mode_scan': {'zh': '拍照识保健品', 'en': 'Scan Bottle', 'ko': '병 촬영 인식'},
 # Compact tab labels for the top segmented control (full titles stay in page heroes).
 'mode_guide_tab': {'zh': '症状', 'en': 'Symptoms', 'ko': '증상'},
 'mode_scan_tab': {'zh': '扫瓶', 'en': 'Scan', 'ko': '스캔'},
 'mode_checkup_tab': {'zh': '体检', 'en': 'Checkup', 'ko': '검진'},
 'nav_symptoms': {'zh': '症状', 'en': 'Symptoms', 'ko': '증상'},
 'nav_scan': {'zh': '扫描', 'en': 'Scan', 'ko': '스캔'},
 'nav_language': {'zh': '语言', 'en': 'Language', 'ko': '언어'},
 'scan_take_photo': {'zh': '拍照', 'en': 'Take Photo', 'ko': '사진 촬영'},
 'scan_upload_photo': {'zh': '上传照片', 'en': 'Upload Photo', 'ko': '사진 업로드'},
 'scan_capture_help': {
     'zh': '优先使用后置摄像头；若权限被拒，请改用上传（相册）。',
     'en': 'Uses the rear camera when available. If permission is blocked, use Upload (gallery).',
     'ko': '가능하면 후면 카메라를 사용합니다. 권한이 막히면 Upload(갤러리)를 이용하세요.',
 },
 'scan_pick_title': {'zh': '选择扫描方式', 'en': 'Choose a scan', 'ko': '스캔 방식 선택'},
 'scan_pick_blurb': {
     'zh': '拍摄保健品瓶身，或上传已打码体检报告。',
     'en': 'Scan a supplement bottle, or upload a redacted checkup report.',
     'ko': '영양제 병을 촬영하거나, 가린 검진표를 업로드하세요.',
 },
 'scan_pick_bottle_title': {'zh': '瓶身扫描', 'en': 'Bottle', 'ko': '병 스캔'},
 'scan_pick_bottle_blurb': {
     'zh': '识别品牌与成分，匹配澳洲最低价。',
     'en': 'Read the label and match lowest AU deals.',
     'ko': '라벨을 읽고 호주 최저가 딜을 찾아 드려요.',
 },
 'scan_pick_checkup_title': {'zh': '体检扫描', 'en': 'Checkup', 'ko': '검진 스캔'},
 'scan_pick_checkup_blurb': {
     'zh': 'Zero-Retention 分析参考区间，推荐营养方向。',
     'en': 'Zero-Retention reference-range cues → nutrient ideas.',
     'ko': 'Zero-Retention으로 참고 구간을 읽고 영양 방향을 제안해요.',
 },
 'scan_pick_change': {'zh': '更换扫描方式', 'en': 'Change scan type', 'ko': '스캔 방식 변경'},
 'selected_chips_label': {'zh': '已选', 'en': 'Selected', 'ko': '선택됨'},
 'nav_lang_hint': {'zh': '语言', 'en': 'Language', 'ko': '언어'},
 'nav_mode_hint': {'zh': '功能', 'en': 'Explore', 'ko': '기능'},
 'lang_zh': {'zh': '简体中文', 'en': '简体中文', 'ko': '简体中文'},
 'lang_en': {'zh': 'English', 'en': 'English', 'ko': 'English'},
 'lang_en_short': {'zh': 'EN', 'en': 'EN', 'ko': 'EN'},
 'lang_zh_short': {'zh': '中文', 'en': '中文', 'ko': '中文'},
 'lang_ko_short': {'zh': '한국어', 'en': '한국어', 'ko': '한국어'},
 'step_symptoms': {'zh': '症状', 'en': 'Symptoms', 'ko': '증상'},
 'step_solution': {'zh': '方案', 'en': 'Solution', 'ko': '플랜'},
 'step_recommend': {'zh': '推荐', 'en': 'Deals', 'ko': '추천'},
 'step1_question': {
     'zh': '今天最想改善哪一项？',
     'en': "What's draining you?",
     'ko': '지금 제일 신경 쓰이는 건?',
 },
 'step1_sub': {
     'zh': '选对补充，从这里开始。',
     'en': 'Fix what feels off.',
     'ko': '내 몸에 딱 맞는 영양제는?',
 },
 'step1_accent': {
     'zh': '改善',
     'en': 'draining',
     'ko': '신경 쓰이는',
 },
 'choice_hint': {
     'zh': '点选卡片，可多选',
     'en': 'Tap to multi-select',
     'ko': '카드를 눌러 선택하세요',
 },
 'inapp_browser_title': {
     'zh': '请在外部浏览器打开',
     'en': 'Open in Chrome or Safari',
     'ko': 'Chrome/Safari에서 열어 주세요',
 },
 'inapp_browser_body': {
     'zh': '内置浏览器可能拦截摄像头。点 ⋯ → 在浏览器中打开，或复制链接。',
     'en': 'In-app browsers may block the camera. Tap ⋯ → Open in browser, or copy the link.',
     'ko': '인앱 브라우저는 카메라를 막을 수 있어요. ⋯ → 브라우저에서 열기, 또는 링크 복사.',
 },
 'inapp_copy_link': {'zh': '复制链接', 'en': 'Copy link', 'ko': '링크 복사'},
 'inapp_copied': {'zh': '已复制', 'en': 'Copied', 'ko': '복사됨'},
 'inapp_help_label': {
     'zh': '相机打不开？',
     'en': 'Camera blocked?',
     'ko': '카메라가 안 되나요?',
 },
 'scan_webcam_optional': {
     'zh': '桌面摄像头（可选）',
     'en': 'Desktop webcam (optional)',
     'ko': '데스크톱 웹캠 (선택)',
 },
 'scan_advanced': {
     'zh': '高级选项',
     'en': 'Advanced',
     'ko': '고급 옵션',
 },
 'scan_blurb_short': {
     'zh': '拍照、上传相册，或搜索产品名。',
     'en': 'Snap, upload from gallery, or search by name.',
     'ko': '촬영·앨범 업로드·제품명 검색.',
 },
 'scan_card_camera': {
     'zh': '拍照',
     'en': 'Camera',
     'ko': '카메라',
 },
 'scan_card_gallery': {
     'zh': '相册',
     'en': 'Gallery',
     'ko': '갤러리',
 },
 'scan_card_search': {
     'zh': '搜索产品',
     'en': 'Search product',
     'ko': '제품 검색',
 },
 'nav_icon_symptoms': {'zh': '🩺', 'en': '🩺', 'ko': '🩺'},
 'nav_icon_scan': {'zh': '📷', 'en': '📷', 'ko': '📷'},
 'nav_icon_language': {'zh': '🌐', 'en': '🌐', 'ko': '🌐'},
 'nav_icon_bottle': {'zh': '🧴', 'en': '🧴', 'ko': '🧴'},
 'nav_icon_checkup': {'zh': '📋', 'en': '📋', 'ko': '📋'},
 'other_placeholder': {'zh': '描述你的症状… 例如：眼睛干涩、腹胀、掉发',
                       'en': 'Describe your symptoms… e.g. dry eyes, bloating, hair thinning',
                       'ko': '증상을 적어 주세요… 예: 눈 건조, 더부룩함, 탈모'},
 'continue_solution': {'zh': '继续查看方案', 'en': 'Continue to Solution', 'ko': '플랜 보기'},
 'need_selection': {'zh': '请至少选择一项。若选择「其他」，请补充简短说明。',
                    'en': 'Select at least one concern. If you choose Other, add a short note.',
                    'ko': '하나 이상 선택해 주세요. 「기타」를 고르면 짧은 설명을 적어 주세요.'},
 'selected': {'zh': '已选', 'en': 'Selected', 'ko': '선택됨'},
 'other_title': {'zh': '其他', 'en': 'Other', 'ko': '기타'},
 'other_tag': {'zh': '自定义', 'en': 'Custom', 'ko': '직접 입력'},
 'step2_intro': {'zh': '根据你分享的情况，以下是常见营养缺口的表现，以及往往值得优先考虑的补充方向。',
                 'en': 'Based on what you shared, here is how common nutrient gaps can show up — '
                       'and which options are often a smart next step.',
                 'ko': '말씀해 주신 내용을 바탕으로, 흔히 부족한 영양소와 우선 살펴볼 방향을 정리했습니다.'},
 'nutrient_kicker': {'zh': '营养素', 'en': 'Nutrient', 'ko': '영양소'},
 'back': {'zh': '← 返回', 'en': '← Back', 'ko': '← 뒤로'},
 'show_deals': {'zh': '查看最低价门店', 'en': 'Show Cheapest Stores', 'ko': '최저가 매장 보기'},
 'step3_intro': {'zh': '以下是匹配你推荐营养素的澳洲最低价优惠：先看每种营养素的最低价，再浏览全部比价列表。',
                 'en': 'Lowest-priced AU deals for your selected nutrients — best price per '
                       'nutrient first, then the full cheapest-first list.',
                 'ko': '선택한 영양소에 맞는 호주 최저가 딜입니다. 영양소별 최저가를 먼저 본 뒤, 전체 가격순 목록을 확인하세요.'},
 'best_per_nutrient': {'zh': '各营养素最低价（Best Price per Selected Nutrient）',
                       'en': 'Best Price per Selected Nutrient',
                       'ko': '선택 영양소별 최저가 (Best Price per Selected Nutrient)'},
 'best_per_nutrient_blurb': {'zh': '你选中的每一种营养素至少对应一条当前最低价优惠，便于横向对比。',
                             'en': 'At least one current best-price deal for each nutrient you '
                                   'selected — easy side-by-side comparison.',
                             'ko': '선택한 각 영양소마다 현재 최저가 딜을 최소 1개씩 보여 드려 비교하기 쉽습니다.'},
 'all_deals_title': {'zh': '全部匹配优惠（按价格从低到高）',
                     'en': 'All matching deals (lowest price first)',
                     'ko': '전체 매칭 딜 (낮은 가격순)'},
 'nutrient_tag': {'zh': '营养素', 'en': 'Nutrient', 'ko': '영양소'},
 'no_deal_for_nutrient': {'zh': '目录中暂无该营养素的在售优惠',
                          'en': 'No in-stock deal for this nutrient in the catalog yet',
                          'ko': '카탈로그에 해당 영양소의 판매 중 딜이 아직 없습니다'},
 'nearest_title': {'zh': '附近门店 & Google 地图导航',
                   'en': 'Nearest Store & Google Maps Directions',
                   'ko': '근처 매장 & Google 지도 길찾기'},
 'nearest_blurb': {'zh': '点下方「检测我的当前位置」用手机/电脑真实 GPS，或选择/搜索 suburb·邮编（含 Narre Warren South、'
                         'Berwick、Clayton 等）。按距离自动匹配最近门店 — 不会默认 Melbourne Central。',
                   'en': 'Tap “Detect my current location” for real browser GPS, or pick/search a '
                         'suburb · postcode (incl. Narre Warren South, Berwick, Clayton). We match '
                         'the nearest store by distance — never a silent Melbourne Central default.',
                   'ko': '아래 「내 현재 위치 감지」로 브라우저 실제 GPS를 쓰거나, suburb·우편번호를 선택/검색하세요 '
                         '(Narre Warren South, Berwick, Clayton 등). 거리 기준 최근접 매장 매칭 — '
                         'Melbourne Central 기본값 없음.'},
 'location_label': {'zh': 'Suburb / 邮编搜索', 'en': 'Suburb / postcode search', 'ko': 'Suburb / 우편번호 검색'},
 'location_placeholder': {'zh': '例如 Narre Warren South 3805、Berwick 3806、Clayton 3168',
                          'en': 'e.g. Narre Warren South 3805, Berwick 3806, Clayton 3168',
                          'ko': '예: Narre Warren South 3805, Berwick 3806, Clayton 3168'},
 'location_quick': {'zh': '快速选择 suburb', 'en': 'Quick suburb', 'ko': '빠른 suburb 선택'},
 'location_choose': {'zh': '选择 suburb / 邮编…', 'en': 'Choose suburb / postcode…', 'ko': 'suburb / 우편번호 선택…'},
 'location_quick_custom': {'zh': '自定义输入…', 'en': 'Custom…', 'ko': '직접 입력…'},
 'location_current': {'zh': '当前位置', 'en': 'Current location', 'ko': '현재 위치'},
 'location_need_fix': {'zh': '输入 suburb / 邮编，或点下方「用我的位置检测」匹配附近门店。',
                         'en': 'Search a suburb / postcode, or tap Detect my location below to match '
                               'nearby stores.',
                         'ko': 'suburb / 우편번호를 검색하거나, 아래 [📍 내 위치로 감지]로 근처 매장을 맞춰 보세요.'},
 'location_coords': {'zh': '坐标 (lat / lng)', 'en': 'Coordinates (lat / lng)', 'ko': '좌표 (lat / lng)'},
 'location_apply_coords': {'zh': '应用坐标', 'en': 'Apply coordinates', 'ko': '좌표 적용'},
 'location_advanced_coords': {'zh': '高级坐标', 'en': 'Advanced coordinates', 'ko': '고급 좌표'},
 'location_use_gps': {'zh': '📍 用我的位置检测',
                      'en': '📍 Detect my location',
                      'ko': '📍 내 위치로 감지'},
 'location_gps_hint': {'zh': '首次打开时会请求一次定位权限。也可随时点按钮重试，或直接搜索 suburb / 邮编。',
                       'en': 'We ask for location once on first visit. You can tap the button to retry, '
                             'or search a suburb / postcode anytime.',
                       'ko': '첫 접속 시 위치 권한을 한 번 요청합니다. 버튼으로 다시 시도하거나 '
                             'suburb / 우편번호를 바로 검색해도 됩니다.'},
 'location_gps_waiting': {'zh': '正在请求定位…',
                          'en': 'Requesting GPS…',
                          'ko': 'GPS 요청 중…'},
 'location_gps_denied': {'zh': '', 'en': '', 'ko': ''},
 'location_gps_timeout': {'zh': '', 'en': '', 'ko': ''},
 'location_gps_unavailable': {'zh': '', 'en': '', 'ko': ''},
 'find_nearest': {'zh': '按此位置更新门店', 'en': 'Update stores for this place', 'ko': '이 위치로 매장 갱신'},
 'directions_origin': {'zh': '导航起点', 'en': 'Directions origin', 'ko': '길찾기 출발지'},
 'nearest_no_store': {'zh': '请先检测 GPS 或选择 suburb / 邮编，即可显示最近的 {retailer} 门店与距离。',
                      'en': 'Detect GPS or choose a suburb / postcode to show the nearest '
                            '{retailer} store and distance.',
                      'ko': 'GPS를 감지하거나 suburb / 우편번호를 선택하면 가장 가까운 {retailer} '
                            '매장과 거리가 표시됩니다.'},
 'retailer_filter': {'zh': '零售商筛选', 'en': 'Retailer filter', 'ko': '판매처 필터'},
 'max_budget': {'zh': '最高预算 (AUD)', 'en': 'Max budget (AUD)', 'ko': '최대 예산 (AUD)'},
 'show_top': {'zh': '显示数量', 'en': 'Show top', 'ko': '표시 개수'},
 'lowest_price': {'zh': '最低价', 'en': 'Lowest price', 'ko': '최저가'},
 'by_price': {'zh': '按价格 #', 'en': '# by price', 'ko': '가격순 #'},
 'view_deal': {'zh': '查看优惠', 'en': 'View Deal', 'ko': '딜 보기'},
 'affiliate_note': {'zh': '联盟合作链接 · 价格已核对',
                    'en': 'Affiliate partner link · Price verified',
                    'ko': '제휴 파트너 링크 · 가격 확인됨'},
 'gift_buy_2': {'zh': '按建议买 2 瓶（联盟价）',
                'en': 'Buy 2 bottles (affiliate)',
                'ko': '추천 2병 구매 (제휴가)'},
 'gift_buy_3': {'zh': '按建议买 3 瓶（联盟价）',
                'en': 'Buy 3 bottles (affiliate)',
                'ko': '추천 3병 구매 (제휴가)'},
 'open_tracked': {'zh': '打开联盟优惠', 'en': 'Open affiliate deal', 'ko': '제휴 딜 열기'},
 'vision_too_large': {'zh': '图片过大，压缩后仍无法分析，请靠近标签重拍。',
                      'en': 'Photo still too large after compress — retake closer to the label.',
                      'ko': '압축 후에도 이미지가 너무 큽니다. 라벨에 더 가까이 다시 찍어 주세요.'},
 'vision_busy': {
     'zh': '扫描服务暂时繁忙。请重试，或改用下方搜索/样例。',
     'en': 'Scan server is temporarily busy. Please try again, or use search / a sample below.',
     'ko': '스캔 서버가 일시적으로 바쁩니다. 다시 시도하거나 아래 검색/샘플을 이용해 주세요.',
 },
 'vision_retry': {'zh': '重新识别', 'en': 'Try again', 'ko': '다시 시도'},
 'vision_session_limit': {'zh': '本会话 Vision 识别次数已达上限，请改用样例扫描或产品名搜索。',
                          'en': 'Session Vision limit reached — use a sample scan or product-name '
                                'search.',
                          'ko': '이 세션의 Vision 인식 한도에 도달했습니다. 샘플 스캔이나 제품명 검색을 이용해 주세요.'},
 'vision_daily_limit': {'zh': '今日 Vision 识别次数已达上限，请改用样例扫描或产品名搜索。',
                        'en': 'Daily Vision limit reached — use a sample scan or product-name '
                              'search.',
                        'ko': '오늘 Vision 인식 한도에 도달했습니다. 샘플 스캔이나 제품명 검색을 이용해 주세요.'},
 'vision_cache_hit': {'zh': '已命中本地扫描缓存（未调用 Vision API）。',
                      'en': 'Served from local scan cache (no Vision API call).',
                      'ko': '로컬 스캔 캐시에서 불러왔습니다 (Vision API 미호출).'},
 'maps_cta': {'zh': '打开 Google 地图', 'en': 'Open in Google Maps', 'ko': 'Google 지도 열기'},
 'nearby': {'zh': '附近', 'en': 'Nearby', 'ko': '근처'},
 'start_over': {'zh': '重新开始', 'en': 'Start Over', 'ko': '다시 시작'},
 'back_solution': {'zh': '← 返回方案', 'en': '← Back to Solution', 'ko': '← 플랜으로'},
 'empty_deals': {'zh': '暂无匹配优惠。可尝试提高预算、清除零售商筛选，或调整症状。',
                 'en': 'No matching deals for this combination. Try raising your budget, clearing '
                       'the retailer filter, or adjusting symptoms.',
                 'ko': '맞는 딜이 없습니다. 예산을 높이거나 판매처 필터를 끄거나 증상을 바꿔 보세요.'},
 'empty_db': {'zh': '尚未找到优惠数据。请先运行爬虫与 normalize_products.py，然后刷新页面。',
              'en': 'No deal data found yet. Run the scrapers and normalize_products.py first, '
                    'then refresh this page.',
              'ko': '딜 데이터가 아직 없습니다. 스크래퍼와 normalize_products.py를 실행한 뒤 새로고침하세요.'},
 'disclaimer': {'zh': '非医疗建议。开始补充前请咨询合格医师，尤其是怀孕、服药或患有慢性病时。',
                'en': 'Not medical advice. Speak with a qualified clinician before starting '
                      'supplements, especially if you are pregnant, taking medication, or managing '
                      'a condition.',
                'ko': '의료 조언이 아닙니다. 특히 임신·복약·만성질환이 있다면 보충 전에 전문의와 상담하세요.'},
 'privacy_summary': {'zh': '无需登录 · '
                           '不收集个人身份信息。仅作信息参考与比价/门店导航，不构成医疗建议；服用前请核对标签并咨询专业人士。部分链接为联盟推广链接，不额外增加购买价格。',
                     'en': 'No account required · No personal data collected. For general '
                           'information and price/store comparison only—not medical advice. Check '
                           'labels and consult a healthcare professional. Affiliate links may earn '
                           'a commission at no extra cost to you.',
                     'ko': '로그인 불필요 · 개인 식별 정보 미수집. 일반 정보와 가격/매장 비교용이며 의료 조언이 아닙니다. 복용 전 라벨을 확인하고 '
                           '전문가와 상담하세요. 일부 링크는 제휴 링크이며 추가 비용은 없습니다.'},
 'privacy_expander_title': {'zh': '隐私与免责声明', 'en': 'Privacy & Disclaimer', 'ko': '개인정보 및 면책 고지'},
 'privacy_anon_title': {'zh': '匿名会话（Anonymous Session）',
                        'en': 'Anonymous Session',
                        'ko': '익명 세션 (Anonymous Session)'},
 'privacy_anon_body': {'zh': '本应用无需登录。我们仅生成随机 UUID '
                             '会话标识（session_id），用于限制扫描次数与记录联盟点击，不收集姓名、邮箱、账号或其他可识别个人身份的信息。',
                       'en': 'No login is required. We only create a random UUID session_id to '
                             'enforce scan limits and log affiliate clicks—never your name, email, '
                             'account, or other personally identifiable information.',
                       'ko': '로그인이 필요 없습니다. 스캔 한도와 제휴 클릭 기록용으로 무작위 UUID session_id만 만들며, 이름·이메일·계정 '
                             '등 개인 식별 정보는 수집하지 않습니다.'},
 'privacy_health_title': {'zh': '健康信息免责（Health Disclaimer）',
                          'en': 'Health Disclaimer',
                          'ko': '건강 정보 면책 (Health Disclaimer)'},
 'privacy_health_body': {'zh': '内容仅供一般信息与比价/门店导航参考，不构成诊断、处方或医疗建议。服用任何保健品前请核对标签，并咨询合格医疗专业人士，尤其是在怀孕、服药或有慢性病时。',
                         'en': 'Content is for general information and price/store comparison '
                               'only—not diagnosis, prescription, or medical advice. Check labels '
                               'and consult a qualified healthcare professional before use, '
                               'especially if pregnant, on medication, or managing a condition.',
                         'ko': '내용은 일반 정보와 가격/매장 비교용이며 진단·처방·의료 조언이 아닙니다. 복용 전 라벨을 확인하고, '
                               '임신·복약·만성질환 시 전문의와 상담하세요.'},
 'privacy_affiliate_title': {'zh': '联盟链接说明（Affiliate Disclosure）',
                             'en': 'Affiliate Disclosure',
                             'ko': '제휴 링크 고지 (Affiliate Disclosure)'},
 'privacy_affiliate_body': {'zh': '部分“查看优惠 / '
                                  '购买”链接为联盟推广链接。您点击后我们可能获得佣金，不会额外增加您的购买价格。价格以零售商页面最终显示为准。',
                            'en': 'Some View Deal / buy links are affiliate partner links. We may '
                                  'earn a commission if you click through, at no extra cost to '
                                  'you. Final prices are always those shown on the retailer’s '
                                  'page.',
                            'ko': '일부 「딜 보기 / 구매」 링크는 제휴 파트너 링크입니다. 클릭 시 수수료가 발생할 수 있으나 구매 가격은 '
                                  '추가되지 않습니다. 최종 가격은 판매처 페이지 표시가 기준입니다.'},
 'scan_title': {'zh': '扫描瓶身', 'en': 'Scan bottle', 'ko': '병 스캔'},
 'scan_blurb': {
     'zh': '拍照或上传瓶身，匹配澳洲最低价。',
     'en': 'Snap or upload a bottle to match lowest AU deals.',
     'ko': '병을 촬영·업로드하면 호주 최저가 딜을 찾아 드려요.',
 },
 'scan_camera': {'zh': '拍照识别', 'en': 'Take a photo', 'ko': '사진 촬영'},
 'scan_upload': {'zh': '上传瓶身照片', 'en': 'Upload bottle photo', 'ko': '병 사진 업로드'},
 'scan_analyze_btn': {'zh': '分析瓶身', 'en': 'Analyze Bottle', 'ko': '병 분석하기'},
 'scan_analyze_hint': {
     'zh': '点下方分析，查看成分、服用量与最低价。',
     'en': 'Tap Analyze for ingredients, dose, and lowest deals.',
     'ko': '분석하면 성분·복용량·최저가가 표시됩니다.',
 },
 'scan_fallback_note': {'zh': '已切换到免费样例 / 文本搜索路径（未计费调用 Vision）。',
                        'en': 'Fell back to free sample / text search (no billable Vision call).',
                        'ko': '무료 샘플 / 텍스트 검색 경로로 전환했습니다 (Vision 과금 호출 없음).'},
 'scan_vision_ok': {'zh': 'Vision 识别成功', 'en': 'Vision analysis succeeded', 'ko': 'Vision 인식 성공'},
 'scan_demo_why': {'zh': 'demo 说明：当前显示演示结果 — {reason}。可用下方样例或产品名搜索立即替换。',
                   'en': 'demo note: showing a demo result — {reason}. Use a sample or product '
                         'search below to replace it.',
                   'ko': 'demo 안내: 지금 보이는 결과는 데모입니다 — {reason}. 아래 샘플이나 제품명 검색으로 바로 바꿀 수 있습니다.'},
 'scan_pick_replace': {'zh': '不满意？选择样例或搜索产品名即可替换当前结果。',
                       'en': 'Not right? Pick a sample or search a product name to replace this '
                             'result.',
                       'ko': '결과가 맞지 않나요? 샘플을 고르거나 제품명을 검색해 바꾸세요.'},
 'scan_search': {'zh': '按产品名搜索', 'en': 'Search by product name', 'ko': '제품명 검색'},
 'scan_search_ph': {'zh': '例如：Swisse Magnesium / 澳佳宝 维生素D',
                    'en': 'e.g. Swisse Magnesium / Blackmores Vitamin D',
                    'ko': '예: Swisse Magnesium / Blackmores Vitamin D / 밀크씨슬'},
 'scan_search_btn': {'zh': '搜索并分析', 'en': 'Search & analyse', 'ko': '검색 및 분석'},
 'scan_demo': {'zh': '试用样例扫描（演示瓶）', 'en': 'Try Sample Scan (demo bottle)', 'ko': '샘플 스캔 체험 (데모 병)'},
 'scan_demo_hint': {'zh': '没有 API Key 也能演示：选择一款样例瓶立即查看完整指南。',
                    'en': 'Works offline without an API key — pick a demo bottle for a full guide.',
                    'ko': 'API Key 없이도 체험 가능 — 데모 병을 고르면 전체 가이드가 표시됩니다.'},
 'scan_analyzing': {'zh': '正在识别瓶身…', 'en': 'Reading the bottle…', 'ko': '병 라벨을 읽는 중…'},
 'scan_api_note': {'zh': '已配置 Vision API 时将自动识图；否则使用样例 / 搜索结果。',
                   'en': 'Uses Vision API when a key is set; otherwise falls back to sample / '
                         'search.',
                   'ko': 'Vision API 키가 있으면 자동 인식하고, 없으면 샘플/검색 결과로 안내합니다.'},
 'scan_who': {'zh': '适合人群与功效', 'en': 'Who it’s for & benefits', 'ko': '대상 & 효능'},
 'scan_dose': {'zh': '每日服用方法', 'en': 'Daily serving', 'ko': '하루 복용법'},
 'scan_duration': {'zh': '一瓶吃多久', 'en': 'How long one bottle lasts', 'ko': '한 병 소진 기간'},
 'scan_gift': {'zh': '送礼买几瓶合适', 'en': 'Gift pack suggestion', 'ko': '선물 추천 병 수'},
 'scan_deal': {'zh': '当前澳洲最低价', 'en': 'Lowest AU price now', 'ko': '현재 호주 최저가'},
 'scan_no_deal': {'zh': '数据库中暂无完全匹配的在售优惠，可改用症状匹配查看相近营养素。',
                  'en': 'No exact deal in the catalog yet — try the Symptoms Guide for related '
                        'nutrients.',
                  'ko': '카탈로그에 정확히 맞는 판매 딜이 없습니다 — 증상 매칭으로 비슷한 영양소를 확인해 보세요.'},
 'lang_ko': {'zh': '한국어', 'en': '한국어', 'ko': '한국어'},
 'scan_gift_customs_tip': {
     'zh': '参考：请按目的地通关规则核对篮中金额或瓶数（可在免税篮切换 KR / CN / AU）。',
     'en': 'Note: Check the basket against your destination customs guide (switch KR / CN / AU in the basket).',
     'ko': '참고: 목적지 통관 기준에 맞춰 바구니 병수·금액을 확인하세요 (바구니에서 KR/CN/AU 전환).',
 },
 'scan_gift_customs_tip_kr': {
     'zh': '参考：入境韩国时，保健食品一般建议总计不超过 6 瓶。',
     'en': 'Note: Entering Korea, supplements are commonly kept within 6 bottles total.',
     'ko': '참고: 한국 입국 시 건강기능식품은 일반적으로 총 6병 이내가 권장됩니다.',
 },
 'scan_gift_customs_tip_cn': {
     'zh': '参考：中国入境随身行李个人自用常见参考额 5,000 元人民币；个人邮包约 2,000 元。',
     'en': 'Note: China personal luggage often references ¥5,000 RMB; personal parcels ~¥2,000.',
     'ko': '참고: 중국 휴대품은 보통 5,000위안 기준, 개인 소포는 약 2,000위안입니다.',
 },
 'scan_gift_customs_tip_au': {
     'zh': '参考：澳洲本地购买 — 只需看总价与节省，无需出境通关瓶数限制。',
     'en': 'Note: Shopping for AU local use — track total and savings only (no outbound bottle cap).',
     'ko': '참고: 호주 현지 구매 — 총액·절약액만 보면 됩니다 (해외 반출 병수 한도 없음).',
 },
 'vision_key_status': {'zh': 'Vision Key 状态： ', 'en': 'Vision key status: ', 'ko': 'Vision 키 상태: '},
 'link_unavailable': {'zh': '暂无链接', 'en': 'Link unavailable', 'ko': '링크 없음'},
 'no_match_product': {'zh': '未找到匹配产品',
                      'en': 'No matching product found',
                      'ko': '일치하는 제품을 찾지 못했습니다'},
 'demo_manual_pick': {'zh': '你手动选择了演示样例',
                      'en': 'You manually selected a demo sample',
                      'ko': '직접 데모 샘플을 선택했습니다'},
 'demo_vision_unusable': {'zh': 'Vision 未返回可用结果，因此使用演示瓶',
                          'en': 'Vision did not return a usable result, so a demo bottle is shown',
                          'ko': 'Vision이 사용 가능한 결과를 반환하지 않아 데모 병을 표시합니다'},
 # --- AI purchase decision report ---
 'report_title': {'zh': 'AI 购买决策报告', 'en': 'AI purchase decision report', 'ko': 'AI 구매 결정 리포트'},
 'report_badge_value': {'zh': '性价比 {score}/100',
                        'en': 'Value {score}/100',
                        'ko': '가성비 {score}/100'},
 'report_badge_absorb': {'zh': '吸收·原料 {label}',
                         'en': 'Form · {label}',
                         'ko': '원료 · {label}'},
 # customs_status() already returns a full label (e.g. "Clearance-friendly ✓").
 'report_badge_customs': {'zh': '{label}',
                          'en': '{label}',
                          'ko': '{label}'},
 'report_smart_title': {'zh': 'Smart Save · 更省的同成分替代',
                        'en': 'Smart Save · cheaper same-ingredient picks',
                        'ko': 'Smart Save · 더 싼 동일 성분 대체'},
 'report_smart_blurb': {'zh': '按每粒/每份单价对比，帮你一眼看清能省多少。',
                        'en': 'Compared on per-serve unit price so the saving is obvious.',
                        'ko': '1정당·1회분 단가로 비교해 절약액을 바로 보여 줍니다.'},
 'report_smart_save_pill': {'zh': '省约 A${save:.2f} · -{pct:.0f}%',
                            'en': 'SAVE ~A${save:.2f} · -{pct:.0f}%',
                            'ko': 'SAVE ~A${save:.2f} · -{pct:.0f}%'},
 'report_smart_per_serve': {'zh': '/份', 'en': '/serve', 'ko': '/회'},
 'report_smart_was': {'zh': '原单价', 'en': 'Was', 'ko': '기존'},
 'report_smart_now': {'zh': '替代单价', 'en': 'Alt', 'ko': '대체'},
 'report_smart_cta': {'zh': '查看最低价', 'en': 'View lowest deal', 'ko': '최저가 딜 보기'},
 'report_smart_empty': {'zh': '暂未找到更低单价的同成分替代，可先看下方在售优惠。',
                        'en': 'No cheaper same-ingredient unit price yet — see live deals below.',
                        'ko': '더 저렴한 동일 성분 단가를 아직 찾지 못했습니다 — 아래 판매 딜을 확인하세요.'},
 'report_dose_title': {'zh': '每日服用 & 注意', 'en': 'Daily serving & cautions', 'ko': '하루 복용법 & 주의'},
 'report_caution_title': {'zh': '需要注意', 'en': 'Watch out', 'ko': '주의할 점'},
 'report_how_to_take': {'zh': '怎么吃', 'en': 'How to take', 'ko': '복용 방법'},
 'report_synergy_title': {'zh': '一起吃更有协同的营养素',
                          'en': 'Synergy pairing',
                          'ko': '함께 먹으면 시너지가 나는 영양제'},
 'report_synergy_cta': {'zh': '最低价一起看', 'en': 'View synergy deal', 'ko': '최저가 함께 보기'},
 'report_synergy_empty': {'zh': '暂无匹配的协同商品，可稍后再试或改用症状匹配。',
                          'en': 'No synergy deal matched yet — try again later or use Symptoms Guide.',
                          'ko': '시너지 상품을 아직 찾지 못했습니다 — 나중에 다시 시도하거나 증상 매칭을 사용하세요.'},
 'report_duty_title': {'zh': '通关 / 购物篮',
                       'en': 'Customs / shopping basket',
                       'ko': '통관 · 쇼핑 바구니'},
 'report_duty_dest_label': {'zh': '目的地', 'en': 'Destination', 'ko': '목적지'},
 'report_duty_dest_kr': {'zh': '韩国 KR', 'en': 'Korea KR', 'ko': '한국 KR'},
 'report_duty_dest_cn': {'zh': '中国 CN', 'en': 'China CN', 'ko': '중국 CN'},
 'report_duty_dest_au': {'zh': '澳洲 AU', 'en': 'Australia AU', 'ko': '호주 AU'},
 'report_duty_title_kr': {'zh': '韩国通关篮 · 6 瓶上限',
                         'en': 'Korea clearance · 6-bottle guide',
                         'ko': '한국 통관 바구니 · 6병 한도'},
 'report_duty_title_cn': {'zh': '中国通关篮 · 随身 5,000 元',
                         'en': 'China clearance · ¥5,000 luggage',
                         'ko': '중국 통관 바구니 · 휴대 5,000위안'},
 'report_duty_title_au': {'zh': '澳洲本地购物篮',
                         'en': 'Australia local basket',
                         'ko': '호주 현지 장바구니'},
 'report_duty_add': {'zh': '+ 加入购物篮', 'en': '+ Add to basket', 'ko': '+ 바구니에 담기'},
 'report_duty_add_two': {'zh': '+ 加入 2 瓶', 'en': '+ Add 2 bottles', 'ko': '+ 2병 담기'},
 'report_duty_progress': {'zh': '{used} / 6 瓶 · 还可 {left} 瓶',
                          'en': '{used} / 6 bottles · {left} left',
                          'ko': '{used} / 6병 · 여유 {left}병'},
 'report_duty_progress_kr': {'zh': '{used} / 6 瓶 · 还可 {left} 瓶',
                             'en': '{used} / 6 bottles · {left} left',
                             'ko': '{used} / 6병 · 여유 {left}병'},
 'report_duty_caption_kr': {
     'zh': '辅助参考：随身免税约 US$800 · 邮包约 US$150（非正式法律意见）。',
     'en': 'Also: carry-on duty-free ~US$800 · parcel ~US$150 (guide only).',
     'ko': '보조: 휴대품 면세 ~US$800 · 소포 ~US$150 (참고용).',
 },
 'report_duty_progress_cn': {
     'zh': '¥{used_rmb:,.0f} / ¥{limit_rmb:,.0f}（约 A${used_aud:.2f} / A${limit_aud:.2f}）',
     'en': '¥{used_rmb:,.0f} / ¥{limit_rmb:,.0f} (≈ A${used_aud:.2f} / A${limit_aud:.2f})',
     'ko': '¥{used_rmb:,.0f} / ¥{limit_rmb:,.0f} (≈ A${used_aud:.2f} / A${limit_aud:.2f})',
 },
 'report_duty_caption_cn': {
     'zh': '个人邮包约 2,000 元；同一品类大量携带可能被视作商业用途。',
     'en': 'Personal parcels ~¥2,000; bulk of the same item may be treated as commercial.',
     'ko': '개인 소포 ≈2,000위안 · 동일 품목 대량은 상업용으로 볼 수 있어요.',
 },
 'report_duty_over_cn': {
     'zh': '已超过随身行李常见的 5,000 元参考额 — 请减少数量或核对申报。',
     'en': 'Over the common ¥5,000 personal-luggage guide — trim items or check declaration.',
     'ko': '휴대품 5,000위안 참고 한도를 넘겼습니다. 수량을 줄이거나 신고를 확인하세요.',
 },
 'report_duty_progress_au': {
     'zh': '总计 A${total:.2f} · 相对原价约省 A${saved:.2f}',
     'en': 'Total A${total:.2f} · ~A${saved:.2f} saved vs regular',
     'ko': '합계 A${total:.2f} · 정가 대비 약 A${saved:.2f} 절약',
 },
 'report_duty_caption_au': {
     'zh': '本地购买：只显示总价与最低价节省，无出境通关瓶数限制。',
     'en': 'Local AU shop: total + lowest-price savings only — no outbound bottle cap.',
     'ko': '호주 현지: 총액·최저가 절약만 표시 · 해외 반출 병수 한도 없음.',
 },
 'report_duty_strip': {'zh': '篮 {used}/6 · 还可 {left}',
                       'en': 'Basket {used}/6 · {left} left',
                       'ko': '바구니 {used}/6 · 여유 {left}'},
 'report_duty_strip_kr': {'zh': 'KR {used}/6瓶 · 还可 {left}',
                          'en': 'KR {used}/6 · {left} left',
                          'ko': 'KR {used}/6병 · 여유 {left}'},
 'report_duty_strip_cn': {'zh': 'CN ¥{used_rmb:,.0f}/¥{limit_rmb:,.0f}',
                          'en': 'CN ¥{used_rmb:,.0f}/¥{limit_rmb:,.0f}',
                          'ko': 'CN ¥{used_rmb:,.0f}/¥{limit_rmb:,.0f}'},
 'report_duty_strip_au': {'zh': 'AU A${total:.2f} · 省 A${saved:.2f}',
                          'en': 'AU A${total:.2f} · save A${saved:.2f}',
                          'ko': 'AU A${total:.2f} · 절약 A${saved:.2f}'},
 'report_duty_over': {'zh': '已超过韩国入境常见的 6 瓶参考上限，请减少瓶数或拆分行程。',
                      'en': 'Over the common Korea 6-bottle guide — remove bottles or split trips.',
                      'ko': '한국 입국 6병 참고 한도를 초과했습니다. 병 수를 줄이거나 일정을 나누세요.'},
 'report_duty_empty': {'zh': '篮中还没有产品 — 点击「+ 加入购物篮」开始整理。',
                       'en': 'Basket is empty — tap + Add to basket to start.',
                       'ko': '바구니가 비어 있습니다 — + 바구니에 담기로 시작하세요.'},
 'report_duty_remove': {'zh': '移除', 'en': 'Remove', 'ko': '삭제'},
 'report_duty_items': {'zh': '已放入', 'en': 'In your basket', 'ko': '담긴 품목'},
 'report_duty_disclaimer': {
     'zh': '通关数字为消费者参考，实际以海关最新规定为准。',
     'en': 'Figures are consumer guides — always check the latest customs rules.',
     'ko': '통관 숫자는 소비자 참고용이며, 실제는 최신 세관 규정을 따르세요.',
 },
 'report_share_title': {'zh': '家人/朋友服用提醒卡',
                       'en': 'Family dosage card',
                       'ko': '부모님·지인 복약 안내 카드'},
 'report_share_blurb': {'zh': '复制或分享到 KakaoTalk / 微信 / WhatsApp：含产品、功效、服用注意与 Scanned by VitaMatch AU。',
                        'en': 'Copy or share via KakaoTalk / WeChat / WhatsApp — includes product, benefit, cautions, and Scanned by VitaMatch AU.',
                        'ko': '복사하거나 카카오톡·위챗·왓앱으로 공유 — 제품·효능·주의 + Scanned by VitaMatch AU 포함.'},
 'report_share_copy': {'zh': '复制服用卡', 'en': 'Copy dosage card', 'ko': '복약 안내 카드 복사'},
 'report_share_preview': {'zh': '预览', 'en': 'Preview', 'ko': '미리보기'},
 'report_share_copied': {
     'zh': '文本已复制。请粘贴到聊天中。',
     'en': 'Text copied. Paste it into a chat.',
     'ko': '텍스트가 복사되었습니다. 채팅방에 붙여넣으세요.',
 },
 'share_kakao': {'zh': 'KakaoTalk', 'en': 'KakaoTalk', 'ko': '카카오톡'},
 'share_wechat': {'zh': '微信', 'en': 'WeChat', 'ko': '위챗'},
 'share_whatsapp': {'zh': 'WhatsApp', 'en': 'WhatsApp', 'ko': '왓앱'},
 'share_kakao_done': {
     'zh': '文本已复制。请打开 KakaoTalk 粘贴发送。',
     'en': 'Text copied. Open KakaoTalk and paste to send.',
     'ko': '텍스트가 복사되었습니다. 카카오톡에 붙여넣기 해 주세요.',
 },
 'share_wechat_done': {
     'zh': '文本已复制。请打开微信粘贴发送。',
     'en': 'Text copied. Open WeChat and paste to send.',
     'ko': '텍스트가 복사되었습니다. 위챗에 붙여넣기 해 주세요.',
 },
 'share_native_done': {
     'zh': '已打开系统分享。',
     'en': 'Opened the system share sheet.',
     'ko': '시스템 공유 창을 열었습니다.',
 },
 'share_copy_fail': {
     'zh': '复制失败，请长按预览文字手动复制。',
     'en': 'Copy failed — long-press the preview to copy.',
     'ko': '복사에 실패했습니다. 미리보기를 길게 눌러 복사하세요.',
 },
 'share_whatsapp_open': {'zh': 'WhatsApp 分享',
                         'en': 'WhatsApp',
                         'ko': '왓앱'},
 'share_actions_label': {'zh': '分享到', 'en': 'Share via', 'ko': '공유하기'},
 'share_copy_short': {'zh': '复制', 'en': 'Copy', 'ko': '복사'},
 'report_who': {'zh': '适合谁', 'en': "Who it's for", 'ko': '대상'},
 'report_duration': {'zh': '一瓶能吃多久', 'en': 'Bottle lasts', 'ko': '한 병 기간'},
 'pass_title': {'zh': '回国礼物 Shopping Pass · A$7.99',
                'en': 'Return Gift Pass · A$7.99 AUD',
                'ko': '귀국 선물 쇼핑 패스 · A$7.99 AUD'},
 'pass_blurb': {
     'zh': '整理免税清单、深化 Smart Save、服用卡分享，并解锁 Scan Checkup（体检/血液报告参考分析）。免费样例与基础比价仍可用。',
     'en': 'Duty-free list tools, deeper Smart Save, shareable dose cards, plus Scan Checkup (checkup / blood-panel nutrition reference). Free samples and basic deals stay available.',
     'ko': '면세 리스트·Smart Save 심화·복약 카드 공유에 더해 Scan Checkup(건강검진·혈액 결과 참고 분석)을 잠금 해제합니다. 무료 샘플·기본 딜 비교는 그대로입니다.',
 },
 'pass_benefit_1': {'zh': '按目的地（KR/CN/AU）通关篮导出与进度提醒',
                    'en': 'Destination basket export + KR/CN/AU progress reminders',
                    'ko': '목적지(KR/CN/AU)별 바구니 내보내기·진행 알림'},
 'pass_benefit_2': {'zh': 'Smart Save 深度对比与收藏',
                    'en': 'Deeper Smart Save compares & saved picks',
                    'ko': 'Smart Save 심화 비교·저장'},
 'pass_benefit_3': {'zh': '家人服用卡一键转发模板',
                    'en': 'One-tap family dosage share templates',
                    'ko': '복약 안내 카드 원탭 공유 템플릿'},
 'pass_benefit_4': {
     'zh': 'Scan Checkup · 打码体检/血液报告营养参考分析（非诊断）',
     'en': 'Scan Checkup · redacted checkup / blood-panel nutrition reference (non-diagnostic)',
     'ko': 'Scan Checkup · 가린 검진·혈액 결과지 영양 참고 분석 (비진단)',
 },
 'pass_checkup_heading': {
     'zh': 'Pass 内含 · Scan Checkup',
     'en': 'Included with Pass · Scan Checkup',
     'ko': '패스 포함 · Scan Checkup',
 },
 'pass_cta': {'zh': '开通 Shopping Pass · A$7.99',
              'en': 'Unlock Return Gift Pass · A$7.99',
              'ko': '귀국 선물 패스 열기 · A$7.99'},
 'pass_soft': {'zh': '继续免费使用基础功能',
               'en': 'Continue with free basics',
               'ko': '무료 기본 기능 계속 사용'},
 'pass_thanks': {
     'zh': '已记录开通意向（演示）。Scan Checkup 实际上传已解锁；免费样例与比价仍可用。',
     'en': 'Interest logged (demo). Scan Checkup upload is unlocked; free samples and deal links still work.',
     'ko': '관심 의사 기록됨(데모). Scan Checkup 업로드가 잠금 해제되었습니다. 무료 샘플·딜 링크는 계속 이용 가능합니다.',
 },
 # --- Scan Checkup (non-diagnostic / zero-retention) ---
 'mode_checkup': {'zh': '体检报告分析', 'en': 'Scan Checkup', 'ko': '검진표 분석'},
 'checkup_title': {'zh': '体检/血液报告参考分析',
                   'en': 'Checkup / blood panel reference scan',
                   'ko': '건강검진·혈액 결과지 참고 분석'},
 'checkup_blurb': {
     'zh': '上传已打码的体检或血液报告，获取一般营养参考成分——不构成医疗诊断或治疗建议。',
     'en': 'Upload a redacted checkup or blood panel for general nutrition reference ingredients — never a medical diagnosis or treatment plan.',
     'ko': '개인정보를 가린 건강검진·혈액 결과지를 올려 일반 영양 참고 성분을 확인하세요. 의료 진단·치료 계획이 아닙니다.',
 },
 'checkup_consent': {
     'zh': '我理解：本分析仅提供一般营养参考，不能替代医疗诊断或治疗；我已遮挡姓名、出生日期、Medicare/身份证等个人识别信息后再上传。',
     'en': 'I understand this is general nutrition reference only — not a medical diagnosis or treatment — and I have redacted names, dates of birth, Medicare / national ID, and other personal identifiers before upload.',
     'ko': '본 분석은 의료 진단·치료를 대체하지 않는 일반 영양 참고 정보이며, 이름·생년월일·메디케어/주민등록번호 등 개인식별정보를 가린 뒤 업로드하는 것에 동의합니다.',
 },
 'checkup_consent_need': {
     'zh': '请先勾选同意后再上传。',
     'en': 'Tick the consent box before uploading.',
     'ko': '업로드 전에 동의 체크박스를 먼저 선택해 주세요.',
 },
 'checkup_zero_badge': {
     'zh': 'Zero-Retention',
     'en': 'Zero-Retention',
     'ko': 'Zero-Retention',
 },
 'checkup_zero_note': {
     'zh': '图片分析后立即从内存丢弃，不写入磁盘或会话日志。',
     'en': 'Image discarded from memory after analysis — not saved to disk or session logs.',
     'ko': '이미지는 분석 직후 메모리에서 폐기되며, 디스크·세션 로그에 저장되지 않습니다.',
 },
 'checkup_rx': {
     'zh': '我正在服用处方药（勾选后将优先显示就医提示）',
     'en': 'I take prescription medicine (shows a GP consult banner first)',
     'ko': '처방약을 복용 중입니다 (선택 시 GP 상담 배너를 우선 표시)',
 },
 'checkup_upload': {'zh': '上传已打码报告（图片或 PDF）',
                    'en': 'Upload redacted report (image or PDF)',
                    'ko': '가린 결과지 업로드 (이미지 또는 PDF)'},
 'checkup_camera': {
     'zh': '用摄像头拍摄已打码报告',
     'en': 'Take a photo of your redacted report',
     'ko': '가린 결과지를 카메라로 촬영',
 },
 'checkup_capture_hint': {
     'zh': '请先允许浏览器摄像头权限，然后点击 Take Photo。若没有摄像头或拒绝权限，请改用右侧上传（相册/文件）。上传前请遮挡姓名、出生日期、Medicare/身份证等；拍照与上传均 Zero-Retention（分析后丢弃）。',
     'en': 'Allow camera access in the browser, then tap Take Photo. If you have no camera or deny permission, use Upload on the right (gallery / file). Redact names, DOB, Medicare / national ID first — photo and upload both follow Zero-Retention (discarded after analysis).',
     'ko': '브라우저에서 카메라 권한을 허용한 뒤 Take Photo를 누르세요. 카메라가 없거나 권한을 거부했다면 오른쪽 업로드(갤러리/파일)를 이용하세요. 이름·생년월일·메디케어/주민번호 등을 먼저 가리세요. 촬영·업로드 모두 Zero-Retention(분석 후 폐기)입니다.',
 },
 'checkup_camera_permission': {
     'zh': '需允许摄像头权限后，Take Photo 才会可用。',
     'en': 'Allow camera permission so the Take Photo button can activate.',
     'ko': '카메라 권한을 허용해야 Take Photo 버튼을 사용할 수 있습니다.',
 },
 'checkup_camera_fallback': {
     'zh': '无摄像头或权限被拒绝时，请使用旁边的文件上传（相册/文件选择）。',
     'en': 'No camera or permission denied? Use the file upload beside it (gallery / file picker).',
     'ko': '카메라가 없거나 권한을 거부했다면 옆의 파일 업로드(갤러리/파일 선택)를 이용하세요.',
 },
 'checkup_inapp_browser': {
     'zh': 'KakaoTalk / WeChat 等内置浏览器常会拦截摄像头。请点右上角 ⋯ 选择「在浏览器中打开」（Chrome / Safari），或直接使用右侧 Upload 从相册选图。',
     'en': 'In-app browsers (KakaoTalk, WeChat, etc.) often block the camera. Tap ⋯ → Open in browser (Chrome / Safari), or use Upload on the right to pick from your gallery.',
     'ko': '카카오톡·위챗 등 인앱 브라우저는 카메라 권한을 막을 수 있습니다. 오른쪽 상단 ⋯ → 브라우저에서 열기(Chrome/Safari)를 쓰거나, 오른쪽 Upload로 갤러리 사진을 선택하세요.',
 },
 'checkup_analyze': {'zh': '分析报告（不保存文件）',
                     'en': 'Analyse report (file not saved)',
                     'ko': '결과지 분석 (파일 저장 없음)'},
 'checkup_samples': {'zh': '没有报告？先用样例体验',
                     'en': 'No report handy? Try a sample first',
                     'ko': '결과지가 없다면? 샘플로 먼저 체험'},
 'checkup_redflag_liver': {
     'zh': '报告中肝相关指标需关注 — 新增任何营养补充前，请先咨询全科医生（GP）。',
     'en': 'Liver-related markers are flagged on the sheet — speak with a GP before starting any new supplement.',
     'ko': '결과지에 간 관련 수치가 관심 표시됨 — 새 영양제 섭취 전 전문의(GP)와 먼저 상담하세요.',
 },
 'checkup_redflag_kidney': {
     'zh': '报告中肾相关指标需关注 — 新增营养补充前请先咨询医生。',
     'en': 'Kidney-related markers are flagged — consult a GP before new supplements.',
     'ko': '신장 관련 수치가 관심 표시됨 — 새 영양제 전 GP와 상담하세요.',
 },
 'checkup_redflag_rx': {
     'zh': '您已注明正在服用处方药 — 营养补充可能与药物相互影响，请先咨询医生或药师。',
     'en': 'You noted prescription medicine use — supplements can interact with medicines; check with a GP or pharmacist first.',
     'ko': '처방약 복용을 표시하셨습니다 — 영양제가 약물과 상호작용할 수 있으니 먼저 의사·약사와 상담하세요.',
 },
 'checkup_findings': {'zh': '参考区间线索（非诊断）',
                      'en': 'Reference-range cues (non-diagnostic)',
                      'ko': '참고치 단서 (비진단)'},
 'checkup_pick_nutrients': {
     'zh': '选择要匹配最低价的营养成分',
     'en': 'Choose nutrients to match with Best Price deals',
     'ko': '최저가 딜과 매칭할 영양 성분을 선택하세요',
 },
 'checkup_show_deals': {'zh': '查看匹配最低价与购买报告',
                       'en': 'Show Best Price deals & purchase report',
                       'ko': '최저가 딜·구매 리포트 보기'},
 'checkup_need_nutrient': {'zh': '请至少选择一种营养成分。',
                          'en': 'Select at least one nutrient.',
                          'ko': '영양 성분을 하나 이상 선택해 주세요.'},
 'checkup_status_ok': {'zh': '已完成内存分析并丢弃上传内容。',
                      'en': 'In-memory analysis done; upload discarded.',
                      'ko': '메모리 분석 완료 · 업로드 파일 폐기됨.'},
 'checkup_status_fail': {
     'zh': '无法解析该文件。请确认已打码，或改用下方样例体验（未保存任何文件）。',
     'en': 'Could not read that file. Confirm it is redacted, or try a sample below (nothing was saved).',
     'ko': '파일을 읽지 못했습니다. 개인정보 가림 여부를 확인하거나 아래 샘플을 이용해 주세요 (저장되지 않음).',
 },
 'checkup_status_large': {'zh': '文件过大（上限约 8MB），未保存。',
                         'en': 'File too large (≈8MB max). Nothing saved.',
                         'ko': '파일이 너무 큽니다(최대 약 8MB). 저장되지 않았습니다.'},
 'checkup_clear': {'zh': '清除本次参考结果',
                   'en': 'Clear this reference result',
                   'ko': '이번 참고 결과 지우기'},
 'checkup_status_label': {'zh': '参考状态', 'en': 'Reference status', 'ko': '참고 상태'},
 'checkup_samples_free': {
     'zh': '免费样例预览（不调用 Vision，无 Unlock）',
     'en': 'Free sample previews (no Vision call · no Unlock needed)',
     'ko': '무료 샘플 미리보기 (Vision 호출 없음 · Unlock 불필요)',
 },
 'checkup_unlock_title': {
     'zh': '解锁我的报告分析 · A$7.99',
     'en': 'Unlock my report analysis · A$7.99',
     'ko': '내 결과지 분석 잠금 해제 · A$7.99',
 },
 'checkup_unlock_blurb': {
     'zh': '实际上传已打码体检/血液报告需要 Return Gift Pass。可先用上方免费样例体验完整结果流。',
     'en': 'Uploading your own redacted checkup/blood panel needs the Return Gift Pass. Try a free sample above first to see the full result flow.',
     'ko': '실제 가린 검진·혈액 결과지 업로드는 Return Gift Pass가 필요합니다. 위 무료 샘플로 전체 결과 흐름을 먼저 확인해 보세요.',
 },
 'checkup_unlock_cta': {
     'zh': 'A$7.99 Unlock · 启用实际上传',
     'en': 'A$7.99 Unlock · enable my upload',
     'ko': 'A$7.99 Unlock · 내 업로드 활성화',
 },
 'checkup_unlock_hint': {
     'zh': '请先用样例确认结果样式，再决定是否 Unlock。',
     'en': 'Try a sample first to see how results look, then Unlock when ready.',
     'ko': '샘플로 결과 형태를 먼저 확인한 뒤 Unlock 하세요.',
 },
 'checkup_unlocked_badge': {
     'zh': '已 Unlock · 可上传自己的已打码报告',
     'en': 'Unlocked · you can upload your own redacted report',
     'ko': 'Unlock됨 · 가린 본인 결과지를 업로드할 수 있습니다',
 },
 'checkup_test_unlock': {
     'zh': '开发者解锁',
     'en': 'Developer unlock',
     'ko': '개발자 잠금 해제',
 },
 'checkup_test_unlock_help': {
     'zh': '仅用于联调。',
     'en': 'For local QA only.',
     'ko': '로컬 QA 전용입니다.',
 },
 'checkup_status_no_key': {
     'zh': '未配置 Vision Key。文件未保存 — 请改用免费样例，或配置密钥后再试。',
     'en': 'No Vision key configured. Nothing was saved — try a free sample, or add a key and retry.',
     'ko': 'Vision 키가 없습니다. 저장되지 않았습니다 — 무료 샘플을 쓰거나 키 설정 후 다시 시도하세요.',
 },
 'checkup_status_cache': {
     'zh': '命中会话缓存（未重复调用 Vision）· 上传内容已丢弃。',
     'en': 'Session cache hit (no repeat Vision call) · upload discarded.',
     'ko': '세션 캐시 적중 (Vision 재호출 없음) · 업로드 폐기됨.',
 },
 'medical_disclaimer_title': {
     'zh': '医疗免责声明',
     'en': 'Medical disclaimer',
     'ko': '의료 면책',
 },
 'medical_disclaimer': {
     'zh': 'VitaMatch AU 提供一般营养与价格参考信息，不提供医疗诊断、处方或治疗建议，也不能替代执业医生、药师或其他合格医疗专业人士的意见。如有不适、异常检验结果、慢性病或正在服药，请先咨询医生。产品信息与价格可能变化；请以门店/官网及 TGA 相关标注为准。',
     'en': 'VitaMatch AU provides general nutrition and price reference information only. It does not diagnose, prescribe, or treat any condition and does not replace advice from a registered doctor, pharmacist, or other qualified clinician. If you feel unwell, have abnormal lab results, chronic conditions, or take medicines, speak with a GP first. Product details and prices can change — always check the retailer and relevant TGA labelling.',
     'ko': 'VitaMatch AU는 일반적인 영양·가격 참고 정보만 제공합니다. 질병을 진단·처방·치료하지 않으며, 의사·약사 등 자격 있는 의료 전문가의 조언을 대체하지 않습니다. 이상 수치·만성질환·복약이 있으면 먼저 GP와 상담하세요. 제품 정보·가격은 변동될 수 있으며 매장/공식 표기 및 TGA 관련 표시를 확인하세요.',
 },
}

SYMPTOM_I18N: dict[str, dict[str, dict[str, str]]] = {'tiredness': {'tag': {'zh': '精力', 'en': 'Energy', 'ko': '에너지'},
               'title': {'zh': '疲劳 & 精力不足', 'en': 'Tired & Low Energy', 'ko': '피로 & 기운 없음'}},
 'energy': {'tag': {'zh': '精力', 'en': 'Energy', 'ko': '에너지'},
            'title': {'zh': '疲劳 & 精力不足', 'en': 'Tired & Low Energy', 'ko': '피로 & 기운 없음'}},
 'immunity': {'tag': {'zh': '免疫', 'en': 'Immunity', 'ko': '면역'},
              'title': {'zh': '免疫力低 & 易感冒',
                        'en': 'Low Immunity & Frequent Colds',
                        'ko': '면역력 저하 & 잦은 감기'}},
 'bone_joint': {'tag': {'zh': '骨骼关节', 'en': 'Mobility', 'ko': '관절·뼈'},
                'title': {'zh': '关节、骨骼 & 肌肉酸痛',
                          'en': 'Joint, Bone & Muscle Aches',
                          'ko': '관절·뼈 & 근육통'}},
 'sleep_stress': {'tag': {'zh': '休息', 'en': 'Rest', 'ko': '휴식'},
                  'title': {'zh': '睡眠差 & 压力大', 'en': 'Poor Sleep & Stress', 'ko': '수면 부족 & 스트레스'}},
 'focus': {'tag': {'zh': '专注', 'en': 'Focus', 'ko': '집중'},
           'title': {'zh': '脑雾 & 注意力差', 'en': 'Brain Fog & Low Focus', 'ko': '브레인 포그 & 집중력 저하'}}}

NUTRIENT_I18N: dict[str, dict[str, dict[str, str]]] = {'Vitamin B12': {'impact': {'zh': '缺乏维生素 B12 时，容易感到疲劳、无力，并伴有脑雾感。',
                            'en': 'If you lack Vitamin B12, it can lead to fatigue, weakness, and '
                                  'lingering brain fog.',
                            'ko': '비타민 B12가 부족하면 피로·무력감과 브레인 포그가 이어질 수 있습니다.'},
                 'action': {'zh': '为改善相关不适，适当补充**维生素 B12** 往往是实用选择。',
                            'en': 'To help improve your symptoms, getting more **Vitamin B12** can '
                                  'be a great choice.',
                            'ko': '증상 개선을 위해 **비타민 B12**를 챙기는 것이 실용적인 선택일 수 있습니다.'}},
 'Iron': {'impact': {'zh': '缺铁时，携氧能力下降，日常容易觉得没劲、头晕。',
                     'en': 'If you lack Iron, oxygen delivery can feel lower — leaving you drained '
                           'or light-headed.',
                     'ko': '철분이 부족하면 산소 운반이 떨어져 쉽게 지치거나 어지러울 수 있습니다.'},
          'action': {'zh': '在合适情况下补充**铁**，有助于改善相关精力问题。',
                     'en': 'To help improve your symptoms, getting more **Iron** (when '
                           'appropriate) can be a practical next step.',
                     'ko': '적절한 경우 **철분**을 보충하면 에너지 관련 불편에 도움이 될 수 있습니다.'}},
 'CoQ10': {'impact': {'zh': '辅酶 Q10 不足时，细胞能量代谢可能感觉「跟不上」。',
                      'en': 'If CoQ10 is low, cellular energy pathways can feel under-supported.',
                      'ko': '코엔자임 Q10이 부족하면 세포 에너지 대사가 따라가지 못하는 느낌이 날 수 있습니다.'},
           'action': {'zh': '补充**辅酶 Q10** 可作为提升日常能量感的方向之一。',
                      'en': 'To help improve your symptoms, getting more **CoQ10** can be a great '
                            'choice.',
                      'ko': '**코엔자임 Q10(CoQ10)** 보충은 일상 활력 지원 방향 중 하나입니다.'}},
 'Vitamin C': {'impact': {'zh': '缺乏维生素 C 时，免疫细胞功能与恢复节奏可能变慢。',
                          'en': 'If you lack Vitamin C, immune cell function and recovery can feel '
                                'slower.',
                          'ko': '비타민 C가 부족하면 면역 세포 기능과 회복 리듬이 더딜 수 있습니다.'},
               'action': {'zh': '适当增加**维生素 C** 摄入，有助于支持免疫相关需求。',
                          'en': 'To help improve your symptoms, getting more **Vitamin C** can be '
                                'a great choice.',
                          'ko': '**비타민 C**를 충분히 챙기면 면역 관련 요구에 도움이 될 수 있습니다.'}},
 'Vitamin D': {'impact': {'zh': '缺乏维生素 D 时，骨骼密度、肌肉疲劳与季节性免疫力都可能受影响。',
                          'en': 'If you lack Vitamin D, it can lead to low bone density, muscle '
                                'fatigue, and weaker seasonal immune resilience.',
                          'ko': '비타민 D가 부족하면 골밀도·근육 피로·계절성 면역력이 영향받을 수 있습니다.'},
               'action': {'zh': '补充**维生素 D** 常被作为骨骼与免疫支持的优先选项。',
                          'en': 'To help improve your symptoms, getting more **Vitamin D** can be '
                                'a great choice.',
                          'ko': '**비타민 D**는 뼈와 면역 지원을 위해 자주 우선 고려됩니다.'}},
 'Zinc': {'impact': {'zh': '缺锌时，免疫信号与组织修复支持可能不足。',
                     'en': 'If you lack Zinc, immune signalling and tissue repair may be less '
                           'supported.',
                     'ko': '아연이 부족하면 면역 신호와 조직 회복 지원이 약해질 수 있습니다.'},
          'action': {'zh': '适量补充**锌**，有助于支持免疫相关机能。',
                     'en': 'To help improve your symptoms, getting more **Zinc** can be a great '
                           'choice.',
                     'ko': '**아연**을 적절히 보충하면 면역 관련 기능 지원에 도움이 될 수 있습니다.'}},
 'Calcium': {'impact': {'zh': '缺钙时，骨骼矿化与长期骨强度支持可能不足。',
                        'en': 'If you lack Calcium, bone mineralisation and long-term bone '
                              'strength can be under-supported.',
                        'ko': '칼슘이 부족하면 뼈 무기질화와 장기 골강도 지원이 부족해질 수 있습니다.'},
             'action': {'zh': '补充**钙**有助于支持骨骼相关目标。',
                        'en': 'To help improve your symptoms, getting more **Calcium** can be a '
                              'great choice.',
                        'ko': '**칼슘** 보충은 뼈 건강 목표에 도움이 될 수 있습니다.'}},
 'Magnesium': {'impact': {'zh': '缺镁时，肌肉紧绷、恢复慢与睡眠不安更常见。',
                          'en': 'If you lack Magnesium, muscle tightness, slower recovery, and '
                                'restless sleep can feel more common.',
                          'ko': '마그네슘이 부족하면 근육 긴장·회복 지연·불안한 수면이 더 흔할 수 있습니다.'},
               'action': {'zh': '补充**镁**常用于放松与睡眠支持。',
                          'en': 'To help improve your symptoms, getting more **Magnesium** can be '
                                'a great choice.',
                          'ko': '**마그네슘**은 이완과 수면 지원에 자주 쓰입니다.'}},
 'Glucosamine': {'impact': {'zh': '关节舒适度不佳时，人们常关注软骨支持类营养素。',
                            'en': 'If joint comfort is a concern, cartilage-supportive nutrients '
                                  'are often discussed.',
                            'ko': '관절이 불편할 때 연골 지원 영양소를 많이 살펴봅니다.'},
                 'action': {'zh': '可考虑补充**氨基葡萄糖（Glucosamine）**。',
                            'en': 'To help improve your symptoms, getting more **Glucosamine** can '
                                  'be a great choice.',
                            'ko': '**글루코사민** 보충을 고려해 볼 수 있습니다.'}},
 'B-Complex / Multivitamin': {'impact': {'zh': 'B 族维生素摄入不足时，抗压与日常能量平衡可能受影响。',
                                         'en': 'If B-vitamin intake is low, stress resilience and '
                                               'daily energy balance may feel off.',
                                         'ko': '비타민 B군이 부족하면 스트레스 대응과 하루 에너지 균형이 흔들릴 수 있습니다.'},
                              'action': {'zh': '**复合 B 族 / 多种维生素**可帮助覆盖日常缺口。',
                                         'en': 'To help improve your symptoms, a **B-Complex / '
                                               'Multivitamin** can be a great choice.',
                                         'ko': '**B콤플렉스 / 종합비타민**은 일상 결핍을 넓게 보완하는 데 도움이 될 수 '
                                               '있습니다.'}},
 'Omega-3 / Fish Oil': {'impact': {'zh': '缺乏 Omega-3（EPA/DHA）时，大脑与神经功能支持可能不足。',
                                   'en': 'If you lack Omega-3 (EPA/DHA), normal brain and nerve '
                                         'function may be less supported.',
                                   'ko': '오메가3(EPA/DHA)가 부족하면 뇌·신경 기능 지원이 약해질 수 있습니다.'},
                        'action': {'zh': '补充**Omega-3 / 鱼油**是常见的认知与心血管支持选择。',
                                   'en': 'To help improve your symptoms, getting more **Omega-3 / '
                                         'Fish Oil** can be a great choice.',
                                   'ko': '**오메가3 / 피쉬오일**은 인지·혈행 지원에 흔히 선택됩니다.'}},
 'Vitamin A': {'impact': {'zh': '长时间用眼疲劳时，人们常把维生素 A / 护眼组合与休息习惯一起讨论。',
                          'en': 'If screen fatigue is high, Vitamin A / eye-support blends are '
                                'often discussed alongside rest habits.',
                          'ko': '장시간 화면 피로가 있을 때 비타민 A·눈 건강 조합과 휴식을 함께 이야기합니다.'},
               'action': {'zh': '可考虑补充**维生素 A**（并结合用眼休息）。',
                          'en': 'To help improve your symptoms, getting more **Vitamin A** can be '
                                'a great choice.',
                          'ko': '**비타민 A**(및 눈 휴식)를 고려해 볼 수 있습니다.'}},
 'Probiotics': {'impact': {'zh': '肠道菌群失衡时，日常舒适与规律感可能变差。',
                           'en': 'If gut balance is off, comfort and regularity can feel harder '
                                 'day to day.',
                           'ko': '장내 균총이 흔들리면 일상 편안함과 규칙성이 떨어질 수 있습니다.'},
                'action': {'zh': '补充**益生菌**可作为肠道支持方向。',
                           'en': 'To help improve your symptoms, getting more **Probiotics** can '
                                 'be a great choice.',
                           'ko': '**프로바이오틱스**는 장 건강 지원 방향이 될 수 있습니다.'}},
 'Collagen': {'impact': {'zh': '头发、皮肤或指甲状态变弱时，常会考虑胶原蛋白相关方案。',
                         'en': 'If hair, skin, or nails feel weaker, collagen-supportive routines '
                               'are commonly explored.',
                         'ko': '모발·피부·손톱 상태가 약해질 때 콜라겐 관련 루틴을 자주 살펴봅니다.'},
              'action': {'zh': '可考虑补充**胶原蛋白**。',
                         'en': 'To help improve your symptoms, getting more **Collagen** can be a '
                               'great choice.',
                         'ko': '**콜라겐** 보충을 고려해 볼 수 있습니다.'}},
 'Milk Thistle': {'impact': {'zh': '关注肝脏保养时，人们常会提到奶蓟草（水飞蓟素）。',
                             'en': 'Milk thistle (silymarin) is often discussed for everyday '
                                   'liver-care routines.',
                             'ko': '간 건강을 챙길 때 밀크씨슬(실리마린)을 자주 찾습니다.'},
                  'action': {'zh': '**奶蓟草（Milk Thistle）**是澳洲药房常见的肝健康选择。',
                             'en': 'Milk thistle is a popular Chemist Warehouse pick for liver '
                                   'support.',
                             'ko': '**밀크씨슬**은 호주 약국에서 간 케어로 많이 고르는 성분입니다.'}},
 'Lutein': {'impact': {'zh': '用眼疲劳、蓝光暴露多时，常会讨论叶黄素护理。',
                       'en': 'Lutein is often discussed for eye comfort with screen time and blue '
                             'light.',
                       'ko': '눈 피로·블루라이트 노출이 많을 때 루테인 케어를 자주 이야기합니다.'},
            'action': {'zh': '**叶黄素（Lutein）**是澳洲常见的护眼选择。',
                       'en': 'Lutein is a popular AU pharmacy choice for eye support.',
                       'ko': '**루테인**은 눈 건강 지원으로 호주에서 인기 있는 선택입니다.'}},
 'Green Lipped Mussel': {'impact': {'zh': '关节不适时，人们常把绿唇贻贝与关节舒适支持一起讨论。',
                                    'en': 'Green lipped mussel is often discussed alongside joint '
                                          'comfort routines.',
                                    'ko': '관절 불편이 있을 때 초록입홍합(Green Lipped Mussel)을 함께 살펴봅니다.'},
                         'action': {'zh': '**绿唇贻贝**是关节支持的常见选项。',
                                    'en': 'Green lipped mussel is a common AU option for joint '
                                          'support.',
                                    'ko': '**초록입홍합**은 관절 편안함 지원으로 자주 추천됩니다.'}}}


def t(key: str, lang: str | None = None) -> str:
    lang = lang or DEFAULT_LANG
    row = UI.get(key) or {}
    return row.get(lang) or row.get(LANG_EN) or row.get(LANG_ZH) or key


def symptom_label(symptom_id: str, field: str, lang: str) -> str | None:
    row = SYMPTOM_I18N.get(symptom_id, {}).get(field)
    if not row:
        return None
    return row.get(lang) or row.get(LANG_EN)


def nutrient_copy(name: str, field: str, lang: str, fallback: str) -> str:
    row = NUTRIENT_I18N.get(name, {}).get(field)
    if not row:
        return fallback
    return row.get(lang) or row.get(LANG_EN) or fallback


def localize_symptom(item: dict[str, Any], lang: str) -> dict[str, Any]:
    out = dict(item)
    sid = str(item.get("id") or "")
    tag = symptom_label(sid, "tag", lang)
    title = symptom_label(sid, "title", lang)
    if tag:
        out["tag"] = tag
    if title:
        out["title"] = title
    return out


def localize_nutrient(nutrient: dict[str, Any], lang: str) -> dict[str, Any]:
    out = dict(nutrient)
    name = str(nutrient.get("name") or "")
    out["impact"] = nutrient_copy(name, "impact", lang, str(nutrient.get("impact") or ""))
    out["action"] = nutrient_copy(name, "action", lang, str(nutrient.get("action") or ""))
    return out


_REASON_PREFIX = {
    "Contains preferred nutrients:": {
        "zh": "含所选营养素：",
        "ko": "선택한 영양소 포함:",
        "en": "Contains preferred nutrients:",
    },
    "Best price for": {
        "zh": "当前最低价：",
        "ko": "현재 최저가:",
        "en": "Best price for",
    },
    "Within budget": {
        "zh": "预算内",
        "ko": "예산 이내",
        "en": "Within budget",
    },
    "Matched to your recommended nutrients": {
        "zh": "匹配你推荐的营养素与当前澳洲优惠",
        "ko": "추천 영양소와 현재 호주 딜에 매칭됨",
        "en": "Matched to your recommended nutrients",
    },
    "Matches your goals:": {
        "zh": "匹配你的目标：",
        "ko": "목표와 일치:",
        "en": "Matches your goals:",
    },
    "Strong discount": {
        "zh": "高折扣",
        "ko": "높은 할인",
        "en": "Strong discount",
    },
    "Good discount": {
        "zh": "优惠折扣",
        "ko": "좋은 할인",
        "en": "Good discount",
    },
}


def localize_reason(reason: str, lang: str) -> str:
    """Light localization for recommendation reason snippets shown in deal cards."""
    text = (reason or "").strip()
    if not text or lang == LANG_EN:
        return text
    for en_prefix, row in _REASON_PREFIX.items():
        if text.startswith(en_prefix):
            rest = text[len(en_prefix) :]
            return f"{row.get(lang) or en_prefix}{rest}"
        if en_prefix in text and lang in (LANG_ZH, LANG_KO):
            return text.replace(en_prefix, row.get(lang) or en_prefix, 1)
    return text
