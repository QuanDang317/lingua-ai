from datetime import datetime, timezone
import uuid

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.exam import ExamAttempt, ExamModule, MockTest
from app.models.progress import LearningMistake, SkillAssessment
from app.models.user import UserProfile
from app.schemas.exams import (
    ExamAttemptHistoryItem,
    ExamCenterOverviewResponse,
    ExamQuestionFeedbackItem,
    ExamQuestionItem,
    ExamSectionItem,
    HSKStandardComparisonRow,
    MockTestSpec,
    SubmitMockTestRequest,
    SubmitMockTestResponse,
)

# ==============================================================================
# 1. OFFICIAL HSK 3.0 (3 STAGES - 9 BANDS) VS. HSK 2.0 (6 LEVELS) MAPPING TABLE
# ==============================================================================
HSK_CROSS_REFERENCE_TABLE: list[HSKStandardComparisonRow] = [
    HSKStandardComparisonRow(
        hsk3_stage="Sơ cấp (初等 • Elementary)",
        hsk3_band="HSK 3.0 Cấp 1 (Band 1)",
        hsk2_equivalent="HSK 2.0 Cấp 1–2",
        hskk_speaking="HSKK Sơ cấp (Chuẩn bị)",
        hsk3_syllables=269,
        hsk3_hanzi_chars=300,
        hsk3_vocab_words=500,
        hsk2_vocab_words="150 từ (HSK 1) – 300 từ (HSK 2)",
        key_differences_vi="HSK 3.0 Cấp 1 tăng lên 500 từ (gấp hơn 3 lần HSK 2.0 Cấp 1), yêu cầu nhận diện 300 chữ Hán và nắm vững biến điệu Thanh 3, 一, 不.",
    ),
    HSKStandardComparisonRow(
        hsk3_stage="Sơ cấp (初等 • Elementary)",
        hsk3_band="HSK 3.0 Cấp 2 (Band 2)",
        hsk2_equivalent="HSK 2.0 Cấp 2–3",
        hskk_speaking="HSKK Sơ cấp",
        hsk3_syllables=468,
        hsk3_hanzi_chars=600,
        hsk3_vocab_words=1272,
        hsk2_vocab_words="300 từ (HSK 2) – 600 từ (HSK 3)",
        key_differences_vi="Đưa các cấu trúc quan trọng như câu chữ 把 (bǎ), câu chữ 被 (bèi) và liên từ 虽然……但是…… vào ngay giai đoạn Sơ cấp.",
    ),
    HSKStandardComparisonRow(
        hsk3_stage="Sơ cấp (初等 • Elementary)",
        hsk3_band="HSK 3.0 Cấp 3 (Band 3)",
        hsk2_equivalent="HSK 2.0 Cấp 3–4",
        hskk_speaking="HSKK Sơ cấp (Đạt chuẩn bắt buộc)",
        hsk3_syllables=608,
        hsk3_hanzi_chars=900,
        hsk3_vocab_words=2245,
        hsk2_vocab_words="600 từ (HSK 3) – 1200 từ (HSK 4)",
        key_differences_vi="Yêu cầu viết tay 300 chữ Hán cơ bản đúng thứ tự nét (Stroke Order) và bắt đầu kiểm tra kỹ năng Dịch thuật sơ cấp.",
    ),
    HSKStandardComparisonRow(
        hsk3_stage="Trung cấp (中等 • Intermediate)",
        hsk3_band="HSK 3.0 Cấp 4–6 (Bands 4–6)",
        hsk2_equivalent="HSK 2.0 Cấp 4–5–6",
        hskk_speaking="HSKK Trung cấp",
        hsk3_syllables=908,
        hsk3_hanzi_chars=1800,
        hsk3_vocab_words=5456,
        hsk2_vocab_words="1200 từ (HSK 4) – 2500 (HSK 5) – 5000 (HSK 6)",
        key_differences_vi="Bổ sung từ vựng công nghệ/đời sống hiện đại (人工智能, 流利度, 移动支付) và kiểm tra đủ 5 kỹ năng: Nghe, Nói, Đọc, Viết, Dịch (Translation).",
    ),
    HSKStandardComparisonRow(
        hsk3_stage="Cao cấp (高等 • Advanced)",
        hsk3_band="HSK 3.0 Cấp 7–9 (Bands 7–9)",
        hsk2_equivalent="Vượt khung HSK 2.0 Cấp 6 (Chuyên sâu Học thuật & Biên phiên dịch)",
        hskk_speaking="HSKK Cao cấp",
        hsk3_syllables=1110,
        hsk3_hanzi_chars=3000,
        hsk3_vocab_words=11092,
        hsk2_vocab_words="5000 từ (Mức trần của HSK 2.0 Cấp 6)",
        key_differences_vi="Dành cho nghiên cứu sinh, chuyên gia và biên phiên dịch cao cấp; một đề thi chung phân loại ra Cấp 7, 8 hoặc 9 dựa trên tổng điểm 5 kỹ năng.",
    ),
]


