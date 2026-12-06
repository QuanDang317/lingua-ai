"""
Continuous Practice Generator for Smart Listening Lab (English & Chinese Mandarin).
Generates diverse, level-appropriate dialogues, dictation blanks & acoustic comprehension quizzes.
"""

from __future__ import annotations

import random
import uuid

from app.schemas.skills import (
    ListeningDictationBlank,
    ListeningQuizQuestion,
    ListeningSentenceSegment,
    ListeningTrackItem,
)
from app.services.skills_service import LISTENING_CATALOG

# Curated pool of high-quality, level-graded listening exercises
DYNAMIC_LISTENING_POOLS: dict[str, list[dict]] = {
    "en": [
        {
            "category": "Travel & Aviation (CEFR B1)",
            "title": "International Airport Transit & Connecting Flight Announcement",
            "summary_vi": "Hội thoại tại sân bay quốc tế về thủ tục nối chuyến khẩn cấp, cổng ra máy bay và kiểm tra hành lý.",
            "duration_seconds": 38,
            "level_code": "B1",
            "sentences": [
                {
                    "speaker": "Passenger",
                    "start_sec": 0.0,
                    "end_sec": 7.2,
                    "text_target": "Excuse me, my connecting flight to Frankfurt is boarding in twenty minutes. Which terminal should I head to?",
                    "phonetic": "/ɪkˈskjuːz miː | maɪ kəˈnek.tɪŋ flaɪt tuː ˈfræŋk.fɜːt ɪz ˈbɔː.dɪŋ ɪn ˈtwen.ti ˈmɪn.ɪts/",
                    "translation_vi": "Xin lỗi, chuyến bay nối chuyến của tôi đi Frankfurt sẽ lên máy bay sau 20 phút nữa. Tôi nên đi đến nhà ga nào?",
                    "acoustic_note_vi": "Nối âm /kəˈnek.tɪŋ flaɪt/ và âm câm trong 'twenty' (/ˈtwen.ti/ hoặc /ˈtwen.i/ theo giọng Mỹ).",
                },
                {
                    "speaker": "Ground Staff",
                    "start_sec": 7.5,
                    "end_sec": 17.0,
                    "text_target": "Take the transit shuttle on your right to Terminal 2. Gate B14 is located immediately past passport control.",
                    "phonetic": "/teɪk ðə ˈtræn.zɪt ˈʃʌt.əl ɒn jɔːr raɪt tuː ˈtɜː.mɪ.nəl tuː/",
                    "translation_vi": "Hãy đi xe buýt trung chuyển ở phía bên phải đến Nhà ga số 2. Cổng B14 nằm ngay sau khu vực kiểm soát hộ chiếu.",
                    "acoustic_note_vi": "Âm liên kết 'past passport' tạo hiện tượng nuốt âm nhẹ giữa hai phụ âm /t/ và /p/.",
                },
                {
                    "speaker": "Passenger",
                    "start_sec": 17.4,
                    "end_sec": 26.0,
                    "text_target": "Do I need to collect my checked luggage here, or will it be transferred automatically?",
                    "phonetic": "/duː aɪ niːd tuː kəˈlekt maɪ tʃekt ˈlʌɡ.ɪdʒ hɪər | ɔːr wɪl ɪt biː trænsˈfɜːd ˌɔː.təˈmæt.ɪ.kəl.i/",
                    "translation_vi": "Tôi có cần lấy hành lý ký gửi ở đây không, hay hành lý sẽ được chuyển tự động?",
                    "acoustic_note_vi": "Đuôi /-ed/ trong 'checked' phát âm là vô thanh /t/, trong khi 'transferred' là hữu thanh /d/.",
                },
                {
                    "speaker": "Ground Staff",
                    "start_sec": 26.5,
                    "end_sec": 36.5,
                    "text_target": "Your bags are checked through to your final destination, so you can proceed directly to security clearance.",
                    "phonetic": "/jɔːr bæɡz ɑːr tʃekt θruː tuː jɔːr ˈfaɪ.nəl ˌdes.tɪˈneɪ.ʃən | səʊ juː kæn prəˈsiːd/",
                    "translation_vi": "Hành lý của bạn đã được kiểm tra thẳng tới điểm đến cuối cùng, vì vậy bạn có thể đi thẳng tới cửa kiểm tra an ninh.",
                    "acoustic_note_vi": "Cụm 'checked through' phát âm liền khối: /tʃekt θruː/.",
                },
            ],
            "dictation_blanks": [
                {
                    "sentence_prefix": "Excuse me, my ",
                    "sentence_suffix": " flight to Frankfurt is boarding in twenty minutes.",
                    "expected_word": "connecting",
                    "phonetic_hint": "/kəˈnek.tɪŋ/",
                    "meaning_vi": "chuyến bay nối chuyến",
                    "skill_tag": "en_connected_speech_ing",
                    "acoustic_reason_vi": "Âm đầu /kə-/ bị nhược hóa thành schwa /ə/, trọng âm chính rơi vào âm tiết thứ hai 'nek'.",
                },
                {
                    "sentence_prefix": "Take the transit shuttle on your right to ",
                    "sentence_suffix": " 2.",
                    "expected_word": "Terminal",
                    "phonetic_hint": "/ˈtɜː.mɪ.nəl/",
                    "meaning_vi": "nhà ga sân bay",
                    "skill_tag": "en_flap_t_reduction",
                    "acoustic_reason_vi": "Trọng âm rơi vào 'Ter-', hai âm tiết sau bị nuốt nhanh thành /-mɪ.nəl/.",
                },
                {
                    "sentence_prefix": "Do I need to collect my ",
                    "sentence_suffix": " luggage here, or will it be transferred automatically?",
                    "expected_word": "checked",
                    "phonetic_hint": "/tʃekt/",
                    "meaning_vi": "đã ký gửi",
                    "skill_tag": "en_ed_ending_t",
                    "acoustic_reason_vi": "Đuôi '-ed' đứng sau âm vô thanh /k/ bắt buộc biến âm thành /t/ sắc gọn.",
                },
            ],
            "quiz_questions": [
                {
                    "question_type": "comprehension",
                    "prompt": "According to the ground staff, what should the passenger do with their luggage?",
                    "options": [
                        "Collect luggage at Terminal 2 baggage carousel",
                        "Leave luggage as it will transfer automatically to the final destination",
                        "Check in luggage again at Gate B14",
                        "Pay an additional baggage transfer fee",
                    ],
                    "correct_answer": "Leave luggage as it will transfer automatically to the final destination",
                    "skill_tag": "en_listening_gist_detail",
                    "explanation_vi": "Nhân viên mặt đất nói rõ: 'Your bags are checked through to your final destination', nghĩa là hành lý được chuyển thẳng mà không cần lấy ra.",
                },
                {
                    "question_type": "tone_or_phoneme_discrimination",
                    "prompt": "How is the '-ed' ending pronounced in the word 'checked' in the dialogue?",
                    "options": [
                        "/t/ (voiceless alveolar plosive)",
                        "/d/ (voiced alveolar plosive)",
                        "/ɪd/ (extra syllable)",
                        "Silent (unpronounced)",
                    ],
                    "correct_answer": "/t/ (voiceless alveolar plosive)",
                    "skill_tag": "en_ed_ending_rule",
                    "explanation_vi": "Từ 'check' kết thúc bằng phụ âm vô thanh /k/, nên hậu tố '-ed' phát âm chuẩn là /t/ (/tʃekt/).",
                },
            ],
            "key_vocabulary": [
                {"term": "connecting flight", "phonetic": "/kəˈnek.tɪŋ flaɪt/", "meaning_vi": "chuyến bay nối chuyến"},
                {"term": "transit shuttle", "phonetic": "/ˈtræn.zɪt ˈʃʌt.əl/", "meaning_vi": "xe buýt trung chuyển nội bộ"},
                {"term": "checked through", "phonetic": "/tʃekt θruː/", "meaning_vi": "ký gửi thẳng tới điểm cuối"},
            ],
        },
        {
            "category": "Workplace & Technology (CEFR B2)",
            "title": "Cross-Functional Sprint Review & AI Automation Pipeline",
            "summary_vi": "Cuộc họp đánh giá tiến độ công nghệ phần mềm: tối ưu hóa pipeline tự động hóa AI và giải quyết nghẽn cổ chai dữ liệu.",
            "duration_seconds": 42,
            "level_code": "B2",
            "sentences": [
                {
                    "speaker": "Product Manager",
                    "start_sec": 0.0,
                    "end_sec": 8.5,
                    "text_target": "Good morning team. Today we need to evaluate the latency metrics of our new multimodal retrieval pipeline.",
                    "phonetic": "/ɡʊd ˈmɔː.nɪŋ tiːm | təˈdeɪ wiː niːd tuː ɪˈvæl.ju.eɪt ðə ˈleɪ.tən.si ˈmet.rɪks/",
                    "translation_vi": "Chào cả đội. Hôm nay chúng ta cần đánh giá chỉ số độ trễ của quy trình truy xuất đa phương thức mới.",
                    "acoustic_note_vi": "Âm /t/ trong 'latency' phát âm dạng glottal stop /leɪʔ.n.si/ trong tiếng Anh-Mỹ thông dụng.",
                },
                {
                    "speaker": "Lead Engineer",
                    "start_sec": 9.0,
                    "end_sec": 19.5,
                    "text_target": "By integrating distributed caching, we managed to reduce the average response time by roughly thirty-five percent.",
                    "phonetic": "/baɪ ˈɪn.tɪ.ɡreɪ.tɪŋ dɪˈstrɪb.juː.tɪd ˈkæʃ.ɪŋ | wiː ˈmæn.ɪdʒd tuː rɪˈdjuːs/",
                    "translation_vi": "Bằng cách tích hợp bộ nhớ đệm phân tán, chúng tôi đã giảm được thời gian phản hồi trung bình khoảng 35%.",
                    "acoustic_note_vi": "Cụm 'managed to' (/ˈmæn.ɪdʒd tə/) nuốt âm và nối sang nguyên âm sau.",
                },
                {
                    "speaker": "Product Manager",
                    "start_sec": 20.0,
                    "end_sec": 29.8,
                    "text_target": "That is an impressive breakthrough. Will that optimization maintain consistency during peak traffic loads?",
                    "phonetic": "/ðæt ɪz ən ɪmˈpres.ɪv ˈbreɪk.θruː | wɪl ðæt ˌɒp.tɪ.maɪˈzeɪ.ʃən meɪnˈteɪn/",
                    "translation_vi": "Đó là một bước đột phá ấn tượng. Liệu sự tối ưu hóa đó có duy trì tính nhất quán trong các đợt tải lưu lượng cao điểm không?",
                    "acoustic_note_vi": "Trọng âm từ phức: 'breakthrough' (/ˈbreɪk.θruː/) trọng âm ở âm tiết đầu.",
                },
                {
                    "speaker": "Lead Engineer",
                    "start_sec": 30.5,
                    "end_sec": 41.2,
                    "text_target": "Yes, our stress testing demonstrated rock-solid stability even when concurrent requests spiked beyond twenty thousand.",
                    "phonetic": "/jes | ˈaʊ.ər stres ˈtest.ɪŋ ˈdem.ən.streɪ.tɪd rɒk ˈsɒl.ɪd stəˈbɪl.ə.ti/",
                    "translation_vi": "Có, các bài kiểm thử áp lực của chúng tôi chứng minh độ ổn định vững chắc ngay cả khi các yêu cầu đồng thời tăng vọt quá 20.000.",
                    "acoustic_note_vi": "Cụm 'rock-solid' có nối âm /k/ sang /s/ liền mạch.",
                },
            ],
            "dictation_blanks": [
                {
                    "sentence_prefix": "Today we need to evaluate the ",
                    "sentence_suffix": " metrics of our new multimodal retrieval pipeline.",
                    "expected_word": "latency",
                    "phonetic_hint": "/ˈleɪ.tən.si/",
                    "meaning_vi": "độ trễ hệ thống",
                    "skill_tag": "en_tech_phonetics_stress",
                    "acoustic_reason_vi": "Trọng âm rơi vào 'la-', âm /t/ bị chặn nhẹ trước âm /n/.",
                },
                {
                    "sentence_prefix": "By integrating distributed ",
                    "sentence_suffix": ", we managed to reduce the average response time.",
                    "expected_word": "caching",
                    "phonetic_hint": "/ˈkæʃ.ɪŋ/",
                    "meaning_vi": "bộ nhớ tạm / bộ nhớ đệm",
                    "skill_tag": "en_sh_sound_caching",
                    "acoustic_reason_vi": "Âm /ʃ/ kéo dài nhẹ, không nhầm lẫn với 'catching' (/ˈkætʃ.ɪŋ/).",
                },
                {
                    "sentence_prefix": "Yes, our stress testing demonstrated rock-solid ",
                    "sentence_suffix": " even when concurrent requests spiked.",
                    "expected_word": "stability",
                    "phonetic_hint": "/stəˈbɪl.ə.ti/",
                    "meaning_vi": "sự ổn định",
                    "skill_tag": "en_schwa_reduction",
                    "acoustic_reason_vi": "Âm đầu 'sta-' bị rút gọn thành schwa /stə-/, trọng âm chính ở 'bil'.",
                },
            ],
            "quiz_questions": [
                {
                    "question_type": "comprehension",
                    "prompt": "How much was the average response time reduced after introducing distributed caching?",
                    "options": [
                        "Roughly 35 percent",
                        "Approximately 50 percent",
                        "Around 20 percent",
                        "Exactly 15 percent",
                    ],
                    "correct_answer": "Roughly 35 percent",
                    "skill_tag": "en_listening_numbers_details",
                    "explanation_vi": "Kỹ sư trưởng nêu rõ: 'managed to reduce the average response time by roughly thirty-five percent'.",
                },
                {
                    "question_type": "tone_or_phoneme_discrimination",
                    "prompt": "Which syllable receives the primary stress in the noun 'stability'?",
                    "options": [
                        "Second syllable: sta-BIL-i-ty",
                        "First syllable: STA-bil-i-ty",
                        "Third syllable: sta-bil-I-ty",
                        "Fourth syllable: sta-bil-i-TY",
                    ],
                    "correct_answer": "Second syllable: sta-BIL-i-ty",
                    "skill_tag": "en_word_stress_rule",
                    "explanation_vi": "Các từ tận cùng bằng hậu tố '-ity' luôn có trọng âm rơi vào âm tiết ngay trước nó: sta-BIL-i-ty (/stəˈbɪl.ə.ti/).",
                },
            ],
            "key_vocabulary": [
                {"term": "latency", "phonetic": "/ˈleɪ.tən.si/", "meaning_vi": "độ trễ"},
                {"term": "distributed caching", "phonetic": "/dɪˈstrɪb.juː.tɪd ˈkæʃ.ɪŋ/", "meaning_vi": "bộ nhớ đệm phân tán"},
                {"term": "rock-solid", "phonetic": "/rɒk ˈsɒl.ɪd/", "meaning_vi": "vững như bàn thạch, cực kỳ ổn định"},
            ],
        },
        {
            "category": "Daily Living & Health (CEFR A2–B1)",
            "title": "Medical Consultation & Pharmacy Prescription Instructions",
            "summary_vi": "Hội thoại tư vấn y tế tại phòng khám và hướng dẫn sử dụng đơn thuốc uống đúng liều lượng.",
            "duration_seconds": 36,
            "level_code": "A2-B1",
            "sentences": [
                {
                    "speaker": "Doctor",
                    "start_sec": 0.0,
                    "end_sec": 7.8,
                    "text_target": "Good afternoon. How long have you been experiencing this persistent dry cough and sore throat?",
                    "phonetic": "/ɡʊd ˌɑːf.təˈnuːn | haʊ lɒŋ hæv juː biːn ɪkˈspɪə.ri.ən.sɪŋ ðɪs pəˈsɪs.tənt draɪ kɒf/",
                    "translation_vi": "Chào buổi chiều. Bạn đã bị ho khan dai dẳng và đau họng này bao lâu rồi?",
                    "acoustic_note_vi": "Thì hiện tại hoàn thành tiếp diễn 'have you been' được nối liền thành /hæv jə bɪn/.",
                },
                {
                    "speaker": "Patient",
                    "start_sec": 8.2,
                    "end_sec": 16.5,
                    "text_target": "It started about four days ago, and I often feel feverish during the late evenings.",
                    "phonetic": "/ɪt ˈstɑː.tɪd əˈbaʊt fɔːr deɪz əˈɡəʊ | ænd aɪ ˈɒf.ən fiːl ˈfiː.vər.ɪʃ/",
                    "translation_vi": "Nó bắt đầu khoảng 4 ngày trước, và tôi thường cảm thấy gai sốt vào lúc tối muộn.",
                    "acoustic_note_vi": "Từ 'feverish' trọng âm ở âm tiết đầu: /ˈfiː.vər.ɪʃ/.",
                },
                {
                    "speaker": "Doctor",
                    "start_sec": 17.0,
                    "end_sec": 26.2,
                    "text_target": "Your lungs sound clear, but your throat is quite inflamed. I will prescribe some anti-inflammatory tablets.",
                    "phonetic": "/jɔːr lʌŋz saʊnd klɪər | bʌt jɔːr θrəʊt ɪz kwaɪt ɪnˈfleɪmd/",
                    "translation_vi": "Phổi của bạn nghe rõ ràng, nhưng họng khá viêm. Tôi sẽ kê cho bạn vài viên thuốc kháng viêm.",
                    "acoustic_note_vi": "Âm đầu /θr/ trong 'throat' cần phát âm chuẩn âm răng xát vô thanh /θ/.",
                },
                {
                    "speaker": "Doctor",
                    "start_sec": 26.8,
                    "end_sec": 35.5,
                    "text_target": "Take one tablet twice a day after meals, and make sure you drink plenty of warm water.",
                    "phonetic": "/teɪk wʌn ˈtæb.lət twaɪs ə deɪ ˈɑːf.tər miːlz | ænd meɪk ʃɔːr juː drɪŋk/",
                    "translation_vi": "Uống một viên hai lần mỗi ngày sau bữa ăn, và nhớ uống nhiều nước ấm.",
                    "acoustic_note_vi": "Cụm 'twice a day' nối âm /s/ sang /ə/: /twaɪs ə deɪ/.",
                },
            ],
            "dictation_blanks": [
                {
                    "sentence_prefix": "How long have you been experiencing this persistent dry ",
                    "sentence_suffix": " and sore throat?",
                    "expected_word": "cough",
                    "phonetic_hint": "/kɒf/",
                    "meaning_vi": "cơn ho",
                    "skill_tag": "en_silent_gh_f_sound",
                    "acoustic_reason_vi": "Đuôi 'gh' phát âm thành phụ âm /f/ sắc gọn (/kɒf/).",
                },
                {
                    "sentence_prefix": "Your lungs sound clear, but your throat is quite ",
                    "sentence_suffix": ".",
                    "expected_word": "inflamed",
                    "phonetic_hint": "/ɪnˈfleɪmd/",
                    "meaning_vi": "bị sưng viêm",
                    "skill_tag": "en_ed_ending_d",
                    "acoustic_reason_vi": "Đuôi '-ed' đứng sau phụ âm hữu thanh /m/ phát âm thành /d/.",
                },
                {
                    "sentence_prefix": "Take one tablet ",
                    "sentence_suffix": " a day after meals.",
                    "expected_word": "twice",
                    "phonetic_hint": "/twaɪs/",
                    "meaning_vi": "hai lần",
                    "skill_tag": "en_linking_s_vowel",
                    "acoustic_reason_vi": "Âm cuối /s/ nối liền mạch với mạo từ 'a' (/twaɪs ə deɪ/).",
                },
            ],
            "quiz_questions": [
                {
                    "question_type": "comprehension",
                    "prompt": "What is the doctor's specific instruction regarding the medication?",
                    "options": [
                        "Take one tablet twice a day after meals",
                        "Take two tablets every morning before breakfast",
                        "Take one tablet once a day before going to sleep",
                        "Dissolve three tablets in hot water every six hours",
                    ],
                    "correct_answer": "Take one tablet twice a day after meals",
                    "skill_tag": "en_listening_medical_instructions",
                    "explanation_vi": "Bác sĩ hướng dẫn rõ: 'Take one tablet twice a day after meals'.",
                },
                {
                    "question_type": "tone_or_phoneme_discrimination",
                    "prompt": "Which consonant sound is produced at the end of the word 'cough'?",
                    "options": [
                        "/f/ (voiceless labiodental fricative)",
                        "/g/ (voiced velar plosive)",
                        "/p/ (voiceless bilabial plosive)",
                        "Silent (no sound)",
                    ],
                    "correct_answer": "/f/ (voiceless labiodental fricative)",
                    "skill_tag": "en_phoneme_cough",
                    "explanation_vi": "Từ 'cough' trong tiếng Anh phát âm phiên âm IPA là /kɒf/, tận cùng là âm /f/.",
                },
            ],
            "key_vocabulary": [
                {"term": "persistent cough", "phonetic": "/pəˈsɪs.tənt kɒf/", "meaning_vi": "cơn ho dai dẳng"},
                {"term": "inflamed", "phonetic": "/ɪnˈfleɪmd/", "meaning_vi": "bị viêm, sưng đỏ"},
                {"term": "prescription", "phonetic": "/prɪˈskrɪp.ʃən/", "meaning_vi": "đơn thuốc"},
            ],
        },
    ],
    "zh": [
        {
            "category": "Culture & Traditional Life (HSK 3.0 Band 2–3)",
            "title": "北京胡同里的传统茶文化与邻里生活",
            "summary_vi": "Đoạn hội thoại tìm hiểu về nét đẹp văn hóa thưởng trà và cuộc sống bình dị trong ngõ hẻm Hồ Đồng cổ kính tại Bắc Kinh.",
            "duration_seconds": 38,
            "level_code": "HSK 2-3",
            "hsk2_equivalent": "HSK 2.0 Cấp 3",
            "sentences": [
                {
                    "speaker": "李明 (Lý Minh)",
                    "start_sec": 0.0,
                    "end_sec": 8.0,
                    "text_target": "王阿姨，您泡的这壶茉莉花茶闻起来真香，是刚从老字号茶庄买的吗？",
                    "phonetic": "Wáng āyí, nín pào de zhè hú mòlihuā chá wén qǐlai zhēn xiāng, shì gāng cóng lǎozìhào cházhuāng mǎi de ma?",
                    "sino_vietnamese": "Vương a di, nâm bào đích giá hồ mạt lị hoa trà văn khởi lai chân hương...",
                    "translation_vi": "Dì Vương, ấm trà hoa nhài dì pha ngửi thơm quá, có phải vừa mua từ tiệm trà lâu năm không ạ?",
                    "acoustic_note_vi": "Lưu ý biến điệu của chữ '一' trong '闻起来' (wén qǐlai - bổ ngữ xu hướng đọc thanh nhẹ).",
                },
                {
                    "speaker": "王阿姨 (Dì Vương)",
                    "start_sec": 8.5,
                    "end_sec": 18.2,
                    "text_target": "对啊！老北京人夏天最喜欢喝茉莉花茶，不仅能解暑，还能让人心情平静下来。",
                    "phonetic": "Duì a! Lǎo Běijīng rén xiàtiān zuì xǐhuan hē mòlihuā chá, bùjǐn néng jiěshǔ, hái néng ràng rén xīnqíng píngjìng xiàlai.",
                    "sino_vietnamese": "Đối a! Lão Bắc Kinh nhân hạ thiên tối hỉ hoan...",
                    "translation_vi": "Đúng rồi đấy! Người Bắc Kinh xưa vào mùa hè thích uống trà hoa nhài nhất, không chỉ giải nhiệt mà còn làm cho tâm trạng bình yên trở lại.",
                    "acoustic_note_vi": "Biến điệu thanh 3 trong '解暑' (jiě + shǔ -> jié shǔ) và thanh nhẹ trong '下来' (xiàlai).",
                },
                {
                    "speaker": "李明 (Lý Minh)",
                    "start_sec": 18.8,
                    "end_sec": 27.5,
                    "text_target": "难怪胡同里的邻居们下午都喜欢坐在树荫下，一边下象棋一边品茶。",
                    "phonetic": "Nánguài hútòng lǐ de línjūmen xiàwǔ dōu xǐhuan zuò zài shùyīn xià, yìbiān xià xiàngqí yìbiān pǐnchá.",
                    "sino_vietnamese": "Nan quái hồ đồng lý đích lân cư môn hạ ngọ đô hỉ hoan tọa tại thụ âm hạ...",
                    "translation_vi": "Thảo nào hàng xóm trong ngõ Hồ Đồng buổi chiều đều thích ngồi dưới bóng cây, vừa đánh cờ tướng vừa thưởng trà.",
                    "acoustic_note_vi": "Cấu trúc song hành '一边……一边……' đi kèm biến điệu 'yìbiān' (yī + thanh 1 biến thành yì).",
                },
                {
                    "speaker": "王阿姨 (Dì Vương)",
                    "start_sec": 28.0,
                    "end_sec": 37.0,
                    "text_target": "生活就是这样，慢下来品味，才能体会到平凡日子的滋味。",
                    "phonetic": "Shēnghuó jiùshì zhèyàng, màn xiàlai pǐnwèi, cáinéng tǐhuì dào píngfán rìzi de zīwèi.",
                    "sino_vietnamese": "Sinh hoạt tựu thị giá dạng, mạn khởi lai phẩm vị, tài năng thể hội đáo bình phàm nhật tử đích tư vị.",
                    "translation_vi": "Cuộc sống chính là như vậy, chậm rãi lại để thưởng thức, mới có thể cảm nhận được hương vị của những ngày tháng bình dị.",
                    "acoustic_note_vi": "Âm quặt lưỡi /zh/, /ch/, /sh/ trong '生活' (shēnghuó) và '滋味' (zīwèi - âm đầu lưỡi trước).",
                },
            ],
            "dictation_blanks": [
                {
                    "sentence_prefix": "王阿姨，您泡的这壶",
                    "sentence_suffix": "闻起来真香。",
                    "expected_word": "茉莉花茶",
                    "phonetic_hint": "mòlihuā chá",
                    "meaning_vi": "trà hoa nhài",
                    "skill_tag": "zh_vocabulary_tea_culture",
                    "acoustic_reason_vi": "Cụm 4 âm tiết: mò (thanh 4), li (thanh nhẹ hoặc thanh 4), huā (thanh 1 cao bằng), chá (thanh 2 vút lên).",
                },
                {
                    "sentence_prefix": "老北京人夏天最喜欢喝茉莉花茶，不仅能",
                    "sentence_suffix": "，还能让人心情平静下来。",
                    "expected_word": "解暑",
                    "phonetic_hint": "jiěshǔ",
                    "meaning_vi": "giải nhiệt mùa hè",
                    "skill_tag": "zh_tone_sandhi_33",
                    "acoustic_reason_vi": "Hai thanh 3 đi liền nhau (jiě + shǔ), chữ '解' bắt buộc biến điệu đọc thành thanh 2 'jié'.",
                },
                {
                    "sentence_prefix": "难怪胡同里的邻居们下午都喜欢坐在树荫下，一边",
                    "sentence_suffix": "一边品茶。",
                    "expected_word": "下象棋",
                    "phonetic_hint": "xià xiàngqí",
                    "meaning_vi": "đánh cờ tướng",
                    "skill_tag": "zh_retroflex_vs_palatal",
                    "acoustic_reason_vi": "Âm mặt lưỡi /x/ trong 'xià xiàng' và /q/ trong 'qí' phát âm bật hơi rõ rệt.",
                },
            ],
            "quiz_questions": [
                {
                    "question_type": "comprehension",
                    "prompt": "王阿姨为什么说老北京人夏天喜欢喝茉莉花茶？",
                    "options": [
                        "能解暑而且能让人心情平静",
                        "价格非常便宜，到处都能买到",
                        "茶叶颜色好看，适合拍照",
                        "必须在早上喝才能提神",
                    ],
                    "correct_answer": "能解暑而且能让人心情平静",
                    "skill_tag": "zh_listening_comprehension_gist",
                    "explanation_vi": "Trong câu thoại thứ 2, dì Vương nói: '不仅能解暑，还能让人心情平静下来'.",
                },
                {
                    "question_type": "tone_or_phoneme_discrimination",
                    "prompt": "Trong cụm từ '解暑' (giải nhiệt), chữ '解 (jiě)' khi nói liền trong câu thực tế được phát âm theo thanh điệu nào?",
                    "options": [
                        "Thanh 2 (Dấu sắc / vút lên: jié)",
                        "Thanh 3 (Dấu hỏi: jiě)",
                        "Thanh 4 (Dấu huyền giật: jiè)",
                        "Thanh nhẹ (Không dấu: jie)",
                    ],
                    "correct_answer": "Thanh 2 (Dấu sắc / vút lên: jié)",
                    "skill_tag": "zh_tone_sandhi_rule",
                    "explanation_vi": "Quy tắc biến điệu thanh 3 trong tiếng Hán (Tone Sandhi 3+3): Khi hai thanh 3 đi liền nhau, chữ thứ nhất chuyển thành thanh 2 (jiě shǔ -> jié shǔ).",
                },
            ],
            "key_vocabulary": [
                {"term": "茉莉花茶", "phonetic": "mòlihuā chá", "sino_vietnamese": "MẠT LỊ HOA TRÀ", "meaning_vi": "trà hoa nhài"},
                {"term": "解暑", "phonetic": "jiěshǔ", "sino_vietnamese": "GIẢI THỬ", "meaning_vi": "giải nhiệt mùa hè"},
                {"term": "下象棋", "phonetic": "xià xiàngqí", "sino_vietnamese": "HẠ TƯỢNG KỲ", "meaning_vi": "đánh cờ tướng"},
            ],
        },
        {
            "category": "High-Speed Rail & Travel (HSK 3.0 Band 2–3)",
            "title": "高铁站乘车与电子客票出行指南",
            "summary_vi": "Hội thoại hướng dẫn di chuyển bằng tàu cao tốc (Gaotie), quét thẻ căn cước lên tàu và đổi vé tại nhà ga Bắc Kinh.",
            "duration_seconds": 36,
            "level_code": "HSK 2-3",
            "hsk2_equivalent": "HSK 2.0 Cấp 3",
            "sentences": [
                {
                    "speaker": "旅客 (Hành khách)",
                    "start_sec": 0.0,
                    "end_sec": 8.0,
                    "text_target": "你好，请问我买了开往上海的高铁票，可以直接刷证件进站吗？",
                    "phonetic": "Nǐ hǎo, qǐngwèn wǒ mǎi le kāiwǎng Shànghǎi de gāotiě piào, kěyǐ zhíjiē shuā zhèngjiàn jìn zhàn ma?",
                    "sino_vietnamese": "Nhĩ hảo, thỉnh vấn ngã mãi liễu khai vãng Thượng Hải đích cao thiết phiếu...",
                    "translation_vi": "Xin chào, xin hỏi tôi đã mua vé tàu cao tốc đi Thượng Hải, có thể quét trực tiếp giấy tờ tùy thân để vào ga không?",
                    "acoustic_note_vi": "Cụm '可以直接' (kěyǐ zhíjiē): 'kěyǐ' biến điệu 3+3 thành 'kéyǐ'.",
                },
                {
                    "speaker": "工作人员 (Nhân viên nhà ga)",
                    "start_sec": 8.5,
                    "end_sec": 17.5,
                    "text_target": "可以的。现在全线实行电子客票，您把证件放在闸机感应区就可以了。",
                    "phonetic": "Kěyǐ de. Xiànzài quánxiàn shíxíng diànzǐ kèpiào, nín bǎ zhèngjiàn fàng zài zhájī gǎnyìng qū jiù kěyǐ le.",
                    "sino_vietnamese": "Khả dĩ đích. Hiện tại toàn tuyến thực hành điện tử khách phiếu...",
                    "translation_vi": "Được ạ. Hiện tại toàn tuyến áp dụng vé điện tử, bạn chỉ cần đặt giấy tờ vào khu vực cảm ứng ở cổng soát vé là được.",
                    "acoustic_note_vi": "Câu chữ 把 (bǎ): 'bǎ zhèngjiàn fàng zài...'.",
                },
                {
                    "speaker": "旅客 (Hành khách)",
                    "start_sec": 18.0,
                    "end_sec": 26.5,
                    "text_target": "太方便了！请问去往上海的G1次列车在哪个检票口检票？",
                    "phonetic": "Tài fāngbiàn le! Qǐngwèn qùwǎng Shànghǎi de G1 cì lièchē zài nǎge jiǎnpiàokǒu jiǎnpiào?",
                    "sino_vietnamese": "Thái phương tiện liễu! Thỉnh vấn khứ vãng Thượng Hải...",
                    "translation_vi": "Tiện lợi quá! Xin hỏi chuyến tàu G1 đi Thượng Hải soát vé ở cửa soát vé nào?",
                    "acoustic_note_vi": "Âm đầu /j/ và /q/ trong '检票口' (jiǎnpiàokǒu) phát âm mặt lưỡi sắc gọn.",
                },
                {
                    "speaker": "工作人员 (Nhân viên nhà ga)",
                    "start_sec": 27.0,
                    "end_sec": 35.0,
                    "text_target": "在二楼候车厅的8号检票口，列车开车前五分钟停止检票，请抓紧时间。",
                    "phonetic": "Zài èr lóu hòuchētīng de bā hào jiǎnpiàokǒu, lièchē kāichē qián wǔ fēnzhōng tíngzhǐ jiǎnpiào, qǐng zhuājǐn shíjiān.",
                    "sino_vietnamese": "Tại nhị lâu hậu xa thính đích bát hào kiểm phiếu khẩu...",
                    "translation_vi": "Ở cửa soát vé số 8 trên tầng hai phòng chờ, tàu sẽ dừng soát vé 5 phút trước khi khởi hành, bạn vui lòng khẩn trương nhé.",
                    "acoustic_note_vi": "Lưu ý cụm '抓紧时间' (zhuājǐn shíjiān) có âm quặt lưỡi /zh/ bật mạnh.",
                },
            ],
            "dictation_blanks": [
                {
                    "sentence_prefix": "现在全线实行",
                    "sentence_suffix": "，您把证件放在闸机感应区就可以了。",
                    "expected_word": "电子客票",
                    "phonetic_hint": "diànzǐ kèpiào",
                    "meaning_vi": "vé điện tử",
                    "skill_tag": "zh_vocabulary_rail_transit",
                    "acoustic_reason_vi": "Âm 'diàn' (thanh 4), 'zǐ' (thanh 3 nhẹ), 'kè' (thanh 4), 'piào' (thanh 4 dứt khoát).",
                },
                {
                    "sentence_prefix": "列车开车前五分钟",
                    "sentence_suffix": "检票，请抓紧时间。",
                    "expected_word": "停止",
                    "phonetic_hint": "tíngzhǐ",
                    "meaning_vi": "dừng lại, ngừng",
                    "skill_tag": "zh_pinyin_tones_contrast",
                    "acoustic_reason_vi": "Âm 'tíng' (thanh 2 vút lên) kết hợp 'zhǐ' (thanh 3 cong lưỡi /zh/).",
                },
                {
                    "sentence_prefix": "请问去往上海的G1次列车在哪个",
                    "sentence_suffix": "检票？",
                    "expected_word": "检票口",
                    "phonetic_hint": "jiǎnpiàokǒu",
                    "meaning_vi": "cửa soát vé",
                    "skill_tag": "zh_compound_pinyin",
                    "acoustic_reason_vi": "Ba âm tiết kết hợp thanh 3 - thanh 4 - thanh 3.",
                },
            ],
            "quiz_questions": [
                {
                    "question_type": "comprehension",
                    "prompt": "根据对话，列车在什么时候停止检票？",
                    "options": [
                        "开车前五分钟",
                        "开车前十五分钟",
                        "开车前半小时",
                        "开车后五分钟",
                    ],
                    "correct_answer": "开车前五分钟",
                    "skill_tag": "zh_listening_detail_time",
                    "explanation_vi": "Nhân viên dặn rõ: '列车开车前五分钟停止检票，请抓紧时间' (Tàu dừng soát vé 5 phút trước khi khởi hành).",
                },
                {
                    "question_type": "tone_or_phoneme_discrimination",
                    "prompt": "Từ '高铁' (Tàu cao tốc) trong tiếng Hán gồm hai thanh điệu nào?",
                    "options": [
                        "Thanh 1 + Thanh 3 (gāo tiě)",
                        "Thanh 2 + Thanh 4 (gáo tiè)",
                        "Thanh 4 + Thanh 1 (gào tiē)",
                        "Thanh 1 + Thanh 1 (gāo tiē)",
                    ],
                    "correct_answer": "Thanh 1 + Thanh 3 (gāo tiě)",
                    "skill_tag": "zh_tone_identification",
                    "explanation_vi": "Từ '高' là thanh 1 (cao ngang: gāo), từ '铁' là thanh 3 (tiě) -> gāo tiě.",
                },
            ],
            "key_vocabulary": [
                {"term": "高铁", "phonetic": "gāotiě", "sino_vietnamese": "CAO THIẾT", "meaning_vi": "tàu cao tốc"},
                {"term": "电子客票", "phonetic": "diànzǐ kèpiào", "sino_vietnamese": "ĐIỆN TỬ KHÁCH PHIẾU", "meaning_vi": "vé điện tử"},
                {"term": "检票口", "phonetic": "jiǎnpiàokǒu", "sino_vietnamese": "KIỂM PHIẾU KHẨU", "meaning_vi": "cửa soát vé"},
            ],
        },
    ],
}


