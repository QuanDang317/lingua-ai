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


async def _ensure_course(
    db: AsyncSession,
    *,
    level_id,
    slug: str,
    title: str,
    description: str,
    order_index: int,
    is_gatekeeper_required: bool = True,
    estimated_minutes: int = 60,
) -> Course:
    existing = (
        await db.execute(select(Course).where(Course.slug == slug))
    ).scalar_one_or_none()
    if existing is not None:
        return existing
    course = Course(
        level_id=level_id,
        slug=slug,
        title=title,
        description=description,
        order_index=order_index,
        is_gatekeeper_required=is_gatekeeper_required,
        estimated_minutes=estimated_minutes,
    )
    db.add(course)
    await db.flush()
    return course


async def _ensure_lesson_bundle(
    db: AsyncSession,
    *,
    course_id,
    lesson_data: dict,
    contents: list[dict],
    exercise_data: dict,
    questions: list[dict],
) -> Lesson:
    existing = (
        await db.execute(select(Lesson).where(Lesson.slug == lesson_data["slug"]))
    ).scalar_one_or_none()
    if existing is not None:
        return existing

    lesson = Lesson(course_id=course_id, **lesson_data)
    db.add(lesson)
    await db.flush()

    db.add_all([LessonContent(lesson_id=lesson.id, **c) for c in contents])

    ex = Exercise(lesson_id=lesson.id, **exercise_data)
    db.add(ex)
    await db.flush()

    db.add_all([ExerciseQuestion(exercise_id=ex.id, **q) for q in questions])
    await db.flush()
    return lesson


async def seed_english_curriculum(db: AsyncSession) -> list[Vocabulary]:
    """Seed comprehensive English CEFR (A1 -> C2) roadmap, lessons, exercises, and FSRS vocabulary."""
    en_path = (
        await db.execute(
            select(LearningPath).where(LearningPath.slug == "en-cefr-mastery-path")
        )
    ).scalar_one_or_none()
    if en_path is None:
        en_path = LearningPath(
            language_code="en",
            slug="en-cefr-mastery-path",
            title="General English & Academic Mastery (CEFR A1 → C2 + IELTS/TOEIC)",
            description=(
                "Lộ trình Tiếng Anh tuần tự toàn diện từ mất gốc (A1) đến thành thạo bản xứ (C2), "
                "tích hợp ngữ âm IPA, nối âm thực tế và chuẩn đầu ra TOEIC 4 kỹ năng & IELTS Academic."
            ),
            path_type="general_cefr",
            is_sequential=True,
            metadata_json={
                "standards": ["CEFR A1-C2", "IELTS Academic & General 4.0-8.5+", "TOEIC 4 Skills"],
                "gatekeeper_rule": "Bắt buộc đạt >= 80% tại bài Unit/Level Assessment để mở khóa cấp độ kế tiếp.",
            },
        )
        db.add(en_path)
        await db.flush()

    # Define all 6 sequential CEFR levels
    levels_meta = [
        (
            1,
            "A1",
            "Beginner (CEFR A1)",
            "Nền tảng Giao tiếp, Ngữ âm IPA & Phản xạ Câu cơ bản",
            "Xây dựng 600+ từ vựng cốt lõi, làm chủ thì Hiện tại đơn, Hiện tại tiếp diễn, quy tắc nối âm cơ bản và giao tiếp hàng ngày.",
            "CEFR A1 (TOEIC 120–220)",
        ),
        (
            2,
            "A2",
            "Elementary (CEFR A2)",
            "Mở rộng Tình huống Đời sống, Quá khứ & Tương lai",
            "Làm chủ thì Quá khứ đơn, Hiện tại hoàn thành nền tảng, so sánh hơn/nhất và mô tả trải nghiệm cá nhân.",
            "CEFR A2 (IELTS 3.5–4.0 / TOEIC 225–545)",
        ),
        (
            3,
            "B1",
            "Intermediate (CEFR B1)",
            "Giao tiếp Độc lập, Công việc & Tư duy Đoạn văn",
            "Phát triển khả năng tranh luận, câu điều kiện, mệnh đề quan hệ và chuẩn bị nền tảng IELTS Speaking Part 2 / TOEIC Part 3-4.",
            "CEFR B1 (IELTS 4.5–5.0 / TOEIC 550–780)",
        ),
        (
            4,
            "B2",
            "Upper Intermediate (CEFR B2)",
            "Tiếng Anh Học thuật & Thương mại Chuyên sâu",
            "Diễn đạt lưu loát các chủ đề trừu tượng, đảo ngữ, câu bị động nâng cao và viết bài luận IELTS Task 2 chuẩn cấu trúc.",
            "CEFR B2 (IELTS 5.5–6.5 / TOEIC 785–940)",
        ),
        (
            5,
            "C1",
            "Advanced (CEFR C1)",
            "Làm chủ Ngôn ngữ Học thuật, Collocations & Idiomatic Nuances",
            "Sử dụng ngôn ngữ linh hoạt trong môi trường học thuật và đàm phán quốc tế với độ chính xác ngữ âm cao.",
            "CEFR C1 (IELTS 7.0–8.0 / TOEIC 945–990)",
        ),
        (
            6,
            "C2",
            "Proficiency (CEFR C2)",
            "Thành thạo Tương đương Người Bản xứ Có Học vấn",
            "Thấu hiểu mọi sắc thái tu từ, ẩn dụ văn hóa và phản biện chuyên sâu ở tốc độ bản xứ.",
            "CEFR C2 (IELTS 8.5–9.0)",
        ),
    ]

    existing_levels = {
        lv.code: lv
        for lv in (
            await db.execute(
                select(ProficiencyLevel).where(ProficiencyLevel.learning_path_id == en_path.id)
            )
        )
        .scalars()
        .all()
    }
    level_objs: dict[str, ProficiencyLevel] = dict(existing_levels)
    for order_idx, code, title, subtitle, desc, cefr_eq in levels_meta:
        if code in level_objs:
            continue
        lvl = ProficiencyLevel(
            learning_path_id=en_path.id,
            code=code,
            title=title,
            subtitle=subtitle,
            description=desc,
            order_index=order_idx,
            passing_score_percent=80,
            cefr_equivalent=cefr_eq,
            standard_comparison_json={
                "cefr_band": code,
                "benchmark": cefr_eq,
                "required_skills": ["Vocabulary", "Grammar", "Listening", "Speaking", "Reading", "Writing"],
            },
        )
        db.add(lvl)
        level_objs[code] = lvl
    await db.flush()

    existing_u1_a1 = (
        await db.execute(
            select(Course).where(Course.slug == "en-a1-unit-1-identity-daily-routines")
        )
    ).scalar_one_or_none()
    if existing_u1_a1 is None:
        await _seed_english_a1_a2(db, level_objs)

    await _seed_english_b1_to_c2(db, level_objs)
    return await _seed_english_vocabulary(db)


