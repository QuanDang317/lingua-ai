from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.curriculum import (
    Course,
    Exercise,
    ExerciseQuestion,
    LearningPath,
    Lesson,
    LessonContent,
    ProficiencyLevel,
)
from app.models.vocabulary import Vocabulary
from app.seeds.seed_english import _ensure_course, _ensure_lesson_bundle


async def seed_chinese_curriculum(db: AsyncSession) -> list[Vocabulary]:
    """Seed Chinese Mandarin roadmap: Pinyin & Tone Sandhi Foundation -> HSK 3.0 (9 Bands) explicitly mapped to HSK 2.0 (6 Levels) & HSKK."""
    zh_path = (
        await db.execute(
            select(LearningPath).where(LearningPath.slug == "zh-hsk3-and-hsk2-mastery-path")
        )
    ).scalar_one_or_none()
    if zh_path is None:
        zh_path = LearningPath(
            language_code="zh",
            slug="zh-hsk3-and-hsk2-mastery-path",
            title="Chinese Mandarin Mastery: Pinyin Foundation → HSK 3.0 (Cấp 1–9) & Quy chiếu HSK 2.0",
            description=(
                "Lộ trình Tiếng Trung chuẩn hóa từ Ngữ âm Pinyin, Thanh điệu & Biến điệu (Tone Sandhi), "
                "Thứ tự nét chữ Hán (Stroke Order) đến hệ thống HSK 3.0 mới (3 giai đoạn - 9 cấp) đối chiếu chi tiết với HSK 2.0 (6 cấp) và HSKK."
            ),
            path_type="zh_foundation_hsk3",
            is_sequential=True,
            metadata_json={
                "hsk3_vs_hsk2_key_differences": {
                    "structure": "HSK 3.0 chia làm 3 giai đoạn (Sơ cấp 1-3, Trung cấp 4-6, Cao cấp 7-9) và kiểm tra đủ 5 kỹ năng: Nghe, Nói, Đọc, Viết chữ Hán, Dịch thuật.",
                    "band_1_comparison": "HSK 3.0 Cấp 1 yêu cầu 500 từ vựng và 300 chữ Hán (gấp hơn 3 lần so với 150 từ của HSK 2.0 Cấp 1 cũ).",
                    "handwriting_requirement": "HSK 3.0 bắt buộc chuẩn hóa kỹ năng nhận diện và viết chữ Hán theo đúng thứ tự nét (Stroke Order) ngay từ Sơ cấp.",
                }
            },
        )
        db.add(zh_path)
        await db.flush()

    levels_meta = [
        (
            1,
            "PINYIN",
            "Stage 0: Pinyin, Initials/Finals & Tone Sandhi Foundation",
            "Nền tảng Thanh mẫu, Vận mẫu, 4 Thanh điệu + Thanh nhẹ & Quy tắc Biến điệu",
            "Làm chủ 21 thanh mẫu, 36 vận mẫu, phân biệt nhóm âm z/c/s vs zh/ch/sh/r, và các quy tắc biến điệu bắt buộc (3+3, 一 yī, 不 bù) trước khi vào chữ Hán.",
            "Pre-A1",
            "Nền tảng bắt buộc trước HSK 2.0 Cấp 1 & HSK 3.0 Cấp 1",
            {
                "focus": "Phonetics & Tone Contour Accuracy",
                "hsk3_requirement": "Phát âm chuẩn 4 thanh điệu + thanh nhẹ, tự động áp dụng biến điệu khi nói.",
                "hsk2_requirement": "Tương đương giai đoạn nhập môn ngữ âm.",
            },
        ),
        (
            2,
            "HSK3-L1",
            "Basic Chinese – HSK 3.0 Cấp 1 (Sơ cấp 1)",
            "500 Từ vựng • 300 Chữ Hán • Giao tiếp Nền tảng & Thứ tự nét",
            "Giao tiếp các chủ đề thiết yếu hàng ngày, nắm vững trật tự câu SVO, trạng ngữ chỉ thời gian/địa điểm, lượng từ cơ bản và viết chữ Hán đúng thứ tự nét.",
            "CEFR A1",
            "Tương đương HSK 2.0 Cấp 1 + toàn bộ HSK 2.0 Cấp 2 (300–500 từ)",
            {
                "hsk3_vocab_count": 500,
                "hsk3_hanzi_count": 300,
                "hsk2_vocab_count": 150,
                "critical_note_vi": "HSK 3.0 Cấp 1 yêu cầu 500 từ vựng (tương đương HSK 2.0 Cấp 2 cũ) và bắt buộc nắm vững 300 chữ Hán cơ bản.",
            },
        ),
        (
            3,
            "HSK3-L2",
            "Basic Chinese – HSK 3.0 Cấp 2 (Sơ cấp 2)",
            "1.272 Từ vựng • 600 Chữ Hán • Hội thoại Đời sống Mở rộng",
            "Sử dụng thành thạo bổ ngữ kết quả, bổ ngữ xu hướng, câu chữ 把/被 cơ bản và giao tiếp tự nhiên trong sinh hoạt, học tập.",
            "CEFR A2",
            "Tương đương HSK 2.0 Cấp 3 + một phần HSK 2.0 Cấp 4",
            {
                "hsk3_vocab_count": 1272,
                "hsk3_hanzi_count": 600,
                "hsk2_vocab_count": 300,
                "critical_note_vi": "HSK 3.0 Cấp 2 (1.272 từ) vượt xa HSK 2.0 Cấp 3 (600 từ).",
            },
        ),
        (
            4,
            "HSK3-L3",
            "Basic Chinese – HSK 3.0 Cấp 3 & HSKK Sơ cấp",
            "2.245 Từ vựng • 900 Chữ Hán • Hoàn tất Giai đoạn Sơ cấp",
            "Hoàn thiện nền tảng Sơ cấp HSK 3.0 kèm chuẩn đầu ra nói HSKK Sơ cấp.",
            "CEFR B1",
            "Tương đương HSK 2.0 Cấp 4 (1.200 từ) + mở rộng",
            {
                "hsk3_vocab_count": 2245,
                "hsk3_hanzi_count": 900,
                "hsk2_vocab_count": 600,
                "critical_note_vi": "Hoàn tất Giai đoạn Sơ cấp HSK 3.0 yêu cầu thi kèm chứng chỉ nói HSKK Sơ cấp.",
            },
        ),
        (
            5,
            "HSK3-L4-L6",
            "Intermediate Chinese – HSK 3.0 Cấp 4–6 & HSKK Trung cấp",
            "3.245 → 5.456 Từ vựng • Đọc báo chí, Thuyết trình & Dịch thuật",
            "Giai đoạn Trung cấp HSK 3.0: Làm chủ từ ghép học thuật, thành ngữ (成语), đọc hiểu văn bản dài và giao tiếp chuyên môn.",
            "CEFR B2 – C1",
            "Tương đương HSK 2.0 Cấp 5 – Cấp 6 (2.500–5.000 từ)",
            {
                "hsk3_vocab_count": 5456,
                "hsk2_vocab_count": 5000,
                "critical_note_vi": "Bổ sung kỹ năng Dịch thuật (Translation) và HSKK Trung cấp bắt buộc.",
            },
        ),
        (
            6,
            "HSK3-L7-L9",
            "Advanced Chinese – HSK 3.0 Cấp 7–9 & HSKK Cao cấp",
            "11.092 Từ vựng • Trình độ Học thuật & Chuyên gia Cao cấp",
            "Cấp độ cao nhất của HSK 3.0 dành cho nghiên cứu sinh, biên phiên dịch viên và quản lý cấp cao làm việc bằng tiếng Trung.",
            "CEFR C2",
            "Vượt chuẩn HSK 2.0 Cấp 6 (Cấp độ mới hoàn toàn của HSK 3.0)",
            {
                "hsk3_vocab_count": 11092,
                "hsk2_vocab_count": 5000,
                "critical_note_vi": "HSK 2.0 dừng ở Cấp 6 (5.000 từ); HSK 3.0 mở rộng Cấp 7–9 lên tới 11.092 từ.",
            },
        ),
    ]

    existing_levels = {
        lv.code: lv
        for lv in (
            await db.execute(
                select(ProficiencyLevel).where(ProficiencyLevel.learning_path_id == zh_path.id)
            )
        )
        .scalars()
        .all()
    }
    level_objs: dict[str, ProficiencyLevel] = dict(existing_levels)
    for order_idx, code, title, subtitle, desc, cefr_eq, hsk2_eq, comp_json in levels_meta:
        if code in level_objs:
            continue
        lvl = ProficiencyLevel(
            learning_path_id=zh_path.id,
            code=code,
            title=title,
            subtitle=subtitle,
            description=desc,
            order_index=order_idx,
            passing_score_percent=80,
            cefr_equivalent=cefr_eq,
            hsk2_equivalent=hsk2_eq,
            standard_comparison_json=comp_json,
        )
        db.add(lvl)
        level_objs[code] = lvl
    await db.flush()

    existing_u1_pinyin = (
        await db.execute(
            select(Course).where(Course.slug == "zh-pinyin-unit-1-tones-and-sandhi")
        )
    ).scalar_one_or_none()
    if existing_u1_pinyin is None:
        await _seed_chinese_pinyin_hsk1(db, level_objs)

    await _seed_chinese_hsk2_to_hsk9(db, level_objs)
    return await _seed_chinese_vocabulary(db)