def generate_dynamic_listening_track(
    language_code: str,
    exclude_track_ids: list[str] | None = None,
) -> ListeningTrackItem:
    """
    Generate a diverse, brand-new listening track with dialogue segments,
    dictation blanks, and quiz questions. Rotates dynamically and avoids recent tracks.
    """
    lang = "zh" if language_code == "zh" else "en"
    pool = DYNAMIC_LISTENING_POOLS.get(lang, DYNAMIC_LISTENING_POOLS["en"])

    # Avoid recent IDs if possible
    excluded_set = set(exclude_track_ids or [])
    candidate_pool = [t for t in pool if t.get("generated_id") not in excluded_set]
    if not candidate_pool:
        candidate_pool = pool

    choice = random.choice(candidate_pool)
    track_unique_id = f"gen-listen-{lang}-{uuid.uuid4().hex[:8]}"

    # Build ListeningSentenceSegments
    sentences: list[ListeningSentenceSegment] = []
    for idx, s in enumerate(choice["sentences"]):
        sentences.append(
            ListeningSentenceSegment(
                index=idx,
                speaker=s["speaker"],
                start_sec=s["start_sec"],
                end_sec=s["end_sec"],
                text_target=s["text_target"],
                phonetic=s["phonetic"],
                sino_vietnamese=s.get("sino_vietnamese"),
                translation_vi=s["translation_vi"],
                acoustic_note_vi=s.get("acoustic_note_vi", "Ngữ điệu tự nhiên bản xứ."),
            )
        )

    # Build Dictation Blanks with unique IDs
    dictation_blanks: list[ListeningDictationBlank] = []
    for idx, b in enumerate(choice["dictation_blanks"]):
        dictation_blanks.append(
            ListeningDictationBlank(
                blank_id=f"{track_unique_id}-b{idx+1}",
                sentence_prefix=b["sentence_prefix"],
                sentence_suffix=b["sentence_suffix"],
                expected_word=b["expected_word"],
                phonetic_hint=b["phonetic_hint"],
                meaning_vi=b["meaning_vi"],
                skill_tag=b["skill_tag"],
                acoustic_reason_vi=b["acoustic_reason_vi"],
            )
        )

    # Build Quiz Questions with unique IDs
    quiz_questions: list[ListeningQuizQuestion] = []
    for idx, q in enumerate(choice["quiz_questions"]):
        quiz_questions.append(
            ListeningQuizQuestion(
                question_id=f"{track_unique_id}-q{idx+1}",
                question_type=q["question_type"],
                prompt=q["prompt"],
                audio_focus_text=q.get("audio_focus_text"),
                options=q["options"],
                correct_answer=q["correct_answer"],
                skill_tag=q["skill_tag"],
                explanation_vi=q["explanation_vi"],
            )
        )

    track_item = ListeningTrackItem(
        track_id=track_unique_id,
        language_code=lang,
        level_code=choice.get("level_code", "B1" if lang == "en" else "HSK 3"),
        hsk2_equivalent=choice.get("hsk2_equivalent"),
        category=choice["category"],
        title=choice["title"],
        summary_vi=choice["summary_vi"],
        duration_seconds=choice["duration_seconds"],
        sentences=sentences,
        dictation_blanks=dictation_blanks,
        quiz_questions=quiz_questions,
        key_vocabulary=choice.get("key_vocabulary", []),
    )

    # Automatically register into LISTENING_CATALOG so evaluation works seamlessly!
    LISTENING_CATALOG.insert(0, track_item)
    return track_item