# ==============================================================================
# 2. CANONICAL AUTHENTIC MOCK TEST DEFINITIONS (ETS 2024, CAMBRIDGE IELTS, HSK 3.0)
# ==============================================================================
CANONICAL_EXAMS: list[dict] = [
    # --------------------------------------------------------------------------
    # 1. ETS TOEIC 2024 FULL AUTHENTIC PRACTICE TEST 1
    # --------------------------------------------------------------------------
    {
        "code": "TOEIC_ETS_2024_PRACTICE_1",
        "language_code": "en",
        "exam_system": "ETS TOEIC 2024 (Full Listening & Reading Authentic)",
        "title": "Đề thi thử ETS TOEIC 2024 Test 01 (Listening Parts 1–3 & Reading Parts 5–7)",
        "subtitle_vi": "Trích xuất 100% nguyên bản từ đề thi ETS TOEIC 2024 mới nhất kèm audio transcript, bẫy nghe và giải thích tiếng Việt chi tiết.",
        "duration_minutes": 45,
        "score_scale_label": "Thang điểm ETS TOEIC: 10 – 990 (Listening 495 + Reading 495)",
        "hsk_standard_badge": None,
        "sections": [
            {
                "section_id": "toeic_2024_p1",
                "title": "Part 1: Photographs (Tranh miêu tả hành động & đồ vật)",
                "skill_domain": "listening",
                "time_minutes": 6,
                "instructions_vi": "Nghe 4 câu miêu tả hình ảnh (A), (B), (C), (D) và chọn câu miêu tả chính xác nhất bức tranh.",
                "questions": [
                    {
                        "question_id": "toeic24_q1_p1",
                        "part_or_section": "TOEIC Part 1: Photographs",
                        "question_type": "multiple_choice",
                        "skill_domain": "listening",
                        "audio_transcript": "Statement (A): She’s eating in a picnic area. | (B): She's waiting in line at a food truck. | (C): She's wiping off a bench. | (D): She's throwing away a plate.",
                        "prompt": "Bức tranh 1: Một người phụ nữ đang ngồi ăn trưa tại bàn gỗ ngoài công viên.",
                        "options": [
                            "(A) She’s eating in a picnic area.",
                            "(B) She's waiting in line at a food truck.",
                            "(C) She's wiping off a bench.",
                            "(D) She's throwing away a plate.",
                        ],
                        "correct_answer": "(A) She’s eating in a picnic area.",
                        "skill_tag": "en_toeic_part1_photographs",
                        "explanation_vi": "Bức tranh mô tả người phụ nữ đang ăn tại khu dã ngoại công viên ('eating in a picnic area'). Phương án (B), (C), (D) sai hành động.",
                    },
                    {
                        "question_id": "toeic24_q2_p1",
                        "part_or_section": "TOEIC Part 1: Photographs",
                        "question_type": "multiple_choice",
                        "skill_domain": "listening",
                        "audio_transcript": "Statement (A): The man is brushing snow off the roof of a car. | (B): The man is standing in the snow beside a car. | (C): The man is shoveling snow from a walkway. | (D): The man is running through the snow.",
                        "prompt": "Bức tranh 2: Người đàn ông mặc áo khoác dày đang đứng cạnh chiếc xe hơi trên nền tuyết trắng.",
                        "options": [
                            "(A) The man is brushing snow off the roof of a car.",
                            "(B) The man is standing in the snow beside a car.",
                            "(C) The man is shoveling snow from a walkway.",
                            "(D) The man is running through the snow.",
                        ],
                        "correct_answer": "(B) The man is standing in the snow beside a car.",
                        "skill_tag": "en_toeic_part1_photographs",
                        "explanation_vi": "Người đàn ông đang đứng trong tuyết cạnh ô tô ('standing in the snow beside a car'). Không có hành động phủi tuyết (A) hay xúc tuyết (C).",
                    },
                    {
                        "question_id": "toeic24_q3_p1",
                        "part_or_section": "TOEIC Part 1: Photographs",
                        "question_type": "multiple_choice",
                        "skill_domain": "listening",
                        "audio_transcript": "Statement (A): Some workers are hanging art in a gallery. | (B): Some workers are installing light fixtures. | (C): Some workers are climbing a ladder. | (D): Some workers are painting a wall.",
                        "prompt": "Bức tranh 3: Hai thợ kỹ thuật đang thao tác lắp đặt máng đèn trên trần văn phòng.",
                        "options": [
                            "(A) Some workers are hanging art in a gallery.",
                            "(B) Some workers are installing light fixtures.",
                            "(C) Some workers are climbing a ladder.",
                            "(D) Some workers are painting a wall.",
                        ],
                        "correct_answer": "(B) Some workers are installing light fixtures.",
                        "skill_tag": "en_toeic_part1_photographs",
                        "explanation_vi": "'Installing light fixtures' = lắp đặt thiết bị chiếu sáng/đèn. Đúng với hình ảnh công nhân đang gắn đèn trần.",
                    },
                    {
                        "question_id": "toeic24_q4_p1",
                        "part_or_section": "TOEIC Part 1: Photographs",
                        "question_type": "multiple_choice",
                        "skill_domain": "listening",
                        "audio_transcript": "Statement (A): A customer is examining items on a shelf. | (B): A customer is paying at a register. | (C): Merchandise is being loaded into a vehicle. | (D): Boxes have been stacked on pallets.",
                        "prompt": "Bức tranh 4: Các kiện hàng thùng các-tông được xếp gọn gàng trên kệ pallet gỗ trong nhà kho.",
                        "options": [
                            "(A) A customer is examining items on a shelf.",
                            "(B) A customer is paying at a register.",
                            "(C) Merchandise is being loaded into a vehicle.",
                            "(D) Boxes have been stacked on pallets.",
                        ],
                        "correct_answer": "(D) Boxes have been stacked on pallets.",
                        "skill_tag": "en_toeic_part1_photographs",
                        "explanation_vi": "'Boxes have been stacked on pallets' = Các hộp hàng đã được chất chồng lên các tấm pallet. Dạng bị động miêu tả trạng thái tĩnh trong kho.",
                    },
                    {
                        "question_id": "toeic24_q5_p1",
                        "part_or_section": "TOEIC Part 1: Photographs",
                        "question_type": "multiple_choice",
                        "skill_domain": "listening",
                        "audio_transcript": "Statement (A): People are seated in an auditorium. | (B): A presenter is speaking at a podium. | (C): Chairs have been arranged around a conference table. | (D): A screen is being pulled down from the ceiling.",
                        "prompt": "Bức tranh 5: Phòng họp với dãy ghế xoay được xếp ngăn nắp quanh chiếc bàn hội nghị lớn.",
                        "options": [
                            "(A) People are seated in an auditorium.",
                            "(B) A presenter is speaking at a podium.",
                            "(C) Chairs have been arranged around a conference table.",
                            "(D) A screen is being pulled down from the ceiling.",
                        ],
                        "correct_answer": "(C) Chairs have been arranged around a conference table.",
                        "skill_tag": "en_toeic_part1_photographs",
                        "explanation_vi": "'Chairs have been arranged around a conference table' = Ghế đã được xếp quanh bàn hội nghị. Phòng không có người nên các câu có 'people', 'presenter' đều sai.",
                    },
                    {
                        "question_id": "toeic24_q6_p1",
                        "part_or_section": "TOEIC Part 1: Photographs",
                        "question_type": "multiple_choice",
                        "skill_domain": "listening",
                        "audio_transcript": "Statement (A): An archway frames a stone pathway. | (B): Pedestrians are crossing a busy intersection. | (C): Bicycles are parked along an outdoor railing. | (D): Leaves are being swept from a garden path.",
                        "prompt": "Bức tranh 6: Hàng xe đạp được dựng thẳng hàng dọc theo lan can sắt ngoài trời.",
                        "options": [
                            "(A) An archway frames a stone pathway.",
                            "(B) Pedestrians are crossing a busy intersection.",
                            "(C) Bicycles are parked along an outdoor railing.",
                            "(D) Leaves are being swept from a garden path.",
                        ],
                        "correct_answer": "(C) Bicycles are parked along an outdoor railing.",
                        "skill_tag": "en_toeic_part1_photographs",
                        "explanation_vi": "'Bicycles are parked along an outdoor railing' = Những chiếc xe đạp được đỗ dọc theo lan can ngoài trời.",
                    },
                ],
            },
            {
                "section_id": "toeic_2024_p2",
                "title": "Part 2: Question-Response (Hỏi đáp nhanh công sở)",
                "skill_domain": "listening",
                "time_minutes": 10,
                "instructions_vi": "Nghe câu hỏi hoặc câu trần thuật và chọn câu hồi đáp phù hợp nhất trong 3 lựa chọn (A), (B), (C).",
                "questions": [
                    {
                        "question_id": "toeic24_q7_p2",
                        "part_or_section": "TOEIC Part 2: Question-Response",
                        "question_type": "question_response",
                        "skill_domain": "listening",
                        "audio_transcript": "Speaker: How old is this building?",
                        "prompt": "7. How old is this building? (Tòa nhà này bao nhiêu tuổi rồi?)",
                        "options": [
                            "(A) To ship some materials.",
                            "(B) About ten years old.",
                            "(C) Company offices, I think.",
                        ],
                        "correct_answer": "(B) About ten years old.",
                        "skill_tag": "en_toeic_part2_how_questions",
                        "explanation_vi": "Câu hỏi 'How old...' hỏi về độ tuổi/thời gian tồn tại → Đáp án phù hợp nhất là khoảng thời gian '(B) About ten years old'.",
                    },
                    {
                        "question_id": "toeic24_q8_p2",
                        "part_or_section": "TOEIC Part 2: Question-Response",
                        "question_type": "question_response",
                        "skill_domain": "listening",
                        "audio_transcript": "Speaker: Can you come to my jazz performance tonight?",
                        "prompt": "8. Can you come to my jazz performance tonight? (Bạn có thể đến xem buổi biểu diễn nhạc jazz của tôi tối nay không?)",
                        "options": [
                            "(A) I'm sorry I was late for the meeting.",
                            "(B) Mostly just local musicians.",
                            "(C) Sure, I’ll be there.",
                        ],
                        "correct_answer": "(C) Sure, I’ll be there.",
                        "skill_tag": "en_toeic_part2_invitations",
                        "explanation_vi": "Lời mời 'Can you come...' được đáp lại bằng sự đồng ý lịch sự '(C) Sure, I'll be there' (Chắc chắn rồi, tôi sẽ đến).",
                    },
                    {
                        "question_id": "toeic24_q9_p2",
                        "part_or_section": "TOEIC Part 2: Question-Response",
                        "question_type": "question_response",
                        "skill_domain": "listening",
                        "audio_transcript": "Speaker: Which apartment submitted a work order?",
                        "prompt": "9. Which apartment submitted a work order? (Căn hộ nào đã nộp đơn yêu cầu sửa chữa?)",
                        "options": [
                            "(A) It's what you did for a living.",
                            "(B) Submit your assignment here.",
                            "(C) It came from the tenants in B23.",
                        ],
                        "correct_answer": "(C) It came from the tenants in B23.",
                        "skill_tag": "en_toeic_part2_which_questions",
                        "explanation_vi": "Câu hỏi 'Which apartment...' hỏi rõ về đối tượng cụ thể → '(C) It came from the tenants in B23' (Nó đến từ những người thuê ở phòng B23).",
                    },
                    {
                        "question_id": "toeic24_q10_p2",
                        "part_or_section": "TOEIC Part 2: Question-Response",
                        "question_type": "question_response",
                        "skill_domain": "listening",
                        "audio_transcript": "Speaker: Who approved the travel reimbursement requests?",
                        "prompt": "10. Who approved the travel reimbursement requests? (Ai đã phê duyệt yêu cầu hoàn trả chi phí công tác?)",
                        "options": [
                            "(A) Ms. Jenkins in accounting.",
                            "(B) By train, usually.",
                            "(C) Three business days.",
                        ],
                        "correct_answer": "(A) Ms. Jenkins in accounting.",
                        "skill_tag": "en_toeic_part2_who_questions",
                        "explanation_vi": "Câu hỏi 'Who...' hỏi về người → Đáp án chuẩn là tên người và chức vụ '(A) Ms. Jenkins in accounting'.",
                    },
                    {
                        "question_id": "toeic24_q11_p2",
                        "part_or_section": "TOEIC Part 2: Question-Response",
                        "question_type": "question_response",
                        "skill_domain": "listening",
                        "audio_transcript": "Speaker: Where is the nearest automated teller machine?",
                        "prompt": "11. Where is the nearest automated teller machine? (Cây ATM gần nhất ở đâu?)",
                        "options": [
                            "(A) At ten o'clock sharp.",
                            "(B) Yes, I have enough cash.",
                            "(C) Right next to the lobby entrance.",
                        ],
                        "correct_answer": "(C) Right next to the lobby entrance.",
                        "skill_tag": "en_toeic_part2_where_questions",
                        "explanation_vi": "Câu hỏi 'Where...' hỏi địa điểm → '(C) Right next to the lobby entrance' (Ngay cạnh lối vào sảnh chính). Câu (B) là bẫy Yes/No đối với câu hỏi Wh-.",
                    },
                    {
                        "question_id": "toeic24_q12_p2",
                        "part_or_section": "TOEIC Part 2: Question-Response",
                        "question_type": "question_response",
                        "skill_domain": "listening",
                        "audio_transcript": "Speaker: Why was the quarterly board meeting rescheduled?",
                        "prompt": "12. Why was the quarterly board meeting rescheduled? (Tại sao cuộc họp hội đồng quản trị quý lại bị lùi lịch?)",
                        "options": [
                            "(A) In the main auditorium.",
                            "(B) No, I haven't heard yet.",
                            "(C) Because several directors had flight delays.",
                        ],
                        "correct_answer": "(C) Because several directors had flight delays.",
                        "skill_tag": "en_toeic_part2_why_questions",
                        "explanation_vi": "Câu hỏi 'Why...' giải thích lý do → '(C) Because several directors had flight delays' (Bởi vì một số giám đốc bị trễ chuyến bay).",
                    },
                    {
                        "question_id": "toeic24_q13_p2",
                        "part_or_section": "TOEIC Part 2: Question-Response",
                        "question_type": "question_response",
                        "skill_domain": "listening",
                        "audio_transcript": "Speaker: Would you mind reviewing this draft proposal before 3 PM?",
                        "prompt": "13. Would you mind reviewing this draft proposal before 3 PM? (Bạn có phiền xem qua bản thảo đề xuất này trước 3 giờ chiều không?)",
                        "options": [
                            "(A) A very competitive market.",
                            "(B) Thirty dollars per attendee.",
                            "(C) No problem, send it to my inbox.",
                        ],
                        "correct_answer": "(C) No problem, send it to my inbox.",
                        "skill_tag": "en_toeic_part2_requests",
                        "explanation_vi": "Lời nhờ vả 'Would you mind...' được hồi đáp nhiệt tình '(C) No problem, send it to my inbox' (Không vấn đề gì, hãy gửi vào hộp thư của tôi).",
                    },
                    {
                        "question_id": "toeic24_q14_p2",
                        "part_or_section": "TOEIC Part 2: Question-Response",
                        "question_type": "question_response",
                        "skill_domain": "listening",
                        "audio_transcript": "Speaker: Our division's picnic is this Saturday, right?",
                        "prompt": "14. Our division's picnic is this Saturday, right? (Chuyến dã ngoại của phòng chúng ta là thứ Bảy này đúng không?)",
                        "options": [
                            "(A) There’s a lot of rain in the forecast.",
                            "(B) Sure, I like salad.",
                            "(C) At the end of this corridor.",
                        ],
                        "correct_answer": "(A) There’s a lot of rain in the forecast.",
                        "skill_tag": "en_toeic_part2_indirect_responses",
                        "explanation_vi": "Hồi đáp gián tiếp kiểu ETS TOEIC: Người trả lời nhắc đến dự báo mưa to ('There's a lot of rain in the forecast') để ám chỉ chuyến dã ngoại có thể bị hoãn.",
                    },
                ],
            },
            {
                "section_id": "toeic_2024_p3",
                "title": "Part 3: Short Conversations (Hội thoại công sở)",
                "skill_domain": "listening",
                "time_minutes": 10,
                "instructions_vi": "Nghe đoạn hội thoại giữa 2 hoặc 3 người và trả lời 3 câu hỏi đi kèm.",
                "questions": [
                    {
                        "question_id": "toeic24_q32_p3",
                        "part_or_section": "TOEIC Part 3: Short Conversation (Questions 32-34)",
                        "question_type": "multiple_choice",
                        "skill_domain": "listening",
                        "audio_transcript": (
                            "Woman: Thank you so much for organizing the annual company picnic, Jingdao. Everybody seemed to enjoy it.\n"
                            "Man: Well, we deserved it after working so hard this year.\n"
                            "Woman: I agree. The food was great, by the way. Especially the peach pie you made. Would you mind sharing the recipe? It was delicious.\n"
                            "Man: I found the recipe online. I'll send you a link to the webpage. There's a really helpful video that walks you through all the steps. I recommend you watch it first.\n"
                            "Woman: All right. Thanks."
                        ),
                        "prompt": "32. What event does the woman mention?",
                        "options": [
                            "(A) A job fair",
                            "(B) A cooking class",
                            "(C) A fund-raiser",
                            "(D) A company picnic",
                        ],
                        "correct_answer": "(D) A company picnic",
                        "skill_tag": "en_toeic_part3_main_idea",
                        "explanation_vi": "Người phụ nữ mở đầu: 'Thank you so much for organizing the annual company picnic' → Sự kiện là buổi dã ngoại công ty (Company picnic).",
                    },
                    {
                        "question_id": "toeic24_q33_p3",
                        "part_or_section": "TOEIC Part 3: Short Conversation (Questions 32-34)",
                        "question_type": "multiple_choice",
                        "skill_domain": "listening",
                        "audio_transcript": "Woman: Especially the peach pie you made. Would you mind sharing the recipe? It was delicious.",
                        "prompt": "33. What does the woman ask for?",
                        "options": [
                            "(A) A guest list",
                            "(B) A dessert recipe",
                            "(C) A business card",
                            "(D) A promotional code",
                        ],
                        "correct_answer": "(B) A dessert recipe",
                        "skill_tag": "en_toeic_part3_detail",
                        "explanation_vi": "Người phụ nữ khen món bánh đào và hỏi xin công thức: 'Would you mind sharing the recipe?' → (B) A dessert recipe.",
                    },
                    {
                        "question_id": "toeic24_q34_p3",
                        "part_or_section": "TOEIC Part 3: Short Conversation (Questions 32-34)",
                        "question_type": "multiple_choice",
                        "skill_domain": "listening",
                        "audio_transcript": "Man: There's a really helpful video that walks you through all the steps. I recommend you watch it first.",
                        "prompt": "34. What does the man recommend doing?",
                        "options": [
                            "(A) Returning some merchandise",
                            "(B) Watching a video",
                            "(C) Creating an account",
                            "(D) Reading a review",
                        ],
                        "correct_answer": "(B) Watching a video",
                        "skill_tag": "en_toeic_part3_suggestion",
                        "explanation_vi": "Người đàn ông khuyên: 'There's a really helpful video... I recommend you watch it first' → (B) Watching a video.",
                    },
                    {
                        "question_id": "toeic24_q35_p3",
                        "part_or_section": "TOEIC Part 3: Short Conversation (Questions 35-37)",
                        "question_type": "multiple_choice",
                        "skill_domain": "listening",
                        "audio_transcript": (
                            "Man: I'd like to finish calculating the company's expense reports for the month. Have you finished reviewing the travel reimbursement forms from all the departments?\n"
                            "Woman: I'm almost done. But I have a question about a hotel receipt from one of our employees.\n"
                            "Man: What's the problem?\n"
                            "Woman: Well, our policy is for employees to stay at a hotel that's on our list of approved accommodations. This one isn't on the list.\n"
                            "Man: Who submitted the receipt?\n"
                            "Woman: Moritz Siegler, one of our sales representatives.\n"
                            "Man: Hmm. He's a new employee and may have forgotten the policy. As a supervisor, I can approve the expense this one time."
                        ),
                        "prompt": "35. What is the man trying to finish?",
                        "options": [
                            "(A) Calculating monthly expense reports",
                            "(B) Arranging flight reservations",
                            "(C) Interviewing sales candidates",
                            "(D) Updating an employee handbook",
                        ],
                        "correct_answer": "(A) Calculating monthly expense reports",
                        "skill_tag": "en_toeic_part3_detail",
                        "explanation_vi": "Người đàn ông nói: 'I'd like to finish calculating the company's expense reports for the month' → (A).",
                    },
                    {
                        "question_id": "toeic24_q36_p3",
                        "part_or_section": "TOEIC Part 3: Short Conversation (Questions 35-37)",
                        "question_type": "multiple_choice",
                        "skill_domain": "listening",
                        "audio_transcript": "Woman: Well, our policy is for employees to stay at a hotel that's on our list of approved accommodations. This one isn't on the list.",
                        "prompt": "36. What issue does the woman mention?",
                        "options": [
                            "(A) A receipt was damaged in transit.",
                            "(B) An expense was submitted after the deadline.",
                            "(C) A hotel is not on the company's approved list.",
                            "(D) A signature is missing from a form.",
                        ],
                        "correct_answer": "(C) A hotel is not on the company's approved list.",
                        "skill_tag": "en_toeic_part3_detail",
                        "explanation_vi": "Người phụ nữ giải thích khách sạn này không nằm trong danh sách khách sạn được công ty phê duyệt ('isn't on the list of approved accommodations').",
                    },
                    {
                        "question_id": "toeic24_q37_p3",
                        "part_or_section": "TOEIC Part 3: Short Conversation (Questions 35-37)",
                        "question_type": "multiple_choice",
                        "skill_domain": "listening",
                        "audio_transcript": "Man: He's a new employee and may have forgotten the policy. As a supervisor, I can approve the expense this one time.",
                        "prompt": "37. What will the man do?",
                        "options": [
                            "(A) Contact the hotel manager",
                            "(B) Approve the expense this one time",
                            "(C) Deduct money from a paycheck",
                            "(D) Transfer the employee to another department",
                        ],
                        "correct_answer": "(B) Approve the expense this one time",
                        "skill_tag": "en_toeic_part3_action",
                        "explanation_vi": "Người giám sát quyết định châm chước phê duyệt chi phí lần này vì nhân viên mới quên quy định: 'approve the expense this one time'.",
                    },
                ],
            },
            {
                "section_id": "toeic_2024_p5",
                "title": "Part 5: Incomplete Sentences (Ngữ pháp & Từ vựng thương mại)",
                "skill_domain": "reading",
                "time_minutes": 10,
                "instructions_vi": "Chọn từ hoặc cụm từ thích hợp nhất trong 4 lựa chọn (A), (B), (C), (D) để hoàn thành câu.",
                "questions": [
                    {
                        "question_id": "toeic24_q101_p5",
                        "part_or_section": "TOEIC Part 5: Incomplete Sentences",
                        "question_type": "fill_blank",
                        "skill_domain": "reading",
                        "prompt": "101. The human resources department announced that all new employees must submit _______ tax forms by Friday.",
                        "options": [
                            "(A) they",
                            "(B) their",
                            "(C) them",
                            "(D) theirs",
                        ],
                        "correct_answer": "(B) their",
                        "skill_tag": "en_toeic_part5_pronouns",
                        "explanation_vi": "Đứng trước cụm danh từ 'tax forms' cần một tính từ sở hữu (Possessive Adjective) → Chọn '(B) their'.",
                    },
                    {
                        "question_id": "toeic24_q102_p5",
                        "part_or_section": "TOEIC Part 5: Incomplete Sentences",
                        "question_type": "fill_blank",
                        "skill_domain": "reading",
                        "prompt": "102. The keynote speaker presented a _______ analysis of emerging trends in the artificial intelligence sector.",
                        "options": [
                            "(A) comprehend",
                            "(B) comprehension",
                            "(C) comprehensively",
                            "(D) comprehensive",
                        ],
                        "correct_answer": "(D) comprehensive",
                        "skill_tag": "en_toeic_part5_word_form",
                        "explanation_vi": "Đứng trước danh từ 'analysis' cần một tính từ (Adjective) để bổ nghĩa: 'comprehensive analysis' = bản phân tích toàn diện, sâu sắc.",
                    },
                    {
                        "question_id": "toeic24_q103_p5",
                        "part_or_section": "TOEIC Part 5: Incomplete Sentences",
                        "question_type": "fill_blank",
                        "skill_domain": "reading",
                        "prompt": "103. Mr. Henderson will oversee the factory expansion project _______ he returns from the branch office in Tokyo.",
                        "options": [
                            "(A) unless",
                            "(B) whereas",
                            "(C) once",
                            "(D) despite",
                        ],
                        "correct_answer": "(C) once",
                        "skill_tag": "en_toeic_part5_conjunctions",
                        "explanation_vi": "Liên từ chỉ thời gian 'once' = ngay sau khi (+ mệnh đề S+V). Câu có nghĩa: Ông Henderson sẽ giám sát dự án ngay sau khi ông ấy trở về từ Tokyo.",
                    },
                    {
                        "question_id": "toeic24_q104_p5",
                        "part_or_section": "TOEIC Part 5: Incomplete Sentences",
                        "question_type": "fill_blank",
                        "skill_domain": "reading",
                        "prompt": "104. The board of directors expressed great _______ with the quarterly performance results delivered by the logistics team.",
                        "options": [
                            "(A) satisfaction",
                            "(B) satisfy",
                            "(C) satisfied",
                            "(D) satisfying",
                        ],
                        "correct_answer": "(A) satisfaction",
                        "skill_tag": "en_toeic_part5_word_form",
                        "explanation_vi": "Sau tính từ 'great' cần một danh từ (Noun): 'express satisfaction with' = bày tỏ sự hài lòng đối với cái gì.",
                    },
                    {
                        "question_id": "toeic24_q105_p5",
                        "part_or_section": "TOEIC Part 5: Incomplete Sentences",
                        "question_type": "fill_blank",
                        "skill_domain": "reading",
                        "prompt": "105. All conference attendees are strongly advised to register _______ to secure their preferred workshop slots.",
                        "options": [
                            "(A) early",
                            "(B) earlier",
                            "(C) earliest",
                            "(D) earliness",
                        ],
                        "correct_answer": "(A) early",
                        "skill_tag": "en_toeic_part5_adverbs",
                        "explanation_vi": "Cần trạng từ 'early' bổ nghĩa cho động từ 'register' (đăng ký sớm). Không có yếu tố so sánh hơn hay nhất nên chọn nguyên mẫu.",
                    },
                    {
                        "question_id": "toeic24_q106_p5",
                        "part_or_section": "TOEIC Part 5: Incomplete Sentences",
                        "question_type": "fill_blank",
                        "skill_domain": "reading",
                        "prompt": "106. Neither the chief financial officer _______ the regional sales managers anticipate a decline in third-quarter revenue.",
                        "options": [
                            "(A) and",
                            "(B) or",
                            "(C) nor",
                            "(D) but",
                        ],
                        "correct_answer": "(C) nor",
                        "skill_tag": "en_toeic_part5_correlative_conjunctions",
                        "explanation_vi": "Cặp liên từ tương quan kinh điển: 'Neither ... nor ...' (Không ... cũng không ...).",
                    },
                    {
                        "question_id": "toeic24_q107_p5",
                        "part_or_section": "TOEIC Part 5: Incomplete Sentences",
                        "question_type": "fill_blank",
                        "skill_domain": "reading",
                        "prompt": "107. Dr. Vance's groundbreaking study has been cited _______ in peer-reviewed scientific journals across Europe.",
                        "options": [
                            "(A) frequent",
                            "(B) frequently",
                            "(C) frequency",
                            "(D) frequencies",
                        ],
                        "correct_answer": "(B) frequently",
                        "skill_tag": "en_toeic_part5_adverbs",
                        "explanation_vi": "Vị trí bổ nghĩa cho động từ bị động 'has been cited' bắt buộc là một trạng từ kết thúc bằng đuôi '-ly' → '(B) frequently' (được trích dẫn thường xuyên).",
                    },
                    {
                        "question_id": "toeic24_q108_p5",
                        "part_or_section": "TOEIC Part 5: Incomplete Sentences",
                        "question_type": "fill_blank",
                        "skill_domain": "reading",
                        "prompt": "108. The newly renovated auditorium is capable _______ accommodating over eight hundred guests simultaneously.",
                        "options": [
                            "(A) for",
                            "(B) in",
                            "(C) of",
                            "(D) with",
                        ],
                        "correct_answer": "(C) of",
                        "skill_tag": "en_toeic_part5_prepositions",
                        "explanation_vi": "Cấu trúc cố định: 'capable of doing something' = có năng lực/khả năng làm gì.",
                    },
                ],
            },
            {
                "section_id": "toeic_2024_p7",
                "title": "Part 7: Reading Comprehension (Đọc hiểu văn bản công sở)",
                "skill_domain": "reading",
                "time_minutes": 9,
                "instructions_vi": "Đọc bản ghi nhớ nội bộ và trả lời các câu hỏi đọc hiểu bên dưới.",
                "questions": [
                    {
                        "question_id": "toeic24_q147_p7",
                        "part_or_section": "TOEIC Part 7: Single Passage Memo",
                        "question_type": "reading_comprehension",
                        "skill_domain": "reading",
                        "stimulus_text": (
                            "MEMORANDUM\n"
                            "To: All Department Heads\n"
                            "From: Evelyn Vance, Chief Sustainability Officer\n"
                            "Date: October 14, 2026\n"
                            "Subject: Energy Efficiency Guidelines for Corporate Headquarters\n\n"
                            "As part of our commitment to reducing carbon emissions by 25% before 2028, we will implement new facility protocols beginning next Monday. First, central heating and cooling systems will be calibrated to operate within an eco-friendly temperature band of 21°C to 23°C during regular business hours (8:00 AM – 6:00 PM). Second, automated motion sensors will turn off hallway and restroom illumination after 10 minutes of inactivity.\n\n"
                            "Department heads are requested to remind team members to power down all individual monitors and desktop workstations before departing each evening. Any employee requiring weekend facility access must notify building security 48 hours in advance."
                        ),
                        "prompt": "147. What is the primary objective of the memorandum?",
                        "options": [
                            "(A) To announce a relocation of company headquarters",
                            "(B) To outline measures for reducing corporate energy consumption",
                            "(C) To solicit feedback on employee cafeteria menus",
                            "(D) To recruit volunteers for an upcoming community tree-planting event",
                        ],
                        "correct_answer": "(B) To outline measures for reducing corporate energy consumption",
                        "skill_tag": "en_toeic_part7_main_purpose",
                        "explanation_vi": "Tiêu đề và nội dung thông báo rõ 'Energy Efficiency Guidelines... reducing carbon emissions by 25%' → (B) Phác thảo các biện pháp giảm tiêu thụ năng lượng của công ty.",
                    },
                    {
                        "question_id": "toeic24_q148_p7",
                        "part_or_section": "TOEIC Part 7: Single Passage Memo",
                        "question_type": "reading_comprehension",
                        "skill_domain": "reading",
                        "stimulus_text": "Department heads are requested to remind team members to power down all individual monitors and desktop workstations before departing each evening.",
                        "prompt": "148. What are team members instructed to do before leaving each evening?",
                        "options": [
                            "(A) Submit a weekend access badge to security",
                            "(B) Lock all conference room doors",
                            "(C) Turn off their monitors and desktop computers",
                            "(D) Clean the coffee machines in the pantry",
                        ],
                        "correct_answer": "(C) Turn off their monitors and desktop computers",
                        "skill_tag": "en_toeic_part7_detail",
                        "explanation_vi": "'Power down all individual monitors and desktop workstations' được diễn đạt lại thành '(C) Turn off their monitors and desktop computers'.",
                    },
                ],
            },
        ],
    },

    # --------------------------------------------------------------------------
    # 2. CAMBRIDGE IELTS ACADEMIC PRACTICE TEST 1
    # --------------------------------------------------------------------------
    {
        "code": "IELTS_ACADEMIC_CAMBRIDGE_TEST_1",
        "language_code": "en",
        "exam_system": "IELTS Academic (Cambridge Standard Diagnostic)",
        "title": "IELTS Academic Practice Test 01 (Listening Note Completion & Reading TFNG/Headings)",
        "subtitle_vi": "Đề thi IELTS Academic chuẩn Cambridge: kiểm tra nghe điền từ, bài giảng đại học, đọc hiểu True/False/Not Given và Matching Headings.",
        "duration_minutes": 40,
        "score_scale_label": "Thang điểm chuẩn IELTS: Band 1.0 – 9.0",
        "hsk_standard_badge": None,
        "sections": [
            {
                "section_id": "ielts_listening_s1",
                "title": "Section I: IELTS Listening (Note Completion & Dialogue)",
                "skill_domain": "listening",
                "time_minutes": 15,
                "instructions_vi": "Nghe đoạn ghi âm và điền vào chỗ trống hoặc chọn câu trả lời đúng nhất.",
                "questions": [
                    {
                        "question_id": "ielts_q1_s1",
                        "part_or_section": "IELTS Listening Section 1: Travel Agency Booking",
                        "question_type": "note_completion",
                        "skill_domain": "listening",
                        "audio_transcript": "Travel Agent: For your accommodation during the Edinburgh conference, we have booked a double ensuite room at the Highland Crest Hotel on Princes Street. The confirmation code is EC-9402.",
                        "prompt": "Complete the booking form: Accommodation booked at _______ Street.",
                        "options": [
                            "Princes",
                            "Queen",
                            "George",
                            "Royal",
                        ],
                        "correct_answer": "Princes",
                        "skill_tag": "en_ielts_listening_note_completion",
                        "explanation_vi": "Nhân viên đại lý nêu rõ: 'at the Highland Crest Hotel on Princes Street' → Điền tên phố 'Princes'.",
                    },
                    {
                        "question_id": "ielts_q2_s4",
                        "part_or_section": "IELTS Listening Section 4: Academic Lecture",
                        "question_type": "note_completion",
                        "skill_domain": "listening",
                        "audio_transcript": "Lecturer: Contrary to earlier assumptions that adult brains lose adaptability, longitudinal MRI scans confirm that intensive bilingual training increases grey matter density in the inferior parietal cortex.",
                        "prompt": "Complete the lecture note: Intensive bilingual training in adults leads to higher _______ density in the inferior parietal cortex.",
                        "options": [
                            "grey matter",
                            "white blood cell",
                            "acoustic wave",
                            "lexical stress",
                        ],
                        "correct_answer": "grey matter",
                        "skill_tag": "en_ielts_listening_note_completion",
                        "explanation_vi": "Giảng viên nêu rõ: 'increases grey matter density in the inferior parietal cortex'.",
                    },
                ],
            },
            {
                "section_id": "ielts_reading_s1",
                "title": "Section II: IELTS Academic Reading (True/False/Not Given & Matching Headings)",
                "skill_domain": "reading",
                "time_minutes": 25,
                "instructions_vi": "Đọc văn bản học thuật và xác định nhận định là TRUE, FALSE hoặc NOT GIVEN.",
                "questions": [
                    {
                        "question_id": "ielts_q3_tfng",
                        "part_or_section": "IELTS Reading: True / False / Not Given",
                        "question_type": "tfng",
                        "skill_domain": "reading",
                        "stimulus_text": (
                            "Paragraph A: Artificial intelligence voice tutors provide learners with a psychologically safe environment to practice spontaneous speech. While automated systems can diagnose phoneme-level pronunciation errors within milliseconds, they do not yet replicate the shared lived experiences of a human mentor."
                        ),
                        "prompt": "Statement: AI voice tutors are currently capable of fully replacing the shared lived experiences of human mentors.",
                        "options": [
                            "FALSE",
                            "TRUE",
                            "NOT GIVEN",
                        ],
                        "correct_answer": "FALSE",
                        "skill_tag": "en_ielts_reading_tfng",
                        "explanation_vi": "Bài đọc khẳng định rõ 'they do not yet replicate the shared lived experiences of a human mentor' (mâu thuẫn trực tiếp với nhận định → Chọn FALSE).",
                    },
                    {
                        "question_id": "ielts_q4_heading",
                        "part_or_section": "IELTS Reading: Matching Headings",
                        "question_type": "matching_headings",
                        "skill_domain": "reading",
                        "stimulus_text": (
                            "Paragraph B: Unlike legacy flashcard algorithms that use fixed multipliers, the Free Spaced Repetition Scheduler (FSRS) models human memory through three distinct variables: Difficulty, Stability, and Retrievability. This mathematical model reduces daily review workloads by up to 25% while maintaining 90% long-term retention."
                        ),
                        "prompt": "Choose the most suitable heading for Paragraph B:",
                        "options": [
                            "iii. A three-variable mathematical model for optimizing memory retention",
                            "i. The historical origins of paper flashcards in the nineteenth century",
                            "ii. Why pronunciation is more important than vocabulary size",
                            "iv. Financial barriers to adopting educational software",
                        ],
                        "correct_answer": "iii. A three-variable mathematical model for optimizing memory retention",
                        "skill_tag": "en_ielts_reading_matching_headings",
                        "explanation_vi": "Trọng tâm toàn đoạn B nói về mô hình toán học 3 biến số (Difficulty, Stability, Retrievability) của FSRS giúp tối ưu hóa khả năng ghi nhớ dài hạn.",
                    },
                ],
            },
        ],
    },

    # --------------------------------------------------------------------------
    # 3. HSK 3.0 BAND 1 OFFICIAL MOCK TEST (HANBAN H11006 AUTHENTIC)
    # --------------------------------------------------------------------------
    {
        "code": "HSK30_BAND1_OFFICIAL_H11006",
        "language_code": "zh",
        "exam_system": "HSK 3.0 Cấp 1 (Hanban H11006 Chính Thức)",
        "title": "Đề thi HSK 3.0 Cấp 1 – Mã đề Hanban H11006 (Toàn bộ 4 phần Nghe & Đọc)",
        "subtitle_vi": "Trích xuất nguyên bản từ đề thi chính thức H11006 của Hanban/Khổng Tử học viện kèm audio transcript và đáp án chính xác.",
        "duration_minutes": 35,
        "score_scale_label": "Thang điểm HSK 3.0: 0 – 300 (Đạt chuẩn >= 180 điểm)",
        "hsk_standard_badge": "HSK 3.0 Cấp 1 (500 từ vựng • 300 chữ Hán cơ bản • Chuẩn Hanban H11006)",
        "sections": [
            {
                "section_id": "hsk1_listening_p1",
                "title": "Phần I: HSK 1 听力 第一部分 (Phán đoán Đúng / Sai)",
                "skill_domain": "listening",
                "time_minutes": 8,
                "instructions_vi": "Nghe từ vựng hoặc cụm từ và phán đoán xem nội dung có khớp với câu hỏi hay không (Đúng √ hoặc Sai ×).",
                "questions": [
                    {
                        "question_id": "hsk1_q1",
                        "part_or_section": "HSK 1 听力 第一部分 (第 1 题)",
                        "question_type": "true_false",
                        "skill_domain": "listening",
                        "audio_transcript": "录音文本：对不起 (duìbuqǐ - xin lỗi)",
                        "prompt": "1. 录音播放：‘对不起’。判断：图文是否相符？",
                        "options": [
                            "× (Sai)",
                            "√ (Đúng)",
                        ],
                        "correct_answer": "× (Sai)",
                        "skill_tag": "zh_hsk1_listening_words",
                        "explanation_vi": "Theo đáp án chính thức đề H11006: Câu 1 là × (Sai) vì tranh vẽ hành động chào tạm biệt chứ không phải tạ lỗi.",
                    },
                    {
                        "question_id": "hsk1_q2",
                        "part_or_section": "HSK 1 听力 第一部分 (第 2 题)",
                        "question_type": "true_false",
                        "skill_domain": "listening",
                        "audio_transcript": "录音文本：很热 (hěn rè - rất nóng)",
                        "prompt": "2. 录音播放：‘很热’。判断：图文是否相符？",
                        "options": [
                            "× (Sai)",
                            "√ (Đúng)",
                        ],
                        "correct_answer": "× (Sai)",
                        "skill_tag": "zh_hsk1_listening_words",
                        "explanation_vi": "Theo đáp án chính thức đề H11006: Câu 2 là × (Sai).",
                    },
                    {
                        "question_id": "hsk1_q3",
                        "part_or_section": "HSK 1 听力 第一部分 (第 3 题)",
                        "question_type": "true_false",
                        "skill_domain": "listening",
                        "audio_transcript": "录音文本：一个杯子 (yí gè bēizi - một cái cốc)",
                        "prompt": "3. 录音播放：‘一个杯子’。判断：图文是否相符？",
                        "options": [
                            "√ (Đúng)",
                            "× (Sai)",
                        ],
                        "correct_answer": "√ (Đúng)",
                        "skill_tag": "zh_hsk1_listening_words",
                        "explanation_vi": "Theo đáp án chính thức đề H11006: Câu 3 là √ (Đúng) vì tranh vẽ một chiếc cốc uống nước.",
                    },
                ],
            },
            {
                "section_id": "hsk1_listening_p3",
                "title": "Phần II: HSK 1 听力 第三部分 (Hội thoại ngắn Câu 11–15)",
                "skill_domain": "listening",
                "time_minutes": 10,
                "instructions_vi": "Nghe 5 đoạn hội thoại ngắn giữa nam và nữ và chọn đáp án đúng.",
                "questions": [
                    {
                        "question_id": "hsk1_q11",
                        "part_or_section": "HSK 1 听力 第三部分 (第 11 题)",
                        "question_type": "multiple_choice",
                        "skill_domain": "listening",
                        "audio_transcript": "男：这些衣服怎么样？\n女：都太大了，我不喜欢。",
                        "prompt": "11. 男：这些衣服怎么样？女：都太大了，我不喜欢。 (Quần áo này thế nào? - Đều quá to rồi, tôi không thích.)",
                        "options": [
                            "太大了，不喜欢 (Quá to, không thích)",
                            "非常漂亮 (Rất đẹp)",
                            "太贵了 (Quá đắt)",
                            "颜色很好 (Màu sắc rất đẹp)",
                        ],
                        "correct_answer": "太大了，不喜欢 (Quá to, không thích)",
                        "skill_tag": "zh_hsk1_listening_dialogue",
                        "explanation_vi": "Người nữ nói rõ: '都太大了，我不喜欢' (Đều quá to rồi, tôi không thích).",
                    },
                    {
                        "question_id": "hsk1_q12",
                        "part_or_section": "HSK 1 听力 第三部分 (第 12 题)",
                        "question_type": "multiple_choice",
                        "skill_domain": "listening",
                        "audio_transcript": "女：你看见我的书了吗？\n男：在电脑那儿。",
                        "prompt": "12. 问：书在哪儿？ (Sách ở đâu?)",
                        "options": [
                            "在电脑那儿 (Ở chỗ máy tính)",
                            "在桌子下面 (Ở dưới bàn)",
                            "在椅子上面 (Ở trên ghế)",
                            "在学校里 (Ở trong trường)",
                        ],
                        "correct_answer": "在电脑那儿 (Ở chỗ máy tính)",
                        "skill_tag": "zh_hsk1_listening_dialogue",
                        "explanation_vi": "Người nam trả lời trực tiếp vị trí của quyển sách: '在电脑那儿' (Ở chỗ máy vi tính).",
                    },
                    {
                        "question_id": "hsk1_q13",
                        "part_or_section": "HSK 1 听力 第三部分 (第 13 题)",
                        "question_type": "multiple_choice",
                        "skill_domain": "listening",
                        "audio_transcript": "男：对不起，没有茶了。\n女：没关系，我喝水。",
                        "prompt": "13. 问：女的要喝什么？ (Người phụ nữ sẽ uống gì?)",
                        "options": [
                            "喝水 (Uống nước lọc)",
                            "喝茶 (Uống trà)",
                            "喝咖啡 (Uống cà phê)",
                            "喝牛奶 (Uống sữa)",
                        ],
                        "correct_answer": "喝水 (Uống nước lọc)",
                        "skill_tag": "zh_hsk1_listening_dialogue",
                        "explanation_vi": "Vì hết trà nên người phụ nữ nói: '没关系，我喝水' (Không sao, tôi uống nước lọc).",
                    },
                    {
                        "question_id": "hsk1_q14",
                        "part_or_section": "HSK 1 听力 第三部分 (第 14 题)",
                        "question_type": "multiple_choice",
                        "skill_domain": "listening",
                        "audio_transcript": "女：坐车时，我爱坐前面。\n男：我爱坐后面。",
                        "prompt": "14. 问：男的坐车时爱坐哪儿？ (Người nam thích ngồi ở đâu khi đi xe?)",
                        "options": [
                            "爱坐后面 (Thích ngồi phía sau)",
                            "爱坐前面 (Thích ngồi phía trước)",
                            "爱开车 (Thích tự lái xe)",
                            "爱走路 (Thích đi bộ)",
                        ],
                        "correct_answer": "爱坐后面 (Thích ngồi phía sau)",
                        "skill_tag": "zh_hsk1_listening_dialogue",
                        "explanation_vi": "Người nam trả lời: '我爱坐后面' (Tôi thích ngồi phía sau).",
                    },
                    {
                        "question_id": "hsk1_q15",
                        "part_or_section": "HSK 1 听力 第三部分 (第 15 题)",
                        "question_type": "multiple_choice",
                        "skill_domain": "listening",
                        "audio_transcript": "男：那个饭馆儿人很少。\n女：好，那我们去那儿吃。",
                        "prompt": "15. 问：他们决定去哪儿吃饭？ (Họ quyết định đi đâu ăn cơm?)",
                        "options": [
                            "去人很少的饭馆儿 (Đi quán ăn ít người)",
                            "在家做饭 (Nấu cơm ở nhà)",
                            "去学校食堂 (Đi nhà ăn trường)",
                            "去商店买水果 (Đi cửa hàng mua hoa quả)",
                        ],
                        "correct_answer": "去人很少的饭馆儿 (Đi quán ăn ít người)",
                        "skill_tag": "zh_hsk1_listening_dialogue",
                        "explanation_vi": "Người nam khen '那个饭馆儿人很少', người nữ đồng ý: '好，那我们去那儿吃'.",
                    },
                ],
            },
            {
                "section_id": "hsk1_listening_p4",
                "title": "Phần III: HSK 1 听力 第四部分 (Hội thoại & Câu hỏi Câu 16–20)",
                "skill_domain": "listening",
                "time_minutes": 10,
                "instructions_vi": "Nghe một câu trần thuật và một câu hỏi, sau đó chọn phương án đúng nhất.",
                "questions": [
                    {
                        "question_id": "hsk1_q16",
                        "part_or_section": "HSK 1 听力 第四部分 (第 16 题)",
                        "question_type": "multiple_choice",
                        "skill_domain": "listening",
                        "audio_transcript": "文本：今天是二零一零年八月七日，星期六。\n问：昨天星期几？",
                        "prompt": "16. 问：昨天星期几？ (Hôm qua là thứ mấy?)",
                        "options": [
                            "星期四 (Thứ Năm)",
                            "星期五 (Thứ Sáu)",
                            "星期日 (Chủ Nhật)",
                        ],
                        "correct_answer": "星期五 (Thứ Sáu)",
                        "skill_tag": "zh_hsk1_listening_detail",
                        "explanation_vi": "Đoạn ghi âm nêu rõ '今天是...星期六' (Hôm nay là thứ Bảy) → Hôm qua (昨天) phải là thứ Sáu (星期五).",
                    },
                    {
                        "question_id": "hsk1_q17",
                        "part_or_section": "HSK 1 听力 第四部分 (第 17 题)",
                        "question_type": "multiple_choice",
                        "skill_domain": "listening",
                        "audio_transcript": "文本：桌子上的钱是你的吗？\n问：钱在哪儿呢？",
                        "prompt": "17. 问：钱在哪儿呢？ (Tiền ở đâu?)",
                        "options": [
                            "桌子上 (Trên bàn)",
                            "椅子上 (Trên ghế)",
                            "房间里 (Trong phòng)",
                        ],
                        "correct_answer": "桌子上 (Trên bàn)",
                        "skill_tag": "zh_hsk1_listening_detail",
                        "explanation_vi": "Câu hỏi '桌子上的钱是你的吗？' cho biết tiền đang ở trên bàn (桌子上).",
                    },
                    {
                        "question_id": "hsk1_q18",
                        "part_or_section": "HSK 1 听力 第四部分 (第 18 题)",
                        "question_type": "multiple_choice",
                        "skill_domain": "listening",
                        "audio_transcript": "文本：中午的时候，北京下小雨了。\n问：北京什么时候下雨了？",
                        "prompt": "18. 问：北京什么时候下雨了？ (Bắc Kinh mưa vào lúc nào?)",
                        "options": [
                            "早上 (Buổi sáng)",
                            "中午 (Buổi trưa)",
                            "晚上 (Buổi tối)",
                        ],
                        "correct_answer": "中午 (Buổi trưa)",
                        "skill_tag": "zh_hsk1_listening_detail",
                        "explanation_vi": "'中午的时候，北京下小雨了' → Thời điểm mưa là buổi trưa (中午).",
                    },
                    {
                        "question_id": "hsk1_q19",
                        "part_or_section": "HSK 1 听力 第四部分 (第 19 题)",
                        "question_type": "multiple_choice",
                        "skill_domain": "listening",
                        "audio_transcript": "文本：我和儿子在饭店看见了他的同学。\n问：他们看见谁了？",
                        "prompt": "19. 问：他们看见谁了？ (Họ đã nhìn thấy ai?)",
                        "options": [
                            "老师 (Thầy cô giáo)",
                            "朋友 (Bạn bè)",
                            "同学 (Bạn học)",
                        ],
                        "correct_answer": "同学 (Bạn học)",
                        "skill_tag": "zh_hsk1_listening_detail",
                        "explanation_vi": "'我和儿子在饭店看见了他的同学' → Nhìn thấy bạn học của con trai (同学).",
                    },
                    {
                        "question_id": "hsk1_q20",
                        "part_or_section": "HSK 1 听力 第四部分 (第 20 题)",
                        "question_type": "multiple_choice",
                        "skill_domain": "listening",
                        "audio_transcript": "文本：对不起，先生，这里不能打电话。\n问：这儿不能做什么？",
                        "prompt": "20. 问：这儿不能做什么？ (Ở đây không được làm gì?)",
                        "options": [
                            "喝茶 (Uống trà)",
                            "睡觉 (Ngủ)",
                            "打电话 (Gọi điện thoại)",
                        ],
                        "correct_answer": "打电话 (Gọi điện thoại)",
                        "skill_tag": "zh_hsk1_listening_detail",
                        "explanation_vi": "Người nói nhắc nhở '这里不能打电话' (Ở đây không được gọi điện thoại).",
                    },
                ],
            },
            {
                "section_id": "hsk1_reading",
                "title": "Phần IV: HSK 1 阅读 (Đọc hiểu từ vựng & Câu)",
                "skill_domain": "reading",
                "time_minutes": 7,
                "instructions_vi": "Đọc câu chữ Hán và chọn nghĩa đúng.",
                "questions": [
                    {
                        "question_id": "hsk1_q21_read",
                        "part_or_section": "HSK 1 阅读 第一部分",
                        "question_type": "multiple_choice",
                        "skill_domain": "reading",
                        "prompt": "请问：‘医生’ (yīshēng) 的意思是什么？",
                        "options": [
                            "Bác sĩ",
                            "Thầy giáo",
                            "Học sinh",
                            "Tài xế",
                        ],
                        "correct_answer": "Bác sĩ",
                        "skill_tag": "zh_hsk1_reading_vocabulary",
                        "explanation_vi": "Từ vựng cốt lõi HSK 1: 医生 = Bác sĩ.",
                    },
                    {
                        "question_id": "hsk1_q22_read",
                        "part_or_section": "HSK 1 阅读 第二部分",
                        "question_type": "fill_blank",
                        "skill_domain": "reading",
                        "prompt": "我想要一_______茶。(Tôi muốn một ly trà.)",
                        "options": [
                            "杯 (bēi - cốc/ly)",
                            "个 (gè - cái)",
                            "本 (běn - quyển)",
                            "只 (zhī - con)",
                        ],
                        "correct_answer": "杯 (bēi - cốc/ly)",
                        "skill_tag": "zh_hsk1_reading_classifier",
                        "explanation_vi": "Lượng từ dùng cho đồ uống lỏng như trà (茶), nước (水) là '杯' (bēi = cốc/tách).",
                    },
                ],
            },
        ],
    },

    # --------------------------------------------------------------------------
    # 4. HSK 2.0 / 3.0 BAND 2 OFFICIAL MOCK TEST (HANBAN H11007 AUTHENTIC)
    # --------------------------------------------------------------------------
    {
        "code": "HSK20_BAND2_OFFICIAL_H11007",
        "language_code": "zh",
        "exam_system": "HSK 2.0 / 3.0 Cấp 2 (Hanban H11007 Chính Thức)",
        "title": "Đề thi HSK 3.0 Cấp 2 – Mã đề Hanban H11007 (Hội thoại đời sống & Đọc hiểu)",
        "subtitle_vi": "Trích xuất từ đề thi chính thức H11007 của Hanban: kiểm tra 1272 từ vựng HSK 3.0 Cấp 2, câu chữ 把, liên từ 虽然……但是…….",
        "duration_minutes": 40,
        "score_scale_label": "Thang điểm HSK 3.0: 0 – 300 (Đạt chuẩn >= 180 điểm)",
        "hsk_standard_badge": "HSK 3.0 Cấp 2 (1272 từ vựng • Cấu trúc câu chữ 把 • Chuẩn Hanban H11007)",
        "sections": [
            {
                "section_id": "hsk2_listening_dialogues",
                "title": "Phần I: HSK 2 听力 第三、四部分 (Hội thoại đời sống Câu 11–20)",
                "skill_domain": "listening",
                "time_minutes": 15,
                "instructions_vi": "Nghe các đoạn hội thoại thực tế từ đề Hanban H11007 và chọn đáp án chính xác.",
                "questions": [
                    {
                        "question_id": "hsk2_q11",
                        "part_or_section": "HSK 2 听力 第三部分 (第 11 题)",
                        "question_type": "multiple_choice",
                        "skill_domain": "listening",
                        "audio_transcript": "男：小姐，你买什么？\n女：我买苹果。",
                        "prompt": "11. 问：女的想买什么？ (Người phụ nữ muốn mua gì?)",
                        "options": [
                            "苹果 (Táo)",
                            "西瓜 (Dưa hấu)",
                            "香蕉 (Chuối)",
                            "衣服 (Quần áo)",
                        ],
                        "correct_answer": "苹果 (Táo)",
                        "skill_tag": "zh_hsk2_listening_dialogue",
                        "explanation_vi": "Người phụ nữ trả lời ngắn gọn, rõ ràng: '我买苹果' (Tôi mua táo).",
                    },
                    {
                        "question_id": "hsk2_q12",
                        "part_or_section": "HSK 2 听力 第三部分 (第 12 题)",
                        "question_type": "multiple_choice",
                        "skill_domain": "listening",
                        "audio_transcript": "女：十一点了，睡觉吧。\n男：不，明天星期六。",
                        "prompt": "12. 问：男的为什么现在不想睡觉？ (Tại sao người nam hiện chưa muốn đi ngủ?)",
                        "options": [
                            "明天是星期六 (Ngày mai là thứ Bảy)",
                            "他肚子饿了 (Anh ấy đói bụng)",
                            "他要看电影 (Anh ấy muốn xem phim)",
                            "明天要早起考试 (Ngày mai phải dậy sớm đi thi)",
                        ],
                        "correct_answer": "明天是星期六 (Ngày mai là thứ Bảy)",
                        "skill_tag": "zh_hsk2_listening_inference",
                        "explanation_vi": "Người nam từ chối đi ngủ vì '明天星期六' (Ngày mai là thứ Bảy, được nghỉ).",
                    },
                    {
                        "question_id": "hsk2_q16",
                        "part_or_section": "HSK 2 听力 第四部分 (第 16 题)",
                        "question_type": "multiple_choice",
                        "skill_domain": "listening",
                        "audio_transcript": "文本：我认识他，他是我爸爸的学生。\n问：那个人是谁？",
                        "prompt": "16. 问：那个人是谁？ (Người đó là ai?)",
                        "options": [
                            "爸爸的学生 (Học sinh của bố)",
                            "爸爸的老师 (Thầy giáo của bố)",
                            "他的同学 (Bạn học của anh ấy)",
                            "他的同事 (Đồng nghiệp của anh ấy)",
                        ],
                        "correct_answer": "爸爸的学生 (Học sinh của bố)",
                        "skill_tag": "zh_hsk2_listening_detail",
                        "explanation_vi": "Người nói giới thiệu rõ: '他是我爸爸的学生' (Anh ấy là học sinh của bố tôi).",
                    },
                    {
                        "question_id": "hsk2_q17",
                        "part_or_section": "HSK 2 听力 第四部分 (第 17 题)",
                        "question_type": "multiple_choice",
                        "skill_domain": "listening",
                        "audio_transcript": "文本：我们坐上午九点的飞机。\n问：飞机是几点的？",
                        "prompt": "17. 问：飞机是几点的？ (Máy bay cất cánh lúc mấy giờ?)",
                        "options": [
                            "上午九点 (9 giờ sáng)",
                            "上午八点 (8 giờ sáng)",
                            "下午九点 (9 giờ tối)",
                            "中午十二点 (12 giờ trưa)",
                        ],
                        "correct_answer": "上午九点 (9 giờ sáng)",
                        "skill_tag": "zh_hsk2_listening_detail",
                        "explanation_vi": "Thông tin thời gian trong câu: '上午九点的飞机' (Chuyến bay lúc 9 giờ sáng).",
                    },
                ],
            },
            {
                "section_id": "hsk2_reading_grammar",
                "title": "Phần II: HSK 2 阅读 (Ngữ pháp Câu chữ 把 & Đọc hiểu)",
                "skill_domain": "reading",
                "time_minutes": 25,
                "instructions_vi": "Chọn cấu trúc ngữ pháp và từ vựng thích hợp.",
                "questions": [
                    {
                        "question_id": "hsk2_q21_ba",
                        "part_or_section": "HSK 2 语法: Câu chữ 把",
                        "question_type": "grammar",
                        "skill_domain": "reading",
                        "prompt": "请完成句子：请你_______门关上。(Xin bạn hãy đóng cửa lại.)",
                        "options": [
                            "把 (bǎ - giới từ xử trí đối tượng)",
                            "被 (bèi - bị động)",
                            "在 (zài - ở)",
                            "给 (gěi - cho)",
                        ],
                        "correct_answer": "把 (bǎ - giới từ xử trí đối tượng)",
                        "skill_tag": "zh_hsk2_grammar_ba_construction",
                        "explanation_vi": "Cấu trúc câu chữ 把: S + 把 + O + V + Thành phần khác (请你把门关上).",
                    },
                    {
                        "question_id": "hsk2_q22_conjunction",
                        "part_or_section": "HSK 2 语法: Liên từ",
                        "question_type": "fill_blank",
                        "skill_domain": "reading",
                        "prompt": "_______外面下雨了，_______我们还是按时去上课。(Tuy ngoài trời mưa, nhưng chúng tôi vẫn đi học đúng giờ.)",
                        "options": [
                            "虽然……但是…… (Tuy... nhưng...)",
                            "因为……所以…… (Bởi vì... cho nên...)",
                            "不但……而且…… (Không những... mà còn...)",
                            "如果……就…… (Nếu... thì...)",
                        ],
                        "correct_answer": "虽然……但是…… (Tuy... nhưng...)",
                        "skill_tag": "zh_hsk2_grammar_conjunctions",
                        "explanation_vi": "Cặp liên từ chỉ sự chuyển ngoặt biểu thị sự tương phản: '虽然……但是……' (Tuy rằng ... nhưng ...).",
                    },
                ],
            },
        ],
    },
    # --------------------------------------------------------------------------
    # 5. HSKK SƠ CẤP (CHINESE SPEAKING PROFICIENCY - ELEMENTARY MOCK)
    # --------------------------------------------------------------------------
    {
        "code": "HSKK-BASIC-MOCK",
        "language_code": "zh",
        "exam_system": "HSKK Khẩu ngữ Sơ cấp (Chinese Speaking Proficiency)",
        "title": "Đề thi thử HSKK Sơ cấp (初级) – Phản xạ Thanh điệu, Hỏi đáp & Thuyết trình",
        "subtitle_vi": "Mô phỏng trọn vẹn 3 phần thi HSKK Sơ cấp chuẩn Hanban (Nghe lặp lại, Nghe trả lời nhanh, Trả lời chủ đề) gắn kết lộ trình HSK 3.0 Cấp 1–3.",
        "duration_minutes": 20,
        "score_scale_label": "Thang điểm HSKK: 0 – 100 (Đạt chuẩn >= 60 điểm)",
        "hsk_standard_badge": "HSKK Sơ cấp (初级) • Gắn kết HSK 3.0 Cấp 1–3",
        "sections": [
            {
                "section_id": "hskk_basic_p1",
                "title": "Phần 1: 听后重复 (Nghe và Lặp lại – Thanh điệu & Biến điệu)",
                "skill_domain": "speaking",
                "time_minutes": 6,
                "instructions_vi": "Nghe câu mẫu và chọn phương án phát âm/biến điệu chuẩn Bắc Kinh nhất để lặp lại chính xác.",
                "questions": [
                    {
                        "question_id": "hskk_b_q1",
                        "part_or_section": "HSKK 初级 第一部分 (听后重复)",
                        "question_type": "multiple_choice",
                        "skill_domain": "speaking",
                        "audio_transcript": "录音：你好，我想买一本不太贵的汉语词典。",
                        "prompt": "1. Khi lặp lại câu '你好，我想买一本不太贵的汉语词典', chuỗi biến điệu chuẩn của '你好', '一本', '不太贵' là gì?",
                        "options": [
                            "ní hǎo / yì běn / bú tài guì",
                            "nǐ hǎo / yī běn / bù tài guì",
                            "nì hǎo / yí běn / bǔ tài guì",
                            "ní hào / yì běn / bù tài guì",
                        ],
                        "correct_answer": "ní hǎo / yì běn / bú tài guì",
                        "skill_tag": "zh_tone_3_sandhi",
                        "explanation_vi": "你好 (3+3 -> ní hǎo); 一 đứng trước Thanh 3 (本 běn) biến thành Thanh 4 (yì běn); 不 đứng trước Thanh 4 (太 tài) biến thành Thanh 2 (bú tài).",
                    },
                    {
                        "question_id": "hskk_b_q2",
                        "part_or_section": "HSKK 初级 第一部分 (听后重复)",
                        "question_type": "multiple_choice",
                        "skill_domain": "speaking",
                        "audio_transcript": "录音：老师每天早上七点半去学校上课。",
                        "prompt": "2. Khi phát âm '老师' và '早上' trong câu trên, thanh mẫu nào cần uốn lưỡi (quặt lưỡi)?",
                        "options": [
                            "Âm tiết '师 (shī)' và '上 (shàng)' dùng thanh mẫu quặt lưỡi sh-",
                            "Âm tiết '早 (zǎo)' dùng thanh mẫu quặt lưỡi zh-",
                            "Cả '早' và '师' đều là âm đầu lưỡi thẳng s-/z-",
                            "Không có âm tiết nào uốn lưỡi",
                        ],
                        "correct_answer": "Âm tiết '师 (shī)' và '上 (shàng)' dùng thanh mẫu quặt lưỡi sh-",
                        "skill_tag": "zh_pinyin_initials_zh_ch_sh",
                        "explanation_vi": "'师 (shī)' và '上 (shàng)' là âm quặt lưỡi sh-, đối lập với âm đầu lưỡi thẳng z- trong '早 (zǎo)'.",
                    },
                ],
            },
            {
                "section_id": "hskk_basic_p2",
                "title": "Phần 2: 听后回答 (Nghe câu hỏi và Phản xạ trả lời ngắn)",
                "skill_domain": "speaking",
                "time_minutes": 7,
                "instructions_vi": "Nghe câu hỏi giao tiếp và chọn câu trả lời đúng trật tự ngữ pháp tiếng Trung tự nhiên nhất.",
                "questions": [
                    {
                        "question_id": "hskk_b_q3",
                        "part_or_section": "HSKK 初级 第二部分 (听后回答)",
                        "question_type": "question_response",
                        "skill_domain": "speaking",
                        "audio_transcript": "问：你每天一般几点睡觉？",
                        "prompt": "3. Giám khảo hỏi: '你每天一般几点睡觉？' (Mỗi ngày bạn thường đi ngủ lúc mấy giờ?) — Câu trả lời tự nhiên nhất:",
                        "options": [
                            "我每天一般晚上十一点左右睡觉。",
                            "我睡觉每天晚上十一点一般。",
                            "每天我十一点睡觉在晚上。",
                            "睡觉我十一点每天。",
                        ],
                        "correct_answer": "我每天一般晚上十一点左右睡觉。",
                        "skill_tag": "zh_word_order_svo",
                        "explanation_vi": "Trong tiếng Trung, trạng ngữ thời gian ('每天一般晚上十一点左右') luôn đứng trước động từ chính ('睡觉').",
                    },
                    {
                        "question_id": "hskk_b_q4",
                        "part_or_section": "HSKK 初级 第二部分 (听后回答)",
                        "question_type": "question_response",
                        "skill_domain": "speaking",
                        "audio_transcript": "问：周末你喜欢跟朋友去哪儿玩儿？",
                        "prompt": "4. Giám khảo hỏi: '周末你喜欢跟朋友去哪儿玩儿？' — Câu trả lời chuẩn trật tự '跟 ai + ở đâu/làm gì':",
                        "options": [
                            "周末我常跟朋友去公园散步或者喝茶。",
                            "周末我喜欢去公园跟朋友。",
                            "我跟去公园朋友周末玩儿。",
                            "去公园我朋友跟周末。",
                        ],
                        "correct_answer": "周末我常跟朋友去公园散步或者喝茶。",
                        "skill_tag": "zh_word_order_svo",
                        "explanation_vi": "Cấu trúc chuẩn: Thời gian (周末) + Chủ ngữ (我) + Phó từ (常) + 跟 + Đối tượng (朋友) + 去 + Địa điểm (公园) + Động tác.",
                    },
                ],
            },
            {
                "section_id": "hskk_basic_p3",
                "title": "Phần 3: 回答问题 (Trình bày theo chủ đề HSKK Sơ cấp)",
                "skill_domain": "speaking",
                "time_minutes": 7,
                "instructions_vi": "Đọc đề bài thuyết trình ngắn (1.5 phút) và chọn cấu trúc diễn đạt mạch lạc, giàu điểm ngữ pháp nhất.",
                "questions": [
                    {
                        "question_id": "hskk_b_q5",
                        "part_or_section": "HSKK 初级 第三部分 (命题说话)",
                        "question_type": "multiple_choice",
                        "skill_domain": "speaking",
                        "stimulus_text": "Chủ đề HSKK: 请介绍一下你最喜欢的一门外语，说说你为什么学习它，以及你是怎么学习的。",
                        "prompt": "5. Đoạn mở bài và triển khai nào đạt tiêu chuẩn HSKK Sơ cấp cao điểm nhất?",
                        "options": [
                            "我最喜欢汉语。虽然汉字写起来有一点儿难，但是我每天早上练习发音和听写，所以口语越来越流利了。",
                            "我喜欢汉语。汉语好。我学习。",
                            "汉语因为我喜欢，所以难但是学。",
                            "我学习汉语在每天早上图书馆但是很累。",
                        ],
                        "correct_answer": "我最喜欢汉语。虽然汉字写起来有一点儿难，但是我每天早上练习发音和听写，所以口语越来越流利了。",
                        "skill_tag": "zh_suiran_danshi_conjunction",
                        "explanation_vi": "Đáp án A kết hợp trôi chảy liên từ '虽然……但是……', '所以', trạng ngữ thời gian trước động từ và bổ ngữ biến đổi '越来越流利了'.",
                    },
                    {
                        "question_id": "hskk_b_q6",
                        "part_or_section": "HSKK 初级 第三部分 (命题说话)",
                        "question_type": "multiple_choice",
                        "skill_domain": "speaking",
                        "stimulus_text": "Chủ đề HSKK: 请谈谈你最难忘的一次旅行 (Hãy kể về một chuyến du lịch khó quên nhất của bạn).",
                        "prompt": "6. Câu kết thúc bài nói HSKK nào sử dụng đúng cấu trúc câu chữ '把' và '对……感兴趣'?",
                        "options": [
                            "那次旅行不仅让我对当地文化更感兴趣，也让我把很多平时学到的汉语用在了实际生活中。",
                            "那次旅行我把当地文化很感兴趣。",
                            "我把很多汉语在生活中用那次旅行。",
                            "当地文化把我感兴趣了那次旅行。",
                        ],
                        "correct_answer": "那次旅行不仅让我对当地文化更感兴趣，也让我把很多平时学到的汉语用在了实际生活中。",
                        "skill_tag": "zh_ba_sentence_structure",
                        "explanation_vi": "Sử dụng chính xác '对……感兴趣' (hứng thú với) và câu chữ 把 ('把 + tân ngữ + 用在 + 实际生活中').",
                    },
                ],
            },
        ],
    },
    # --------------------------------------------------------------------------
    # 6. HSKK TRUNG CẤP (CHINESE SPEAKING PROFICIENCY - INTERMEDIATE MOCK)
    # --------------------------------------------------------------------------
    {
        "code": "HSKK-INTERMEDIATE-MOCK",
        "language_code": "zh",
        "exam_system": "HSKK Khẩu ngữ Trung cấp (Chinese Speaking Proficiency)",
        "title": "Đề thi thử HSKK Trung cấp (中级) – Lặp lại câu dài, Tả tranh & Biện luận",
        "subtitle_vi": "Kiểm tra khả năng nói đoạn văn dài, miêu tả tình huống công sở và trình bày quan điểm với thành ngữ theo chuẩn HSK 3.0 Cấp 4–6.",
        "duration_minutes": 25,
        "score_scale_label": "Thang điểm HSKK: 0 – 100 (Đạt chuẩn >= 60 điểm)",
        "hsk_standard_badge": "HSKK Trung cấp (中级) • Gắn kết HSK 3.0 Cấp 4–6",
        "sections": [
            {
                "section_id": "hskk_mid_p1",
                "title": "Phần 1: 听后重复 (Nghe lặp lại câu ghép Trung cấp)",
                "skill_domain": "speaking",
                "time_minutes": 8,
                "instructions_vi": "Xác định cấu trúc liên từ và thanh điệu chính xác để lặp lại câu phức HSKK Trung cấp.",
                "questions": [
                    {
                        "question_id": "hskk_m_q1",
                        "part_or_section": "HSKK 中级 第一部分",
                        "question_type": "multiple_choice",
                        "skill_domain": "speaking",
                        "audio_transcript": "录音：无论遇到多么大的困难，只要大家团结合作，就没有解决不了的问题。",
                        "prompt": "1. Trong câu vừa nghe, cặp cấu trúc điều kiện/bao quát nào được kết hợp?",
                        "options": [
                            "无论……，只要……，就…… (Bất luận..., chỉ cần..., thì...)",
                            "虽然……，但是…… (Tuy..., nhưng...)",
                            "与其……，不如…… (Thà..., còn hơn...)",
                            "之所以……，是因为…… (Sở dĩ..., là vì...)",
                        ],
                        "correct_answer": "无论……，只要……，就…… (Bất luận..., chỉ cần..., thì...)",
                        "skill_tag": "zh_complex_conjunctions",
                        "explanation_vi": "HSKK Trung cấp thường ghép '无论 + câu hỏi phiếm chỉ' với '只要……，就……' để nhấn mạnh quyết tâm.",
                    },
                    {
                        "question_id": "hskk_m_q2",
                        "part_or_section": "HSKK 中级 第一部分",
                        "question_type": "multiple_choice",
                        "skill_domain": "speaking",
                        "audio_transcript": "录音：养成良好的阅读习惯，对提高语言表达能力大有帮助。",
                        "prompt": "2. Cụm '养成……习惯' và '对……大有帮助' trong câu trên mang nghĩa chuẩn là:",
                        "options": [
                            "Hình thành thói quen ... và có ích rất lớn đối với việc ...",
                            "Từ bỏ thói quen ... vì không có ích cho việc ...",
                            "Đọc sách mỗi ngày sẽ làm giảm khả năng diễn đạt",
                            "Chỉ đọc sách mới cần thiết trong học ngoại ngữ",
                        ],
                        "correct_answer": "Hình thành thói quen ... và có ích rất lớn đối với việc ...",
                        "skill_tag": "zh_hsk4_6_synonym_collocation",
                        "explanation_vi": "'养成……习惯' (hình thành/bồi dưỡng thói quen) và '对……大有帮助' (giúp ích rất lớn cho...) là collocation vàng cho HSKK Trung cấp.",
                    },
                ],
            },
            {
                "section_id": "hskk_mid_p2",
                "title": "Phần 2 & 3: 看图说话 & 回答问题 (Miêu tả tình huống & Trình bày quan điểm)",
                "skill_domain": "speaking",
                "time_minutes": 17,
                "instructions_vi": "Chọn cách diễn đạt HSKK Trung cấp logic, tự nhiên và sử dụng thành ngữ đúng ngữ cảnh.",
                "questions": [
                    {
                        "question_id": "hskk_m_q3",
                        "part_or_section": "HSKK 中级 第二部分 (看图说话)",
                        "question_type": "multiple_choice",
                        "skill_domain": "speaking",
                        "stimulus_text": "Tình huống tranh: Một nhóm nhân viên trẻ đang thảo luận sôi nổi quanh bảng trắng có biểu đồ tăng trưởng trong phòng họp hiện đại.",
                        "prompt": "3. Câu mở đầu miêu tả tranh nào tự nhiên và giàu từ vựng HSK 4–5 nhất?",
                        "options": [
                            "从图片中我们可以看到，几位年轻的同事正在会议室里围绕着白板上的数据图表热烈地讨论工作方案。",
                            "图片里有很多人在房间看白板说话。",
                            "他们把白板在会议室里已经站着看了。",
                            "尽管他们很累，所以他们在看图表。",
                        ],
                        "correct_answer": "从图片中我们可以看到，几位年轻的同事正在会议室里围绕着白板上的数据图表热烈地讨论工作方案。",
                        "skill_tag": "zh_reading_academic_inference",
                        "explanation_vi": "Mẫu mở đầu chuẩn HSKK Trung cấp: '从图片中我们可以看到……' kết hợp trạng ngữ '正在 + nơi chốn + 围绕着…… + 热烈地讨论……'.",
                    },
                    {
                        "question_id": "hskk_m_q4",
                        "part_or_section": "HSKK 中级 第三部分 (回答问题)",
                        "question_type": "multiple_choice",
                        "skill_domain": "speaking",
                        "stimulus_text": "Đề bài HSKK: 有人认为人工智能翻译会取代外语学习，你同意这种观点吗？为什么？",
                        "prompt": "4. Luận điểm phản biện nào dùng chính xác thành ngữ và cấu trúc '只有……，才……'?",
                        "options": [
                            "我并不完全同意。机器翻译虽然快捷，但语言学习不可能一蹴而就；只有通过真实的跨文化交流，才能体会语言背后的情感共鸣。",
                            "我同意，因为机器翻译让我们画蛇添足，不用学外语了。",
                            "虽然人工智能很方便，所以大家都不需要口语交流。",
                            "只有用机器翻译，大家就一定能成为语言专家。",
                        ],
                        "correct_answer": "我并不完全同意。机器翻译虽然快捷，但语言学习不可能一蹴而就；只有通过真实的跨文化交流，才能体会语言背后的情感共鸣。",
                        "skill_tag": "zh_zhiyou_cai_ba_translation",
                        "explanation_vi": "Sử dụng thành ngữ '一蹴而就' (thành công ngay lập tức) và cấu trúc '只有……，才……' để phản biện thuyết phục.",
                    },
                ],
            },
        ],
    },
]