async def _seed_english_a1_a2(
    db: AsyncSession, level_objs: dict[str, ProficiencyLevel]
) -> None:
    # --- LEVEL A1: UNIT 1 ---
    u1_a1 = Course(
        level_id=level_objs["A1"].id,
        slug="en-a1-unit-1-identity-daily-routines",
        title="Unit 1: Personal Identity, Daily Routines & Connected Speech",
        description="Làm chủ từ vựng giới thiệu bản thân, ngữ pháp Hiện tại đơn (Present Simple), hòa hợp Chủ ngữ - Động từ và kỹ năng nghe nối âm tiếng Anh.",
        order_index=1,
        is_gatekeeper_required=True,
        estimated_minutes=60,
    )
    db.add(u1_a1)
    await db.flush()

    # Lesson 1.1: Vocabulary & IPA
    l1_vocab = Lesson(
        course_id=u1_a1.id,
        slug="en-a1-u1-l1-vocabulary-routines",
        title="Lesson 1.1: Daily Routines & Professional Identity (Vocabulary & IPA)",
        summary="Học 15 từ/cụm từ cốt lõi về lịch trình hàng ngày và công việc kèm phiên âm IPA chuẩn Anh-Mỹ.",
        lesson_type="vocabulary",
        order_index=1,
        estimated_minutes=15,
        passing_threshold=80,
        is_gatekeeper=False,
        xp_reward=50,
        skill_tags=["en_daily_routines", "en_present_simple"],
    )
    db.add(l1_vocab)
    await db.flush()

    db.add_all(
        [
            LessonContent(
                lesson_id=l1_vocab.id,
                order_index=1,
                title="Cụm động từ cố định (Collocations) về Lịch trình Hàng ngày",
                content_type="vocab_spotlight",
                body_json={
                    "intro_vi": "Thay vì học từng từ rời rạc, hãy học theo cụm từ cố định (Collocations) kèm trọng âm IPA để nói tự nhiên như người bản xứ:",
                    "items": [
                        {
                            "term": "commute to work",
                            "phonetic": "/kəˈmjuːt tuː wɜːrk/",
                            "part_of_speech": "verb phrase",
                            "meaning_vi": "đi lại giữa nhà và nơi làm việc",
                            "meaning_en": "travel regularly between home and workplace",
                            "example_target": "I usually commute to work by subway at 7:30 AM.",
                            "example_vi": "Tôi thường đi làm bằng tàu điện ngầm lúc 7:30 sáng.",
                        },
                        {
                            "term": "schedule a meeting",
                            "phonetic": "/ˈskedʒ.uːl ə ˈmiː.tɪŋ/",
                            "part_of_speech": "verb phrase",
                            "meaning_vi": "lên lịch một cuộc họp",
                            "meaning_en": "arrange a time for a formal discussion",
                            "example_target": "She always schedules a team meeting on Monday mornings.",
                            "example_vi": "Cô ấy luôn lên lịch họp nhóm vào các buổi sáng thứ Hai.",
                        },
                        {
                            "term": "stick to a routine",
                            "phonetic": "/stɪk tuː ə ruːˈtiːn/",
                            "part_of_speech": "idiomatic phrase",
                            "meaning_vi": "duy trì thói quen/lịch trình cố định",
                            "meaning_en": "continue doing a regular sequence of actions",
                            "example_target": "Sticking to a morning routine helps me stay productive.",
                            "example_vi": "Duy trì thói quen buổi sáng giúp tôi làm việc hiệu quả.",
                        },
                    ],
                },
            ),
            LessonContent(
                lesson_id=l1_vocab.id,
                order_index=2,
                title="Hội thoại Mẫu: Buổi sáng tại Văn phòng Quốc tế",
                content_type="dialogue",
                body_json={
                    "lines": [
                        {
                            "speaker": "Alex (Native Tutor)",
                            "text": "Good morning, Minh! How long does your morning commute usually take?",
                            "phonetic": "/ɡʊd ˈmɔːr.nɪŋ mɪn | haʊ lɔːŋ dʌz jʊr ˈmɔːr.nɪŋ kəˈmjuːt ˈjuː.ʒu.ə.li teɪk/",
                            "vi": "Chào buổi sáng, Minh! Quãng đường đi làm buổi sáng của bạn thường mất bao lâu?",
                        },
                        {
                            "speaker": "Minh (Learner)",
                            "text": "It takes about twenty minutes by metro. I always arrive before 8:30 AM.",
                            "phonetic": "/ɪt teɪks əˈbaʊt ˈtwen.t̬i ˈmɪn.ɪts baɪ ˈmet.roʊ | aɪ ˈɔːl.weɪz əˈraɪv bɪˈfɔːr eɪt ˈθɜːr.t̬i/",
                            "vi": "Mất khoảng 20 phút đi tàu điện. Tôi luôn đến trước 8 giờ 30 sáng.",
                        },
                    ]
                },
            ),
        ]
    )

    ex_l1 = Exercise(
        lesson_id=l1_vocab.id,
        title="Practice: Daily Routine Collocations & Usage",
        instructions_vi="Hoàn thành các câu hỏi dưới đây (Đạt >= 80% để mở khóa Bài 1.2).",
        exercise_type="practice",
        skill_focus="vocabulary",
        passing_score=80.0,
    )
    db.add(ex_l1)
    await db.flush()
    db.add_all(
        [
            ExerciseQuestion(
                exercise_id=ex_l1.id,
                order_index=1,
                question_type="multiple_choice",
                skill_tag="en_daily_routines",
                points=50.0,
                prompt_json={
                    "question": "Which verb best completes the collocation: 'I ___ to work by metro every day because traffic is heavy.'",
                    "options": ["commute", "voyage", "wander", "migrate"],
                },
                answer_schema_json={
                    "correct_answer": "commute",
                    "explanation_vi": "'Commute to work' là cụm từ chuẩn chỉ việc đi lại hàng ngày giữa nhà và nơi làm việc.",
                    "mistake_type": "vocabulary",
                },
            ),
            ExerciseQuestion(
                exercise_id=ex_l1.id,
                order_index=2,
                question_type="multiple_choice",
                skill_tag="en_present_simple",
                points=50.0,
                prompt_json={
                    "question": "Choose the grammatically correct sentence:",
                    "options": [
                        "My manager schedule a briefing every Friday.",
                        "My manager schedules a briefing every Friday.",
                        "My manager is schedule a briefing every Friday.",
                        "My manager scheduling a briefing every Friday.",
                    ],
                },
                answer_schema_json={
                    "correct_answer": "My manager schedules a briefing every Friday.",
                    "explanation_vi": "Chủ ngữ 'My manager' là ngôi thứ 3 số ít + trạng từ lặp lại 'every Friday' -> động từ phải thêm '-s' ('schedules').",
                    "mistake_type": "grammar",
                },
            ),
        ]
    )

    # Lesson 1.2: Grammar & Connected Speech
    l2_grammar = Lesson(
        course_id=u1_a1.id,
        slug="en-a1-u1-l2-grammar-connected-speech",
        title="Lesson 1.2: Present Simple, Subject-Verb Agreement & Connected Speech",
        summary="Nắm vững quy tắc chia động từ Hiện tại đơn, đại từ bất định (Everyone/Someone) và quy tắc nối âm phụ âm - nguyên âm khi nghe nói.",
        lesson_type="grammar",
        order_index=2,
        estimated_minutes=20,
        passing_threshold=80,
        is_gatekeeper=False,
        xp_reward=60,
        skill_tags=["en_present_simple", "en_subject_verb_agreement", "en_connected_speech"],
    )
    db.add(l2_grammar)
    await db.flush()

    db.add_all(
        [
            LessonContent(
                lesson_id=l2_grammar.id,
                order_index=1,
                title="Cấu trúc Ngữ pháp Trọng tâm: Present Simple & Subject-Verb Agreement",
                content_type="grammar_note",
                body_json={
                    "rules": [
                        {
                            "heading": "1. Ngôi thứ 3 số ít (He / She / It / Singular Noun)",
                            "formula": "S (He/She/It) + V-s/es | Negative: S + does not (doesn't) + V_inf",
                            "explanation_vi": "Lỗi phổ biến nhất của người Việt khi nói là quên phát âm âm đuôi /-s/, /-z/, /-ɪz/ hoặc vẫn giữ '-s' sau 'doesn't'.",
                            "examples": [
                                "✅ She works in fintech. / ❌ She work in fintech.",
                                "✅ He doesn't take the bus. / ❌ He doesn't takes the bus.",
                            ],
                        },
                        {
                            "heading": "2. Đại từ bất định (Everyone, Someone, Nobody, Each)",
                            "formula": "Everyone / Somebody / Nobody + Singular Verb (V-s/es)",
                            "explanation_vi": "Dù mang nghĩa 'mọi người', trong ngữ pháp tiếng Anh 'Everyone / Everybody' luôn đi với động từ chia số ít.",
                            "examples": [
                                "✅ Everyone in our class speaks English clearly.",
                            ],
                        },
                        {
                            "heading": "3. Kỹ thuật Nghe Nối âm (Connected Speech: Consonant + Vowel)",
                            "formula": "Consonant End + Vowel Start -> Linked Syllable",
                            "explanation_vi": "Khi từ trước kết thúc bằng phụ âm và từ sau bắt đầu bằng nguyên âm, người bản xứ đọc nối liền mạch: 'pick it up' -> /pɪ.kɪ.tʌp/, 'work at eight' -> /wɜːr.kə.teɪt/.",
                            "examples": [
                                "🔊 'check it out' -> /tʃe.kɪ.taʊt/",
                                "🔊 'an hour ago' -> /ə.naʊə.rə.ɡoʊ/",
                            ],
                        },
                    ]
                },
            )
        ]
    )

    ex_l2 = Exercise(
        lesson_id=l2_grammar.id,
        title="Practice: Subject-Verb Agreement & Connected Speech",
        instructions_vi="Trả lời đúng tối thiểu 80% để mở khóa Bài Kiểm tra Đánh giá Unit 1 (Gatekeeper Assessment).",
        exercise_type="practice",
        skill_focus="grammar",
        passing_score=80.0,
    )
    db.add(ex_l2)
    await db.flush()
    db.add_all(
        [
            ExerciseQuestion(
                exercise_id=ex_l2.id,
                order_index=1,
                question_type="multiple_choice",
                skill_tag="en_subject_verb_agreement",
                points=35.0,
                prompt_json={
                    "question": "Everyone in the engineering department ___ the daily stand-up at 9:00 AM.",
                    "options": ["attend", "attends", "attending", "are attending"],
                },
                answer_schema_json={
                    "correct_answer": "attends",
                    "explanation_vi": "'Everyone' là chủ ngữ số ít nên động từ ở thì hiện tại đơn phải thêm '-s' ('attends').",
                    "mistake_type": "grammar",
                },
            ),
            ExerciseQuestion(
                exercise_id=ex_l2.id,
                order_index=2,
                question_type="multiple_choice",
                skill_tag="en_present_simple",
                points=35.0,
                prompt_json={
                    "question": "Select the correct negative sentence:",
                    "options": [
                        "David doesn't works on weekends.",
                        "David don't work on weekends.",
                        "David doesn't work on weekends.",
                        "David not work on weekends.",
                    ],
                },
                answer_schema_json={
                    "correct_answer": "David doesn't work on weekends.",
                    "explanation_vi": "Sau trợ động từ 'doesn't', động từ chính 'work' bắt buộc ở dạng nguyên mẫu không 'to' và không '-s'.",
                    "mistake_type": "grammar",
                },
            ),
            ExerciseQuestion(
                exercise_id=ex_l2.id,
                order_index=3,
                question_type="multiple_choice",
                skill_tag="en_connected_speech",
                points=30.0,
                prompt_json={
                    "question": "Trong giao tiếp tự nhiên, cụm từ 'pick it up' được nối âm (Consonant-to-Vowel linking) như thế nào?",
                    "options": [
                        "/pɪ.kɪ.tʌp/ (nối âm /k/ sang /ɪ/ và /t/ sang /ʌ/)",
                        "/pɪk ɪt ʌp/ (ngắt quãng hoàn toàn giữa 3 từ)",
                        "/pɪ.ʌp/ (nuốt hoàn toàn từ 'it')",
                        "/pɪk.tʌp/",
                    ],
                },
                answer_schema_json={
                    "correct_answer": "/pɪ.kɪ.tʌp/ (nối âm /k/ sang /ɪ/ và /t/ sang /ʌ/)",
                    "explanation_vi": "Phụ âm cuối /k/ của 'pick' nối với nguyên âm /ɪ/ của 'it', và phụ âm /t/ nối với nguyên âm /ʌ/ của 'up'.",
                    "diagnostic_tip_vi": "Nhận diện nối âm giúp bạn tăng ngay 25% khả năng nghe hiểu TOEIC Part 1-2 và IELTS Listening.",
                    "mistake_type": "listening_decoding",
                },
            ),
        ]
    )

    # Lesson 1.3: UNIT 1 GATEKEEPER ASSESSMENT
    l3_gate = Lesson(
        course_id=u1_a1.id,
        slug="en-a1-u1-l3-unit-gatekeeper-assessment",
        title="Lesson 1.3: Unit 1 Gatekeeper Assessment (Mở khóa Level A2)",
        summary="Bài kiểm tra tổng hợp Từ vựng, Ngữ pháp Hiện tại đơn, Hòa hợp S-V và Nghe nối âm. Bắt buộc đạt >= 80% để mở khóa cấp độ tiếp theo.",
        lesson_type="unit_assessment",
        order_index=3,
        estimated_minutes=15,
        passing_threshold=80,
        is_gatekeeper=True,
        xp_reward=120,
        skill_tags=[
            "en_present_simple",
            "en_subject_verb_agreement",
            "en_connected_speech",
            "en_daily_routines",
        ],
    )
    db.add(l3_gate)
    await db.flush()

    db.add(
        LessonContent(
            lesson_id=l3_gate.id,
            order_index=1,
            title="Quy chế Bài kiểm tra Mở khóa Cấp độ (Sequential Gatekeeper)",
            content_type="theory",
            body_json={
                "overview_vi": (
                    "Đây là bài đánh giá năng lực cuối Unit 1. Bạn cần đạt tối thiểu 80% để mở khóa Level A2. "
                    "Nếu đạt dưới 80%, AI Tutor sẽ chẩn đoán chính xác các skill_tags bạn bị hổng, lưu vào Sổ cái lỗi sai "
                    "(Structured Mistake Ledger) và sinh ngay Bài tập Bổ trợ (Remedial Exercises) để bạn ôn luyện."
                )
            },
        )
    )

    ex_gate = Exercise(
        lesson_id=l3_gate.id,
        title="Unit 1 Gatekeeper Assessment (Pass Threshold: 80%)",
        instructions_vi="Hoàn thành 4 câu hỏi đánh giá toàn diện. Đạt >= 80% để mở khóa Level A2.",
        exercise_type="unit_gatekeeper",
        skill_focus="grammar",
        time_limit_seconds=600,
        passing_score=80.0,
    )
    db.add(ex_gate)
    await db.flush()
    db.add_all(
        [
            ExerciseQuestion(
                exercise_id=ex_gate.id,
                order_index=1,
                question_type="multiple_choice",
                skill_tag="en_present_simple",
                points=25.0,
                prompt_json={
                    "question": "How often ___ your team leader review the project roadmap?",
                    "options": ["do", "does", "is", "are"],
                },
                answer_schema_json={
                    "correct_answer": "does",
                    "explanation_vi": "Chủ ngữ 'your team leader' là ngôi thứ 3 số ít và động từ chính là 'review' (nguyên mẫu) nên dùng trợ động từ 'does'.",
                    "mistake_type": "grammar",
                },
            ),
            ExerciseQuestion(
                exercise_id=ex_gate.id,
                order_index=2,
                question_type="multiple_choice",
                skill_tag="en_subject_verb_agreement",
                points=25.0,
                prompt_json={
                    "question": "Nobody in the conference room ___ the answer to that technical question.",
                    "options": ["know", "knows", "knowing", "are knowing"],
                },
                answer_schema_json={
                    "correct_answer": "knows",
                    "explanation_vi": "Đại từ bất định 'Nobody' luôn đi với động từ chia ngôi thứ 3 số ít ('knows').",
                    "mistake_type": "grammar",
                },
            ),
            ExerciseQuestion(
                exercise_id=ex_gate.id,
                order_index=3,
                question_type="multiple_choice",
                skill_tag="en_connected_speech",
                points=25.0,
                prompt_json={
                    "question": "Khi nghe câu 'She works in an office', cụm 'in an office' nối âm tự nhiên thành:",
                    "options": [
                        "/ɪ.nə.ˈnɒf.ɪs/",
                        "/ɪn ʌn ˈɒf.ɪs/",
                        "/ɪn.ˈɒf.ɪs/",
                        "/ɪ.ˈnɒf/",
                    ],
                },
                answer_schema_json={
                    "correct_answer": "/ɪ.nə.ˈnɒf.ɪs/",
                    "explanation_vi": "Âm /n/ của 'in' nối sang /ə/ của 'an', và âm /n/ của 'an' nối sang /ɒ/ của 'office' tạo thành chuỗi mượt mà /ɪ.nə.ˈnɒf.ɪs/.",
                    "mistake_type": "listening_decoding",
                },
            ),
            ExerciseQuestion(
                exercise_id=ex_gate.id,
                order_index=4,
                question_type="multiple_choice",
                skill_tag="en_daily_routines",
                points=25.0,
                prompt_json={
                    "question": "Choose the most natural phrase: 'Even when working remotely, I try to ___ a strict schedule.'",
                    "options": ["stick to", "glue on", "paste with", "catch up"],
                },
                answer_schema_json={
                    "correct_answer": "stick to",
                    "explanation_vi": "'Stick to a schedule / routine' nghĩa là kiên trì tuân thủ một lịch trình hoặc thói quen.",
                    "mistake_type": "vocabulary",
                },
            ),
        ]
    )

    # --- LEVEL A2: UNIT 1 (Initially Locked until A1 Gatekeeper is passed) ---
    u1_a2 = Course(
        level_id=level_objs["A2"].id,
        slug="en-a2-unit-1-past-experiences-storytelling",
        title="Unit 1 (A2): Past Experiences, Irregular Verbs & IELTS Part 1 Storytelling",
        description="Làm chủ thì Quá khứ đơn (Past Simple), phát âm đuôi -ed (/t/, /d/, /ɪd/) và kỹ năng kể lại trải nghiệm cá nhân.",
        order_index=1,
        is_gatekeeper_required=True,
        estimated_minutes=60,
    )
    db.add(u1_a2)
    await db.flush()

    l1_a2 = Lesson(
        course_id=u1_a2.id,
        slug="en-a2-u1-l1-past-simple-ed-pronunciation",
        title="Lesson 2.1: Past Simple Mastery & -ed Ending Pronunciation (/t/, /d/, /ɪd/)",
        summary="Tránh lỗi quên chia động từ quá khứ khi nói và phát âm chuẩn 3 cách đọc đuôi -ed.",
        lesson_type="grammar",
        order_index=1,
        estimated_minutes=20,
        passing_threshold=80,
        is_gatekeeper=True,
        xp_reward=80,
        skill_tags=["en_past_simple"],
    )
    db.add(l1_a2)
    await db.flush()

    db.add(
        LessonContent(
            lesson_id=l1_a2.id,
            order_index=1,
            title="Quy tắc Thì Quá khứ đơn & 3 cách phát âm đuôi -ed",
            content_type="grammar_note",
            body_json={
                "rules": [
                    {
                        "heading": "1. Động từ Bất quy tắc (Irregular Verbs) trong Giao tiếp",
                        "formula": "Yesterday / Last week / In 2025 + S + V2/V-ed",
                        "explanation_vi": "Khi nói tiếng Anh phản xạ nhanh, người học rất hay giữ nguyên động từ hiện tại ('Yesterday I go...'). Hãy tập phản xạ bật ngay dạng quá khứ ('Yesterday I went...').",
                        "examples": [
                            "go -> went | take -> took | buy -> bought | think -> thought",
                        ],
                    }
                ]
            },
        )
    )

    ex_a2 = Exercise(
        lesson_id=l1_a2.id,
        title="A2 Gatekeeper Check: Past Simple & Irregular Verbs",
        instructions_vi="Hoàn thành bài tập Quá khứ đơn.",
        exercise_type="unit_gatekeeper",
        skill_focus="grammar",
        passing_score=80.0,
    )
    db.add(ex_a2)
    await db.flush()
    db.add(
        ExerciseQuestion(
            exercise_id=ex_a2.id,
            order_index=1,
            question_type="multiple_choice",
            skill_tag="en_past_simple",
            points=100.0,
            prompt_json={
                "question": "Last night, I ___ a 15-minute live speaking session with the AI Tutor.",
                "options": ["complete", "completed", "completing", "has completed"],
            },
            answer_schema_json={
                "correct_answer": "completed",
                "explanation_vi": "Có mốc thời gian quá khứ xác định 'Last night' nên dùng Past Simple ('completed').",
                "mistake_type": "grammar",
            },
        )
    )