async def _seed_chinese_pinyin_hsk1(
    db: AsyncSession, level_objs: dict[str, ProficiencyLevel]
) -> None:
    # ==========================================================================
    # LEVEL 0 (PINYIN): UNIT 1 - INITIALS, TONES & TONE SANDHI
    # ==========================================================================
    u1_pinyin = Course(
        level_id=level_objs["PINYIN"].id,
        slug="zh-pinyin-unit-1-tones-and-sandhi",
        title="Unit 1: Thanh mẫu dễ nhầm (z/c/s vs zh/ch/sh) & Quy tắc Biến điệu (Tone Sandhi)",
        description="Xây dựng nền tảng phát âm Bắc Kinh chuẩn xác: phân biệt âm đầu lưỡi thẳng vs âm quặt lưỡi, làm chủ 4 thanh điệu và 3 quy tắc biến điệu quan trọng nhất.",
        order_index=1,
        is_gatekeeper_required=True,
        estimated_minutes=50,
    )
    db.add(u1_pinyin)
    await db.flush()

    # Lesson 0.1: Pinyin Initials & Tone Sandhi Theory + Practice
    l1_pinyin = Lesson(
        course_id=u1_pinyin.id,
        slug="zh-pinyin-u1-l1-initials-and-tone-sandhi",
        title="Lesson 0.1: Phân biệt z/c/s vs zh/ch/sh & Quy tắc Biến điệu Thanh 3, 一 (yī), 不 (bù)",
        summary="Hiểu rõ vị trí đặt lưỡi của nhóm âm quặt lưỡi và thực hành biến điệu 3+3 -> 2+3 (你好 ní hǎo) cùng biến điệu của 一 và 不.",
        lesson_type="speaking",
        order_index=1,
        estimated_minutes=20,
        passing_threshold=80,
        is_gatekeeper=False,
        xp_reward=60,
        skill_tags=["zh_pinyin_initials_zh_ch_sh", "zh_tone_3_sandhi", "zh_yi_bu_sandhi"],
    )
    db.add(l1_pinyin)
    await db.flush()

    db.add_all(
        [
            LessonContent(
                lesson_id=l1_pinyin.id,
                order_index=1,
                title="Bảng Phân biệt Thanh mẫu & Quy tắc Biến điệu Bắt buộc (Tone Sandhi)",
                content_type="tone_drill",
                body_json={
                    "sections": [
                        {
                            "heading": "1. Nhóm Âm đầu lưỡi thẳng (z, c, s) vs. Âm quặt lưỡi (zh, ch, sh, r)",
                            "explanation_vi": (
                                "• z / c / s: Đầu lưỡi đặt thẳng, chạm nhẹ mặt sau răng cửa trên (c bật hơi mạnh).\n"
                                "• zh / ch / sh / r: Đầu lưỡi cong lên chạm vào vòm ngạc cứng (ch bật hơi mạnh)."
                            ),
                            "examples": [
                                {
                                    "hanzi": "四 vs 十",
                                    "pinyin": "sì vs shí",
                                    "sino_vietnamese": "TỨ vs THẬP",
                                    "meaning_vi": "Số 4 (âm thẳng s) vs Số 10 (âm cong lưỡi sh)",
                                },
                                {
                                    "hanzi": "吃饭",
                                    "pinyin": "chī fàn",
                                    "sino_vietnamese": "THỰC PHẠN",
                                    "meaning_vi": "Ăn cơm (ch bật hơi quặt lưỡi + thanh 1)",
                                },
                            ],
                        },
                        {
                            "heading": "2. Quy tắc Biến điệu Thanh 3 (3 + 3 → 2 + 3)",
                            "explanation_vi": (
                                "Khi hai âm tiết Thanh 3 đứng liền nhau, âm tiết đầu tiên PHẢI đọc thành Thanh 2 (nhưng khi viết ký hiệu Pinyin vẫn viết dấu Thanh 3)."
                            ),
                            "examples": [
                                {
                                    "hanzi": "你好",
                                    "pinyin": "nǐ hǎo (Phát âm thực tế: ní hǎo)",
                                    "sino_vietnamese": "NHĨ HẢO",
                                    "meaning_vi": "Xin chào (nǐ biến thành ní)",
                                },
                                {
                                    "hanzi": "很好",
                                    "pinyin": "hěn hǎo (Phát âm thực tế: hén hǎo)",
                                    "sino_vietnamese": "NGẨN HẢO",
                                    "meaning_vi": "Rất khỏe / Rất tốt (hěn biến thành hén)",
                                },
                            ],
                        },
                        {
                            "heading": "3. Quy tắc Biến điệu của 不 (bù) và 一 (yī)",
                            "explanation_vi": (
                                "• 不 (bù) + Thanh 4 → đọc thành Thanh 2 (bú): 不是 (bú shì), 不对 (bú duì).\n"
                                "• 一 (yī) + Thanh 4 → đọc thành Thanh 2 (yí): 一个 (yí gè); đứng trước Thanh 1/2/3 → đọc thành Thanh 4 (yì): 一天 (yì tiān), 一本 (yì běn)."
                            ),
                            "examples": [
                                {
                                    "hanzi": "不是 / 一个",
                                    "pinyin": "bú shì / yí gè",
                                    "sino_vietnamese": "BẤT THỊ / NHẤT CÁ",
                                    "meaning_vi": "Không phải / Một cái",
                                }
                            ],
                        },
                    ]
                },
            )
        ]
    )

    ex_pinyin = Exercise(
        lesson_id=l1_pinyin.id,
        title="Kiểm tra Ngữ âm Pinyin & Biến điệu (Pass >= 80%)",
        instructions_vi="Chọn đáp án Pinyin và biến điệu chính xác để mở khóa Bài kiểm tra Gatekeeper Pinyin.",
        exercise_type="practice",
        skill_focus="speaking",
        passing_score=80.0,
    )
    db.add(ex_pinyin)
    await db.flush()
    db.add_all(
        [
            ExerciseQuestion(
                exercise_id=ex_pinyin.id,
                order_index=1,
                question_type="tone_discrimination",
                skill_tag="zh_tone_3_sandhi",
                points=35.0,
                prompt_json={
                    "question": "Khi nói cụm từ '你好 (nǐ hǎo - Xin chào)' hoặc '很好 (hěn hǎo - Rất tốt)', âm tiết đầu tiên được phát âm thực tế theo thanh mấy?",
                    "options": [
                        "Thanh 2 (ní hǎo / hén hǎo)",
                        "Giữ nguyên Thanh 3 trầm (nǐ hǎo / hěn hǎo)",
                        "Thanh 4 (nì hǎo / hèn hǎo)",
                        "Thanh nhẹ (ni hǎo)",
                    ],
                },
                answer_schema_json={
                    "correct_answer": "Thanh 2 (ní hǎo / hén hǎo)",
                    "explanation_vi": "Theo quy tắc Biến điệu Thanh 3 (3 + 3 -> 2 + 3), âm tiết Thanh 3 đứng trước một Thanh 3 khác bắt buộc đọc thành Thanh 2.",
                    "mistake_type": "tone",
                },
            ),
            ExerciseQuestion(
                exercise_id=ex_pinyin.id,
                order_index=2,
                question_type="pinyin_matching",
                skill_tag="zh_yi_bu_sandhi",
                points=35.0,
                prompt_json={
                    "question": "Chọn cách phát âm đúng biến điệu của chữ '不' trong từ '不是 (không phải)':",
                    "options": ["bú shì", "bù shì", "bǔ shì", "bū shì"],
                },
                answer_schema_json={
                    "correct_answer": "bú shì",
                    "explanation_vi": "Chữ '是 (shì)' mang Thanh 4, nên '不 (bù)' đứng trước nó phải biến điệu từ Thanh 4 sang Thanh 2 ('bú shì').",
                    "mistake_type": "tone",
                },
            ),
            ExerciseQuestion(
                exercise_id=ex_pinyin.id,
                order_index=3,
                question_type="pinyin_matching",
                skill_tag="zh_pinyin_initials_zh_ch_sh",
                points=30.0,
                prompt_json={
                    "question": "Từ '老师 (lǎoshī - Giáo viên, Hán Việt: Lão sư)' sử dụng thanh mẫu nào ở âm tiết thứ hai?",
                    "options": [
                        "sh (âm quặt lưỡi: shī)",
                        "s (âm đầu lưỡi thẳng: sī)",
                        "x (âm mặt lưỡi: xī)",
                        "ch (âm bật hơi: chī)",
                    ],
                },
                answer_schema_json={
                    "correct_answer": "sh (âm quặt lưỡi: shī)",
                    "explanation_vi": "'师' đọc là 'shī' (thanh mẫu quặt lưỡi 'sh' + thanh 1).",
                    "mistake_type": "pronunciation",
                },
            ),
        ]
    )

    # ==========================================================================
    # LEVEL 1 (HSK3-L1): UNIT 1 - HANZI, STROKE ORDER, SVO & MEASURE WORDS
    # ==========================================================================
    u1_hsk1 = Course(
        level_id=level_objs["HSK3-L1"].id,
        slug="zh-hsk3-band1-unit-1-greetings-svo-hanzi",
        title="Unit 1 (HSK 3.0 Cấp 1): Chữ Hán Cốt lõi, Trật tự câu SVO, Lượng từ & Thứ tự nét",
        description="Học đầy đủ Chữ Hán giản thể, Pinyin, Âm Hán-Việt, Nghĩa tiếng Việt, quy tắc 7 nét chữ Hán cơ bản và ngữ pháp HSK 3.0 Band 1 (đối chiếu HSK 2.0 Level 1).",
        order_index=1,
        is_gatekeeper_required=True,
        estimated_minutes=60,
    )
    db.add(u1_hsk1)
    await db.flush()

    l1_hsk1 = Lesson(
        course_id=u1_hsk1.id,
        slug="zh-hsk3-b1-u1-l1-svo-measure-words-strokes",
        title="Lesson 1.1: Giao tiếp HSK 3.0 Cấp 1, Lượng từ (个/本/口) & Thứ tự nét chữ Hán",
        summary="Tích hợp 4 kỹ năng + Thứ tự nét viết chữ Hán (Stroke Order), phân biệt rõ yêu cầu của HSK 3.0 Cấp 1 (500 từ) và HSK 2.0 Cấp 1 (150 từ).",
        lesson_type="unit_assessment",
        order_index=1,
        estimated_minutes=25,
        passing_threshold=80,
        is_gatekeeper=True,
        xp_reward=100,
        skill_tags=["zh_word_order_svo", "zh_measure_words", "zh_tone_3_sandhi"],
    )
    db.add(l1_hsk1)
    await db.flush()

    db.add_all(
        [
            LessonContent(
                lesson_id=l1_hsk1.id,
                order_index=1,
                title="Từ vựng Trọng tâm (Chữ Hán giản thể + Pinyin + Hán-Việt + Thứ tự nét)",
                content_type="vocab_spotlight",
                body_json={
                    "intro_vi": "Mỗi từ vựng Tiếng Trung trên LinguaAI đều hiển thị đầy đủ 5 lớp thông tin kèm hướng dẫn thứ tự nét viết (Stroke Order):",
                    "items": [
                        {
                            "term": "学习",
                            "phonetic": "xué xí",
                            "sino_vietnamese": "HỌC TẬP",
                            "part_of_speech": "động từ (verb)",
                            "meaning_vi": "học, học tập",
                            "meaning_en": "to study; to learn",
                            "example_target": "我每天学习汉语。",
                            "example_phonetic": "Wǒ měitiān xuéxí Hànyǔ.",
                            "example_vi": "Tôi học tiếng Trung mỗi ngày.",
                            "stroke_order_guide": [
                                "Chữ 学 (8 nét): Chấm (丶) -> Chấm (丶) -> Phẩy (丿) -> Móc ngang (乛) -> Ngang móc (フ) -> Móc dọc (亅) -> Ngang (一)",
                                "Chữ 习 (3 nét): Ngang gập móc (𠃌) -> Chấm (丶) -> Hất (㇀)",
                            ],
                            "hsk3_band": "HSK 3.0 Band 1",
                            "hsk2_level": "HSK 2.0 Level 1",
                        },
                        {
                            "term": "汉语",
                            "phonetic": "Hàn yǔ",
                            "sino_vietnamese": "HÁN NGỮ",
                            "part_of_speech": "danh từ (noun)",
                            "meaning_vi": "tiếng Hán, tiếng Trung Quốc",
                            "meaning_en": "Chinese language (Mandarin)",
                            "example_target": "他说汉语说得很好。",
                            "example_phonetic": "Tā shuō Hànyǔ shuō de hěn hǎo.",
                            "example_vi": "Anh ấy nói tiếng Trung rất giỏi.",
                            "stroke_order_guide": [
                                "Bộ Thủy 氵 (3 nét bên trái viết trước) + Bộ Hựu 又 (2 nét bên phải)",
                                "Bộ Ngôn 讠 (2 nét trái) + Chữ Ngô 吾 (5 nét phải: Ngang -> Dọc -> Ngang gập -> Khẩu 口)",
                            ],
                            "hsk3_band": "HSK 3.0 Band 1",
                            "hsk2_level": "HSK 2.0 Level 1",
                        },
                        {
                            "term": "准备",
                            "phonetic": "zhǔn bèi",
                            "sino_vietnamese": "CHUẨN BỊ",
                            "part_of_speech": "động từ (verb)",
                            "meaning_vi": "chuẩn bị, sẵn sàng",
                            "meaning_en": "to prepare; to get ready",
                            "example_target": "我正在准备HSK考试。",
                            "example_phonetic": "Wǒ zhèngzài zhǔnbèi HSK kǎoshì.",
                            "example_vi": "Tôi đang chuẩn bị cho kỳ thi HSK.",
                            "stroke_order_guide": [
                                "Lưu ý chuẩn HSK: Từ '准备 (zhǔnbèi)' ở HSK 2.0 cũ thuộc Cấp 2, nhưng trong HSK 3.0 mới đã được đưa ngay vào Cấp 1!",
                            ],
                            "hsk3_band": "HSK 3.0 Band 1",
                            "hsk2_level": "HSK 2.0 Level 2 (Điểm khác biệt HSK 3.0 vs 2.0)",
                        },
                    ],
                },
            ),
            LessonContent(
                lesson_id=l1_hsk1.id,
                order_index=2,
                title="Ngữ pháp & Quy tắc Thứ tự nét chữ Hán (Stroke Order Rules)",
                content_type="stroke_order_demo",
                body_json={
                    "rules": [
                        {
                            "rule_name": "Quy tắc Trật tự câu Tiếng Trung (Time & Place before Verb)",
                            "formula": "Chủ ngữ (S) + Thời gian (Time) + 在 + Địa điểm (Place) + Động từ (V) + Tân ngữ (O)",
                            "explanation_vi": "Tuyệt đối không đặt thời gian và địa điểm ở cuối câu như tiếng Việt/tiếng Anh. Ví dụ: 'Tôi hôm nay ở trường học tiếng Trung' -> 我今天在学校学习汉语。",
                        },
                        {
                            "rule_name": "7 Quy tắc Bút thuận (Stroke Order) cốt lõi khi viết Chữ Hán",
                            "formula": "Ngang trước sổ sau (十) • Phẩy trước mác sau (人) • Trên trước dưới sau (三) • Trái trước phải sau (好) • Ngoài trước trong sau (同) • Vào trước đóng sau (国) • Giữa trước hai bên sau (小)",
                            "explanation_vi": "Viết đúng thứ tự nét giúp chữ Hán cân đối, tăng tốc độ viết và nhận diện chính xác trên bảng vẽ Hanzi Canvas.",
                        },
                    ]
                },
            ),
        ]
    )

    ex_hsk1 = Exercise(
        lesson_id=l1_hsk1.id,
        title="Gatekeeper Assessment: HSK 3.0 Cấp 1 (Trật tự câu, Lượng từ & Chữ Hán)",
        instructions_vi="Đạt >= 80% để hoàn thành Unit 1 của HSK 3.0 Band 1. Nếu chưa đạt, AI Tutor sẽ sinh bài học bù ngay lập tức.",
        exercise_type="unit_gatekeeper",
        skill_focus="grammar",
        passing_score=80.0,
    )
    db.add(ex_hsk1)
    await db.flush()
    db.add_all(
        [
            ExerciseQuestion(
                exercise_id=ex_hsk1.id,
                order_index=1,
                question_type="sentence_reorder",
                skill_tag="zh_word_order_svo",
                points=40.0,
                prompt_json={
                    "question": "Chọn câu sắp xếp đúng ngữ pháp Tiếng Trung: 'Hôm nay tôi học tiếng Trung ở Bắc Kinh.'",
                    "options": [
                        "我今天在北京学习汉语。",
                        "我学习汉语在北京今天。",
                        "我学习今天在北京汉语。",
                        "今天我学习汉语在北京。",
                    ],
                },
                answer_schema_json={
                    "correct_answer": "我今天在北京学习汉语。",
                    "explanation_vi": "Trạng ngữ chỉ thời gian (今天) và địa điểm (在北京) bắt buộc đứng TRƯỚC động từ chính (学习).",
                    "mistake_type": "grammar",
                },
            ),
            ExerciseQuestion(
                exercise_id=ex_hsk1.id,
                order_index=2,
                question_type="multiple_choice",
                skill_tag="zh_measure_words",
                points=30.0,
                prompt_json={
                    "question": "Điền lượng từ chuẩn xác vào chỗ trống: '两 ___ 汉语书' (Hai quyển sách tiếng Hán)",
                    "options": ["本 (běn)", "个 (gè)", "口 (kǒu)", "杯 (bēi)"],
                },
                answer_schema_json={
                    "correct_answer": "本 (běn)",
                    "explanation_vi": "'本 (běn - Hán Việt: Bổn/Bản)' là lượng từ chuyên dùng cho sách, vở, từ điển, tạp chí.",
                    "mistake_type": "vocabulary",
                },
            ),
            ExerciseQuestion(
                exercise_id=ex_hsk1.id,
                order_index=3,
                question_type="hanzi_stroke",
                skill_tag="zh_tone_3_sandhi",
                points=30.0,
                prompt_json={
                    "question": "Trong câu '我很好 (Wǒ hěn hǎo - Tôi rất khỏe)' có 3 âm tiết Thanh 3 liên tiếp. Cách phát âm tự nhiên chuẩn nhất là:",
                    "options": [
                        "wǒ hén hǎo (hoặc wó hén hǎo tùy nhịp ngắt)",
                        "wǒ hěn hǎo (giữ nguyên cả 3 thanh 3 trầm)",
                        "wò hèn hào",
                        "wō hēn hāo",
                    ],
                },
                answer_schema_json={
                    "correct_answer": "wǒ hén hǎo (hoặc wó hén hǎo tùy nhịp ngắt)",
                    "explanation_vi": "Theo nhịp ngữ nghĩa '我 / 很好', '很' đứng trước '好' nên biến thành thanh 2 ('wǒ hén hǎo'); khi nói liền nhanh cả 3 chữ thì biến thành 'wó hén hǎo'.",
                    "mistake_type": "tone",
                },
            ),
        ]
    )