from app.services.exam_catalog_expander import get_expanded_canonical_exams  # noqa: E402

CANONICAL_EXAMS.extend(get_expanded_canonical_exams())


async def ensure_exams_seeded(db: AsyncSession) -> None:
    """Idempotently seed and update ExamModule and MockTest rows so all attempts are relational and up-to-date."""
    existing_modules = {
        m.code: m for m in (await db.execute(select(ExamModule))).scalars().all()
    }
    existing_mocks_by_mod_id = {
        mt.exam_module_id: mt
        for mt in (await db.execute(select(MockTest))).scalars().all()
    }
    changed = False

    for spec in CANONICAL_EXAMS:
        code = spec["code"]
        total_q = sum(len(s["questions"]) for s in spec["sections"])

        if code not in existing_modules:
            mod = ExamModule(
                language_code=spec["language_code"],
                exam_system=spec["exam_system"],
                code=code,
                title=spec["title"],
                description=spec["subtitle_vi"],
                scoring_rubric_json={
                    "score_scale_label": spec["score_scale_label"],
                    "hsk_standard_badge": spec.get("hsk_standard_badge"),
                },
            )
            db.add(mod)
            await db.flush()

            mt = MockTest(
                exam_module_id=mod.id,
                title=spec["title"],
                duration_minutes=spec["duration_minutes"],
                total_questions=total_q,
                sections_json=spec["sections"],
            )
            db.add(mt)
            changed = True
        else:
            mod = existing_modules[code]
            mt = existing_mocks_by_mod_id.get(mod.id)
            if mt is None:
                mt = MockTest(
                    exam_module_id=mod.id,
                    title=spec["title"],
                    duration_minutes=spec["duration_minutes"],
                    total_questions=total_q,
                    sections_json=spec["sections"],
                )
                db.add(mt)
                changed = True
            elif mt.total_questions != total_q or mod.title != spec["title"]:
                mod.title = spec["title"]
                mod.description = spec["subtitle_vi"]
                mod.scoring_rubric_json = {
                    "score_scale_label": spec["score_scale_label"],
                    "hsk_standard_badge": spec.get("hsk_standard_badge"),
                }
                mt.title = spec["title"]
                mt.duration_minutes = spec["duration_minutes"]
                mt.total_questions = total_q
                mt.sections_json = spec["sections"]
                changed = True

    if changed:
        await db.commit()