async def _seed_english_b1_to_c2(
    db: AsyncSession, level_objs: dict[str, ProficiencyLevel]
) -> None:
    # --- LEVEL B1: UNIT 1 ---
    u1_b1 = await _ensure_course(
        db,
        level_id=level_objs["B1"].id,
        slug="en-b1-unit-1-independent-communication-ielts-toeic",
        title="Unit 1 (B1): Tense Contrast, Workplace Collocations & IELTS/TOEIC Foundations",
        description="Phân biệt chính xác Hiện tại hoàn thành vs. Quá khứ đơn, câu điều kiện loại 1–2, mệnh đề quan hệ và từ vựng công sở TOEIC Part 5–6.",
        order_index=1,
        is_gatekeeper_required=True,
        estimated_minutes=65,
    )

    await _ensure_lesson_bundle(
        db,
        course_id=u1_b1.id,
        lesson_data={
            "slug": "en-b1-u1-l1-present-perfect-vs-past-simple",
            "title": "Lesson 3.1: Present Perfect vs. Past Simple & Workplace Reporting",
            "summary": "Chấm dứt lỗi nhầm lẫn 'since/for' với 'yesterday/in 2021', kết hợp từ vựng báo cáo công việc chuẩn TOEIC.",
            "lesson_type": "grammar",
            "order_index": 1,
            "estimated_minutes": 25,
            "passing_threshold": 80,
            "is_gatekeeper": False,
            "xp_reward": 80,
            "skill_tags": ["en_present_perfect_vs_past_simple", "en_toeic_part5_word_form"],
        },
        contents=[
            {
                "order_index": 1,
                "title": "Đối chiếu Hiện tại hoàn thành & Quá khứ đơn trong IELTS/TOEIC",
                "content_type": "grammar_note",
                "body_json": {
                    "rules": [
                        {
                            "heading": "1. Khoảng thời gian kéo dài đến hiện tại vs. Mốc thời gian đã khép lại",
                            "formula": "Present Perfect: S + have/has + V3/ed (+ since/for) | Past Simple: S + V2/ed (+ yesterday/last/in 2022)",
                            "explanation_vi": "Không bao giờ dùng Hiện tại hoàn thành khi câu có mốc thời gian quá khứ xác định như 'yesterday', 'last quarter', 'in 2021'.",
                            "examples": [
                                "✅ I have worked in logistics since 2022.",
                                "✅ I submitted the quarterly budget report yesterday afternoon.",
                            ],
                        },
                        {
                            "heading": "2. Word Form & Collocation trong TOEIC Part 5",
                            "formula": "Verb + Adverb | Adjective + Noun (e.g., comprehensive analysis, renew automatically)",
                            "explanation_vi": "Nhận diện nhanh từ loại qua hậu tố: '-tion/-ment' (danh từ), '-ive/-able' (tính từ), '-ly' (trạng từ).",
                            "examples": [
                                "✅ The board reviewed a comprehensive analysis of market trends.",
                            ],
                        },
                    ]
                },
            },
            {
                "order_index": 2,
                "title": "Từ vựng B1 Trọng tâm (TOEIC & IELTS Speaking)",
                "content_type": "vocab_spotlight",
                "body_json": {
                    "intro_vi": "Các cụm từ thường gặp trong báo cáo công việc và IELTS Speaking Part 2:",
                    "items": [
                        {
                            "term": "reallocate funds",
                            "phonetic": "/ˌriːˈæl.ə.keɪt fʌndz/",
                            "part_of_speech": "verb phrase",
                            "meaning_vi": "phân bổ lại ngân sách/nguồn vốn",
                            "meaning_en": "distribute financial resources differently",
                            "example_target": "Management decided to reallocate funds to digital channels.",
                            "example_vi": "Ban lãnh đạo quyết định phân bổ lại ngân sách cho các kênh kỹ thuật số.",
                        },
                        {
                            "term": "meet a deadline",
                            "phonetic": "/miːt ə ˈded.laɪn/",
                            "part_of_speech": "verb phrase",
                            "meaning_vi": "hoàn thành đúng hạn chót",
                            "meaning_en": "finish a task by the required time",
                            "example_target": "Our engineering squad worked together to meet the Friday deadline.",
                            "example_vi": "Đội kỹ thuật đã phối hợp để hoàn thành đúng hạn chót thứ Sáu.",
                        },
                    ],
                },
            },
        ],
        exercise_data={
            "title": "B1 Practice: Tense Contrast & TOEIC Lexicon",
            "instructions_vi": "Hoàn thành 3 câu hỏi chuẩn B1 (Đạt >= 80%).",
            "exercise_type": "practice",
            "skill_focus": "grammar",
            "passing_score": 80.0,
        },
        questions=[
            {
                "order_index": 1,
                "question_type": "multiple_choice",
                "skill_tag": "en_present_perfect_vs_past_simple",
                "points": 35.0,
                "prompt_json": {
                    "question": "Choose the grammatically accurate sentence:",
                    "options": [
                        "I have worked at this firm since 2022, after I graduated in 2021.",
                        "I have worked here since 2022, after I have graduated in 2021.",
                        "I am working here since 2022.",
                        "I worked here since three years.",
                    ],
                },
                "answer_schema_json": {
                    "correct_answer": "I have worked at this firm since 2022, after I graduated in 2021.",
                    "explanation_vi": "'since 2022' dùng Present Perfect ('have worked'), còn mốc đã kết thúc 'in 2021' dùng Past Simple ('graduated').",
                    "mistake_type": "grammar",
                },
            },
            {
                "order_index": 2,
                "question_type": "fill_blank",
                "skill_tag": "en_toeic_part5_word_form",
                "points": 35.0,
                "prompt_json": {
                    "question": "The keynote speaker presented a _______ analysis of emerging trends in artificial intelligence.",
                    "options": ["comprehend", "comprehension", "comprehensively", "comprehensive"],
                },
                "answer_schema_json": {
                    "correct_answer": "comprehensive",
                    "explanation_vi": "Trước danh từ 'analysis' cần một tính từ bổ nghĩa: 'comprehensive analysis' (phân tích toàn diện).",
                    "mistake_type": "vocabulary",
                },
            },
            {
                "order_index": 3,
                "question_type": "multiple_choice",
                "skill_tag": "en_toeic_business_lexicon",
                "points": 30.0,
                "prompt_json": {
                    "question": "To reduce print waste, the director chose to _______ funds toward digital training.",
                    "options": ["reallocate", "evaporate", "hesitate", "pronounce"],
                },
                "answer_schema_json": {
                    "correct_answer": "reallocate",
                    "explanation_vi": "'Reallocate funds' = phân bổ lại nguồn ngân sách.",
                    "mistake_type": "vocabulary",
                },
            },
        ],
    )

    await _ensure_lesson_bundle(
        db,
        course_id=u1_b1.id,
        lesson_data={
            "slug": "en-b1-u1-l2-conditionals-relative-clauses-gatekeeper",
            "title": "Lesson 3.2: Conditionals, Relative Clauses & B1 Unit Gatekeeper",
            "summary": "Làm chủ câu điều kiện loại 1–2, mệnh đề quan hệ xác định và kỹ năng mở rộng ý IELTS Speaking Part 2.",
            "lesson_type": "unit_assessment",
            "order_index": 2,
            "estimated_minutes": 20,
            "passing_threshold": 80,
            "is_gatekeeper": True,
            "xp_reward": 120,
            "skill_tags": ["en_conditionals", "en_relative_clauses", "en_present_perfect_vs_past_simple"],
        },
        contents=[
            {
                "order_index": 1,
                "title": "Câu Điều kiện (Type 1 & 2) & Mệnh đề Quan hệ",
                "content_type": "grammar_note",
                "body_json": {
                    "rules": [
                        {
                            "heading": "1. Conditional Type 1 vs. Type 2",
                            "formula": "Type 1 (Real): If + S + V(s/es), S + will + V | Type 2 (Hypothetical): If + S + V2/were, S + would + V",
                            "explanation_vi": "Dùng Type 2 trong IELTS Speaking Part 2/3 để giả định tình huống không có thật ở hiện tại và ghi điểm Grammatical Range.",
                            "examples": [
                                "✅ If our team finishes early, we will review the slides.",
                                "✅ If I had more time, I would practice shadowing every morning.",
                            ],
                        }
                    ]
                },
            }
        ],
        exercise_data={
            "title": "B1 Gatekeeper Assessment (Pass >= 80%)",
            "instructions_vi": "Đạt >= 80% để hoàn thành Level B1.",
            "exercise_type": "unit_gatekeeper",
            "skill_focus": "grammar",
            "passing_score": 80.0,
        },
        questions=[
            {
                "order_index": 1,
                "question_type": "multiple_choice",
                "skill_tag": "en_conditionals",
                "points": 50.0,
                "prompt_json": {
                    "question": "If the branch office _______ closer to the port, shipping costs would be significantly lower.",
                    "options": ["is", "were", "will be", "has been"],
                },
                "answer_schema_json": {
                    "correct_answer": "were",
                    "explanation_vi": "Câu điều kiện loại 2 (giả định trái với hiện tại, vế chính dùng 'would be') nên mệnh đề If dùng 'were'.",
                    "mistake_type": "grammar",
                },
            },
            {
                "order_index": 2,
                "question_type": "multiple_choice",
                "skill_tag": "en_relative_clauses",
                "points": 50.0,
                "prompt_json": {
                    "question": "The candidate _______ portfolio impressed the hiring panel was offered the role immediately.",
                    "options": ["who", "whom", "whose", "which"],
                },
                "answer_schema_json": {
                    "correct_answer": "whose",
                    "explanation_vi": "'whose + danh từ (portfolio)' chỉ sự sở hữu của ứng viên ('hồ sơ của ứng viên đó').",
                    "mistake_type": "grammar",
                },
            },
        ],
    )

    # --- LEVEL B2: UNIT 1 ---
    u1_b2 = await _ensure_course(
        db,
        level_id=level_objs["B2"].id,
        slug="en-b2-unit-1-academic-business-fluency",
        title="Unit 1 (B2): Academic Argumentation, TOEIC Part 7 & IELTS Band 6.5+",
        description="Phân tích văn bản thương mại TOEIC Part 7, cấu trúc nhượng bộ, câu bị động học thuật và từ vựng Band 6.5+.",
        order_index=1,
        is_gatekeeper_required=True,
        estimated_minutes=70,
    )

    await _ensure_lesson_bundle(
        db,
        course_id=u1_b2.id,
        lesson_data={
            "slug": "en-b2-u1-l1-passive-modals-business-reading",
            "title": "Lesson 4.1: Formal Passive, Business Reading & Hedging Vocabulary",
            "summary": "Đọc hiểu thông báo doanh nghiệp chuẩn TOEIC Part 7 và sử dụng động từ khuyết thiếu phỏng đoán / bị động học thuật.",
            "lesson_type": "reading",
            "order_index": 1,
            "estimated_minutes": 25,
            "passing_threshold": 80,
            "is_gatekeeper": False,
            "xp_reward": 90,
            "skill_tags": ["en_toeic_part7_reading", "en_academic_cohesion"],
        },
        contents=[
            {
                "order_index": 1,
                "title": "Đọc hiểu Công sở & Paraphrase Trọng tâm (TOEIC Part 7 / IELTS)",
                "content_type": "theory",
                "body_json": {
                    "overview_vi": (
                        "Ở trình độ B2, câu hỏi đọc hiểu hiếm khi lặp lại nguyên văn từ khóa trong bài đọc mà thường dùng từ đồng nghĩa (paraphrase): "
                        "ví dụ 'cutting delays in half' ↔ 'reducing delays by 50%', 'is being repainted' ↔ 'maintenance work is being carried out'."
                    )
                },
            },
            {
                "order_index": 2,
                "title": "Từ vựng B2 Học thuật & Thương mại",
                "content_type": "vocab_spotlight",
                "body_json": {
                    "intro_vi": "Nâng cấp diễn đạt từ B1 lên B2 với các động từ và tính từ chính xác:",
                    "items": [
                        {
                            "term": "mitigate",
                            "phonetic": "/ˈmɪt.ɪ.ɡeɪt/",
                            "part_of_speech": "verb",
                            "meaning_vi": "giảm nhẹ, làm dịu bớt (rủi ro, tác động xấu)",
                            "meaning_en": "make less severe, harmful, or painful",
                            "example_target": "IoT sensors help mitigate perishable cargo spoilage during transit.",
                            "example_vi": "Cảm biến IoT giúp giảm thiểu hư hỏng hàng hóa dễ hỏng trong quá trình vận chuyển.",
                        },
                        {
                            "term": "articulate",
                            "phonetic": "/ɑːrˈtɪk.jə.lət/",
                            "part_of_speech": "adjective / verb",
                            "meaning_vi": "diễn đạt lưu loát, mạch lạc",
                            "meaning_en": "able to express ideas clearly and effectively",
                            "example_target": "An articulate presenter simplifies complex data for stakeholders.",
                            "example_vi": "Người thuyết trình mạch lạc giúp đơn giản hóa dữ liệu phức tạp cho các bên liên quan.",
                        },
                    ],
                },
            },
        ],
        exercise_data={
            "title": "B2 Reading & Academic Grammar Practice",
            "instructions_vi": "Đọc ngữ cảnh và chọn đáp án chính xác nhất.",
            "exercise_type": "practice",
            "skill_focus": "reading",
            "passing_score": 80.0,
        },
        questions=[
            {
                "order_index": 1,
                "question_type": "multiple_choice",
                "skill_tag": "en_toeic_part7_reading",
                "points": 35.0,
                "prompt_json": {
                    "question": "Excerpt: 'The upgraded cold-chain fleet reduced agricultural spoilage by 34% while cutting customs delays in half.' What happened to customs delays?",
                    "options": [
                        "They decreased by 50 percent.",
                        "They increased by 34 percent.",
                        "They remained completely unchanged.",
                        "They were shifted to air freight.",
                    ],
                },
                "answer_schema_json": {
                    "correct_answer": "They decreased by 50 percent.",
                    "explanation_vi": "'cutting customs delays in half' đồng nghĩa với giảm 50% ('decreased by 50 percent').",
                    "mistake_type": "reading",
                },
            },
            {
                "order_index": 2,
                "question_type": "fill_blank",
                "skill_tag": "en_toeic_part5_prepositions",
                "points": 35.0,
                "prompt_json": {
                    "question": "_______ the high cost of raw materials, the manufacturer maintained stable profit margins.",
                    "options": ["Even though", "Notwithstanding", "Provided that", "Whereas"],
                },
                "answer_schema_json": {
                    "correct_answer": "Notwithstanding",
                    "explanation_vi": "Trước cụm danh từ ('the high cost...') dùng giới từ nhượng bộ 'Notwithstanding' (= Despite).",
                    "mistake_type": "grammar",
                },
            },
            {
                "order_index": 3,
                "question_type": "multiple_choice",
                "skill_tag": "en_academic_cohesion",
                "points": 30.0,
                "prompt_json": {
                    "question": "Which sentence correctly uses a past participle clause to express passive meaning concisely?",
                    "options": [
                        "Equipped with thermal sensors, the containers prevented spoilage.",
                        "Equipping with thermal sensors, the containers prevented spoilage.",
                        "Equipped with thermal sensors, spoilage was prevented the containers.",
                        "To equip thermal sensors, the containers prevented spoilage.",
                    ],
                },
                "answer_schema_json": {
                    "correct_answer": "Equipped with thermal sensors, the containers prevented spoilage.",
                    "explanation_vi": "Mệnh đề phân từ quá khứ 'Equipped with...' mang nghĩa bị động và cùng chủ ngữ 'the containers'.",
                    "mistake_type": "grammar",
                },
            },
        ],
    )

    await _ensure_lesson_bundle(
        db,
        course_id=u1_b2.id,
        lesson_data={
            "slug": "en-b2-u1-l2-ielts-argumentation-gatekeeper",
            "title": "Lesson 4.2: IELTS Task 2 Cohesion & B2 Unit Gatekeeper",
            "summary": "Liên kết đoạn văn nghị luận, diễn đạt nguyên nhân - kết quả học thuật và kiểm tra tổng hợp B2.",
            "lesson_type": "unit_assessment",
            "order_index": 2,
            "estimated_minutes": 20,
            "passing_threshold": 80,
            "is_gatekeeper": True,
            "xp_reward": 140,
            "skill_tags": ["en_academic_cohesion", "en_reading_academic_paraphrase"],
        },
        contents=[
            {
                "order_index": 1,
                "title": "Cấu trúc Nghị luận IELTS Writing Task 2 Band 6.5–7.0",
                "content_type": "grammar_note",
                "body_json": {
                    "rules": [
                        {
                            "heading": "1. Concession & Contrast (Nhượng bộ & Tương phản)",
                            "formula": "While + Clause 1 (concession), Clause 2 (main argument)",
                            "explanation_vi": "Mở câu bằng 'While...' hoặc 'Although...' giúp cân bằng lập luận hai chiều — tiêu chí bắt buộc cho Band 7.0 Coherence & Cohesion.",
                            "examples": [
                                "✅ While automated tools offer speed, live interaction remains indispensable.",
                            ],
                        }
                    ]
                },
            }
        ],
        exercise_data={
            "title": "B2 Gatekeeper Assessment (Pass >= 80%)",
            "instructions_vi": "Hoàn thành bài đánh giá B2 để sẵn sàng bước vào C1.",
            "exercise_type": "unit_gatekeeper",
            "skill_focus": "writing",
            "passing_score": 80.0,
        },
        questions=[
            {
                "order_index": 1,
                "question_type": "multiple_choice",
                "skill_tag": "en_reading_academic_paraphrase",
                "points": 50.0,
                "prompt_json": {
                    "question": "Excerpt: 'While automated translation offers unprecedented speed, spontaneous vocal interaction remains indispensable for neuroplasticity.' What does the author argue?",
                    "options": [
                        "Automated tools are fast, yet live speaking cannot be replaced for cognitive adaptation.",
                        "Automated translation completely removes the need to speak.",
                        "Spontaneous interaction is slower than paper dictionaries.",
                        "Neuroplasticity occurs without human effort.",
                    ],
                },
                "answer_schema_json": {
                    "correct_answer": "Automated tools are fast, yet live speaking cannot be replaced for cognitive adaptation.",
                    "explanation_vi": "'remains indispensable' = không thể thay thế; 'While' tạo tương phản giữa tốc độ dịch máy và vai trò thiết yếu của giao tiếp trực tiếp.",
                    "mistake_type": "reading",
                },
            },
            {
                "order_index": 2,
                "question_type": "multiple_choice",
                "skill_tag": "en_academic_cohesion",
                "points": 50.0,
                "prompt_json": {
                    "question": "Choose the most formal academic verb to complete: 'Empirical studies _______ that spaced repetition enhances long-term recall.'",
                    "options": ["demonstrate", "tell", "chat", "guess"],
                },
                "answer_schema_json": {
                    "correct_answer": "demonstrate",
                    "explanation_vi": "'Empirical studies demonstrate that...' là cụm từ chuẩn văn phong học thuật IELTS/Research.",
                    "mistake_type": "vocabulary",
                },
            },
        ],
    )

    # --- LEVEL C1: UNIT 1 ---
    u1_c1 = await _ensure_course(
        db,
        level_id=level_objs["C1"].id,
        slug="en-c1-unit-1-advanced-academic-rhetoric",
        title="Unit 1 (C1): Negative Inversion, Subjunctive Mood & IELTS Band 7.5–8.0",
        description="Làm chủ đảo ngữ phủ định, thức giả định (Mandative Subjunctive), True/False/Not Given nâng cao và từ vựng học thuật C1.",
        order_index=1,
        is_gatekeeper_required=True,
        estimated_minutes=75,
    )

    await _ensure_lesson_bundle(
        db,
        course_id=u1_c1.id,
        lesson_data={
            "slug": "en-c1-u1-l1-inversion-subjunctive-lexicon",
            "title": "Lesson 5.1: Negative Inversion, Mandative Subjunctive & C1 Collocations",
            "summary": "Sử dụng nhuần nhuyễn đảo ngữ 'Not only... but also', thức giả định 'recommend that S + V_inf' và từ vựng C1.",
            "lesson_type": "grammar",
            "order_index": 1,
            "estimated_minutes": 25,
            "passing_threshold": 80,
            "is_gatekeeper": False,
            "xp_reward": 110,
            "skill_tags": ["en_negative_inversion_not_only", "en_subjunctive_that_clause"],
        },
        contents=[
            {
                "order_index": 1,
                "title": "Đảo ngữ Phủ định & Thức Giả định (Band 8.0 Grammatical Range)",
                "content_type": "grammar_note",
                "body_json": {
                    "rules": [
                        {
                            "heading": "1. Negative Inversion (Not only / Seldom / Rarely / Had...)",
                            "formula": "Not only + Aux (does/did/has) + S + V_inf, but S + also + V",
                            "explanation_vi": "Khi trạng ngữ phủ định/giới hạn đứng đầu câu, mệnh đề ngay sau đó PHẢI đảo trợ động từ lên trước chủ ngữ như câu hỏi.",
                            "examples": [
                                "✅ Not only does daily vocal practice enhance fluency, but it also reinforces accuracy.",
                                "✅ Had the logistics team verified the manifest earlier, the delay would have been avoided.",
                            ],
                        },
                        {
                            "heading": "2. Mandative Subjunctive (Thức giả định sau động từ kiến nghị/yêu cầu)",
                            "formula": "recommend / insist / require / vital + that + S + V_inf (bare infinitive)",
                            "explanation_vi": "Động từ trong mệnh đề 'that' luôn giữ nguyên thể không 'to', không chia '-s' hay '-ed' bất kể chủ ngữ số ít.",
                            "examples": [
                                "✅ The legal advisor recommended that every contractor sign an NDA.",
                            ],
                        },
                    ]
                },
            },
            {
                "order_index": 2,
                "title": "Từ vựng Học thuật C1 (Academic Word List)",
                "content_type": "vocab_spotlight",
                "body_json": {
                    "intro_vi": "Ba từ vựng học thuật tần suất cao trong IELTS Reading & Writing Task 2:",
                    "items": [
                        {
                            "term": "ubiquitous",
                            "phonetic": "/juːˈbɪk.wɪ.təs/",
                            "part_of_speech": "adjective",
                            "meaning_vi": "phổ biến khắp nơi, đâu đâu cũng có",
                            "meaning_en": "present, appearing, or found everywhere",
                            "example_target": "Mobile payment platforms have become ubiquitous in urban commerce.",
                            "example_vi": "Các nền tảng thanh toán di động đã trở nên phổ biến khắp nơi trong thương mại đô thị.",
                        },
                        {
                            "term": "corroborate",
                            "phonetic": "/kəˈrɒb.ə.reɪt/",
                            "part_of_speech": "verb",
                            "meaning_vi": "xác nhận, củng cố (bằng chứng, giả thuyết)",
                            "meaning_en": "confirm or give support to a statement or theory",
                            "example_target": "Isotopic evidence corroborated the researchers' primary hypothesis.",
                            "example_vi": "Bằng chứng đồng vị đã củng cố giả thuyết chính của các nhà nghiên cứu.",
                        },
                    ],
                },
            },
        ],
        exercise_data={
            "title": "C1 Practice: Inversion & Mandative Subjunctive",
            "instructions_vi": "Chọn phương án chuẩn C1 Academic Grammar.",
            "exercise_type": "practice",
            "skill_focus": "grammar",
            "passing_score": 80.0,
        },
        questions=[
            {
                "order_index": 1,
                "question_type": "multiple_choice",
                "skill_tag": "en_negative_inversion_not_only",
                "points": 35.0,
                "prompt_json": {
                    "question": "Which sentence uses formal negative inversion accurately?",
                    "options": [
                        "Not only does daily vocal practice enhance fluency, but it also reinforces grammatical accuracy.",
                        "Not only daily vocal practice enhances fluency, but also it reinforces grammar.",
                        "Not only does daily vocal practice enhances fluency, it also reinforces grammar.",
                        "Not only daily vocal practice does enhance fluency, and it reinforces grammar.",
                    ],
                },
                "answer_schema_json": {
                    "correct_answer": "Not only does daily vocal practice enhance fluency, but it also reinforces grammatical accuracy.",
                    "explanation_vi": "Sau 'Not only' cần đảo trợ động từ 'does' trước chủ ngữ và giữ nguyên thể 'enhance'.",
                    "mistake_type": "grammar",
                },
            },
            {
                "order_index": 2,
                "question_type": "fill_blank",
                "skill_tag": "en_subjunctive_that_clause",
                "points": 35.0,
                "prompt_json": {
                    "question": "The legal advisor recommended that every contractor _______ a non-disclosure agreement.",
                    "options": ["sign", "signs", "signed", "signing"],
                },
                "answer_schema_json": {
                    "correct_answer": "sign",
                    "explanation_vi": "Sau 'recommend that + S', động từ chia ở thức giả định nguyên mẫu không 'to' ('sign').",
                    "mistake_type": "grammar",
                },
            },
            {
                "order_index": 3,
                "question_type": "sentence_reorder",
                "skill_tag": "en_ielts_conditional_inversion",
                "points": 30.0,
                "prompt_json": {
                    "question": "Select the correctly structured Type 3 Conditional Inversion:",
                    "options": [
                        "Had the logistics team verified the customs manifest earlier, the shipment would not have been delayed.",
                        "Did the logistics team verified the customs manifest earlier, the shipment would not delay.",
                        "If had the logistics team verified the manifest, the shipment would not be delayed.",
                        "Had verified the logistics team the manifest, the shipment would not have delayed.",
                    ],
                },
                "answer_schema_json": {
                    "correct_answer": "Had the logistics team verified the customs manifest earlier, the shipment would not have been delayed.",
                    "explanation_vi": "Đảo ngữ điều kiện loại 3: Had + S + V3/ed, S + would (not) + have + V3/ed.",
                    "mistake_type": "grammar",
                },
            },
        ],
    )

    await _ensure_lesson_bundle(
        db,
        course_id=u1_c1.id,
        lesson_data={
            "slug": "en-c1-u1-l2-ielts-tfng-academic-gatekeeper",
            "title": "Lesson 5.2: IELTS Academic Reading (TFNG) & C1 Gatekeeper",
            "summary": "Phân biệt chuẩn xác FALSE vs. NOT GIVEN trong bài đọc học thuật Cambridge IELTS.",
            "lesson_type": "unit_assessment",
            "order_index": 2,
            "estimated_minutes": 20,
            "passing_threshold": 80,
            "is_gatekeeper": True,
            "xp_reward": 150,
            "skill_tags": ["en_ielts_reading_tfng", "en_reading_academic_paraphrase"],
        },
        contents=[
            {
                "order_index": 1,
                "title": "Chiến lược Phân biệt FALSE vs. NOT GIVEN (IELTS Academic)",
                "content_type": "theory",
                "body_json": {
                    "overview_vi": (
                        "FALSE: Thông tin trong câu phát biểu MÂU THUẪN TRỰC TIẾP với dữ kiện trong bài đọc (ví dụ bài viết hoàn vốn sau 4.5 năm, câu hỏi ghi 'never recovers'). "
                        "NOT GIVEN: Bài đọc KHÔNG đề cập hoặc không đủ dữ kiện để khẳng định hay bác bỏ chi tiết đó."
                    )
                },
            }
        ],
        exercise_data={
            "title": "C1 Gatekeeper Assessment (Pass >= 80%)",
            "instructions_vi": "Hoàn thành bài kiểm tra True/False/Not Given chuẩn C1.",
            "exercise_type": "unit_gatekeeper",
            "skill_focus": "reading",
            "passing_score": 80.0,
        },
        questions=[
            {
                "order_index": 1,
                "question_type": "multiple_choice",
                "skill_tag": "en_ielts_reading_tfng",
                "points": 50.0,
                "prompt_json": {
                    "question": "Passage: 'Lifecycle cost audits demonstrate that reduced HVAC electricity consumption offsets the initial capital expenditure within 4.5 years.' Statement: 'Retrofitting heritage buildings never recovers its initial installation cost.'",
                    "options": ["TRUE", "FALSE", "NOT GIVEN"],
                },
                "answer_schema_json": {
                    "correct_answer": "FALSE",
                    "explanation_vi": "Mâu thuẫn trực tiếp: bài đọc khẳng định hoàn vốn trong 4.5 năm ('offsets... within 4.5 years'), trái với 'never recovers'.",
                    "mistake_type": "reading",
                },
            },
            {
                "order_index": 2,
                "question_type": "multiple_choice",
                "skill_tag": "en_ielts_reading_tfng",
                "points": 50.0,
                "prompt_json": {
                    "question": "Based on the same excerpt, evaluate: 'The Zurich Institute plans to run a follow-up residential study in South America next year.'",
                    "options": ["TRUE", "FALSE", "NOT GIVEN"],
                },
                "answer_schema_json": {
                    "correct_answer": "NOT GIVEN",
                    "explanation_vi": "Không có bất kỳ thông tin nào về kế hoạch nghiên cứu ở Nam Mỹ trong trích đoạn.",
                    "mistake_type": "reading",
                },
            },
        ],
    )

    # --- LEVEL C2: UNIT 1 ---
    u1_c2 = await _ensure_course(
        db,
        level_id=level_objs["C2"].id,
        slug="en-c2-unit-1-proficiency-nuance-mastery",
        title="Unit 1 (C2): Rhetorical Precision, Mixed Conditionals & IELTS 8.5–9.0 Mastery",
        description="Làm chủ sắc thái tu từ, câu chẻ (Cleft Sentences), thành ngữ học thuật-chính luận và độ chính xác bản xứ C2.",
        order_index=1,
        is_gatekeeper_required=True,
        estimated_minutes=80,
    )

    await _ensure_lesson_bundle(
        db,
        course_id=u1_c2.id,
        lesson_data={
            "slug": "en-c2-u1-l1-rhetorical-precision-idioms-gatekeeper",
            "title": "Lesson 6.1: C2 Rhetorical Precision, Mixed Conditionals & Idiomatic Nuance",
            "summary": "Tinh chỉnh sắc thái từ vựng C2, câu điều kiện hỗn hợp, đảo ngữ nâng cao và kiểm tra trình độ Mastery.",
            "lesson_type": "unit_assessment",
            "order_index": 1,
            "estimated_minutes": 30,
            "passing_threshold": 80,
            "is_gatekeeper": True,
            "xp_reward": 200,
            "skill_tags": ["en_c2_rhetoric", "en_mixed_conditionals", "en_c2_lexicon"],
        },
        contents=[
            {
                "order_index": 1,
                "title": "Sắc thái Tu từ & Cấu trúc C2 (IELTS Band 8.5–9.0)",
                "content_type": "grammar_note",
                "body_json": {
                    "rules": [
                        {
                            "heading": "1. Mixed Conditionals & Inverted 'Were... to...'",
                            "formula": "Were + S + to + V_inf, S + would + V / Have + V3",
                            "explanation_vi": "Cấu trúc 'Were policymakers to adopt...' thay thế trang trọng cho 'If policymakers adopted...', tạo giọng văn sắc sảo ở trình độ C2.",
                            "examples": [
                                "✅ Were the central bank to tighten liquidity prematurely, smaller exporters would face acute strain.",
                            ],
                        },
                        {
                            "heading": "2. Nuanced Collocations & Register Control",
                            "formula": "inextricably linked | a watershed moment | commensurate with",
                            "explanation_vi": "Ở cấp độ C2, sự tự nhiên nằm ở khả năng chọn đúng collocation và sắc thái trang trọng (register) thay vì dùng từ đao to búa lớn sai ngữ cảnh.",
                            "examples": [
                                "✅ Compensation should be commensurate with measurable impact.",
                            ],
                        },
                    ]
                },
            },
            {
                "order_index": 2,
                "title": "Từ vựng C2 Tinh hoa",
                "content_type": "vocab_spotlight",
                "body_json": {
                    "intro_vi": "Từ vựng C2 giúp diễn đạt lập luận chính xác và cô đọng:",
                    "items": [
                        {
                            "term": "commensurate",
                            "phonetic": "/kəˈmen.ʃər.ət/",
                            "part_of_speech": "adjective",
                            "meaning_vi": "tương xứng với, xứng đáng với (đi với 'with')",
                            "meaning_en": "corresponding in size or degree; in proportion",
                            "example_target": "Regulatory oversight must be commensurate with systemic risk.",
                            "example_vi": "Sự giám sát pháp lý phải tương xứng với rủi ro hệ thống.",
                        },
                        {
                            "term": "ephemeral",
                            "phonetic": "/ɪˈfem.ər.əl/",
                            "part_of_speech": "adjective",
                            "meaning_vi": "ngắn ngủi, phù du, chóng tàn",
                            "meaning_en": "lasting for a very short time",
                            "example_target": "Initial market euphoria proved ephemeral once earnings were disclosed.",
                            "example_vi": "Sự hưng phấn ban đầu của thị trường hóa ra rất ngắn ngủi khi báo cáo lợi nhuận được công bố.",
                        },
                    ],
                },
            },
        ],
        exercise_data={
            "title": "C2 Mastery Assessment (Pass >= 80%)",
            "instructions_vi": "Hoàn thành bài kiểm tra sắc thái ngữ pháp và từ vựng C2.",
            "exercise_type": "unit_gatekeeper",
            "skill_focus": "grammar",
            "passing_score": 80.0,
        },
        questions=[
            {
                "order_index": 1,
                "question_type": "multiple_choice",
                "skill_tag": "en_mixed_conditionals",
                "points": 35.0,
                "prompt_json": {
                    "question": "_______ the committee to endorse the proposal today, implementation would still take six months.",
                    "options": ["Were", "Should", "Was", "If were"],
                },
                "answer_schema_json": {
                    "correct_answer": "Were",
                    "explanation_vi": "Đảo ngữ điều kiện loại 2 trang trọng: 'Were + S + to V_inf, S + would + V'.",
                    "mistake_type": "grammar",
                },
            },
            {
                "order_index": 2,
                "question_type": "fill_blank",
                "skill_tag": "en_c2_lexicon",
                "points": 35.0,
                "prompt_json": {
                    "question": "Compensation packages ought to be _______ with the complexity and scope of the role.",
                    "options": ["commensurate", "ephemeral", "redundant", "ambiguous"],
                },
                "answer_schema_json": {
                    "correct_answer": "commensurate",
                    "explanation_vi": "Collocation chuẩn: 'commensurate with' = tương xứng với.",
                    "mistake_type": "vocabulary",
                },
            },
            {
                "order_index": 3,
                "question_type": "multiple_choice",
                "skill_tag": "en_c2_rhetoric",
                "points": 30.0,
                "prompt_json": {
                    "question": "In academic prose, which phrasing best conveys nuanced causality without overstating certainty?",
                    "options": [
                        "Preliminary data suggest that urban density may partially account for the variance.",
                        "Preliminary data prove 100% that urban density always causes every variance.",
                        "Urban density obviously makes the variance happen for sure.",
                        "It is totally guaranteed by data that density is the sole reason.",
                    ],
                },
                "answer_schema_json": {
                    "correct_answer": "Preliminary data suggest that urban density may partially account for the variance.",
                    "explanation_vi": "Hedging chuẩn C2 ('suggest', 'may partially account for') thể hiện sự thận trọng khoa học chính xác.",
                    "mistake_type": "writing",
                },
            },
        ],
    )


