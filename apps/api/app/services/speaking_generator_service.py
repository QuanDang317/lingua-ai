"""
Continuous Practice Generator for AI Voice Speaking Studio (English & Chinese Mandarin).
Generates diverse, level-appropriate speaking topics, cue cards & native conversational prompts.
"""

from __future__ import annotations

import random
import uuid

from app.schemas.voice import (
    CueCardPrompt,
    SampleUtteranceOption,
    VoiceScenarioPreset,
)
from app.services.voice_service import VOICE_SCENARIO_PRESETS

DYNAMIC_SPEAKING_POOLS: dict[str, list[dict]] = {
    "en": [
        {
            "mode": "ielts_speaking",
            "mode_label": "4. IELTS Speaking Simulator",
            "title": "IELTS Speaking Part 2 & 3: Sustainable Urban Living & Green Transport",
            "subtitle_vi": "Luyện nói chuyên sâu về phát triển đô thị bền vững, phương tiện giao thông xanh và chính sách giảm lượng khí thải carbon.",
            "target_level": "CEFR B1–C1 (IELTS 6.5–8.0)",
            "ai_persona": "Dr. Eleanor Vance – Cambridge Senior Examiner",
            "opening_line_target": "Good morning. In this speaking task, I would like you to discuss the role of green public transportation in reducing urban pollution. What steps should modern cities prioritize?",
            "opening_line_phonetic": "/ɡʊd ˈmɔː.nɪŋ | ɪn ðɪs ˈspiː.kɪŋ tɑːsk aɪ wʊd laɪk juː tuː dɪˈskʌs/",
            "opening_line_vi": "Chào buổi sáng. Trong bài luyện nói này, tôi muốn bạn thảo luận về vai trò của giao thông công cộng xanh trong việc giảm thiểu ô nhiễm đô thị. Các thành phố hiện đại nên ưu tiên những bước nào?",
            "cue_card": {
                "topic_title": "Describe a sustainable initiative or green project in your city that you admire.",
                "prep_time_seconds": 60,
                "speak_time_seconds": 120,
                "bullet_points": [
                    "What the project or initiative is and where it is located",
                    "How it helps reduce pollution or conserve natural resources",
                    "What challenges the local government faced when implementing it",
                    "And explain why you think this project is essential for future generations.",
                ],
                "exam_note_vi": "Sử dụng từ vựng nâng cao: sustainable infrastructure, renewable energy grid, carbon-neutral, environmental stewardship.",
            },
            "sample_utterances": [
                {
                    "label_vi": "🎯 Trả lời mạch lạc, cấu trúc Band 7.5+",
                    "spoken_text": "I strongly believe that investing in electric bus rapid transit is the most viable solution to combat air pollution in metropolitan areas.",
                    "phonetic_hint": "/aɪ ˈstrɒŋ.li bɪˈliːv ðæt ɪnˈvest.ɪŋ ɪn ɪˈlek.trɪk bʌs ˈræp.ɪd ˈtræn.zɪt/",
                    "simulated_audio_note": "Sử dụng cụm từ học thuật 'viable solution', 'metropolitan areas' với ngữ điệu nhấn trọng âm chuẩn.",
                },
            ],
        },
        {
            "mode": "daily_scenario",
            "mode_label": "2. Daily Conversation (Tình huống Thực tế)",
            "title": "Business Negotiation: Closing a Commercial Contract & Payment Milestones",
            "subtitle_vi": "Mô phỏng đàm phán hợp đồng thương mại quốc tế: thỏa thuận tiến độ thanh toán, cam kết bảo hành và điều khoản phạt vi phạm.",
            "target_level": "CEFR B1–B2 (TOEIC 750+)",
            "ai_persona": "Marcus Hayes – Global Procurement Director",
            "opening_line_target": "Hello! Thank you for walking us through your proposal. Before we finalize the agreement, we would like to negotiate the delivery timeline and warranty terms.",
            "opening_line_phonetic": "/həˈləʊ | ˈθæŋk juː fɔːr ˈwɔː.kɪŋ ʌs θruː jɔːr prəˈpəʊ.zəl/",
            "opening_line_vi": "Xin chào! Cảm ơn bạn đã trình bày qua đề xuất. Trước khi chốt thỏa thuận, chúng tôi muốn đàm phán về tiến độ giao hàng và điều khoản bảo hành.",
            "cue_card": {
                "topic_title": "Negotiating Key Commercial Terms",
                "prep_time_seconds": 45,
                "speak_time_seconds": 90,
                "bullet_points": [
                    "Propose a realistic delivery schedule with milestone checkpoints",
                    "Address the client's concern regarding warranty coverage",
                    "Offer a discount or value-added service in exchange for upfront payment",
                ],
                "exam_note_vi": "Dùng ngôn phong ngoại giao lịch thiệp: 'We would be willing to...', 'Provided that...', 'In return, we can offer...'.",
            },
            "sample_utterances": [
                {
                    "label_vi": "🎯 Đàm phán chuyên nghiệp & nhã nhặn",
                    "spoken_text": "We can certainly expedite the delivery schedule, provided that the initial thirty percent deposit is transferred by next Monday.",
                    "phonetic_hint": "/wiː kæn ˈsɜː.tən.li ˈek.spə.daɪt ðə dɪˈlɪv.ər.i ˈskedʒ.uːl/",
                    "simulated_audio_note": "Phát âm chuẩn từ 'expedite' (/ˈek.spə.daɪt/) và liên từ điều kiện 'provided that'.",
                },
            ],
        },
        {
            "mode": "free_talk",
            "mode_label": "1. Free Talk & Open AI Discussion",
            "title": "Open Discussion: The Ethics & Future of Generative Artificial Intelligence",
            "subtitle_vi": "Trò chuyện tự do cùng AI về tác động của công nghệ AI tạo sinh đối với giáo dục, nghề nghiệp tương lai và tính sáng tạo của con người.",
            "target_level": "CEFR B2–C1",
            "ai_persona": "Aria – AI Ethics Researcher & Conversational Tutor",
            "opening_line_target": "Hi! With the rapid rise of generative AI, many educators wonder whether AI will enhance or diminish critical thinking in students. What is your perspective on this?",
            "opening_line_phonetic": "/haɪ | wɪð ðə ˈræp.ɪd raɪz ɒv ˈdʒen.ər.ə.tɪv eɪ aɪ/",
            "opening_line_vi": "Chào bạn! Với sự phát triển nhanh chóng của AI tạo sinh, nhiều nhà giáo dục băn khoăn liệu AI sẽ nâng cao hay làm suy giảm tư duy phản biện của học sinh. Góc nhìn của bạn về vấn đề này thế nào?",
            "cue_card": {
                "topic_title": "AI in Modern Education & Workplace",
                "prep_time_seconds": 30,
                "speak_time_seconds": 90,
                "bullet_points": [
                    "How you currently use AI tools in your daily learning or work",
                    "The main benefits and potential risks of relying heavily on AI",
                    "Your personal advice for learners to remain competitive in the AI era",
                ],
                "exam_note_vi": "Tự tin nêu quan điểm cá nhân kèm ví dụ thực tế.",
            },
            "sample_utterances": [
                {
                    "label_vi": "🎯 Luận điểm sâu sắc, từ vựng phong phú",
                    "spoken_text": "In my view, AI should serve as an intellectual partner rather than a shortcut that bypasses analytical thought.",
                    "phonetic_hint": "/ɪn maɪ vjuː | eɪ aɪ ʃʊd sɜːv æz ən ˌɪn.təlˈek.tʃu.əl ˈpɑːt.nər/",
                    "simulated_audio_note": "Nối âm tự nhiên 'serve as an', phát âm chuẩn 'intellectual' (/ˌɪn.təlˈek.tʃu.əl/).",
                },
            ],
        },
    ],
    "zh": [
        {
            "mode": "hskk_speaking",
            "mode_label": "6. Chinese Speaking & HSKK Simulator",
            "title": "HSKK Trung cấp: 讨论移动支付与现代数字化生活 (Thảo luận về Thanh toán di động & Cuộc sống số)",
            "subtitle_vi": "Luyện nói chuẩn thi HSKK Trung cấp: trình bày quan điểm về sự tiện lợi của thanh toán di động và ảnh hưởng đến thói quen tiêu dùng.",
            "target_level": "HSK 3.0 Band 3–4 (HSKK Trung cấp)",
            "ai_persona": "Trương Lão Sư – Giám khảo HSKK & Chuyên gia Giảng dạy Khẩu ngữ",
            "opening_line_target": "你好！欢迎进入HSKK中级口语模拟考场。请回答：你认为移动支付给人们的生活带来了哪些最大的改变？",
            "opening_line_phonetic": "Nǐ hǎo! Huānyíng jìnrù HSKK zhōngjí kǒuyǔ mónǐ kǎochǎng. Qǐng huídá: Nǐ rènwéi yídòng zhīfù gěi rénmen de shēnghuó dài lái le nǎxiē zuì dà de gǎibiàn?",
            "opening_line_vi": "Xin chào! Chào mừng bạn vào phòng thi mô phỏng HSKK Trung cấp. Xin hãy trả lời: Bạn nghĩ thanh toán di động đã mang lại những thay đổi lớn nhất nào cho cuộc sống của mọi người?",
            "cue_card": {
                "topic_title": "HSKK Phần 3: 结合自身经历谈谈数字化生活 (Bàn về cuộc sống số hóa từ trải nghiệm bản thân)",
                "prep_time_seconds": 60,
                "speak_time_seconds": 120,
                "bullet_points": [
                    "你平时使用哪些移动支付方式？(Bình thường bạn sử dụng những hình thức thanh toán di động nào?)",
                    "这种生活方式带来了哪些便利与安全隐患？(Lối sống này mang lại sự tiện lợi và rủi ro an ninh nào?)",
                    "老年人在适应数字化生活时遇到了什么困难？(Người cao tuổi gặp khó khăn gì khi thích nghi với cuộc sống số?)",
                ],
                "exam_note_vi": "Sử dụng liên từ cao cấp: 首先 (đầu tiên), 其次 (tiếp theo), 另外 (ngoài ra), 综上所述 (tóm lại). Chú ý thanh điệu rõ ràng.",
            },
            "sample_utterances": [
                {
                    "label_vi": "🎯 Trình bày gãy gọn chuẩn cấu trúc HSKK",
                    "spoken_text": "老师好！我认为移动支付不仅极大地方便了日常购物，而且推动了整个社会的数字化发展。",
                    "phonetic_hint": "Lǎoshī hǎo! Wǒ rènwéi yídòng zhīfù bùjǐn jídà de fāngbiàn le rìcháng gòuwù, érqiě tuīdòng le zhěnggè shèhuì de shùzìhuà fāzhǎn.",
                    "simulated_audio_note": "Dùng chuẩn cặp liên từ '不仅……而且……' và thanh điệu chuẩn của '极大' (jídà - thanh 2 + thanh 4).",
                },
            ],
        },
        {
            "mode": "roleplay",
            "mode_label": "3. Roleplay (Nhập vai Nhân vật)",
            "title": "Nhập vai: Thuê căn hộ tại Thượng Hải & Thỏa thuận hợp đồng thuê nhà",
            "subtitle_vi": "Mô phỏng đàm phán thuê nhà tại Thượng Hải: hỏi về tiền đặt cọc, trang thiết bị gia dụng và tiền điện nước mạng.",
            "target_level": "HSK 3.0 Band 2–3",
            "ai_persona": "Trần Môi Giới – Quản lý Bất động sản Thượng Hải nhiệt tình",
            "opening_line_target": "您好！我是安居地产的小陈。您看中的这套两居室采光非常好，请问您打算什么时候入住？",
            "opening_line_phonetic": "Nín hǎo! Wǒ shì Ānjū Dìchǎn de Xiǎo Chén. Nín kànzhòng de zhè tào liǎngjūshì cǎiguāng hěn hǎo, qǐngwèn nín dǎsuan shénme shíhou rùzhù?",
            "opening_line_vi": "Chào bạn! Tôi là Tiểu Trần bên Bất động sản An Cư. Căn hộ hai phòng ngủ mà bạn ưng ý này đón ánh sáng rất tốt, xin hỏi bạn dự định khi nào dọn vào ở?",
            "cue_card": {
                "topic_title": "Thỏa thuận thuê nhà thực tế",
                "prep_time_seconds": 45,
                "speak_time_seconds": 90,
                "bullet_points": [
                    "Hỏi về hình thức thanh toán tiền cọc (押一付三 hay 押一付一)",
                    "Kiểm tra xem giá thuê đã bao gồm phí quản lý tòa nhà và wifi chưa",
                    "Thương lượng giảm giá nhẹ nếu ký hợp đồng thuê dài hạn 1 năm",
                ],
                "exam_note_vi": "Sử dụng từ vựng thực tế: 押金 (tiền cọc), 房租 (tiền thuê nhà), 物业费 (phí dịch vụ quản lý).",
            },
            "sample_utterances": [
                {
                    "label_vi": "🎯 Thương lượng thuê nhà khéo léo",
                    "spoken_text": "陈经理，如果我签一年的租房合同，每个月的房租可以优惠两百块吗？",
                    "phonetic_hint": "Chén jīnglǐ, rúguǒ wǒ qiān yì nián de zūfáng hétong, měi gè yuè de fángzū kěyǐ yōuhuì liǎngbǎi kuài ma?",
                    "simulated_audio_note": "Biến điệu của '一' trong '一年' (yì nián - thanh 4) và phát âm chuẩn '优惠' (yōuhuì).",
                },
            ],
        },
    ],
}