async def get_exam_center_overview(
    db: AsyncSession,
    user_id: uuid.UUID,
    language_code: str,
) -> ExamCenterOverviewResponse:
    await ensure_exams_seeded(db)

    canonical_codes = {e["code"] for e in CANONICAL_EXAMS}
    stmt = (
        select(MockTest)
        .options(selectinload(MockTest.exam_module))
        .join(MockTest.exam_module)
        .where(
            ExamModule.language_code == language_code,
            ExamModule.code.in_(canonical_codes),
        )
    )
    mock_rows = list((await db.execute(stmt)).scalars().all())

    mock_specs: list[MockTestSpec] = []
    for mt in mock_rows:
        mod = mt.exam_module
        rubric = mod.scoring_rubric_json or {}
        sections = [ExamSectionItem(**s) for s in (mt.sections_json or [])]
        mock_specs.append(
            MockTestSpec(
                mock_test_id=mt.id,
                exam_code=mod.code,
                exam_system=mod.exam_system,
                language_code=mod.language_code,  # type: ignore[arg-type]
                title=mt.title,
                subtitle_vi=mod.description,
                duration_minutes=mt.duration_minutes,
                total_questions=mt.total_questions,
                score_scale_label=rubric.get("score_scale_label", "Chuẩn quốc tế"),
                hsk_standard_badge=rubric.get("hsk_standard_badge"),
                sections=sections,
            )
        )

    # Sort so authentic ETS 2024, H11006, and HSKK mocks appear near the top
    mock_specs.sort(
        key=lambda s: (
            0
            if "PRACTICE_1" in s.exam_code or "H11006" in s.exam_code
            else (1 if "HSKK" in s.exam_code else 2)
        )
    )

    # Exam system cards
    systems_summary = [
        {
            "system_name": "ETS TOEIC (Listening & Reading)",
            "description_vi": "Thang điểm 10–990. Phản ánh năng lực giao tiếp thương mại quốc tế theo chuẩn ETS mới nhất.",
            "target_score": "750 – 850+ Gold Certificate",
            "benchmark_label": "CEFR B2 – C1",
        },
        {
            "system_name": "Cambridge IELTS Academic",
            "description_vi": "Thang điểm Band 1.0–9.0. Yêu cầu phân biệt chính xác False vs. Not Given và hoàn thành ghi chú học thuật.",
            "target_score": "Band 7.0 – 8.0+",
            "benchmark_label": "Du học & Nghiên cứu sau đại học",
        },
    ] if language_code == "en" else [
        {
            "system_name": "HSK 3.0 Chuẩn Mới (3 Giai đoạn – 9 Cấp độ)",
            "description_vi": "Tiêu chuẩn ban hành bởi Bộ Giáo dục TQ: 500 từ (Cấp 1), 1272 từ (Cấp 2), kiểm tra toàn diện Nghe, Đọc, Dịch thuật.",
            "target_score": "HSK 3.0 Cấp 1–3 Đạt chuẩn (>= 180 / 300 điểm)",
            "benchmark_label": "Chuẩn đầu ra Quốc tế",
        },
        {
            "system_name": "HSKK Khẩu Ngữ (Speaking Assessment)",
            "description_vi": "Thi nói trực tiếp: Lặp lại câu, trả lời câu hỏi và thuyết trình theo chủ đề phản xạ nhanh.",
            "target_score": "HSKK Sơ cấp & Trung cấp (>= 60 / 100 điểm)",
            "benchmark_label": "Phản xạ giao tiếp tự nhiên",
        },
    ]

    history_stmt = (
        select(ExamAttempt)
        .options(selectinload(ExamAttempt.mock_test).selectinload(MockTest.exam_module))
        .join(ExamAttempt.mock_test)
        .join(MockTest.exam_module)
        .where(
            ExamAttempt.user_id == user_id,
            ExamModule.language_code == language_code,
        )
        .order_by(ExamAttempt.created_at.desc())
        .limit(10)
    )
    attempts = list((await db.execute(history_stmt)).scalars().all())

    history_items = [
        ExamAttemptHistoryItem(
            attempt_id=att.id,
            mock_test_id=att.mock_test_id,
            test_title=att.mock_test.title,
            exam_system=att.mock_test.exam_module.exam_system,
            raw_score_percent=att.raw_score,
            converted_score_display=att.converted_score_display,
            duration_seconds=att.duration_seconds,
            created_at=att.created_at,
        )
        for att in attempts
    ]

    return ExamCenterOverviewResponse(
        language_code=language_code,  # type: ignore[arg-type]
        exam_systems_summary=systems_summary,
        hsk_cross_reference_table=HSK_CROSS_REFERENCE_TABLE,
        mock_tests=mock_specs,
        recent_attempts=history_items,
    )


