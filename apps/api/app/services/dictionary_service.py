"""
Smart Dictionary Lookup & Multi-Language Sentence Translator (ZH <-> EN <-> VI) with Word Breakdown & Voice Support.
"""

from __future__ import annotations

import re
import httpx
from pydantic import BaseModel
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.vocabulary import Vocabulary


class DictionaryEntryItem(BaseModel):
    id: str
    term: str
    language_code: str
    phonetic: str
    sino_vietnamese: str | None = None
    part_of_speech: str
    meaning_vi: str
    meaning_en: str
    example_target: str
    example_phonetic: str
    example_vi: str
    level_tag: str
    hsk2_level_tag: str | None = None


class TranslateAndAnalyzeRequest(BaseModel):
    text: str
    source_lang: str = "auto"
    target_lang: str = "vi"  # "vi" | "en" | "zh"


class WordBreakdownItem(BaseModel):
    token: str
    phonetic: str
    sino_vietnamese: str | None = None
    part_of_speech: str
    meaning_vi: str
    meaning_en: str
    level_tag: str


class TranslateAndAnalyzeResponse(BaseModel):
    source_text: str
    detected_language: str  # "zh" | "en" | "vi"
    source_phonetic: str
    translation_vi: str
    translation_en: str
    translation_zh: str
    translation_zh_pinyin: str
    word_breakdown: list[WordBreakdownItem]


# Built-in high-frequency bilingual phrase & word dictionary for instant offline/hybrid accuracy
CURATED_SENTENCE_MAP: dict[str, dict[str, str]] = {
    "你好！我想提高我的商业英语和中文水平。": {
        "phonetic": "Nǐ hǎo! Wǒ xiǎng tígāo wǒ de shāngyè Yīngyǔ hé Zhōngwén shuǐpíng.",
        "vi": "Xin chào! Tôi muốn nâng cao trình độ tiếng Anh thương mại và tiếng Trung của mình.",
        "en": "Hello! I want to improve my business English and Chinese proficiency.",
        "zh": "你好！我想提高我的商业英语和中文水平。",
        "zh_pinyin": "Nǐ hǎo! Wǒ xiǎng tígāo wǒ de shāngyè Yīngyǔ hé Zhōngwén shuǐpíng.",
    },
    "We need to negotiate the contract terms before launching the sustainable strategy.": {
        "phonetic": "/wi niːd tə nɪˈɡəʊʃieɪt ðə ˈkɒntrækt tɜːmz bɪˈfɔː ˈlɔːntʃɪŋ ðə səˈsteɪnəbl ˈstrætədʒi/",
        "vi": "Chúng ta cần đàm phán các điều khoản hợp đồng trước khi triển khai chiến lược bền vững.",
        "en": "We need to negotiate the contract terms before launching the sustainable strategy.",
        "zh": "在启动可持续发展战略之前，我们需要协商合同条款。",
        "zh_pinyin": "Zài qǐdòng kě chíxù fāzhǎn zhànlüè zhīqián, wǒmen xūyào xiéshāng hétong tiáokuǎn.",
    },
    "Tôi muốn đặt lịch hẹn phỏng vấn và cải thiện kỹ năng giao tiếp mỗi ngày.": {
        "phonetic": "",
        "vi": "Tôi muốn đặt lịch hẹn phỏng vấn và cải thiện kỹ năng giao tiếp mỗi ngày.",
        "en": "I would like to schedule an interview appointment and improve my communication skills every day.",
        "zh": "我想预约面试，并且每天提高我的沟通技巧。",
        "zh_pinyin": "Wǒ xiǎng yùyuē miànshì, bìngqiě měitiān tígāo wǒ de gōutōng jìqiǎo.",
    },
    "人工智能与环境保护": {
        "phonetic": "Réngōng zhìnéng yǔ huánjìng bǎohù",
        "vi": "Trí tuệ nhân tạo và bảo vệ môi trường",
        "en": "Artificial intelligence and environmental protection",
        "zh": "人工智能与环境保护",
        "zh_pinyin": "Réngōng zhìnéng yǔ huánjìng bǎohù",
    },
}