async def _seed_chinese_hsk2_to_hsk9(
    db: AsyncSession, level_objs: dict[str, ProficiencyLevel]
) -> None:
    # ==========================================================================
    # LEVEL 2 (HSK3-L2): UNIT 1 - BA SENTENCE, COMPARISON & HSKK ELEMENTARY
    # ==========================================================================
    u1_hsk2 = await _ensure_course(
        db,
        level_id=level_objs["HSK3-L2"].id,
        slug="zh-hsk3-band2-unit-1-ba-bei-daily-life",
        title="Unit 1 (HSK 3.0 Cấp 2): Câu chữ 把, So sánh 比 & Phản xạ Giao tiếp HSKK Sơ cấp",
        description="Làm chủ 1.272 từ vựng HSK 3.0 Band 2, cấu trúc xử trí 把 (bǎ), câu so sánh 比 (bǐ), bổ ngữ kết quả và luyện nói HSKK Sơ cấp.",
        order_index=1,
        is_gatekeeper_required=True,
        estimated_minutes=65,
    )

    await _ensure_lesson_bundle(
        db,
        course_id=u1_hsk2.id,
        lesson_data={
            "slug": "zh-hsk3-b2-u1-l1-ba-sentence-and-complements",
            "title": "Lesson 2.1: Câu chữ 把 (bǎ), Câu so sánh 比 (bǐ) & Bổ ngữ Kết quả",
            "summary": "Nắm vững công thức câu chữ 把, cách dùng '多了/得多' trong câu so sánh 比 và từ vựng giao tiếp HSK 3.0 Cấp 2.",
            "lesson_type": "grammar",
            "order_index": 1,
            "estimated_minutes": 25,
            "passing_threshold": 80,
            "is_gatekeeper": False,
            "xp_reward": 90,
            "skill_tags": ["zh_ba_sentence_structure", "zh_bi_comparison_sentence"],
        },
        contents=[
            {
                "order_index": 1,
                "title": "Từ vựng Trọng tâm HSK 3.0 Cấp 2 (Hanzi + Pinyin + Hán-Việt)",
                "content_type": "vocab_spotlight",
                "body_json": {
                    "intro_vi": "Mỗi từ vựng hiển thị đầy đủ Chữ Hán giản thể, Pinyin, Âm Hán-Việt, Nghĩa Việt/Anh và câu ví dụ thực tế:",
                    "items": [
                        {
                            "term": "方便",
                            "phonetic": "fāng biàn",
                            "sino_vietnamese": "PHƯƠNG TIỆN",
                            "part_of_speech": "tính từ (adjective)",
                            "meaning_vi": "tiện lợi, thuận tiện",
                            "meaning_en": "convenient",
                            "example_target": "坐高铁比坐飞机方便得多。",
                            "example_phonetic": "Zuò gāotiě bǐ zuò fēijī fāngbiàn de duō.",
                            "example_vi": "Đi tàu cao tốc tiện lợi hơn đi máy bay nhiều.",
                            "hsk3_band": "HSK 3.0 Band 2",
                            "hsk2_level": "HSK 2.0 Level 3",
                        },
                        {
                            "term": "决定",
                            "phonetic": "jué dìng",
                            "sino_vietnamese": "QUYẾT ĐỊNH",
                            "part_of_speech": "động từ / danh từ",
                            "meaning_vi": "quyết định",
                            "meaning_en": "to decide; decision",
                            "example_target": "我决定每天早上练习半个小时汉语。",
                            "example_phonetic": "Wǒ juédìng měitiān zǎoshang liànxí bàn ge xiǎoshí Hànyǔ.",
                            "example_vi": "Tôi quyết định luyện tập tiếng Trung nửa tiếng mỗi sáng.",
                            "hsk3_band": "HSK 3.0 Band 2",
                            "hsk2_level": "HSK 2.0 Level 3",
                        },
                    ],
                },
            },
            {
                "order_index": 2,
                "title": "Ngữ pháp Trọng tâm: Câu chữ 把 (bǎ) & Câu so sánh 比 (bǐ)",
                "content_type": "grammar_note",
                "body_json": {
                    "rules": [
                        {
                            "heading": "1. Công thức Câu chữ 把 (bǎ)",
                            "formula": "S + (Phó từ: 已经/没/请) + 把 + Tân ngữ xác định + V + Bổ ngữ kết quả/Thành phần khác",
                            "explanation_vi": "Không bao giờ đặt động từ trần trụi ở cuối câu chữ 把; sau động từ bắt buộc có bổ ngữ (ví dụ '关上', '发给经理了', '放在桌子上').",
                            "examples": [
                                "✅ 我已经把那份报告发给经理了。(Tôi đã gửi bản báo cáo đó cho giám đốc rồi.)",
                            ],
                        },
                        {
                            "heading": "2. Câu so sánh hơn với 比 (bǐ)",
                            "formula": "A + 比 + B + Tính từ + (多了 / 得多 / 一点儿)",
                            "explanation_vi": "Tuyệt đối KHÔNG dùng '很', '非常' trước tính từ trong câu chữ 比.",
                            "examples": [
                                "✅ 坐高铁比坐飞机方便得多。 / ❌ 坐高铁比坐飞机很方便。",
                            ],
                        },
                    ]
                },
            },
        ],
        exercise_data={
            "title": "Practice: HSK 3.0 Cấp 2 Grammar & Sentence Structure",
            "instructions_vi": "Hoàn thành các câu hỏi câu chữ 把 và so sánh 比 (Đạt >= 80%).",
            "exercise_type": "practice",
            "skill_focus": "grammar",
            "passing_score": 80.0,
        },
        questions=[
            {
                "order_index": 1,
                "question_type": "sentence_reorder",
                "skill_tag": "zh_ba_sentence_structure",
                "points": 35.0,
                "prompt_json": {
                    "question": "Chọn câu chữ '把' đúng ngữ pháp: 'Tôi đã gửi bản báo cáo quan trọng đó cho giám đốc rồi.'",
                    "options": [
                        "我已经把那份重要的报告发给经理了。",
                        "我已经那份重要的报告把发给经理了。",
                        "我把已经发给经理那份重要的报告了。",
                        "把我已经那份报告发给经理了。",
                    ],
                },
                "answer_schema_json": {
                    "correct_answer": "我已经把那份重要的报告发给经理了。",
                    "explanation_vi": "Trật tự chuẩn: Chủ ngữ (我) + Phó từ (已经) + 把 + Tân ngữ (那份重要的报告) + Động từ (发) + Bổ ngữ (给经理了).",
                    "mistake_type": "grammar",
                },
            },
            {
                "order_index": 2,
                "question_type": "multiple_choice",
                "skill_tag": "zh_bi_comparison_sentence",
                "points": 35.0,
                "prompt_json": {
                    "question": "Chọn câu so sánh hơn với chữ '比 (bǐ)' đúng chuẩn:",
                    "options": [
                        "坐高铁比坐飞机方便得多。",
                        "坐高铁比坐飞机很方便。",
                        "坐高铁非常比坐飞机方便。",
                        "坐高铁比坐飞机更很方便。",
                    ],
                },
                "answer_schema_json": {
                    "correct_answer": "坐高铁比坐飞机方便得多。",
                    "explanation_vi": "Trong câu chữ 比, không dùng '很/非常' trước tính từ; dùng '得多' sau tính từ để nhấn mạnh mức độ nhiều.",
                    "mistake_type": "grammar",
                },
            },
            {
                "order_index": 3,
                "question_type": "fill_blank",
                "skill_tag": "zh_measure_words",
                "points": 30.0,
                "prompt_json": {
                    "question": "Điền lượng từ đúng: '桌子上放着两 ___ 中文词典和三 ___ 铅笔。'",
                    "options": ["本 / 支", "张 / 件", "条 / 双", "辆 / 台"],
                },
                "answer_schema_json": {
                    "correct_answer": "本 / 支",
                    "explanation_vi": "'本 (běn)' dùng cho sách/từ điển; '支 (zhī)' dùng cho bút chì/bút viết.",
                    "mistake_type": "vocabulary",
                },
            },
        ],
    )

    await _ensure_lesson_bundle(
        db,
        course_id=u1_hsk2.id,
        lesson_data={
            "slug": "zh-hsk3-b2-u1-l2-hskk-elementary-dialogue-gatekeeper",
            "title": "Lesson 2.2: Hội thoại Đời sống & Luyện nói HSKK Sơ cấp (Gatekeeper)",
            "summary": "Thực hành hội thoại công sở/đời sống và phản xạ trả lời đề thi HSKK Sơ cấp.",
            "lesson_type": "unit_assessment",
            "order_index": 2,
            "estimated_minutes": 20,
            "passing_threshold": 80,
            "is_gatekeeper": True,
            "xp_reward": 120,
            "skill_tags": ["zh_hskk_elementary_speaking", "zh_complement_of_degree_de"],
        },
        contents=[
            {
                "order_index": 1,
                "title": "Hội thoại & Đề luyện nói HSKK Sơ cấp (Prompt Thực hành)",
                "content_type": "dialogue",
                "body_json": {
                    "lines": [
                        {
                            "speaker": "Giám khảo HSKK",
                            "text": "请谈谈你最近学习汉语的方法，以及你每天怎么练习口语？",
                            "phonetic": "Qǐng tántan nǐ zuìjìn xuéxí Hànyǔ de fāngfǎ, yǐjí nǐ měitiān zěnme liànxí kǒuyǔ?",
                            "vi": "Hãy nói về phương pháp học tiếng Trung gần đây của bạn và cách bạn luyện khẩu ngữ mỗi ngày.",
                        },
                        {
                            "speaker": "Gợi ý Trả lời Chuẩn (HSK 3.0 Band 2)",
                            "text": "虽然工作很忙，但是我每天早上听十五分钟录音，所以汉语说得越来越流利了。",
                            "phonetic": "Suīrán gōngzuò hěn máng, dànshì wǒ měitiān zǎoshang tīng shíwǔ fēnzhōng lùyīn, suǒyǐ Hànyǔ shuō de yuèláiyuè liúlì le.",
                            "vi": "Tuy công việc rất bận, nhưng mỗi sáng tôi nghe ghi âm 15 phút, nên tiếng Trung nói ngày càng trôi chảy hơn.",
                        },
                    ]
                },
            }
        ],
        exercise_data={
            "title": "HSK 3.0 Band 2 Gatekeeper Assessment",
            "instructions_vi": "Đạt >= 80% để hoàn thành Level HSK 3.0 Cấp 2.",
            "exercise_type": "unit_gatekeeper",
            "skill_focus": "speaking",
            "passing_score": 80.0,
        },
        questions=[
            {
                "order_index": 1,
                "question_type": "multiple_choice",
                "skill_tag": "zh_complement_of_degree_de",
                "points": 50.0,
                "prompt_json": {
                    "question": "Chọn câu sử dụng đúng bổ ngữ trình độ với '得 (de)': 'Anh ấy nói tiếng Trung ngày càng lưu loát.'",
                    "options": [
                        "他汉语说得越来越流利了。",
                        "他说汉语越来越得流利了。",
                        "他得越来越流利说汉语。",
                        "他汉语越来越说流利。",
                    ],
                },
                "answer_schema_json": {
                    "correct_answer": "他汉语说得越来越流利了。",
                    "explanation_vi": "Công thức bổ ngữ mức độ: Chủ ngữ + Tân ngữ (đảo hoặc lặp động từ) + Động từ + 得 + Cụm tính từ ('说得越来越流利了').",
                    "mistake_type": "grammar",
                },
            },
            {
                "order_index": 2,
                "question_type": "multiple_choice",
                "skill_tag": "zh_hskk_elementary_speaking",
                "points": 50.0,
                "prompt_json": {
                    "question": "Trong bài thi nói HSKK Sơ cấp (Phần 3 - Trả lời câu hỏi), câu mở đầu nào mạch lạc và tự nhiên nhất cho chủ đề 'Sở thích đọc sách'?",
                    "options": [
                        "我平时很喜欢看书，尤其是历史和文化方面的书，因为这能帮助我放松心情。",
                        "我看书喜欢非常在晚上家里。",
                        "虽然我喜欢看书，所以我不看书。",
                        "把书我每天看在图书馆。",
                    ],
                },
                "answer_schema_json": {
                    "correct_answer": "我平时很喜欢看书，尤其是历史和文化方面的书，因为这能帮助我放松心情。",
                    "explanation_vi": "Triển khai ý mượt mà theo cấu trúc: Thói quen (平时很喜欢) -> Chi tiết (尤其是……方面的书) -> Lý do (因为……).",
                    "mistake_type": "speaking",
                },
            },
        ],
    )

    # ==========================================================================
    # LEVEL 3 (HSK3-L3): UNIT 1 - LOGICAL CONNECTORS, BEI PASSIVE & HSKK
    # ==========================================================================
    u1_hsk3 = await _ensure_course(
        db,
        level_id=level_objs["HSK3-L3"].id,
        slug="zh-hsk3-band3-unit-1-complex-connectors-hskk",
        title="Unit 1 (HSK 3.0 Cấp 3): Câu bị động 被, Liên từ Điều kiện 只有…才… & HSKK Sơ cấp",
        description="Hoàn tất giai đoạn Sơ cấp HSK 3.0 (2.245 từ vựng) kèm kỹ năng dịch thuật sơ cấp và chuẩn đầu ra HSKK Sơ cấp.",
        order_index=1,
        is_gatekeeper_required=True,
        estimated_minutes=70,
    )

    await _ensure_lesson_bundle(
        db,
        course_id=u1_hsk3.id,
        lesson_data={
            "slug": "zh-hsk3-b3-u1-l1-conjunctions-bei-and-hskk-prompts",
            "title": "Lesson 3.1: Câu bị động 被, Liên từ 只有…才… & Phản xạ HSKK Sơ cấp",
            "summary": "Làm chủ câu bị động chữ 被, cấu trúc điều kiện cần 只有……才能…… và bài nói HSKK Sơ cấp hoàn chỉnh.",
            "lesson_type": "unit_assessment",
            "order_index": 1,
            "estimated_minutes": 30,
            "passing_threshold": 80,
            "is_gatekeeper": True,
            "xp_reward": 140,
            "skill_tags": ["zh_bei_passive_sentence", "zh_reading_logical_connectors", "zh_hskk_elementary_speaking"],
        },
        contents=[
            {
                "order_index": 1,
                "title": "Từ vựng Trọng tâm HSK 3.0 Cấp 3 (Hanzi + Pinyin + Hán-Việt)",
                "content_type": "vocab_spotlight",
                "body_json": {
                    "intro_vi": "Từ vựng trọng tâm giai đoạn hoàn tất Sơ cấp HSK 3.0 (tương đương HSK 2.0 Cấp 4):",
                    "items": [
                        {
                            "term": "流利",
                            "phonetic": "liú lì",
                            "sino_vietnamese": "LƯU LỢI",
                            "part_of_speech": "tính từ (adjective)",
                            "meaning_vi": "lưu loát, trôi chảy",
                            "meaning_en": "fluent; smooth",
                            "example_target": "只有每天坚持开口练习，才能真正提高汉语流利度。",
                            "example_phonetic": "Zhǐyǒu měitiān jiānchí kāikǒu liànxí, cáinéng zhēnzhèng tígāo Hànyǔ liúlìdù.",
                            "example_vi": "Chỉ có kiên trì mở miệng luyện tập mỗi ngày mới có thể thực sự nâng cao độ trôi chảy tiếng Trung.",
                            "hsk3_band": "HSK 3.0 Band 3",
                            "hsk2_level": "HSK 2.0 Level 4",
                        },
                        {
                            "term": "解决",
                            "phonetic": "jiě jué",
                            "sino_vietnamese": "GIẢI QUYẾT",
                            "part_of_speech": "động từ (verb)",
                            "meaning_vi": "giải quyết, xử lý (vấn đề)",
                            "meaning_en": "to solve; to resolve",
                            "example_target": "我们已经把这个问题彻底解决了。",
                            "example_phonetic": "Wǒmen yǐjīng bǎ zhège wèntí chèdǐ jiějué le.",
                            "example_vi": "Chúng tôi đã giải quyết triệt để vấn đề này rồi.",
                            "hsk3_band": "HSK 3.0 Band 3",
                            "hsk2_level": "HSK 2.0 Level 4",
                        },
                    ],
                },
            },
            {
                "order_index": 2,
                "title": "Ngữ pháp Cấp 3 & Đề luyện nói HSKK Sơ cấp",
                "content_type": "grammar_note",
                "body_json": {
                    "rules": [
                        {
                            "heading": "1. Câu Bị động chữ 被 (bèi)",
                            "formula": "Chủ ngữ chịu tác động + (已经/没) + 被 + Tác nhân + Động từ + Bổ ngữ kết quả",
                            "explanation_vi": "Lưu ý: Phó từ thời gian ('已经') hoặc phủ định ('没') đặt TRƯỚC chữ '被'.",
                            "examples": [
                                "✅ 会议室的空调已经被维修人员修好了。(Điều hòa phòng họp đã được nhân viên bảo trì sửa xong rồi.)",
                            ],
                        },
                        {
                            "heading": "2. Điều kiện cần và đủ: 只有……，才(能)……",
                            "formula": "只有 + Điều kiện bắt buộc，才(能) + Kết quả",
                            "explanation_vi": "Khác với '只要……就……' (chỉ cần... là...), '只有……才……' nhấn mạnh điều kiện duy nhất/bắt buộc.",
                            "examples": [
                                "✅ 只有把理论和实践结合起来，我们才能彻底解决这个问题。",
                            ],
                        },
                    ]
                },
            },
        ],
        exercise_data={
            "title": "HSK 3.0 Band 3 & HSKK Gatekeeper Assessment",
            "instructions_vi": "Hoàn thành 3 câu hỏi ngữ pháp & khẩu ngữ HSK 3.0 Cấp 3 (Đạt >= 80%).",
            "exercise_type": "unit_gatekeeper",
            "skill_focus": "grammar",
            "passing_score": 80.0,
        },
        questions=[
            {
                "order_index": 1,
                "question_type": "sentence_reorder",
                "skill_tag": "zh_bei_passive_sentence",
                "points": 35.0,
                "prompt_json": {
                    "question": "Chọn câu bị động với chữ '被 (bèi)' đúng chuẩn ngữ pháp:",
                    "options": [
                        "会议室的空调已经被维修人员修好了。",
                        "会议室的空调被维修人员已经修好。",
                        "维修人员已经被会议室的空调修好了。",
                        "会议室的空调修好了被维修人员。",
                    ],
                },
                "answer_schema_json": {
                    "correct_answer": "会议室的空调已经被维修人员修好了。",
                    "explanation_vi": "Phó từ '已经' phải đứng trước '被'; sau động từ cần bổ ngữ kết quả '修好了'.",
                    "mistake_type": "grammar",
                },
            },
            {
                "order_index": 2,
                "question_type": "multiple_choice",
                "skill_tag": "zh_reading_logical_connectors",
                "points": 35.0,
                "prompt_json": {
                    "question": "Chọn bản dịch đúng HSK 3.0: 'Chỉ khi kết hợp lý thuyết với thực tiễn thì chúng ta mới có thể giải quyết triệt để vấn đề này.'",
                    "options": [
                        "只有把理论和实践结合起来，我们才能彻底解决这个问题。",
                        "只要把理论和实践结合起来，我们就才能彻底解决这个问题。",
                        "虽然理论和实践结合起来，但是我们彻底解决这个问题。",
                        "只有理论结合把实践起来，才能我们解决这个问题。",
                    ],
                },
                "answer_schema_json": {
                    "correct_answer": "只有把理论和实践结合起来，我们才能彻底解决这个问题。",
                    "explanation_vi": "Cấu trúc '只有……，才……' kết hợp cụm câu chữ 把 '把理论和实践结合起来'.",
                    "mistake_type": "grammar",
                },
            },
            {
                "order_index": 3,
                "question_type": "multiple_choice",
                "skill_tag": "zh_hskk_elementary_speaking",
                "points": 30.0,
                "prompt_json": {
                    "question": "Prompt HSKK Sơ cấp: '请说说你为什么喜欢学习中文？' — Câu trả lời nào kết hợp tự nhiên cả từ vựng lẫn biến điệu?",
                    "options": [
                        "我对中国文化和现代科技都很感兴趣，而且掌握中文让我有更多国际工作的机会。",
                        "因为我喜欢中文所以很好看。",
                        "中文我对很感兴趣文化。",
                        "我学习中文把工作机会找。",
                    ],
                },
                "answer_schema_json": {
                    "correct_answer": "我对中国文化和现代科技都很感兴趣，而且掌握中文让我有更多国际工作的机会。",
                    "explanation_vi": "Sử dụng đúng cấu trúc '对……很感兴趣' (rất hứng thú với...) và liên từ tăng tiến '而且'.",
                    "mistake_type": "speaking",
                },
            },
        ],
    )

    # ==========================================================================
    # LEVEL 4 (HSK3-L4-L6): UNIT 1 - INTERMEDIATE CHENGYU, TRANSLATION & HSKK MID
    # ==========================================================================
    u1_hsk46 = await _ensure_course(
        db,
        level_id=level_objs["HSK3-L4-L6"].id,
        slug="zh-hsk3-band4-6-unit-1-academic-chengyu-hskk-mid",
        title="Unit 1 (HSK 3.0 Cấp 4–6): Thành ngữ (成语), Dịch thuật & Thuyết trình HSKK Trung cấp",
        description="Làm chủ 3.245–5.456 từ vựng Trung cấp HSK 3.0, từ cận nghĩa công sở, thành ngữ 4 chữ, chữa câu sai (语病) và thuyết trình HSKK Trung cấp.",
        order_index=1,
        is_gatekeeper_required=True,
        estimated_minutes=80,
    )

    await _ensure_lesson_bundle(
        db,
        course_id=u1_hsk46.id,
        lesson_data={
            "slug": "zh-hsk3-b4-6-u1-l1-chengyu-translation-hskk-intermediate",
            "title": "Lesson 4.1: Thành ngữ (成语), Chữa bệnh câu (语病) & HSKK Trung cấp",
            "summary": "Phân biệt từ cận nghĩa HSK 4–6, vận dụng thành ngữ 一蹴而就, phát hiện lỗi thiếu chủ ngữ 通过…使… và luyện nói HSKK Trung cấp.",
            "lesson_type": "unit_assessment",
            "order_index": 1,
            "estimated_minutes": 35,
            "passing_threshold": 80,
            "is_gatekeeper": True,
            "xp_reward": 170,
            "skill_tags": ["zh_chengyu_idioms", "zh_hsk6_faulty_sentence_analysis", "zh_complex_conjunctions"],
        },
        contents=[
            {
                "order_index": 1,
                "title": "Từ vựng & Thành ngữ Trung cấp HSK 3.0 (Cấp 4–6)",
                "content_type": "vocab_spotlight",
                "body_json": {
                    "intro_vi": "Các từ ghép học thuật và thành ngữ cốt lõi xuất hiện liên tục trong đề thi HSK 4–6 và HSKK Trung cấp:",
                    "items": [
                        {
                            "term": "人工智能",
                            "phonetic": "rén gōng zhì néng",
                            "sino_vietnamese": "NHÂN CÔNG TRÍ NĂNG",
                            "part_of_speech": "danh từ (noun)",
                            "meaning_vi": "trí tuệ nhân tạo (AI)",
                            "meaning_en": "artificial intelligence",
                            "example_target": "人工智能工具虽然能提高效率，却无法取代人与人之间的情感共鸣。",
                            "example_phonetic": "Réngōng zhìnéng gōngjù suīrán néng tígāo xiàolǜ, què wúfǎ qǔdài rén yǔ rén zhījiān de qínggǎn gòngmíng.",
                            "example_vi": "Công cụ AI tuy nâng cao hiệu suất nhưng không thể thay thế sự đồng cảm giữa con người.",
                            "hsk3_band": "HSK 3.0 Band 4–5",
                            "hsk2_level": "HSK 3.0 New Modern Lexicon",
                        },
                        {
                            "term": "一蹴而就",
                            "phonetic": "yí cù ér jiù",
                            "sino_vietnamese": "NHẤT TÚC NHI TỰU",
                            "part_of_speech": "thành ngữ (idiom)",
                            "meaning_vi": "làm một bước mà thành công ngay, thành công trong chốc lát",
                            "meaning_en": "accomplish in one move; succeed overnight",
                            "example_target": "掌握一门外语不可能一蹴而就，需要长期的积累。",
                            "example_phonetic": "Zhǎngwò yì mén wàiyǔ bù kěnéng yícù'érjiù, xūyào chángqī de jīlěi.",
                            "example_vi": "Làm chủ một ngoại ngữ không thể thành công một sớm một chiều mà cần tích lũy lâu dài.",
                            "hsk3_band": "HSK 3.0 Band 5–6",
                            "hsk2_level": "HSK 2.0 Level 6",
                        },
                    ],
                },
            },
            {
                "order_index": 2,
                "title": "Hội thoại & Biện luận HSKK Trung cấp (Speaking Prompt)",
                "content_type": "dialogue",
                "body_json": {
                    "lines": [
                        {
                            "speaker": "Đề bài HSKK Trung cấp (Phần 3)",
                            "text": "有人认为，人工智能翻译会让外语学习变得不再重要。对此，你有什么看法？",
                            "phonetic": "Yǒurén rènwéi, réngōng zhìnéng fānyì huì ràng wàiyǔ xuéxí biàndé bú zài zhòngyào. Duìcǐ, nǐ yǒu shénme kànfǎ?",
                            "vi": "Có người cho rằng dịch thuật AI sẽ khiến việc học ngoại ngữ không còn quan trọng. Bạn có quan điểm gì về điều này?",
                        },
                        {
                            "speaker": "Khung trả lời Band Cao",
                            "text": "无论技术多么先进，语言背后承载着文化与思维方式。只有亲自学习外语，才能实现真正的跨文化交流。",
                            "phonetic": "Wúlùn jìshù duōme xiānjìn, yǔyán bèihòu chéngzàizhe wénhuà yǔ sīwéi fāngshì. Zhǐyǒu qīnzì xuéxí wàiyǔ, cáinéng shíxiàn zhēnzhèng de kuà wénhuà jiāoliú.",
                            "vi": "Bất luận công nghệ tiên tiến đến đâu, phía sau ngôn ngữ là văn hóa và tư duy. Chỉ khi tự mình học ngoại ngữ mới thực hiện được giao tiếp liên văn hóa đích thực.",
                        },
                    ]
                },
            },
        ],
        exercise_data={
            "title": "HSK 3.0 Band 4–6 & HSKK Intermediate Assessment",
            "instructions_vi": "Đạt >= 80% để hoàn thành giai đoạn Trung cấp HSK 3.0.",
            "exercise_type": "unit_gatekeeper",
            "skill_focus": "reading",
            "passing_score": 80.0,
        },
        questions=[
            {
                "order_index": 1,
                "question_type": "multiple_choice",
                "skill_tag": "zh_chengyu_idioms",
                "points": 35.0,
                "prompt_json": {
                    "question": "Điền thành ngữ 4 chữ thích hợp: '学习任何一门外语都不可能 _______，必须每天坚持积累词汇和练习口语。'",
                    "options": ["一蹴而就", "画蛇添足", "守株待兔", "井底之蛙"],
                },
                "answer_schema_json": {
                    "correct_answer": "一蹴而就",
                    "explanation_vi": "'一蹴而就' = thành công ngay trong một bước; phủ định '不可能一蹴而就' = không thể một sớm một chiều.",
                    "mistake_type": "vocabulary",
                },
            },
            {
                "order_index": 2,
                "question_type": "multiple_choice",
                "skill_tag": "zh_hsk6_faulty_sentence_analysis",
                "points": 35.0,
                "prompt_json": {
                    "question": "Trong 4 câu sau, câu nào ĐÚNG ngữ pháp (không mắc lỗi 语病)?",
                    "options": [
                        "这次跨文化交流活动，使我们加深了对彼此的了解。",
                        "通过这次跨文化交流活动，使我们加深了对彼此的了解。",
                        "我们已经把那本词典借从图书馆来了。",
                        "他不但会说英语，而且汉语也说得不怎么样。",
                    ],
                },
                "answer_schema_json": {
                    "correct_answer": "这次跨文化交流活动，使我们加深了对彼此的了解。",
                    "explanation_vi": "Dùng đồng thời giới từ '通过……' và động từ gây khiến '使……' sẽ làm câu bị mất chủ ngữ.",
                    "mistake_type": "grammar",
                },
            },
            {
                "order_index": 3,
                "question_type": "multiple_choice",
                "skill_tag": "zh_complex_conjunctions",
                "points": 30.0,
                "prompt_json": {
                    "question": "Hoàn thành câu: '_______ 遇到多么复杂的市场变化，我们团队 _______ 要保持冷静。'",
                    "options": ["无论……都……", "与其……不如……", "既然……那么……", "宁可……也不……"],
                },
                "answer_schema_json": {
                    "correct_answer": "无论……都……",
                    "explanation_vi": "Từ nghi vấn phiếm chỉ '多么' đi cặp với '无论/不管……都……'.",
                    "mistake_type": "grammar",
                },
            },
        ],
    )

    # ==========================================================================
    # LEVEL 5 (HSK3-L7-L9): UNIT 1 - ADVANCED ACADEMIC DISCOURSE & HSKK HIGH
    # ==========================================================================
    u1_hsk79 = await _ensure_course(
        db,
        level_id=level_objs["HSK3-L7-L9"].id,
        slug="zh-hsk3-band7-9-unit-1-advanced-discourse-hskk-high",
        title="Unit 1 (HSK 3.0 Cấp 7–9): Ngôn ngữ Học thuật, Biên phiên dịch & HSKK Cao cấp",
        description="Chinh phục cấp độ cao nhất của HSK 3.0 (11.092 từ vựng): cấu trúc văn viết chính luận, thành ngữ cổ điển và phản biện HSKK Cao cấp.",
        order_index=1,
        is_gatekeeper_required=True,
        estimated_minutes=90,
    )

    await _ensure_lesson_bundle(
        db,
        course_id=u1_hsk79.id,
        lesson_data={
            "slug": "zh-hsk3-b7-9-u1-l1-classical-register-translation-hskk-advanced",
            "title": "Lesson 5.1: Văn phong Học thuật HSK 3.0 Cấp 7–9 & Biện luận HSKK Cao cấp",
            "summary": "Làm chủ từ vựng chính luận cao cấp, cấu trúc nhượng bộ văn viết (固然…然而…) và trả lời phản biện HSKK Cao cấp.",
            "lesson_type": "unit_assessment",
            "order_index": 1,
            "estimated_minutes": 35,
            "passing_threshold": 80,
            "is_gatekeeper": True,
            "xp_reward": 220,
            "skill_tags": ["zh_advanced_academic_register", "zh_chengyu_idioms", "zh_hskk_advanced_debate"],
        },
        contents=[
            {
                "order_index": 1,
                "title": "Từ vựng Học thuật & Chính luận HSK 3.0 Cấp 7–9",
                "content_type": "vocab_spotlight",
                "body_json": {
                    "intro_vi": "Cấp độ 7–9 đòi hỏi khả năng phân tích sắc thái và dùng thành ngữ trang trọng trong bài luận & phiên dịch:",
                    "items": [
                        {
                            "term": "相辅相成",
                            "phonetic": "xiāng fǔ xiāng chéng",
                            "sino_vietnamese": "TƯƠNG PHỤ TƯƠNG THÀNH",
                            "part_of_speech": "thành ngữ (idiom)",
                            "meaning_vi": "bổ trợ lẫn nhau, nương tựa vào nhau để cùng hoàn thiện",
                            "meaning_en": "complement each other",
                            "example_target": "词汇积累与口语实践相辅相成，缺一不可。",
                            "example_phonetic": "Cíhuì jīlěi yǔ kǒuyǔ shíjiàn xiāngfǔ-xiāngchéng, quē yī bù kě.",
                            "example_vi": "Tích lũy từ vựng và thực hành khẩu ngữ bổ trợ lẫn nhau, thiếu một thứ cũng không được.",
                            "hsk3_band": "HSK 3.0 Band 7–9",
                            "hsk2_level": "Vượt chuẩn HSK 2.0 Cấp 6",
                        },
                        {
                            "term": "毋庸置疑",
                            "phonetic": "wú yōng zhì yí",
                            "sino_vietnamese": "VÔ DUNG TRÍ NGHI",
                            "part_of_speech": "thành ngữ (idiom)",
                            "meaning_vi": "không còn gì phải nghi ngờ, hiển nhiên",
                            "meaning_en": "beyond doubt; indisputable",
                            "example_target": "毋庸置疑，跨文化沟通力在人工智能时代愈发关键。",
                            "example_phonetic": "Wúyōng-zhìyí, kuà wénhuà gōutōnglì zài réngōng zhìnéng shídài yùfā guānjiàn.",
                            "example_vi": "Không còn nghi ngờ gì nữa, năng lực giao tiếp liên văn hóa ngày càng then chốt trong kỷ nguyên AI.",
                            "hsk3_band": "HSK 3.0 Band 7–9",
                            "hsk2_level": "Vượt chuẩn HSK 2.0 Cấp 6",
                        },
                    ],
                },
            },
            {
                "order_index": 2,
                "title": "Ngữ pháp Văn viết Cao cấp & Chủ đề HSKK Cao cấp",
                "content_type": "dialogue",
                "body_json": {
                    "lines": [
                        {
                            "speaker": "Chủ đề Biện luận HSKK Cao cấp",
                            "text": "在全球化与本土文化保护之间，城市发展应当如何寻求平衡？",
                            "phonetic": "Zài quánqiúhuà yǔ běntǔ wénhuà bǎohù zhījiān, chéngshì fāzhǎn yīngdāng rúhé xúnqiú pínghéng?",
                            "vi": "Giữa toàn cầu hóa và bảo tồn văn hóa bản địa, sự phát triển đô thị nên tìm kiếm sự cân bằng như thế nào?",
                        },
                        {
                            "speaker": "Diễn đạt Chuẩn HSK 3.0 Cấp 7–9",
                            "text": "现代化进程固然带来了经济活力，然而历史街区的保护亦不容忽视；两者相辅相成，方能塑造城市的独特魅力。",
                            "phonetic": "Xiàndàihuà jìnchéng gùrán dàilái le jīngjì huólì, rán'ér lìshǐ jiēqū de bǎohù yì bù róng hūshì; liǎngzhě xiāngfǔ-xiāngchéng, fāng néng sùzào chéngshì de dútè mèilì.",
                            "vi": "Tiến trình hiện đại hóa tuy mang lại sức sống kinh tế, song việc bảo tồn khu phố cổ cũng không thể xem nhẹ; hai yếu tố bổ trợ lẫn nhau mới tạo nên sức hút riêng cho đô thị.",
                        },
                    ]
                },
            },
        ],
        exercise_data={
            "title": "HSK 3.0 Band 7–9 & HSKK Advanced Mastery Check",
            "instructions_vi": "Hoàn thành bài đánh giá cấp độ cao nhất HSK 3.0 (Đạt >= 80%).",
            "exercise_type": "unit_gatekeeper",
            "skill_focus": "reading",
            "passing_score": 80.0,
        },
        questions=[
            {
                "order_index": 1,
                "question_type": "multiple_choice",
                "skill_tag": "zh_advanced_academic_register",
                "points": 35.0,
                "prompt_json": {
                    "question": "Trong văn phong chính luận HSK 7–9, cặp liên từ trang trọng nào thay thế cho '虽然……，但是……'?",
                    "options": ["固然……，然而……", "不但……，而且……", "既然……，就……", "与其……，不如……"],
                },
                "answer_schema_json": {
                    "correct_answer": "固然……，然而……",
                    "explanation_vi": "'固然……，然而……' (Tuy rằng... song...) là cặp liên từ nhượng bộ chuẩn văn viết học thuật và chính luận.",
                    "mistake_type": "grammar",
                },
            },
            {
                "order_index": 2,
                "question_type": "multiple_choice",
                "skill_tag": "zh_chengyu_idioms",
                "points": 35.0,
                "prompt_json": {
                    "question": "Chọn thành ngữ phù hợp nhất: '理论研究与临床实践 _______，共同推动了现代医学的进步。'",
                    "options": ["相辅相成", "南辕北辙", "刻舟求剑", "掩耳盗铃"],
                },
                "answer_schema_json": {
                    "correct_answer": "相辅相成",
                    "explanation_vi": "'相辅相成' = bổ trợ lẫn nhau cùng phát triển, khớp hoàn toàn với '共同推动' (cùng nhau thúc đẩy).",
                    "mistake_type": "vocabulary",
                },
            },
            {
                "order_index": 3,
                "question_type": "multiple_choice",
                "skill_tag": "zh_hskk_advanced_debate",
                "points": 30.0,
                "prompt_json": {
                    "question": "Khi phản biện trong HSKK Cao cấp với nghĩa 'Hiển nhiên / Không cần bàn cãi rằng...', thành ngữ nào chuẩn xác nhất?",
                    "options": ["毋庸置疑", "半途而废", "因噎废食", "望梅止渴"],
                },
                "answer_schema_json": {
                    "correct_answer": "毋庸置疑",
                    "explanation_vi": "'毋庸置疑' (wúyōng-zhìyí) = không còn gì phải nghi ngờ, thường đặt đầu câu khẳng định luận điểm trong HSKK Cao cấp.",
                    "mistake_type": "speaking",
                },
            },
        ],
    )