def _convert_exam_score(exam_code: str, raw_pct: float) -> str:
    if "TOEIC" in exam_code:
        total_990 = max(10, min(990, int(round((raw_pct / 100.0) * 990 / 5.0) * 5)))
        l_part = min(495, int(round(total_990 * 0.51 / 5.0) * 5))
        r_part = max(5, total_990 - l_part)
        return f"TOEIC {total_990}/990 (Listening {l_part} + Reading {r_part})"
    if "IELTS" in exam_code:
        if raw_pct >= 95:
            band = "8.5"
        elif raw_pct >= 85:
            band = "8.0"
        elif raw_pct >= 72:
            band = "7.0"
        elif raw_pct >= 55:
            band = "6.5"
        else:
            band = "5.5"
        return f"IELTS Overall Band {band} / 9.0"
    if "HSK2" in exam_code:
        pts = int(round((raw_pct / 100.0) * 300))
        status_lbl = "ĐẠT CHUẨN HSK 2.0" if pts >= 180 else "CHƯA ĐẠT (< 180)"
        return f"HSK 2.0: {pts}/300 điểm ({status_lbl})"
    if "HSK3" in exam_code:
        pts = int(round((raw_pct / 100.0) * 300))
        status_lbl = "ĐẠT CHUẨN HSK 3.0" if pts >= 180 else "CHƯA ĐẠT (< 180)"
        return f"HSK 3.0: {pts}/300 điểm ({status_lbl})"
    if "HSKK" in exam_code:
        pts = int(round((raw_pct / 100.0) * 100))
        status_lbl = "ĐẠT CHUẨN HSKK" if pts >= 60 else "CHƯA ĐẠT (< 60)"
        return f"HSKK Khẩu ngữ: {pts}/100 điểm ({status_lbl})"
    pts = int(round((raw_pct / 100.0) * 300))
    status_lbl = "ĐẠT CHUẨN HSK 2.0" if pts >= 180 else "CHƯA ĐẠT (< 180)"
    return f"HSK 2.0: {pts}/300 điểm ({status_lbl})"