# Built-in supplemental vocabulary for common sentence tokens & dictionary queries
SUPPLEMENTAL_LEXICON: list[dict[str, str]] = [
    {
        "id": "sup-zh-1",
        "term": "你好",
        "language_code": "zh",
        "phonetic": "nǐ hǎo",
        "sino_vietnamese": "NHĨ HẢO",
        "part_of_speech": "interj",
        "meaning_vi": "xin chào",
        "meaning_en": "hello; hi",
        "example_target": "你好！很高兴认识你。",
        "example_phonetic": "Nǐ hǎo! Hěn gāoxìng rènshi nǐ.",
        "example_vi": "Xin chào! Rất vui được làm quen với bạn.",
        "level_tag": "HSK 1",
    },
    {
        "id": "sup-zh-2",
        "term": "提高",
        "language_code": "zh",
        "phonetic": "tígāo",
        "sino_vietnamese": "ĐỀ CAO",
        "part_of_speech": "verb",
        "meaning_vi": "nâng cao, cải thiện",
        "meaning_en": "to improve; to raise; to enhance",
        "example_target": "我想提高我的中文水平。",
        "example_phonetic": "Wǒ xiǎng tígāo wǒ de Zhōngwén shuǐpíng.",
        "example_vi": "Tôi muốn nâng cao trình độ tiếng Trung của mình.",
        "level_tag": "HSK 3",
    },
    {
        "id": "sup-zh-3",
        "term": "商业",
        "language_code": "zh",
        "phonetic": "shāngyè",
        "sino_vietnamese": "THƯƠNG NGHIỆP",
        "part_of_speech": "noun",
        "meaning_vi": "thương mại, kinh doanh",
        "meaning_en": "business; commerce; trade",
        "example_target": "上海是中国的商业中心。",
        "example_phonetic": "Shànghǎi shì Zhōngguó de shāngyè zhōngxīn.",
        "example_vi": "Thượng Hải là trung tâm thương mại của Trung Quốc.",
        "level_tag": "HSK 4",
    },
    {
        "id": "sup-zh-4",
        "term": "水平",
        "language_code": "zh",
        "phonetic": "shuǐpíng",
        "sino_vietnamese": "THỦY BÌNH",
        "part_of_speech": "noun",
        "meaning_vi": "trình độ, mức độ",
        "meaning_en": "level; standard; proficiency",
        "example_target": "他的汉语水平很高。",
        "example_phonetic": "Tā de Hànyǔ shuǐpíng hěn gāo.",
        "example_vi": "Trình độ tiếng Hán của anh ấy rất cao.",
        "level_tag": "HSK 3",
    },
    {
        "id": "sup-zh-5",
        "term": "人工智能",
        "language_code": "zh",
        "phonetic": "réngōng zhìnéng",
        "sino_vietnamese": "NHÂN CÔNG TRÍ NĂNG",
        "part_of_speech": "noun",
        "meaning_vi": "trí tuệ nhân tạo (AI)",
        "meaning_en": "artificial intelligence (AI)",
        "example_target": "人工智能正在改变教育行业。",
        "example_phonetic": "Réngōng zhìnéng zhèngzài gǎibiàn jiàoyù hángyè.",
        "example_vi": "Trí tuệ nhân tạo đang thay đổi ngành giáo dục.",
        "level_tag": "HSK 3.0 Band 6",
    },
    {
        "id": "sup-zh-6",
        "term": "环境",
        "language_code": "zh",
        "phonetic": "huánjìng",
        "sino_vietnamese": "HOÀN CẢNH",
        "part_of_speech": "noun",
        "meaning_vi": "môi trường, hoàn cảnh",
        "meaning_en": "environment; surroundings",
        "example_target": "保护自然环境是每个人的责任。",
        "example_phonetic": "Bǎohù zìrán huánjìng shì měi gè rén de zérèn.",
        "example_vi": "Bảo vệ môi trường tự nhiên là trách nhiệm của mỗi người.",
        "level_tag": "HSK 3",
    },
    {
        "id": "sup-zh-7",
        "term": "保护",
        "language_code": "zh",
        "phonetic": "bǎohù",
        "sino_vietnamese": "BẢO HỘ",
        "part_of_speech": "verb",
        "meaning_vi": "bảo vệ, giữ gìn",
        "meaning_en": "to protect; to safeguard",
        "example_target": "我们要保护野生动物。",
        "example_phonetic": "Wǒmen yào bǎohù yěshēng dòngwù.",
        "example_vi": "Chúng ta cần bảo vệ động vật hoang dã.",
        "level_tag": "HSK 4",
    },
    {
        "id": "sup-en-1",
        "term": "negotiate",
        "language_code": "en",
        "phonetic": "/nɪˈɡəʊʃieɪt/",
        "sino_vietnamese": None,
        "part_of_speech": "verb",
        "meaning_vi": "đàm phán, thương lượng",
        "meaning_en": "obtain or bring about by discussion",
        "example_target": "We need to negotiate the contract terms carefully.",
        "example_phonetic": "/wi niːd tə nɪˈɡəʊʃieɪt ðə ˈkɒntrækt tɜːmz ˈkeəfəli/",
        "example_vi": "Chúng ta cần đàm phán cẩn thận các điều khoản hợp đồng.",
        "level_tag": "TOEIC 750+ • IELTS 6.5",
    },
    {
        "id": "sup-en-2",
        "term": "contract",
        "language_code": "en",
        "phonetic": "/ˈkɒntrækt/",
        "sino_vietnamese": None,
        "part_of_speech": "noun",
        "meaning_vi": "hợp đồng, giao kèo",
        "meaning_en": "a written or spoken agreement enforceable by law",
        "example_target": "Both parties signed the commercial contract yesterday.",
        "example_phonetic": "/bəʊθ ˈpɑːtiz saɪnd ðə kəˈmɜːʃl ˈkɒntrækt ˈjestədeɪ/",
        "example_vi": "Cả hai bên đã ký hợp đồng thương mại ngày hôm qua.",
        "level_tag": "TOEIC 600+",
    },
    {
        "id": "sup-en-3",
        "term": "sustainable",
        "language_code": "en",
        "phonetic": "/səˈsteɪnəbl/",
        "sino_vietnamese": None,
        "part_of_speech": "adj",
        "meaning_vi": "bền vững, thân thiện môi trường lâu dài",
        "meaning_en": "able to be maintained at a certain rate or level",
        "example_target": "Sustainable development is a priority for modern enterprises.",
        "example_phonetic": "/səˈsteɪnəbl dɪˈveləpmənt ɪz ə praɪˈɒrəti fɔː ˈmɒdn ˈentəpraɪzɪz/",
        "example_vi": "Phát triển bền vững là ưu tiên hàng đầu của các doanh nghiệp hiện đại.",
        "level_tag": "IELTS Band 7.0",
    },
    {
        "id": "sup-en-4",
        "term": "strategy",
        "language_code": "en",
        "phonetic": "/ˈstrætədʒi/",
        "sino_vietnamese": None,
        "part_of_speech": "noun",
        "meaning_vi": "chiến lược, sách lược",
        "meaning_en": "a plan of action designed to achieve a long-term aim",
        "example_target": "The board approved our new marketing strategy.",
        "example_phonetic": "/ðə bɔːd əˈpruːvd ˈaʊə njuː ˈmɑːkɪtɪŋ ˈstrætədʒi/",
        "example_vi": "Hội đồng quản trị đã phê duyệt chiến lược tiếp thị mới của chúng tôi.",
        "level_tag": "TOEIC 700+ • IELTS 6.5",
    },
]