async def _seed_chinese_vocabulary(db: AsyncSession) -> list[Vocabulary]:
    # Seed Canonical Chinese Vocabulary for FSRS (idempotent by language_code + term)
    zh_vocab_specs = [
        {
            "language_code": "zh",
            "term": "你好",
            "phonetic": "nǐ hǎo",
            "sino_vietnamese": "NHĨ HẢO",
            "part_of_speech": "interjection",
            "meaning_vi": "Xin chào",
            "meaning_en": "Hello; Hi",
            "example_target": "你好，很高兴认识你！",
            "example_phonetic": "Nǐ hǎo, hěn gāoxìng rènshi nǐ!",
            "example_vi": "Xin chào, rất vui được làm quen với bạn!",
            "level_tag": "PINYIN",
            "hsk2_level_tag": "HSK2-1",
            "metadata_json": {
                "tone_sandhi": "Đọc thực tế là 'ní hǎo' (Biến điệu 3+3 -> 2+3)",
                "strokes": {"你": 7, "好": 6},
                "hsk3_band": "HSK 3.0 Band 1",
            },
        },
        {
            "language_code": "zh",
            "term": "学习",
            "phonetic": "xué xí",
            "sino_vietnamese": "HỌC TẬP",
            "part_of_speech": "verb",
            "meaning_vi": "học, học tập, nghiên cứu",
            "meaning_en": "to study; to learn",
            "example_target": "我今天在家学习汉语。",
            "example_phonetic": "Wǒ jīntiān zài jiā xuéxí Hànyǔ.",
            "example_vi": "Hôm nay tôi học tiếng Trung ở nhà.",
            "level_tag": "HSK3-L1",
            "hsk2_level_tag": "HSK2-1",
            "metadata_json": {
                "strokes": {"学": 8, "习": 3},
                "radical": "子 (Tử)",
                "hsk3_band": "HSK 3.0 Band 1",
            },
        },
        {
            "language_code": "zh",
            "term": "准备",
            "phonetic": "zhǔn bèi",
            "sino_vietnamese": "CHUẨN BỊ",
            "part_of_speech": "verb",
            "meaning_vi": "chuẩn bị, sẵn sàng",
            "meaning_en": "to prepare; to get ready",
            "example_target": "我已经准备好参加HSK三级考试了。",
            "example_phonetic": "Wǒ yǐjīng zhǔnbèi hǎo cānjiā HSK sānjí kǎoshì le.",
            "example_vi": "Tôi đã chuẩn bị sẵn sàng tham gia kỳ thi HSK cấp 3 rồi.",
            "level_tag": "HSK3-L1",
            "hsk2_level_tag": "HSK2-2",
            "metadata_json": {
                "strokes": {"准": 10, "备": 8},
                "standard_diff_note": "Thuộc HSK 3.0 Cấp 1 nhưng ở hệ HSK 2.0 cũ thuộc Cấp 2.",
                "hsk3_band": "HSK 3.0 Band 1",
            },
        },
        {
            "language_code": "zh",
            "term": "方便",
            "phonetic": "fāng biàn",
            "sino_vietnamese": "PHƯƠNG TIỆN",
            "part_of_speech": "adjective",
            "meaning_vi": "tiện lợi, thuận tiện",
            "meaning_en": "convenient",
            "example_target": "坐高铁比坐飞机方便得多。",
            "example_phonetic": "Zuò gāotiě bǐ zuò fēijī fāngbiàn de duō.",
            "example_vi": "Đi tàu cao tốc tiện lợi hơn đi máy bay nhiều.",
            "level_tag": "HSK3-L2",
            "hsk2_level_tag": "HSK2-3",
            "metadata_json": {"strokes": {"方": 4, "便": 9}, "hsk3_band": "HSK 3.0 Band 2"},
        },
        {
            "language_code": "zh",
            "term": "流利",
            "phonetic": "liú lì",
            "sino_vietnamese": "LƯU LỢI",
            "part_of_speech": "adjective",
            "meaning_vi": "lưu loát, trôi chảy",
            "meaning_en": "fluent; smooth",
            "example_target": "只有每天练习，才能把汉语说得流利。",
            "example_phonetic": "Zhǐyǒu měitiān liànxí, cáinéng bǎ Hànyǔ shuō de liúlì.",
            "example_vi": "Chỉ có luyện tập mỗi ngày mới có thể nói tiếng Trung lưu loát.",
            "level_tag": "HSK3-L3",
            "hsk2_level_tag": "HSK2-4",
            "metadata_json": {"strokes": {"流": 10, "利": 7}, "hsk3_band": "HSK 3.0 Band 3"},
        },
        {
            "language_code": "zh",
            "term": "一蹴而就",
            "phonetic": "yí cù ér jiù",
            "sino_vietnamese": "NHẤT TÚC NHI TỰU",
            "part_of_speech": "idiom",
            "meaning_vi": "thành công ngay lập tức, một bước lên mây",
            "meaning_en": "accomplish in one move; succeed overnight",
            "example_target": "学习外语不可能一蹴而就。",
            "example_phonetic": "Xuéxí wàiyǔ bù kěnéng yícù'érjiù.",
            "example_vi": "Học ngoại ngữ không thể một sớm một chiều mà thành công ngay được.",
            "level_tag": "HSK3-L4-L6",
            "hsk2_level_tag": "HSK2-6",
            "metadata_json": {"hsk3_band": "HSK 3.0 Band 5–6"},
        },
        {
            "language_code": "zh",
            "term": "相辅相成",
            "phonetic": "xiāng fǔ xiāng chéng",
            "sino_vietnamese": "TƯƠNG PHỤ TƯƠNG THÀNH",
            "part_of_speech": "idiom",
            "meaning_vi": "bổ trợ lẫn nhau, nương tựa nhau cùng hoàn thiện",
            "meaning_en": "complement each other",
            "example_target": "理论与实践相辅相成。",
            "example_phonetic": "Lǐlùn yǔ shíjiàn xiāngfǔ-xiāngchéng.",
            "example_vi": "Lý thuyết và thực tiễn bổ trợ lẫn nhau.",
            "level_tag": "HSK3-L7-L9",
            "hsk2_level_tag": "HSK3-Advanced",
            "metadata_json": {"hsk3_band": "HSK 3.0 Band 7–9"},
        },
    ]

    existing_vocab_by_term = {
        v.term: v
        for v in (
            await db.execute(select(Vocabulary).where(Vocabulary.language_code == "zh"))
        )
        .scalars()
        .all()
    }
    zh_vocab_list: list[Vocabulary] = []
    for spec in zh_vocab_specs:
        if spec["term"] in existing_vocab_by_term:
            zh_vocab_list.append(existing_vocab_by_term[spec["term"]])
        else:
            v = Vocabulary(**spec)
            db.add(v)
            zh_vocab_list.append(v)
    await db.flush()
    return zh_vocab_list