async def submit_mock_test_attempt(
    db: AsyncSession,
    user_id: uuid.UUID,
    payload: SubmitMockTestRequest,
) -> SubmitMockTestResponse:
    stmt = (
        select(MockTest)
        .options(selectinload(MockTest.exam_module))
        .where(MockTest.id == payload.mock_test_id)
    )
    mt = (await db.execute(stmt)).scalar_one_or_none()
    if not mt:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Mock test instance does not exist in exam catalog.",
        )

    mod = mt.exam_module
    sections_data = mt.sections_json or []

    feedbacks: list[ExamQuestionFeedbackItem] = []
    total_q = 0
    total_correct = 0
    weak_tags: list[str] = []
    section_breakdown: dict[str, str] = {}

    for sec in sections_data:
        sec_title = sec.get("title", "Section")
        sec_q_list = [ExamQuestionItem(**q) for q in sec.get("questions", [])]
        sec_correct = 0

        for q in sec_q_list:
            total_q += 1
            ans = payload.answers.get(q.question_id, "").strip()
            is_ok = ans.lower() == q.correct_answer.strip().lower()

            if is_ok:
                total_correct += 1
                sec_correct += 1
            else:
                weak_tags.append(q.skill_tag)
                mistake_type = (
                    "grammar"
                    if q.skill_domain == "reading"
                    else (
                        "tone"
                        if q.skill_domain == "speaking" and ("tone" in q.skill_tag or "sandhi" in q.skill_tag)
                        else ("pronunciation" if q.skill_domain == "speaking" else "listening_decoding")
                    )
                )
                mistake = LearningMistake(
                    user_id=user_id,
                    language_code=mod.language_code,
                    mistake_type=mistake_type,
                    category_tag=q.skill_tag,
                    incorrect_input=ans or "(Không trả lời)",
                    correct_suggestion=q.correct_answer,
                    explanation_vi=q.explanation_vi,
                    context_source="mock_test",
                )
                db.add(mistake)

            feedbacks.append(
                ExamQuestionFeedbackItem(
                    question_id=q.question_id,
                    part_or_section=q.part_or_section,
                    question_type=q.question_type,
                    prompt=q.prompt,
                    user_answer=ans or "(Chưa chọn)",
                    correct_answer=q.correct_answer,
                    is_correct=is_ok,
                    skill_tag=q.skill_tag,
                    explanation_vi=q.explanation_vi,
                )
            )

        sec_pct = round((sec_correct / max(1, len(sec_q_list))) * 100.0, 1)
        section_breakdown[sec_title] = f"{sec_correct}/{len(sec_q_list)} câu đúng ({sec_pct}%)"

    raw_pct = round((total_correct / max(1, total_q)) * 100.0, 1)
    converted_display = _convert_exam_score(mod.code, raw_pct)
    unique_weak = list(dict.fromkeys(weak_tags))

    diag_vi = (
        f"Bạn hoàn thành đề thi '{mt.title}' với mức điểm quy đổi: {converted_display}. "
        + (
            f"Các dạng bài cần ôn tập bổ sung ({unique_weak}) đã được lưu tự động vào Bộ nhớ lỗi sai để AI tạo bài luyện chuyên sâu."
            if unique_weak
            else "Tuyệt vời! Bạn đạt điểm tuyệt đối ở tất cả các Section của đề thi."
        )
    )

    attempt = ExamAttempt(
        user_id=user_id,
        mock_test_id=mt.id,
        raw_score=raw_pct,
        converted_score_display=converted_display,
        duration_seconds=payload.duration_seconds,
        rubric_feedback_json={
            "section_breakdown": section_breakdown,
            "weak_skill_tags": unique_weak,
            "ai_diagnostic_summary_vi": diag_vi,
        },
    )
    db.add(attempt)

    xp = 80 if raw_pct >= 75 else 40
    profile = (
        await db.execute(select(UserProfile).where(UserProfile.user_id == user_id))
    ).scalar_one_or_none()
    if profile:
        profile.total_xp += xp

    skill = (
        await db.execute(
            select(SkillAssessment).where(
                SkillAssessment.user_id == user_id,
                SkillAssessment.language_code == mod.language_code,
            )
        )
    ).scalar_one_or_none()
    if skill and raw_pct >= 75:
        skill.listening_score = min(100.0, round(skill.listening_score + 1.8, 1))
        skill.reading_score = min(100.0, round(skill.reading_score + 2.0, 1))

    await db.commit()
    await db.refresh(attempt)

    return SubmitMockTestResponse(
        attempt_id=attempt.id,
        mock_test_id=mt.id,
        test_title=mt.title,
        exam_system=mod.exam_system,
        raw_score_percent=raw_pct,
        converted_score_display=converted_display,
        section_breakdown=section_breakdown,
        ai_diagnostic_summary_vi=diag_vi,
        weak_skill_tags=unique_weak,
        xp_awarded=xp,
        question_feedbacks=feedbacks,
    )