def _detect_language(text: str) -> str:
    if re.search(r"[\u4e00-\u9fff]", text):
        return "zh"
    if re.search(
        r"[àáạảãâầấậẩẫăằắặẳẵèéẹẻẽêềếệểễìíịỉĩòóọỏõôồốộổỗơờớợởỡùúụủũưừứựửữỳýỵỷỹđ]",
        text.lower(),
    ):
        return "vi"
    return "en"


async def _google_translate_gtx(
    text: str, source_lang: str, target_lang: str
) -> tuple[str, str]:
    """
    Optional unofficial Google Translate GTX lookup (disabled by default unless
    ENABLE_UNOFFICIAL_TRANSLATE_FALLBACK=true) so local DB/lexicon lookup remains deterministic.
    """
    if not settings.ENABLE_UNOFFICIAL_TRANSLATE_FALLBACK:
        return "", ""
    tl = "zh-CN" if target_lang == "zh" else target_lang
    sl = "zh-CN" if source_lang == "zh" else source_lang
    url = "https://translate.googleapis.com/translate_a/single"
    params = [
        ("client", "gtx"),
        ("sl", sl),
        ("tl", tl),
        ("dt", "t"),
        ("dt", "rm"),
        ("q", text),
    ]
    try:
        async with httpx.AsyncClient(timeout=3.5) as client:
            resp = await client.get(url, params=params)
            if resp.status_code == 200:
                data = resp.json()
                translated_parts: list[str] = []
                roman_parts: list[str] = []
                if (
                    isinstance(data, list)
                    and len(data) > 0
                    and isinstance(data[0], list)
                ):
                    for seg in data[0]:
                        if isinstance(seg, list):
                            if len(seg) > 0 and seg[0]:
                                translated_parts.append(str(seg[0]))
                            if tl == "zh-CN" and len(seg) > 2 and seg[2]:
                                roman_parts.append(str(seg[2]))
                            elif sl == "zh-CN" and len(seg) > 3 and seg[3]:
                                roman_parts.append(str(seg[3]))
                return (
                    "".join(translated_parts).strip(),
                    " ".join(roman_parts).strip(),
                )
    except Exception:
        pass
    return "", ""