def generate_dynamic_speaking_scenario(
    language_code: str,
    target_mode: str | None = None,
    exclude_scenario_ids: list[str] | None = None,
) -> VoiceScenarioPreset:
    """
    Generate a diverse, brand-new speaking practice topic with cue cards and native prompts.
    Rotates dynamically through rich themes to prevent repetition.
    """
    lang = "zh" if language_code == "zh" else "en"
    pool = DYNAMIC_SPEAKING_POOLS.get(lang, DYNAMIC_SPEAKING_POOLS["en"])

    excluded_set = set(exclude_scenario_ids or [])
    candidate_pool = [s for s in pool if s.get("generated_id") not in excluded_set]
    if target_mode:
        matched = [s for s in candidate_pool if s["mode"] == target_mode]
        if matched:
            candidate_pool = matched
    if not candidate_pool:
        candidate_pool = pool

    choice = random.choice(candidate_pool)
    unique_id = f"gen-speak-{lang}-{uuid.uuid4().hex[:8]}"

    # Build CueCardPrompt if present
    cue_card_obj = None
    if choice.get("cue_card"):
        cc = choice["cue_card"]
        cue_card_obj = CueCardPrompt(
            topic_title=cc["topic_title"],
            prep_time_seconds=cc.get("prep_time_seconds", 60),
            speak_time_seconds=cc.get("speak_time_seconds", 120),
            bullet_points=cc.get("bullet_points", []),
            exam_note_vi=cc.get("exam_note_vi", ""),
        )

    # Build SampleUtterances
    samples: list[SampleUtteranceOption] = []
    for su in choice.get("sample_utterances", []):
        samples.append(
            SampleUtteranceOption(
                label_vi=su["label_vi"],
                spoken_text=su["spoken_text"],
                phonetic_hint=su["phonetic_hint"],
                simulated_audio_note=su["simulated_audio_note"],
            )
        )

    preset = VoiceScenarioPreset(
        scenario_id=unique_id,
        language_code=lang,
        mode=choice["mode"],
        mode_label=choice["mode_label"],
        title=choice["title"],
        subtitle_vi=choice["subtitle_vi"],
        target_level=choice.get("target_level", "CEFR B1-B2" if lang == "en" else "HSK 3"),
        ai_persona=choice.get("ai_persona", "LinguaAI Native Voice Tutor"),
        opening_line_target=choice["opening_line_target"],
        opening_line_phonetic=choice["opening_line_phonetic"],
        opening_line_vi=choice["opening_line_vi"],
        cue_card=cue_card_obj,
        sample_utterances=samples,
    )

    # Automatically register into VOICE_SCENARIO_PRESETS so session creation works seamlessly!
    VOICE_SCENARIO_PRESETS.insert(0, preset)
    return preset
