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
 'home_customs_kr': {
     'zh': 'KR {used}/6瓶',
     'en': 'KR {used}/6',
     'ko': 'KR {used}/6병',
 },
 'home_customs_cn': {
     'zh': 'CN ¥{used_rmb:,.0f}',
     'en': 'CN ¥{used_rmb:,.0f}',
     'ko': 'CN ¥{used_rmb:,.0f}',
 },
 'home_customs_au': {
     'zh': 'AU 本地',
     'en': 'AU Local',
     'ko': 'AU 현지',
 },
 'home_customs_hint': {
     'zh': '通关参考',
     'en': 'Customs guide',
     'ko': '통관 참고',
 },
 'symptom_feedback_tiredness': {
     'zh': '精力：常参考 B12、铁、辅酶 Q10。',
     'en': 'Energy: B12, iron, and CoQ10 are common references.',
     'ko': '에너지: B12 · 철분 · CoQ10을 자주 검토합니다.',
 },
 'symptom_feedback_immunity': {
     'zh': '免疫：常参考维生素 C、D 与锌。',
     'en': 'Immunity: vitamin C, D, and zinc are common references.',
     'ko': '면역: 비타민 C · D · 아연을 자주 검토합니다.',
 },
 'symptom_feedback_bone_joint': {
     'zh': '关节：常参考 D、钙、镁与葡萄糖胺。',
     'en': 'Joints: D, calcium, magnesium, and glucosamine are common references.',
     'ko': '관절: D · 칼슘 · 마그네슘 · 글루코사민을 자주 검토합니다.',
 },
 'symptom_feedback_sleep_stress': {
     'zh': '睡眠与压力：常参考镁与 B 族。',
     'en': 'Sleep & stress: magnesium and B-complex are common references.',
     'ko': '수면·스트레스: 마그네슘 · B군을 자주 검토합니다.',
 },
 'symptom_feedback_focus': {
     'zh': '专注：常参考 Omega-3 与 B12。',
     'en': 'Focus: Omega-3 and B12 are common references.',
     'ko': '집중: 오메가3 · B12를 자주 검토합니다.',
 },
 'symptom_feedback_other': {
     'zh': '其他：请简要描述，以便匹配营养方向。',
     'en': 'Other: add a brief note so we can map nutrient options.',
     'ko': '기타: 짧게 적어 주시면 영양 방향을 맞춥니다.',
 },
 'symptom_feedback_removed': {
     'zh': '已取消选择。',
     'en': 'Removed from selection.',
     'ko': '선택을 해제했습니다.',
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
 'compress_guide_checkup': {
     'zh': '将已打码体检单对准框内（自动压缩）',
     'en': 'Frame your redacted report — we compress first',
     'ko': '가린 검진지를 프레임에 맞추세요 · 먼저 압축합니다',
 },
 'compress_progress': {
     'zh': '正在压缩照片…',
     'en': 'Compressing photo…',
     'ko': '사진 압축 중…',
 },
 'compress_ready': {
     'zh': '已就绪 · 已压缩',
     'en': 'Ready · compressed',
     'ko': 'Ready · compressed',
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
     'zh': '您希望优先改善哪方面？',
     'en': 'What would you like to improve?',
     'ko': '우선 개선하고 싶은 부분은?',
 },
 'step1_sub': {
     'zh': '选择关注点，查看匹配的营养方向与澳洲优惠。',
     'en': 'Select your concerns to see aligned nutrient options and AU deals.',
     'ko': '관심 증상을 선택하면 맞는 영양 방향과 호주 딜을 안내합니다.',
 },
 'step1_accent': {
     'zh': '改善',
     'en': 'improve',
     'ko': '개선',
 },
 'choice_hint': {
     'zh': '可多选',
     'en': 'Select one or more',
     'ko': '하나 이상 선택',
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
 'continue_solution': {'zh': '查看营养方案', 'en': 'Continue to plan', 'ko': '영양 플랜 보기'},
 'symptom_selected': {'zh': '已选', 'en': 'Selected', 'ko': '선택됨'},
 'need_selection': {
     'zh': '请至少选一项；选「其他」时请简短说明。',
     'en': 'Pick at least one — add a note if you choose Other.',
     'ko': '하나 이상 선택하세요. 「기타」면 짧게 적어 주세요.',
 },
 'selected': {'zh': '已选', 'en': 'Selected', 'ko': '선택됨'},
 'other_title': {'zh': '其他', 'en': 'Other', 'ko': '기타'},
 'other_tag': {'zh': '自定义', 'en': 'Custom', 'ko': '직접 입력'},
 'step2_intro': {
     'zh': '根据你的选择，优先考虑这些营养素。',
     'en': 'Based on your selection, these nutrients are worth reviewing first.',
     'ko': '선택하신 내용 기준으로 먼저 볼 영양소입니다.',
 },
 'nutrient_kicker': {'zh': '营养素', 'en': 'Nutrient', 'ko': '영양소'},
 'sol_selected_label': {'zh': '已选症状', 'en': 'Selected concerns', 'ko': '선택한 증상'},
 'sol_msg_kicker': {'zh': '营养方案', 'en': 'Nutrient plan', 'ko': '영양 플랜'},
 'sol_msg_title': {
     'zh': '为你匹配了 {n} 种优先营养素',
     'en': '{n} priority nutrients for you',
     'ko': '우선 영양소 {n}가지를 정리했습니다',
 },
 'sol_msg_empty': {
     'zh': '请返回选择症状，以便生成营养建议。',
     'en': 'Go back and select concerns to build your nutrient plan.',
     'ko': '증상으로 돌아가 선택하면 영양 플랜을 만들 수 있습니다.',
 },
 'sol_action_hint': {'zh': '下一步可查看最低价', 'en': 'Next: compare lowest AU prices', 'ko': '다음: 호주 최저가 비교'},
 'back': {'zh': '← 返回', 'en': '← Back', 'ko': '← 뒤로'},
 'show_deals': {'zh': '查看最低价', 'en': 'Show lowest deals', 'ko': '최저가 보기'},
 'step3_intro': {
     'zh': '匹配营养素的澳洲最低价 — 先看每种最低价，再看全部列表。',
     'en': 'Lowest AU deals for your nutrients — best per nutrient, then the full list.',
     'ko': '선택한 영양소의 호주 최저가 — 영양소별 최저가 후 전체 목록.',
 },
 'best_per_nutrient': {'zh': '各营养素最低价',
                       'en': 'Best price per nutrient',
                       'ko': '영양소별 최저가'},
 'best_per_nutrient_badge': {
     'zh': 'BEST PER NUTRIENT',
     'en': 'BEST PER NUTRIENT',
     'ko': 'BEST PER NUTRIENT',
 },
 'best_per_nutrient_blurb': {
     'zh': '各营养素澳洲最低价',
     'en': 'Lowest AU price per nutrient',
     'ko': '영양소별 호주 최저가',
 },
 'all_deals_title': {'zh': '全部优惠（低价优先）',
                     'en': 'All deals (lowest first)',
                     'ko': '전체 딜 (낮은 가격순)'},
 'nutrient_tag': {'zh': '营养素', 'en': 'Nutrient', 'ko': '영양소'},
 'no_deal_for_nutrient': {'zh': '目录中暂无该营养素的在售优惠',
                          'en': 'No in-stock deal for this nutrient in the catalog yet',
                          'ko': '카탈로그에 해당 영양소의 판매 중 딜이 아직 없습니다'},
 'nearest_title': {'zh': '附近门店',
                   'en': 'Nearest store',
                   'ko': '근처 매장'},
 'nearest_blurb': {
     'zh': '用 GPS 或搜索 suburb / 邮编，匹配最近门店。',
     'en': 'Use GPS or search a suburb / postcode for the nearest store.',
     'ko': 'GPS 또는 suburb / 우편번호로 가까운 매장을 찾습니다.',
 },
 'location_label': {'zh': 'Suburb / 邮编搜索', 'en': 'Suburb / postcode search', 'ko': 'Suburb / 우편번호 검색'},
 'location_placeholder': {'zh': '例如 2000、Sydney NSW 2000、Parramatta 2150',
                          'en': 'e.g. 2000, Sydney NSW 2000, Parramatta 2150',
                          'ko': '예: 2000, Sydney NSW 2000, Parramatta 2150'},
 'location_quick': {'zh': '快速选择 suburb', 'en': 'Quick suburb', 'ko': '빠른 suburb 선택'},
 'location_choose': {'zh': '选择 suburb / 邮编…', 'en': 'Choose suburb / postcode…', 'ko': 'suburb / 우편번호 선택…'},
 'location_quick_custom': {'zh': '自定义输入…', 'en': 'Custom…', 'ko': '직접 입력…'},
 'location_current': {'zh': '当前位置', 'en': 'Current location', 'ko': '현재 위치'},
 'location_need_fix': {
     'zh': '设置 suburb / 邮编以查看附近门店（例如 2000, Sydney）。',
     'en': 'Set your suburb or postcode to see nearby stores',
     'ko': '주변 매장을 보려면 suburb / 우편번호를 설정하세요 (예: 2000, Sydney).',
 },
 'location_too_far': {
     'zh': '附近 50 公里内没有该零售商门店。请设置 suburb / 邮编（例如 2000, Sydney）后重试。',
     'en': 'Set your suburb or postcode to see nearby stores',
     'ko': '주변 매장을 보려면 suburb / 우편번호를 설정하세요 (예: 2000, Sydney).',
 },
 'location_coords': {'zh': '坐标 (lat / lng)', 'en': 'Coordinates (lat / lng)', 'ko': '좌표 (lat / lng)'},
 'location_apply_coords': {'zh': '应用坐标', 'en': 'Apply coordinates', 'ko': '좌표 적용'},
 'location_advanced_coords': {'zh': '微调位置（可选）', 'en': 'Fine-tune location (optional)', 'ko': '위치 미세 조정 (선택)'},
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
 'by_price': {'zh': '价格 ', 'en': 'Deal #', 'ko': '가격 '},
 'view_deal': {'zh': '查看最低价', 'en': 'View Lowest Price', 'ko': '최저가 딜 보기'},
 # Legacy key kept for older call sites — never claim verification by default.
 'affiliate_note': {'zh': '联盟合作链接 · 请在商店核对现价',
                    'en': 'Affiliate partner link · Check current price in store',
                    'ko': '제휴 파트너 링크 · 매장에서 현재가를 확인하세요'},
 'affiliate_note_verified': {
     'zh': '联盟合作链接 · 价格已核对（{date}）',
     'en': 'Affiliate partner link · Price verified ({date})',
     'ko': '제휴 파트너 링크 · 가격 확인됨 ({date})',
 },
 'check_current_price': {
     'zh': '在 {retailer} 查看实时价格',
     'en': 'Check live price at {retailer}',
     'ko': '{retailer}에서 실시간 가격 확인',
 },
 'last_listed_price': {
     'zh': '上次收录价',
     'en': 'Last listed',
     'ko': '최근 수집가',
 },
 'price_verified_on': {
     'zh': '价格核对日 {date}',
     'en': 'Verified {date}',
     'ko': '확인일 {date}',
 },
 'online_buy_label': {
     'zh': 'Online · 线上',
     'en': 'Online',
     'ko': 'Online · 온라인',
 },
 'offline_guide_label': {
     'zh': 'In-store · 门店',
     'en': 'In-store / Nearby',
     'ko': 'In-store · 매장',
 },
 'compare_check_price': {
     'zh': '查看实时价格',
     'en': 'Check live price',
     'ko': '실시간 가격 확인',
 },
 'your_matches_title': {
     'zh': '为你推荐',
     'en': 'Your matches',
     'ko': '맞춤 추천',
 },
 'your_matches_blurb': {
     'zh': '每张卡片可对比线上与附近门店。',
     'en': 'Compare Online and In-store on each card.',
     'ko': '카드에서 온라인과 매장을 바로 비교하세요.',
 },
 'check_live_price_stock': {
     'zh': '查看实时价格与库存',
     'en': 'Check Live Price & Stock',
     'ko': '실시간 가격·재고 확인',
 },
 'affiliate_disclosure_short': {
     'zh': '含联盟合作链接，点击或购买可能产生佣金，价格不变。',
     'en': 'Contains affiliate links. We may earn a commission at no extra cost to you.',
     'ko': '제휴 링크가 포함됩니다. 추가 비용 없이 수수료가 발생할 수 있습니다.',
 },
 'buy_at_partner': {
     'zh': '在 {retailer} 购买',
     'en': 'Shop {retailer}',
     'ko': '{retailer}에서 구매',
 },
 'weekly_deal_badge': {
     'zh': '本周特惠',
     'en': 'This week’s deal',
     'ko': '이번 주 딜',
 },
 'strength_pack_label': {
     'zh': '{strength} · {count} 粒',
     'en': '{strength} · {count} pack',
     'ko': '{strength} · {count}정',
 },
 'per_unit_estimate': {
     'zh': '约 {_aud}/粒（估算）',
     'en': '~{_aud} / unit (estimate)',
     'ko': '약 {_aud}/정 (추정)',
 },
 'gift_buy_2': {'zh': '买 2 瓶', 'en': 'Buy 2 bottles', 'ko': '2병 구매'},
 'gift_buy_3': {'zh': '买 3 瓶', 'en': 'Buy 3 bottles', 'ko': '3병 구매'},
 'open_tracked': {'zh': '查看最低价', 'en': 'View Lowest Price', 'ko': '최저가 딜 보기'},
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
 'maps_cta': {'zh': '打开地图 →', 'en': 'Open Maps →', 'ko': '지도 열기 →'},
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
 'privacy_summary': {
     'zh': '仅供一般营养与比价参考 — 非医疗建议；请核对标签并咨询医生。部分联盟链接可能产生佣金，您无需额外付费。',
     'en': 'General nutrition & price info only — not medical advice; check labels & consult a GP. Affiliate links may earn a commission at no extra cost to you.',
     'ko': '일반 영양·가격 정보만 제공합니다 — 의료 조언이 아니며, 라벨을 확인하고 GP와 상담하세요. 제휴 링크로 수수료가 발생할 수 있으나 추가 비용은 없습니다.',
 },
 'privacy_expander_title': {'zh': '隐私与免责声明', 'en': 'Privacy & Disclaimer', 'ko': '개인정보 및 면책 고지'},
 'privacy_footer_kicker': {'zh': '法律说明', 'en': 'Legal', 'ko': '법적 고지'},
 'privacy_health_title': {'zh': '健康信息免责', 'en': 'Health disclaimer', 'ko': '건강 정보 면책'},
 'privacy_health_body': {
     'zh': '一般营养与价格比较信息，不构成诊断或处方。服用前请核对标签，并咨询合格专业人士。',
     'en': 'General nutrition and price-comparison info — not a diagnosis or prescription. Check labels and speak with a qualified professional before use.',
     'ko': '일반 영양·가격 비교 정보이며 진단·처방이 아닙니다. 복용 전 라벨을 확인하고 전문가와 상담하세요.',
 },
 'privacy_affiliate_title': {'zh': '联盟链接说明', 'en': 'Affiliate disclosure', 'ko': '제휴 링크 고지'},
 'privacy_affiliate_body': {
     'zh': '部分优惠链接为联盟推广。点击或购买时我们可能获得佣金，不会额外增加您的费用。',
     'en': 'Some deal links are affiliate partners. We may earn a commission if you click or buy — at no extra cost to you.',
     'ko': '일부 딜 링크는 제휴 링크입니다. 클릭·구매 시 수수료가 발생할 수 있으나 추가 비용은 없습니다.',
 },
 'privacy_anon_title': {'zh': '隐私与账户', 'en': 'Privacy & account', 'ko': '개인정보·계정'},
 'privacy_anon_body': {
     'zh': '无需注册。仅使用匿名会话标识；详见隐私政策与使用条款，并可通过下方联系方式查询 ABN。',
     'en': 'No account required. We use an anonymous session id only — see Privacy Policy, Terms of Use, and ABN / contact below.',
     'ko': '계정 없이 이용합니다. 익명 세션만 사용하며, 아래 개인정보처리방침·이용약관·ABN/문의로 확인할 수 있습니다.',
 },
 'privacy_policy_title': {'zh': '隐私政策', 'en': 'Privacy Policy', 'ko': '개인정보처리방침'},
 'privacy_policy_body': {
     'zh': '我们不要求登录，也不收集姓名、邮箱或账号。随机 session_id 仅用于扫描次数限制与联盟点击记录。内容托管于澳洲面向用户的服务；如有隐私问题请邮件联系。',
     'en': 'We do not require login and do not collect name, email, or account details. A random session_id is used only for scan limits and affiliate click logs. This service is operated for users in Australia. Contact us for privacy questions.',
     'ko': '로그인·이름·이메일·계정 정보를 수집하지 않습니다. 무작위 session_id는 스캔 한도와 제휴 클릭 기록에만 씁니다. 호주 이용자를 위한 서비스이며, 문의는 이메일로 주세요.',
 },
 'privacy_terms_title': {'zh': '使用条款', 'en': 'Terms of Use', 'ko': '이용약관'},
 'privacy_terms_body': {
     'zh': 'VitaMatch AU 提供一般信息与零售比价导航。价格以零售商页面为准；我们不对第三方网站内容或交易负责。继续使用即表示您理解本站不提供医疗服务。',
     'en': 'VitaMatch AU provides general information and retail price comparison. Retailer pages control final prices; we are not responsible for third-party sites or purchases. By continuing you acknowledge this is not a medical service.',
     'ko': 'VitaMatch AU는 일반 정보와 소매 가격 비교를 제공합니다. 최종 가격은 판매처 페이지 기준이며, 제3자 사이트·거래에 책임지지 않습니다. 이용 시 의료 서비스가 아님을 이해한 것으로 봅니다.',
 },
 'privacy_link_policy': {'zh': '隐私政策', 'en': 'Privacy Policy', 'ko': '개인정보처리방침'},
 'privacy_link_terms': {'zh': '使用条款', 'en': 'Terms of Use', 'ko': '이용약관'},
 'privacy_link_contact': {'zh': '联系我们', 'en': 'Contact', 'ko': '문의'},
 'privacy_abn_label': {'zh': 'ABN', 'en': 'ABN', 'ko': 'ABN'},
 'privacy_abn_pending': {
     'zh': '待登记 / 邮件查询',
     'en': 'on request',
     'ko': '문의 시 안내',
 },
 'privacy_operated_au': {
     'zh': '于澳洲运营',
     'en': 'Operated in Australia',
     'ko': '호주에서 운영',
 },
 'privacy_contact_hint': {
     'zh': '澳洲运营 · 邮件咨询',
     'en': 'Operated in Australia · Email us',
     'ko': '호주 운영 · 이메일 문의',
 },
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
 'scan_auto_analyze_hint': {
     'zh': '照片就绪后会自动分析。需要时也可再点一次下方按钮。',
     'en': 'Analysis starts automatically once your photo is ready. Use the button only if you need a re-run.',
     'ko': '사진이 준비되면 자동으로 분석합니다. 필요할 때만 아래 버튼으로 다시 실행하세요.',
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
 'scan_stage_ocr': {'zh': 'OCR 识读', 'en': 'OCR', 'ko': 'OCR'},
 'scan_stage_catalog': {'zh': '目录匹配', 'en': 'Catalog', 'ko': '카탈로그'},
 'scan_stage_routine': {'zh': '服用指南', 'en': 'Routine', 'ko': '복용 가이드'},
 'scan_pick_candidates': {
     'zh': '识别把握不足 — 请从 3 个澳洲目录候选中选择，避免锁死错误商品。',
     'en': 'Match confidence is low — pick one of 3 AU catalog candidates instead of locking a single guess.',
     'ko': '매칭 신뢰도가 낮습니다. 오답 1개 대신 호주 카탈로그 후보 3개 중에서 골라 주세요.',
 },
 'scan_pick_this': {'zh': '选这款', 'en': 'Use this bottle', 'ko': '이 제품으로'},
 'scan_stage_fast_catalog': {
     'zh': '已先显示目录匹配，识读仍在进行或已超时回退。',
     'en': 'Showing the catalog match first while Vision finishes or times out.',
     'ko': '카탈로그 매칭을 먼저 보여 주고, Vision이 끝나거나 타임아웃되면 이어서 갱신합니다.',
 },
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
 'scan_free_text_note': {
     'zh': '目录中无完全匹配 SKU — 已根据你输入的品牌/成分/含量生成分析。',
     'en': 'No exact catalog SKU — built this analysis from the brand, ingredient and strength you entered.',
     'ko': '카탈로그에 완전 일치 SKU가 없어 입력한 브랜드·성분·함량으로 분석을 구성했습니다.',
 },
 'scan_detected_label': {
     'zh': '识别到的标签',
     'en': 'Detected label',
     'ko': '인식된 라벨',
 },
 'scan_catalog_unregistered': {
     'zh': 'AU 目录未登记 / 需确认',
     'en': 'AU catalog unregistered / needs confirmation',
     'ko': 'AU 카탈로그 미등록/확인 필요',
 },
 'scan_catalog_unregistered_hint': {
     'zh': '未锁定其他产品卡片。请在下方搜索，或点选成分。',
     'en': 'No other product card was locked. Search below, or pick an ingredient.',
     'ko': '다른 제품 카드는 잠그지 않았습니다. 아래에서 검색하거나 성분을 선택하세요.',
 },
 'scan_partial_note': {
     'zh': '已根据可读信息生成分析。可用更清晰照片重拍，或直接选择产品/成分。',
     'en': 'Built from what we could read. Retake with a clearer photo, or pick a product/ingredient yourself.',
     'ko': '읽힌 범위로 분석을 구성했습니다. 더 선명한 사진으로 다시 찍거나 제품/성분을 직접 선택하세요.',
 },
 'scan_retake_btn': {
     'zh': '换一张照片重拍',
     'en': 'Retake with another photo',
     'ko': '다른 사진으로 다시 찍기',
 },
 'scan_manual_pick_btn': {
     'zh': '直接选择产品/成分',
     'en': 'Pick product / ingredient',
     'ko': '직접 제품/성분 선택',
 },
 'scan_block_summary': {
     'zh': '① 核心摘要',
     'en': '① Key summary',
     'ko': '① 핵심 요약',
 },
 'scan_block_ingredients': {
     'zh': '② 成分与注意',
     'en': '② Ingredients & cautions',
     'ko': '② 성분 & 주의 포인트',
 },
 'scan_block_routine': {
     'zh': '③ 服用节奏',
     'en': '③ Intake routine',
     'ko': '③ 복용 루틴 가이드',
 },
 'scan_block_buy': {
     'zh': '④ 购买比较与组合',
     'en': '④ Buy compare & stack',
     'ko': '④ 구매 비교 & 스택 액션',
 },
 'scan_verdict_fair': {
     'zh': '标签信息可读 — 按成分核对剂量与重复补充。',
     'en': 'Label readable — check dose vs any stacked bottles.',
     'ko': '라벨 판독 가능 — 함량·중복 보충을 확인하세요.',
 },
 'scan_verdict_partial': {
     'zh': '部分可读 — 以下为可读范围内的实用分析。',
     'en': 'Partial read — practical analysis from what was visible.',
     'ko': '부분 판독 — 보이는 범위의 실용 분석입니다.',
 },
 'scan_price_summary_live': {
     'zh': '下方为目录对比价；点 Check live price 看实时库存。',
     'en': 'Catalog compare below — tap Check live price for live stock.',
     'ko': '아래는 카탈로그 비교가 — Check live price로 실시간 재고 확인.',
 },
 'scan_price_summary_none': {
     'zh': '暂无同款目录价 — 可按成分比较相近优惠，或改选产品。',
     'en': 'No exact catalog price yet — compare nearby nutrient deals or pick another product.',
     'ko': '동일 SKU 카탈로그가가 없습니다 — 유사 성분 딜을 비교하거나 제품을 다시 고르세요.',
 },
 'scan_price_live_required': {
     'zh': 'Live price check required — 点门店/联盟页确认现价与库存。',
     'en': 'Live price check required — confirm current price & stock on the retailer page.',
     'ko': 'Live price check required — 매장·제휴 페이지에서 현재가·재고를 확인하세요.',
 },
 'scan_block_buy_help': {
     'zh': '下方为目录匹配商品。价格未核验时请用 Check live price。',
     'en': 'Matched catalog picks below. Use Check live price when not verified.',
     'ko': '아래는 카탈로그 매칭 상품입니다. 미검증 가격은 Check live price로 확인하세요.',
 },
 'checkup_summary_verdict': {
     'zh': '按标记成分核对组合（非诊断）。',
     'en': 'Build a stack from the marked nutrients below.',
     'ko': '표시된 성분으로 스택을 구성하세요.',
 },
 'scan_absorb_title': {
     'zh': '重复 / 吸收注意',
     'en': 'Overlap / absorption',
     'ko': '중복·흡수 주의',
 },
 'scan_timing_title': {
     'zh': '服用时间与进餐',
     'en': 'Timing & meals',
     'ko': '복용 시간대·식사',
 },
 'scan_gp_title': {
     'zh': '药师 / GP 核对',
     'en': 'Pharmacist / GP check',
     'ko': '약사·GP 체크',
 },
 'scan_strength_pill': {
     'zh': '含量 {strength}',
     'en': '{strength}',
     'ko': '{strength}',
 },
 'demo_manual_pick': {'zh': '你手动选择了演示样例',
                      'en': 'You manually selected a demo sample',
                      'ko': '직접 데모 샘플을 선택했습니다'},
 'demo_vision_unusable': {'zh': 'Vision 未返回可用结果，因此使用演示瓶',
                          'en': 'Vision did not return a usable result, so a demo bottle is shown',
                          'ko': 'Vision이 사용 가능한 결과를 반환하지 않아 데모 병을 표시합니다'},
 # --- AI purchase decision report ---
 'report_title': {'zh': 'AI 购买决策报告', 'en': 'AI purchase decision report', 'ko': 'AI 구매 결정 리포트'},
 'report_badge_value': {'zh': '{score}/100 · 性价比合理',
                        'en': '{score}/100 · fair price band',
                        'ko': '{score}/100 · 합리적 가격대'},
 'report_badge_value_high': {'zh': '{score}/100 · 高性价比',
                             'en': '{score}/100 · strong value',
                             'ko': '{score}/100 · 뛰어난 가성비'},
 'report_badge_value_ok': {'zh': '{score}/100 · 可比较后再买',
                           'en': '{score}/100 · compare before buying',
                           'ko': '{score}/100 · 비교 후 선택'},
 'report_badge_absorb': {'zh': '吸收·原料 {label}',
                         'en': 'Form · {label}',
                         'ko': '원료 · {label}'},
 'report_row_label_price': {'zh': 'Price', 'en': 'Price', 'ko': 'Price'},
 'report_row_label_form': {'zh': 'Form', 'en': 'Form', 'ko': 'Form'},
 'report_row_label_verdict': {'zh': 'Verdict', 'en': 'Verdict', 'ko': 'Verdict'},
 'report_row_price': {
     'zh': '{score}/100 · 包装性价比合理',
     'en': '{score}/100 · Fair pack price',
     'ko': '{score}/100 · 합리적 팩 가격',
 },
 'report_row_price_high': {
     'zh': '{score}/100 · 包装性价比出色',
     'en': '{score}/100 · Strong pack price',
     'ko': '{score}/100 · 뛰어난 팩 가격',
 },
 'report_row_price_ok': {
     'zh': '{score}/100 · 先对比再买',
     'en': '{score}/100 · Compare first',
     'ko': '{score}/100 · 먼저 비교',
 },
 'report_row_form': {
     'zh': '标准剂型 · 核对标签成分',
     'en': 'Standard form · check label',
     'ko': '표준 제형 · 라벨 확인',
 },
 'report_row_form_premium': {
     'zh': '高吸收剂型 · 核对标签成分',
     'en': 'High-absorption · check label',
     'ko': '고흡수 제형 · 라벨 확인',
 },
 'report_row_form_good': {
     'zh': '扎实剂型 · 核对标签成分',
     'en': 'Solid form · check label',
     'ko': '탄탄한 제형 · 라벨 확인',
 },
 'report_row_verdict': {
     'zh': '匹配目标则值得入手',
     'en': 'Good pick for your goal',
     'ko': '목표에 맞으면 좋은 선택',
 },
 'report_row_verdict_caution': {
     'zh': '先确认入境规定',
     'en': 'Check import rules first',
     'ko': '통관 규정 먼저 확인',
 },
 'report_row_verdict_compare': {
     'zh': '先对比更省替代款',
     'en': 'Compare cheaper picks below',
     'ko': '아래 더 싼 대안 비교',
 },
 'report_info_form': {
     'zh': '标准剂型 · 请按标签核对成分',
     'en': 'Standard form · confirm ingredients on the label',
     'ko': '표준 제형 · 라벨 기준 성분 확인',
 },
 'report_info_form_premium': {
     'zh': '高吸收剂型 · 请按标签核对成分',
     'en': 'High-absorption form · confirm ingredients on the label',
     'ko': '고흡수 제형 · 라벨 기준 성분 확인',
 },
 'report_info_form_good': {
     'zh': '扎实剂型 · 请按标签核对成分',
     'en': 'Solid form · confirm ingredients on the label',
     'ko': '탄탄한 제형 · 라벨 기준 성분 확인',
 },
 'report_info_conclude': {
     'zh': '若符合营养目标，是实惠之选',
     'en': 'A practical pick if it matches your nutrition goals',
     'ko': '영양 목표에 맞으면 실속 있는 선택',
 },
 'report_info_conclude_caution': {
     'zh': '先核对接法规，再决定是否下单',
     'en': 'Check import rules before you decide to buy',
     'ko': '통관·반입 규정 확인 후 구매하세요',
 },
 'report_info_conclude_compare': {
     'zh': '先看下方更省的同成分替代再决定',
     'en': 'Compare cheaper same-ingredient picks below first',
     'ko': '아래 더 싼 동일 성분 대안을 먼저 비교하세요',
 },
 # customs_status() already returns a full label (e.g. "Clearance-friendly ✓").
 'report_badge_customs': {'zh': '{label}',
                          'en': '{label}',
                          'ko': '{label}'},
 'report_smart_title': {'zh': 'Smart Save · 更省的同成分替代',
                        'en': 'Smart Save · cheaper same-ingredient picks',
                        'ko': 'Smart Save · 더 싼 동일 성분 대체'},
 'report_smart_blurb': {'zh': '按每份单价对比，一眼看清能省多少。',
                        'en': 'Per-serve unit price — see the saving at a glance.',
                        'ko': '1회분 단가로 절약액을 바로 보여 줍니다.'},
 'report_smart_save_pill': {'zh': '可参考替代',
                            'en': 'Alternative to compare',
                            'ko': '비교할 대안'},
 'report_smart_per_serve': {'zh': '', 'en': '', 'ko': ''},
 'report_smart_pack': {'zh': '整瓶参考', 'en': 'Full pack', 'ko': '한 병 기준'},
 'report_smart_was': {'zh': '原价', 'en': 'Was', 'ko': '기존가'},
 'report_smart_now': {'zh': '现价', 'en': 'Now', 'ko': '할인가'},
 'report_smart_cta': {'zh': '查看最低价 →', 'en': 'View Lowest Price →', 'ko': '최저가 딜 보기 →'},
 'report_smart_empty': {'zh': '暂未找到更低单价的同成分替代，可先看下方在售优惠。',
                        'en': 'No cheaper same-ingredient unit price yet — see live deals below.',
                        'ko': '더 저렴한 동일 성분 단가를 아직 찾지 못했습니다 — 아래 판매 딜을 확인하세요.'},
 'report_dose_title': {'zh': '每日服用 & 注意', 'en': 'Daily serving & cautions', 'ko': '하루 복용법 & 주의'},
 'report_caution_title': {'zh': '需要注意', 'en': 'Watch out', 'ko': '주의할 점'},
 'report_how_to_take': {'zh': '怎么吃', 'en': 'How to take', 'ko': '복용 방법'},
 'report_synergy_title': {'zh': '一起吃更有协同的营养素',
                          'en': 'Synergy pairing',
                          'ko': '함께 먹으면 시너지가 나는 영양제'},
 'report_synergy_cta': {'zh': '查看协同优惠 →', 'en': 'View synergy deal →', 'ko': '시너지 딜 보기 →'},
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
 'report_share_blurb': {
     'zh': '复制或分享服用要点到 KakaoTalk / 微信 / WhatsApp。',
     'en': 'Copy or share dose notes via KakaoTalk / WeChat / WhatsApp.',
     'ko': '복용 요약을 카카오톡·위챗·왓앱으로 공유하세요.',
 },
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
     'zh': '一个 Pass，两条清晰服务：回国礼物购物工具 + 体检报告 AI 营养参考（非诊断）。',
     'en': 'One Pass, two clear services: return-gift shopping tools + checkup AI nutrition cues (non-diagnostic).',
     'ko': '하나의 패스로 두 축을 명확히: 귀국 선물 쇼핑 도구 + 검진 AI 영양 참고(비진단).',
 },
 'pass_axis_shopping': {
     'zh': '回国礼物购物',
     'en': 'Return-gift shopping',
     'ko': '귀국 선물 쇼핑',
 },
 'pass_axis_checkup': {
     'zh': '体检 AI 营养参考',
     'en': 'Checkup AI nutrition',
     'ko': '검진 AI 영양 참고',
 },
 'pass_benefit_1': {'zh': '按目的地（KR/CN/AU）通关篮与进度提醒',
                    'en': 'KR/CN/AU destination basket + progress reminders',
                    'ko': '목적지(KR/CN/AU) 통관 바구니·진행 알림'},
 'pass_benefit_2': {'zh': 'Smart Save 深度对比与收藏',
                    'en': 'Deeper Smart Save compares & saved picks',
                    'ko': 'Smart Save 심화 비교·저장'},
 'pass_benefit_3': {'zh': '家人服用卡一键转发模板',
                    'en': 'One-tap family dosage share templates',
                    'ko': '복약 안내 카드 원탭 공유 템플릿'},
 'pass_benefit_4': {
     'zh': '上传已打码体检/血液报告 → 营养成分匹配（非诊断 · Zero-Retention）',
     'en': 'Upload a redacted checkup report → nutrient matches (non-diagnostic · Zero-Retention)',
     'ko': '가린 검진·혈액 결과지 업로드 → 영양 성분 매칭 (비진단 · Zero-Retention)',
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
 'pass_soft_thanks': {
     'zh': '已继续免费基础功能：症状匹配、最低价与通关篮仍可用。随时可开通 Pass。',
     'en': 'Staying on free basics: symptoms, best price, and the customs basket still work. Unlock the Pass anytime.',
     'ko': '무료 기본 기능을 계속 사용합니다. 증상·최저가·통관 바구니는 그대로이며, 원할 때 패스를 열 수 있습니다.',
 },
 'pass_thanks': {
     'zh': '已记录意向（演示）。回国礼物工具与 Scan Checkup 上传已解锁。',
     'en': 'Interest logged (demo). Return-gift tools and Scan Checkup upload are unlocked.',
     'ko': '관심 기록됨(데모). 귀국 선물 도구와 Scan Checkup 업로드가 잠금 해제됐습니다.',
 },
 # --- Scan Checkup (non-diagnostic / zero-retention) ---
 'mode_checkup': {'zh': '体检报告分析', 'en': 'Scan Checkup', 'ko': '검진표 분석'},
 'checkup_title': {'zh': '体检/血液报告参考分析',
                   'en': 'Checkup / blood panel reference scan',
                   'ko': '건강검진·혈액 결과지 참고 분석'},
 'checkup_blurb': {
     'zh': '上传已打码报告，获取营养参考成分（非诊断）。',
     'en': 'Upload a redacted report for nutrition cues — not a diagnosis.',
     'ko': '가린 결과지를 올리면 영양 참고 단서를 보여 드립니다 (비진단).',
 },
 'checkup_consent': {
     'zh': '仅作营养参考（非医疗建议），且已遮挡姓名/证件/出生日期',
     'en': 'Nutrition reference only (not medical advice) & personal ID/name/DOB redacted',
     'ko': 'Nutrition reference only (not medical advice) & personal ID/name/DOB redacted',
 },
 'checkup_consent_need': {
     'zh': '请勾选下方两项后再扫描/上传。',
     'en': 'Tick both boxes below before scan / upload.',
     'ko': '스캔·업로드 전에 아래 두 항목을 모두 체크해 주세요.',
 },
 'checkup_zero_badge': {
     'zh': 'Zero-Retention',
     'en': 'Zero-Retention',
     'ko': 'Zero-Retention',
 },
 'checkup_zero_note': {
     'zh': '分析后立即删除',
     'en': 'deleted after analysis',
     'ko': '분석 후 즉시 삭제',
 },
 'checkup_zero_line': {
     'zh': 'Zero-Retention · 分析后立即删除',
     'en': 'Zero-Retention · deleted after analysis',
     'ko': 'Zero-Retention · 분석 후 즉시 삭제',
 },
 'checkup_consent_kicker': {
     'zh': '上传前同意',
     'en': 'Before you upload',
     'ko': '업로드 전 동의',
 },
 'share_card_download': {
     'zh': '下载服用卡图片',
     'en': 'Download dosage card PNG',
     'ko': '복약 카드 이미지 다운로드',
 },
 'share_card_image_hint': {
     'zh': '可发送到微信的清晰卡片图',
     'en': 'Clean card image ready for WeChat',
     'ko': '위챗 전송용 깔끔한 카드 이미지',
 },
 'checkup_rx': {
     'zh': '正在用药或不确定？请先咨询医生/药师',
     'en': 'On medication or unsure? Check with a GP / pharmacist first',
     'ko': 'On medication or unsure? Check with a GP / pharmacist first',
 },
 'checkup_upload': {'zh': '上传已打码 PDF（可选）',
                    'en': 'Upload redacted PDF (optional)',
                    'ko': '가린 PDF 업로드 (선택)'},
 'checkup_camera': {
     'zh': '用摄像头拍摄已打码报告',
     'en': 'Take a photo of your redacted report',
     'ko': '가린 결과지를 카메라로 촬영',
 },
 'checkup_capture_hint': {
     'zh': '允许摄像头后拍照；也可右侧上传。请先打码姓名/证件。分析后丢弃。',
     'en': 'Allow camera, then snap — or upload on the right. Redact IDs first. Discarded after analysis.',
     'ko': '카메라 허용 후 촬영하거나 오른쪽에서 업로드. ID는 먼저 가리세요. 분석 후 폐기.',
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
     'zh': '内置浏览器可能拦摄像头：⋯ → 浏览器打开，或右侧上传。',
     'en': 'In-app browser blocking camera? ⋯ → Open in browser, or upload on the right.',
     'ko': '인앱에서 카메라가 막히면 ⋯ → 브라우저에서 열기, 또는 오른쪽 업로드.',
 },
 'checkup_analyze': {'zh': '分析报告（不保存文件）',
                     'en': 'Analyse report (file not saved)',
                     'ko': '결과지 분석 (파일 저장 없음)'},
 'checkup_auto_analyze_hint': {
     'zh': '照片/文件就绪后会自动分析。需要时也可再点一次下方按钮。',
     'en': 'Analysis starts automatically after your photo/file is ready. Use the button only if you need a re-run.',
     'ko': '사진/파일이 준비되면 자동으로 분석합니다. 필요할 때만 아래 버튼으로 다시 실행하세요.',
 },
 'checkup_analyzing': {
     'zh': '正在分析报告…',
     'en': 'Analysing report...',
     'ko': '결과지 분석 중…',
 },
 'checkup_analyze_need_file': {
     'zh': '请先拍照或上传已打码体检单（或 PDF）后再分析。',
     'en': 'Take/upload a redacted check-up photo (or PDF) before analysing.',
     'ko': '분석 전에 가린 검진지 사진(또는 PDF)을 먼저 올려 주세요.',
 },
 'checkup_scan_title': {
     'zh': '扫描体检报告',
     'en': 'Scan check-up report',
     'ko': '검진 결과지 스캔',
 },
 'checkup_compress_hint': {
     'zh': '上传已打码体检单：自动压缩（最长边 ≤1280px · JPEG 0.82）后分析，Zero-Retention 不保存原图。',
     'en': 'Upload a redacted check-up report — we compress (long edge ≤1280px · JPEG 0.82), analyse, then Zero-Retention discard (never kept).',
     'ko': '가린 검진 결과지를 업로드하세요. 최장변 ≤1280px · JPEG 0.82로 압축·분석 후 Zero-Retention으로 원본을 저장하지 않습니다.',
 },
 'checkup_partial_note': {
     'zh': '报告读取不完整 — 已给出可读范围内的参考分析。可换清晰照片重拍，或直接勾选营养成分。',
     'en': 'Report read was partial — here is a reference from what we could use. Retake a clearer photo, or pick nutrients yourself.',
     'ko': '결과지 판독이 불완전합니다 — 읽힌 범위의 참고 분석입니다. 선명한 사진으로 다시 찍거나 성분을 직접 선택하세요.',
 },
 'checkup_block_summary': {
     'zh': '① 核心摘要',
     'en': '① Key summary',
     'ko': '① 핵심 요약',
 },
 'checkup_block_markers': {
     'zh': '② 指标与注意',
     'en': '② Markers & cautions',
     'ko': '② 지표 & 주의 포인트',
 },
 'checkup_block_routine': {
     'zh': '③ 服用节奏',
     'en': '③ Intake routine',
     'ko': '③ 복용 루틴 가이드',
 },
 'checkup_block_buy': {
     'zh': '④ 购买比较与组合',
     'en': '④ Buy compare & stack',
     'ko': '④ 구매 비교 & 스택 액션',
 },
 'checkup_pdf_optional': {
     'zh': '可选：上传已打码 PDF（图片请用上方拍照/相册）。',
     'en': 'Optional: upload a redacted PDF (use Camera/Gallery above for photos).',
     'ko': '선택: 가린 PDF 업로드 (사진은 위 카메라/갤러리 사용).',
 },
 'checkup_samples': {
     'zh': '没有报告？一键预览样例。',
     'en': 'No report handy? Preview a sample in 1 tap.',
     'ko': '결과지가 없어도 한 번에 샘플을 미리보세요.',
 },
 'checkup_redflag_liver': {
     'zh': '肝相关指标需关注 — 新增补充前先咨询 GP。',
     'en': 'Liver markers flagged — ask a GP before new supplements.',
     'ko': '간 관련 수치 관심 — 새 영양제 전 GP 상담.',
 },
 'checkup_redflag_kidney': {
     'zh': '肾相关指标需关注 — 新增补充前先咨询医生。',
     'en': 'Kidney markers flagged — ask a GP before new supplements.',
     'ko': '신장 관련 수치 관심 — 새 영양제 전 GP 상담.',
 },
 'checkup_redflag_rx': {
     'zh': '处方药可能与营养补充相互作用 — 先咨询医生/药师。',
     'en': 'Prescription meds may interact — check with a GP or pharmacist.',
     'ko': '처방약과 영양제 상호작용 가능 — 의사·약사와 먼저 확인.',
 },
 'checkup_findings': {
     'zh': '一般营养参考（非诊断）',
     'en': 'General nutrition reference (non-diagnostic)',
     'ko': '일반 영양 참고 (비진단)',
 },
 'checkup_section_summary': {
     'zh': '核心关注与参考',
     'en': 'KEY FOCUS & REFERENCE',
     'ko': '핵심 체크 요약',
 },
 'checkup_section_lifestyle': {
     'zh': '详细执行指南',
     'en': 'DETAILED ACTION GUIDE',
     'ko': '상세 활용 가이드',
 },
 'checkup_section_match': {
     'zh': '定制组合与最低价方案',
     'en': 'CUSTOM STACK & BEST PRICE',
     'ko': '나만의 맞춤 조합 & 최저가',
 },
 'checkup_section_match_title': {
     'zh': '你的可购买组合（1–3 款）',
     'en': 'Your buyable stack (1–3 SKUs)',
     'ko': '바로 구매 가능한 조합 (1–3개)',
 },
 'checkup_section_match_help': {
     'zh': '下方卡片已匹配目录优惠：可走线上联盟店，或用 Nearby 查附近门店现货。',
     'en': 'Cards below are matched from the AU catalog — shop approved online partners or check Nearby stores.',
     'ko': '아래 카드는 호주 카탈로그 매칭 결과입니다. 승인된 온라인 파트너 또는 Nearby 매장에서 확인하세요.',
 },
 'checkup_stack_fallback_note': {
     'zh': '精选澳洲推荐产品',
     'en': 'Recommended Australian picks',
     'ko': '호주 추천 제품',
 },
 'checkup_stack_picks_header': {
     'zh': '精选澳洲推荐产品',
     'en': 'Recommended Australian picks',
     'ko': '호주 추천 제품',
 },
 'checkup_stack_total': {
     'zh': 'Live price check required — 请点各卡片 Check live price。',
     'en': 'Live price check required — tap Check live price on each card.',
     'ko': 'Live price check required — 각 카드에서 Check live price를 누르세요.',
 },
 'checkup_stack_total_live': {
     'zh': 'Live price check required — 门店/联盟页确认现价（不显示估算合计）。',
     'en': 'Live price check required — confirm on retailer pages (no estimated stack total).',
     'ko': 'Live price check required — 매장·제휴 페이지에서 확인 (임의 합계 없음).',
 },
 'checkup_stack_empty_retry': {
     'zh': '暂时无法加载产品卡。请稍后重试或改选营养成分。',
     'en': 'Could not load product cards right now. Retry or adjust nutrients.',
     'ko': '제품 카드를 불러오지 못했습니다. 다시 시도하거나 성분을 조정하세요.',
 },
 'checkup_guide_timing_title': {
     'zh': '服用时机与习惯',
     'en': 'Timing & Daily Habits',
     'ko': '복용 타이밍 & 생활 루틴',
 },
 'checkup_guide_timing_body': {
     'zh': '结合规律三餐、睡眠与日常活动调整，多款补充剂搭配时注意标签说明与服用间隔。',
     'en': 'Pair nutrient choices with steady meals, sleep, and daily activity. Follow label serving gaps when stacking supplements.',
     'ko': '식사·수면·활동 패턴과 함께 점검하고, 여러 제품을 함께 섭취할 때는 라벨 기준 복용 간격을 지키세요.',
 },
 'checkup_guide_select_title': {
     'zh': '科学选品建议',
     'en': 'Smart Product Selection',
     'ko': '중복 없는 제품 선택',
 },
 'checkup_guide_select_body': {
     'zh': '围绕目标营养素与协同成分对比，重点看单份有效含量、剂型，以及澳洲/韩国/中国购买与携带规则。',
     'en': 'Match target nutrients and co-factors. Compare active strength per serve, ingredient form, and AU/KR/CN purchase or customs rules.',
     'ko': '핵심 영양소와 연관 성분을 기준으로 1회 섭취량당 함량, 형태, 호주·한국·중국 구매/반입 조건을 비교하세요.',
 },
 'checkup_guide_gp_title': {
     'zh': '医生/药师确认',
     'en': 'GP / Pharmacist Checkpoints',
     'ko': '의료진·약사 확인',
 },
 'checkup_guide_gp_body': {
     'zh': '开始补充前，或存在指标提示/用药情况时，请向医生或药师确认相互作用。',
     'en': 'Ask your GP or pharmacist about possible interactions with current prescriptions or flagged markers before starting.',
     'ko': '처방약 복용 중이거나 주의 지표가 있다면 섭취 전 의사나 약사에게 상호작용 여부를 꼭 확인하세요.',
 },
 'checkup_value_dedupe': {
     'zh': '剔除重复成分：避免复合配方与单一补充剂之间成分重叠、花冤枉钱',
     'en': 'Cut duplicates: remove overlapping actives across multi-vitamins and single formulas',
     'ko': '중복 성분 제거: 복합제와 단일제 간 겹치는 성분을 걸러 불필요한 중복 구매 방지',
 },
 'checkup_value_stack': {
     'zh': '核心与可选分层：先锁定核心营养，再按预算决定是否添加可选项目',
     'en': 'Core vs. add-on: lock essential nutrients first, then add optional picks within budget',
     'ko': '필수·선택 구분: 꼭 필요한 핵심 영양소를 먼저 잡고, 예산에 맞춰 선택 항목 조절',
 },
 'checkup_value_unit': {
     'zh': '看清真实单价：对比每日/每份实际成本，而不只看瓶身标价',
     'en': 'True unit price: compare cost per daily serve—not just the sticker price on the bottle',
     'ko': '실질 단가 비교: 겉으로 보이는 병 가격만이 아니라 1일/1회 복용 기준 단가로 비교',
 },
 'checkup_status_low': {'zh': '参考偏低', 'en': 'Below range', 'ko': '참고치 이하'},
 'checkup_status_high': {'zh': '参考偏高', 'en': 'Above range', 'ko': '참고치 이상'},
 'checkup_status_borderline': {'zh': '临界参考', 'en': 'Borderline', 'ko': '경계'},
 'checkup_status_noted': {
     'zh': '参考提示',
     'en': 'Reference cue',
     'ko': '참고 단서',
 },
 'checkup_compare_blurb': {
     'zh': '比较要点：核对 AUST L、有效含量（mg/IU/EPA·DHA）、瓶装粒数，并在 Chemist Warehouse / 联盟店确认现价与库存。',
     'en': 'Compare on AU labels: AUST L, actives (mg / IU / EPA·DHA), capsule count, then confirm live price & stock at Chemist Warehouse or partner shops.',
     'ko': '비교 포인트: AUST L, 함량(mg·IU·EPA/DHA), 캡슐 수 확인 후 Chemist Warehouse·제휴몰에서 실시간 가격·재고를 확인하세요.',
 },
 'checkup_pick_nutrients': {
     'zh': '勾选要匹配的营养成分',
     'en': 'Pick nutrients for your custom stack',
     'ko': '맞춤 조합에 넣을 성분 선택',
 },
 'checkup_show_deals': {
     'zh': '查看优惠与购买报告',
     'en': 'Show deals & purchase report',
     'ko': '최저가 딜 & 구매 리포트 보기',
 },
 'checkup_need_nutrient': {'zh': '请至少选择一种营养成分。',
                          'en': 'Select at least one nutrient.',
                          'ko': '영양 성분을 하나 이상 선택해 주세요.'},
 'checkup_status_ok': {'zh': '已完成内存分析并丢弃上传内容。',
                      'en': 'In-memory analysis done; upload discarded.',
                      'ko': '메모리 분석 완료 · 업로드 파일 폐기됨.'},
 'checkup_status_fail': {
     'zh': '无法解析该文件。请确认已打码后重试（未保存任何文件）。',
     'en': 'Could not read that file. Confirm it is redacted and try again (nothing was saved).',
     'ko': '파일을 읽지 못했습니다. 개인정보 가림을 확인한 뒤 다시 시도해 주세요 (저장되지 않음).',
 },
 'checkup_status_empty': {
     'zh': '未收到图片。请先拍照或从相册选择后分析（未保存）。',
     'en': 'No image received. Take a photo or pick from gallery, then analyse (nothing saved).',
     'ko': '이미지가 없습니다. 촬영 또는 갤러리 선택 후 분석해 주세요 (저장되지 않음).',
 },
 'checkup_status_compress': {
     'zh': '图片预处理失败。请换一张更清晰的体检单照片后重试（未保存）。',
     'en': 'Could not prepare that image. Retake a clearer check-up photo and try again (nothing saved).',
     'ko': '이미지 전처리에 실패했습니다. 더 선명한 검진지 사진으로 다시 시도해 주세요 (저장되지 않음).',
 },
 'checkup_status_vision_http': {
     'zh': '分析服务暂时不可用。请稍后重试；文件未保存。',
     'en': 'Analysis service is temporarily unavailable. Try again shortly — nothing was saved.',
     'ko': '분석 서비스를 잠시 사용할 수 없습니다. 잠시 후 다시 시도해 주세요 (저장되지 않음).',
 },
 'checkup_status_vision_parse': {
     'zh': '未能识别报告上的参考数值。请拍全页、避免反光/模糊后重试（未保存）。',
     'en': 'Could not read reference values on the report. Reframe the full page, avoid glare/blur, then retry (nothing saved).',
     'ko': '결과지의 참고 수치를 읽지 못했습니다. 전체 페이지가 나오게 다시 찍고 빛 반사·흐림을 피한 뒤 재시도하세요 (저장되지 않음).',
 },
 'checkup_status_vision_error': {
     'zh': '分析过程出错。请重试；文件未保存。',
     'en': 'Something went wrong during analysis. Please retry — nothing was saved.',
     'ko': '분석 중 오류가 발생했습니다. 다시 시도해 주세요 (저장되지 않음).',
 },
 'checkup_status_unreadable': {
     'zh': '报告文字不够清晰。请靠近拍摄整页、对焦后再试（未保存）。',
     'en': 'The report text is too hard to read. Move closer, capture the full page in focus, then retry (nothing saved).',
     'ko': '결과지 글자가 너무 흐립니다. 가까이서 전체 페이지를 선명하게 다시 촬영한 뒤 재시도하세요 (저장되지 않음).',
 },
 'checkup_status_large': {'zh': '文件过大（上限约 8MB），未保存。',
                         'en': 'File too large (≈8MB max). Nothing saved.',
                         'ko': '파일이 너무 큽니다(최대 약 8MB). 저장되지 않았습니다.'},
 'checkup_clear': {'zh': '清除本次参考结果',
                   'en': 'Clear this reference result',
                   'ko': '이번 참고 결과 지우기'},
 'checkup_status_label': {
     'zh': '核心关注与参考',
     'en': 'Key Focus & Reference',
     'ko': '핵심 체크 요약',
 },
 'checkup_samples_free': {
     'zh': '样例报告预览',
     'en': 'Try Sample Reports',
     'ko': '샘플 리포트 미리보기',
 },
 'checkup_samples_kicker': {
     'zh': '快速体验',
     'en': 'Quick try',
     'ko': '바로 체험',
 },
 'checkup_vip_badge': {
     'zh': 'VIP SERVICE',
     'en': 'VIP SERVICE',
     'ko': 'VIP SERVICE',
 },
 'checkup_unlock_title': {
     'zh': '解锁我的报告分析',
     'en': 'Unlock my report analysis',
     'ko': '내 결과지 분석 잠금 해제',
 },
 'checkup_unlock_price': {
     'zh': 'A$7.99',
     'en': 'A$7.99',
     'ko': 'A$7.99',
 },
 'checkup_unlock_price_note': {
     'zh': '一次解锁',
     'en': 'one-time unlock',
     'ko': '1회 잠금 해제',
 },
 'checkup_unlock_blurb': {
     'zh': '解锁后可上传已打码体检报告，获取 AI 营养参考匹配（分析后丢弃文件）。',
     'en': 'Unlock to upload a redacted checkup report for AI nutrition cues (file discarded after analysis).',
     'ko': 'Unlock 후 가린 검진지를 업로드하면 AI 영양 참고 매칭을 제공합니다 (분석 후 파일 폐기).',
 },
 'checkup_vip_step1_title': {'zh': '1. Upload', 'en': '1. Upload', 'ko': '1. Upload'},
 'checkup_vip_step1_sub': {
     'zh': '上传已打码报告',
     'en': 'Upload a redacted report',
     'ko': '가린 리포트 등록',
 },
 'checkup_vip_step2_title': {'zh': '2. AI Cue', 'en': '2. AI Cue', 'ko': '2. AI Cue'},
 'checkup_vip_step2_sub': {
     'zh': '匹配营养要点',
     'en': 'Match nutrition cues',
     'ko': '영양 포인트 매칭',
 },
 'checkup_vip_step3_title': {'zh': '3. Zero-Save', 'en': '3. Zero-Save', 'ko': '3. Zero-Save'},
 'checkup_vip_step3_sub': {
     'zh': '分析后立即删除',
     'en': 'Deleted right after analysis',
     'ko': '분석 후 즉시 삭제',
 },
 'checkup_vip_free_line': {
     'zh': '免费：症状与最低价查询',
     'en': 'Free: symptoms & best-price lookup',
     'ko': '무료: 증상·최저가 조회',
 },
 'checkup_vip_paid_line': {
     'zh': 'VIP：我的检验报告定制营养策展',
     'en': 'VIP: personal lab-report nutrition curation',
     'ko': 'VIP: 내 검사지 맞춤 영양 큐레이션',
 },
 'checkup_unlock_cta': {
     'zh': 'Unlock · A$7.99',
     'en': 'Unlock · A$7.99',
     'ko': 'Unlock · A$7.99',
 },
 'checkup_unlock_hint': {
     'zh': '勾选同意项后 Unlock，即可上传自己的已打码报告。',
     'en': 'Tick the consent boxes, then Unlock to upload your own redacted report.',
     'ko': '동의 항목을 체크한 뒤 Unlock하면 가린 본인 결과지를 업로드할 수 있습니다.',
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
     'zh': '未配置 Vision Key。文件未保存 — 请配置密钥后再试。',
     'en': 'No Vision key configured. Nothing was saved — add a key and retry.',
     'ko': 'Vision 키가 없습니다. 저장되지 않았습니다 — 키를 설정한 뒤 다시 시도하세요.',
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
     'zh': '仅供一般营养与价格参考 — 非医疗建议或诊断。请核对产品标签，并咨询医生或药师。',
     'en': 'General nutrition & price info only — not medical advice or diagnosis. Check product labels and consult a GP or pharmacist.',
     'ko': '일반 영양·가격 정보만 제공하며 의료 조언·진단이 아닙니다. 제품 라벨을 확인하고 GP 또는 약사와 상담하세요.',
 },
}

SYMPTOM_I18N: dict[str, dict[str, dict[str, str]]] = {'tiredness': {'tag': {'zh': '精力', 'en': 'Energy', 'ko': '에너지'},
               'title': {'zh': '精力不足', 'en': 'Low energy', 'ko': '에너지 저하'}},
 'energy': {'tag': {'zh': '精力', 'en': 'Energy', 'ko': '에너지'},
            'title': {'zh': '精力不足', 'en': 'Low energy', 'ko': '에너지 저하'}},
 'immunity': {'tag': {'zh': '免疫', 'en': 'Immunity', 'ko': '면역'},
              'title': {'zh': '免疫支持',
                        'en': 'Immune support',
                        'ko': '면역 지원'}},
 'bone_joint': {'tag': {'zh': '骨骼关节', 'en': 'Mobility', 'ko': '관절·뼈'},
                'title': {'zh': '关节与肌肉',
                          'en': 'Joint & muscle comfort',
                          'ko': '관절·근육 불편'}},
 'sleep_stress': {'tag': {'zh': '休息', 'en': 'Rest', 'ko': '휴식'},
                  'title': {'zh': '睡眠与压力', 'en': 'Sleep & stress', 'ko': '수면·스트레스'}},
 'focus': {'tag': {'zh': '专注', 'en': 'Focus', 'ko': '집중'},
           'title': {'zh': '专注与清晰度', 'en': 'Focus & clarity', 'ko': '집중·맑은 정신'}}}

NUTRIENT_I18N: dict[str, dict[str, dict[str, str]]] = {
 'Vitamin B12': {
     'impact': {'zh': '支持精力与清晰度。', 'en': 'Supports energy and mental clarity.', 'ko': '에너지와 맑은 정신에 도움.'},
     'action': {'zh': '优先考虑 B12', 'en': 'Prioritise B12', 'ko': 'B12 우선 검토'},
 },
 'Iron': {
     'impact': {'zh': '支持携氧与日常体力。', 'en': 'Supports oxygen delivery and stamina.', 'ko': '산소 운반·스태미나에 도움.'},
     'action': {'zh': '合适时补充铁', 'en': 'Consider iron when appropriate', 'ko': '필요 시 철분 검토'},
 },
 'CoQ10': {
     'impact': {'zh': '支持细胞能量代谢。', 'en': 'Supports cellular energy metabolism.', 'ko': '세포 에너지 대사에 도움.'},
     'action': {'zh': '可考虑辅酶 Q10', 'en': 'Consider CoQ10', 'ko': 'CoQ10 검토'},
 },
 'Vitamin C': {
     'impact': {'zh': '支持免疫与恢复。', 'en': 'Supports immune recovery.', 'ko': '면역·회복에 도움.'},
     'action': {'zh': '可补充维生素 C', 'en': 'Consider Vitamin C', 'ko': '비타민 C 검토'},
 },
 'Vitamin D': {
     'impact': {'zh': '支持骨骼、肌肉与季节免疫。', 'en': 'Supports bones, muscle, and seasonal immunity.', 'ko': '뼈·근육·계절 면역에 도움.'},
     'action': {'zh': '可补充维生素 D', 'en': 'Consider Vitamin D', 'ko': '비타민 D 검토'},
 },
 'Zinc': {
     'impact': {'zh': '支持免疫与组织修复。', 'en': 'Supports immunity and tissue repair.', 'ko': '면역·조직 회복에 도움.'},
     'action': {'zh': '可适量补充锌', 'en': 'Consider Zinc', 'ko': '아연 검토'},
 },
 'Calcium': {
     'impact': {'zh': '支持骨骼强度。', 'en': 'Supports bone strength.', 'ko': '뼈 강도에 도움.'},
     'action': {'zh': '可补充钙', 'en': 'Consider Calcium', 'ko': '칼슘 검토'},
 },
 'Magnesium': {
     'impact': {'zh': '支持放松、恢复与睡眠。', 'en': 'Supports relaxation, recovery, and sleep.', 'ko': '이완·회복·수면에 도움.'},
     'action': {'zh': '可补充镁', 'en': 'Consider Magnesium', 'ko': '마그네슘 검토'},
 },
 'Glucosamine': {
     'impact': {'zh': '支持关节软骨舒适。', 'en': 'Supports joint cartilage comfort.', 'ko': '관절·연골 편안함에 도움.'},
     'action': {'zh': '可考虑氨基葡萄糖', 'en': 'Consider Glucosamine', 'ko': '글루코사민 검토'},
 },
 'B-Complex / Multivitamin': {
     'impact': {'zh': '支持能量与抗压平衡。', 'en': 'Supports energy and stress balance.', 'ko': '에너지·스트레스 균형에 도움.'},
     'action': {'zh': '可考虑复合 B', 'en': 'Consider B-complex', 'ko': 'B콤플렉스 검토'},
 },
 'Omega-3 / Fish Oil': {
     'impact': {'zh': '支持脑与神经健康。', 'en': 'Supports brain and nerve health.', 'ko': '뇌·신경 건강에 도움.'},
     'action': {'zh': '可补充 Omega-3', 'en': 'Consider Omega-3', 'ko': '오메가3 검토'},
 },
 'Vitamin A': {
     'impact': {'zh': '支持用眼与视觉护理。', 'en': 'Supports eye comfort and vision care.', 'ko': '눈 편안함·시력 케어에 도움.'},
     'action': {'zh': '可考虑维生素 A', 'en': 'Consider Vitamin A', 'ko': '비타민 A 검토'},
 },
 'Probiotics': {
     'impact': {'zh': '支持肠道舒适与平衡。', 'en': 'Supports gut comfort and balance.', 'ko': '장 편안함·균형에 도움.'},
     'action': {'zh': '可补充益生菌', 'en': 'Consider probiotics', 'ko': '프로바이오틱스 검토'},
 },
 'Collagen': {
     'impact': {'zh': '支持发肤甲结构。', 'en': 'Supports hair, skin, and nail structure.', 'ko': '모발·피부·손톱 구조에 도움.'},
     'action': {'zh': '可考虑胶原蛋白', 'en': 'Consider collagen', 'ko': '콜라겐 검토'},
 },
 'Milk Thistle': {
     'impact': {'zh': '常用于肝脏保养。', 'en': 'Often used in liver-care routines.', 'ko': '간 케어에 자주 사용.'},
     'action': {'zh': '可考虑奶蓟草', 'en': 'Consider milk thistle', 'ko': '밀크씨슬 검토'},
 },
 'Lutein': {
     'impact': {'zh': '支持屏幕用眼舒适。', 'en': 'Supports screen-related eye comfort.', 'ko': '화면 사용 시 눈 편안함에 도움.'},
     'action': {'zh': '可考虑叶黄素', 'en': 'Consider lutein', 'ko': '루테인 검토'},
 },
 'Green Lipped Mussel': {
     'impact': {'zh': '支持关节舒适。', 'en': 'Supports joint comfort.', 'ko': '관절 편안함에 도움.'},
     'action': {'zh': '可考虑绿唇贻贝', 'en': 'Consider green lipped mussel', 'ko': '초록입홍합 검토'},
 },
}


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
    "Matched selected nutrient + current AU deal": {
        "zh": "匹配所选营养素与当前澳洲优惠",
        "ko": "선택 영양소 + 현재 호주 딜 매칭",
        "en": "Matched selected nutrient + current AU deal",
    },
    "Best price for": {
        # Legacy prefix — stripped from cards; keep keys for old session strings.
        "zh": "",
        "ko": "",
        "en": "",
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