async def search_dictionary_entries(
    db: AsyncSession,
    query: str,
    language_code: str | None = None,
    limit: int = 36,
) -> list[DictionaryEntryItem]:
    q_clean = query.strip()
    stmt = select(Vocabulary)
    if language_code in ("en", "zh"):
        stmt = stmt.where(Vocabulary.language_code == language_code)

    if q_clean:
        pattern = f"%{q_clean}%"
        stmt = stmt.where(
            or_(
                Vocabulary.term.ilike(pattern),
                Vocabulary.phonetic.ilike(pattern),
                Vocabulary.sino_vietnamese.ilike(pattern),
                Vocabulary.meaning_vi.ilike(pattern),
                Vocabulary.meaning_en.ilike(pattern),
            )
        )

    stmt = stmt.limit(limit)
    rows = (await db.execute(stmt)).scalars().all()

    results: list[DictionaryEntryItem] = []
    seen_terms: set[str] = set()
    for vocab in rows:
        seen_terms.add(vocab.term.lower())
        results.append(
            DictionaryEntryItem(
                id=str(vocab.id),
                term=vocab.term,
                language_code=vocab.language_code,
                phonetic=vocab.phonetic or vocab.term,
                sino_vietnamese=vocab.sino_vietnamese,
                part_of_speech=vocab.part_of_speech or "word",
                meaning_vi=vocab.meaning_vi,
                meaning_en=vocab.meaning_en or vocab.meaning_vi,
                example_target=vocab.example_target or vocab.term,
                example_phonetic=vocab.example_phonetic or "",
                example_vi=vocab.example_vi or vocab.meaning_vi,
                level_tag=vocab.level_tag or "HSK / IELTS",
                hsk2_level_tag=vocab.hsk2_level_tag,
            )
        )

    for sup in SUPPLEMENTAL_LEXICON:
        if len(results) >= limit:
            break
        if language_code in ("en", "zh") and sup["language_code"] != language_code:
            continue
        if sup["term"].lower() in seen_terms:
            continue
        if q_clean:
            q_low = q_clean.lower()
            haystack = " ".join(
                str(sup.get(k, "") or "").lower()
                for k in ("term", "phonetic", "sino_vietnamese", "meaning_vi", "meaning_en")
            )
            if q_low not in haystack:
                continue
        seen_terms.add(sup["term"].lower())
        results.append(DictionaryEntryItem(**sup))

    return results