async def _seed_english_vocabulary(db: AsyncSession) -> list[Vocabulary]:
    # Seed Canonical English Vocabulary for FSRS (idempotent by language_code + term)
    en_vocab_specs = [
        {
            "language_code": "en",
            "term": "commute",
            "phonetic": "/kəˈmjuːt/",
            "part_of_speech": "verb / noun",
            "meaning_vi": "đi lại thường xuyên giữa nhà và nơi làm việc",
            "meaning_en": "travel some distance between one's home and place of work on a regular basis",
            "example_target": "She commutes from suburban Tokyo to the city center every morning.",
            "example_phonetic": "/ʃiː kəˈmjuːts frɒm səˈbɜː.bən ˈtoʊ.ki.oʊ/",
            "example_vi": "Cô ấy đi làm từ ngoại ô Tokyo vào trung tâm thành phố mỗi sáng.",
            "level_tag": "A1",
            "metadata_json": {"synonyms": ["travel", "shuttle"], "antonyms": ["stay put"]},
        },
        {
            "language_code": "en",
            "term": "articulate",
            "phonetic": "/ɑːrˈtɪk.jə.lət/",
            "part_of_speech": "adjective / verb",
            "meaning_vi": "diễn đạt lưu loát, rõ ràng, mạch lạc",
            "meaning_en": "having or showing the ability to speak fluently and coherently",
            "example_target": "An articulate speaker can explain complex ideas with simplicity.",
            "example_phonetic": "/æn ɑːrˈtɪk.jə.lət ˈspiː.kər/",
            "example_vi": "Một người nói năng lưu loát có thể giải thích những ý tưởng phức tạp một cách đơn giản.",
            "level_tag": "B2",
            "metadata_json": {"synonyms": ["eloquent", "fluent"], "antonyms": ["inarticulate"]},
        },
        {
            "language_code": "en",
            "term": "itinerary",
            "phonetic": "/aɪˈtɪn.ə.rer.i/",
            "part_of_speech": "noun",
            "meaning_vi": "lịch trình chuyến đi, hành trình chi tiết",
            "meaning_en": "a planned route or journey and schedule of events",
            "example_target": "Our conference itinerary includes a keynote speech at 9 AM.",
            "example_phonetic": "/ˈaʊ.ər ˈkɑːn.fər.əns aɪˈtɪn.ə.rer.i/",
            "example_vi": "Lịch trình hội nghị của chúng tôi bao gồm bài phát biểu chính lúc 9 giờ sáng.",
            "level_tag": "A2",
            "metadata_json": {"synonyms": ["schedule", "agenda", "programme"], "exam_freq": "TOEIC High Frequency"},
        },
        {
            "language_code": "en",
            "term": "reallocate",
            "phonetic": "/ˌriːˈæl.ə.keɪt/",
            "part_of_speech": "verb",
            "meaning_vi": "phân bổ lại (ngân sách, nguồn lực)",
            "meaning_en": "allocate or distribute resources in a different way",
            "example_target": "The board decided to reallocate funds to digital channels.",
            "example_phonetic": "/ðə bɔːrd dɪˈsaɪ.dɪd tuː ˌriːˈæl.ə.keɪt fʌndz/",
            "example_vi": "Hội đồng quyết định phân bổ lại ngân sách cho các kênh kỹ thuật số.",
            "level_tag": "B1",
            "metadata_json": {"synonyms": ["redistribute", "reassign"], "exam_freq": "TOEIC / IELTS"},
        },
        {
            "language_code": "en",
            "term": "ubiquitous",
            "phonetic": "/juːˈbɪk.wɪ.təs/",
            "part_of_speech": "adjective",
            "meaning_vi": "phổ biến khắp mọi nơi, đâu đâu cũng thấy",
            "meaning_en": "present, appearing, or found everywhere",
            "example_target": "AI assistants have become ubiquitous in modern workplaces.",
            "example_phonetic": "/ˌeɪˈaɪ əˈsɪs.tənts hæv bɪˈkʌm juːˈbɪk.wɪ.təs/",
            "example_vi": "Trợ lý AI đã trở nên phổ biến khắp nơi trong môi trường làm việc hiện đại.",
            "level_tag": "C1",
            "metadata_json": {"synonyms": ["omnipresent", "pervasive"], "exam_freq": "IELTS Band 7.5+"},
        },
        {
            "language_code": "en",
            "term": "commensurate",
            "phonetic": "/kəˈmen.ʃər.ət/",
            "part_of_speech": "adjective",
            "meaning_vi": "tương xứng với, xứng với",
            "meaning_en": "corresponding in size or degree; in proportion",
            "example_target": "Authority should always be commensurate with responsibility.",
            "example_phonetic": "/ɔːˈθɒr.ə.ti ʃʊd biː kəˈmen.ʃər.ət wɪð rɪˌspɒn.səˈbɪl.ə.ti/",
            "example_vi": "Quyền hạn phải luôn tương xứng với trách nhiệm.",
            "level_tag": "C2",
            "metadata_json": {"synonyms": ["proportionate", "corresponding"], "exam_freq": "CEFR C2"},
        },
    ]

    existing_vocab_by_term = {
        v.term: v
        for v in (
            await db.execute(select(Vocabulary).where(Vocabulary.language_code == "en"))
        )
        .scalars()
        .all()
    }
    en_vocab_list: list[Vocabulary] = []
    for spec in en_vocab_specs:
        if spec["term"] in existing_vocab_by_term:
            en_vocab_list.append(existing_vocab_by_term[spec["term"]])
        else:
            v = Vocabulary(**spec)
            db.add(v)
            en_vocab_list.append(v)
    await db.flush()
    return en_vocab_list