async def translate_and_analyze_text(
    db: AsyncSession,
    payload: TranslateAndAnalyzeRequest,
) -> TranslateAndAnalyzeResponse:
    raw_text = payload.text.strip()
    if not raw_text:
        return TranslateAndAnalyzeResponse(
            source_text="",
            detected_language="zh",
            source_phonetic="",
            translation_vi="",
            translation_en="",
            translation_zh="",
            translation_zh_pinyin="",
            word_breakdown=[],
        )

    detected = _detect_language(raw_text)

    # 1. Extract matching vocabulary items from DB for word-by-word breakdown
    all_vocab = (await db.execute(select(Vocabulary))).scalars().all()

    breakdown: list[WordBreakdownItem] = []
    seen_terms: set[str] = set()

    if detected == "zh":
        zh_vocabs = [
            v for v in all_vocab if v.language_code == "zh" and v.term in raw_text
        ]
        zh_vocabs.sort(key=lambda item: len(item.term), reverse=True)
        for v in zh_vocabs:
            if v.term not in seen_terms:
                seen_terms.add(v.term)
                breakdown.append(
                    WordBreakdownItem(
                        token=v.term,
                        phonetic=v.phonetic or v.term,
                        sino_vietnamese=v.sino_vietnamese,
                        part_of_speech=v.part_of_speech or "word",
                        meaning_vi=v.meaning_vi,
                        meaning_en=v.meaning_en or v.meaning_vi,
                        level_tag=v.level_tag or "HSK 3.0",
                    )
                )
        for sup in SUPPLEMENTAL_LEXICON:
            if sup["language_code"] == "zh" and sup["term"] in raw_text and sup["term"] not in seen_terms:
                seen_terms.add(sup["term"])
                breakdown.append(
                    WordBreakdownItem(
                        token=sup["term"],
                        phonetic=sup["phonetic"],
                        sino_vietnamese=sup.get("sino_vietnamese"),
                        part_of_speech=sup["part_of_speech"],
                        meaning_vi=sup["meaning_vi"],
                        meaning_en=sup["meaning_en"],
                        level_tag=sup["level_tag"],
                    )
                )
    else:
        lower_tokens = set(re.findall(r"[a-zA-ZÀ-ỹ]+", raw_text.lower()))
        for v in all_vocab:
            term_low = v.term.lower()
            if (
                term_low in lower_tokens
                or (len(term_low) > 3 and term_low in raw_text.lower())
            ) and v.term not in seen_terms:
                seen_terms.add(v.term)
                breakdown.append(
                    WordBreakdownItem(
                        token=v.term,
                        phonetic=v.phonetic or v.term,
                        sino_vietnamese=v.sino_vietnamese,
                        part_of_speech=v.part_of_speech or "word",
                        meaning_vi=v.meaning_vi,
                        meaning_en=v.meaning_en or v.meaning_vi,
                        level_tag=v.level_tag or "TOEIC / IELTS",
                    )
                )
        for sup in SUPPLEMENTAL_LEXICON:
            term_low = sup["term"].lower()
            if (term_low in lower_tokens or (len(term_low) > 3 and term_low in raw_text.lower())) and sup["term"] not in seen_terms:
                seen_terms.add(sup["term"])
                breakdown.append(
                    WordBreakdownItem(
                        token=sup["term"],
                        phonetic=sup["phonetic"],
                        sino_vietnamese=sup.get("sino_vietnamese"),
                        part_of_speech=sup["part_of_speech"],
                        meaning_vi=sup["meaning_vi"],
                        meaning_en=sup["meaning_en"],
                        level_tag=sup["level_tag"],
                    )
                )

    breakdown = breakdown[:12]

    # 2. Check exact curated sentence match first
    if raw_text in CURATED_SENTENCE_MAP:
        cur = CURATED_SENTENCE_MAP[raw_text]
        return TranslateAndAnalyzeResponse(
            source_text=raw_text,
            detected_language=detected,
            source_phonetic=cur.get("phonetic", ""),
            translation_vi=cur.get("vi", ""),
            translation_en=cur.get("en", ""),
            translation_zh=cur.get("zh", raw_text),
            translation_zh_pinyin=cur.get("zh_pinyin", cur.get("phonetic", "")),
            word_breakdown=breakdown,
        )

    # 3. Check if raw_text is an exact single word in our DB
    exact_match = next(
        (v for v in all_vocab if v.term.lower() == raw_text.lower()),
        None,
    )
    if exact_match:
        v = exact_match
        lc = v.language_code
        zh_trans = v.term if lc == "zh" else ""
        zh_pin = v.phonetic if lc == "zh" else ""
        if lc == "en":
            zh_trans, zh_pin = await _google_translate_gtx(raw_text, "en", "zh")
        return TranslateAndAnalyzeResponse(
            source_text=raw_text,
            detected_language=lc,
            source_phonetic=v.phonetic or "",
            translation_vi=v.meaning_vi,
            translation_en=v.meaning_en or v.term,
            translation_zh=zh_trans or v.term,
            translation_zh_pinyin=zh_pin,
            word_breakdown=breakdown,
        )

    # 4. Translate full sentence or arbitrary word across VI, EN, ZH
    trans_vi = raw_text if detected == "vi" else ""
    trans_en = raw_text if detected == "en" else ""
    trans_zh = raw_text if detected == "zh" else ""
    zh_pinyin = ""
    src_phonetic = ""

    if detected == "zh":
        trans_vi, pin_from_vi = await _google_translate_gtx(raw_text, "zh", "vi")
        trans_en, pin_from_en = await _google_translate_gtx(raw_text, "zh", "en")
        zh_pinyin = (
            pin_from_vi
            or pin_from_en
            or " ".join(b.phonetic for b in breakdown)
        )
        src_phonetic = zh_pinyin
    elif detected == "en":
        trans_vi, _ = await _google_translate_gtx(raw_text, "en", "vi")
        trans_zh, zh_pinyin = await _google_translate_gtx(raw_text, "en", "zh")
        src_phonetic = " ".join(
            b.phonetic for b in breakdown if b.phonetic.startswith("/")
        )
    else:
        trans_zh, zh_pinyin = await _google_translate_gtx(raw_text, "vi", "zh")
        trans_en, _ = await _google_translate_gtx(raw_text, "vi", "en")

    if not trans_vi:
        trans_vi = (
            " / ".join(f"{b.token}: {b.meaning_vi}" for b in breakdown)
            if breakdown
            else f"[Bản dịch Tiếng Việt]: {raw_text}"
        )
    if not trans_en:
        trans_en = (
            " / ".join(f"{b.token}: {b.meaning_en}" for b in breakdown)
            if breakdown
            else raw_text
        )
    if not trans_zh:
        trans_zh = raw_text

    return TranslateAndAnalyzeResponse(
        source_text=raw_text,
        detected_language=detected,
        source_phonetic=src_phonetic,
        translation_vi=trans_vi,
        translation_en=trans_en,
        translation_zh=trans_zh,
        translation_zh_pinyin=zh_pinyin,
        word_breakdown=breakdown,
    )
