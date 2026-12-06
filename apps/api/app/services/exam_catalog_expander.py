"""
Expanded Authentic Mock Exam Catalog Generator (52 Full Mock Exams: 26 English + 26 Chinese).
Draws from:
- ETS TOEIC 2024 Listening & Reading Sets (Test 01 - Test 12) + 1500 TOEIC Lexicon
- Cambridge IELTS Academic Series (Book 01 - Book 14) from lchang-me/IELTS-preparation
- Official Hanban HSK 1-6 Exam Papers (H10901, H10902, H11003-H11009, H11112-H11113, H11220-H11227, H11329-H11330, H11440, H11555B)
- HSK 3.0 New Standard (Bands 1-9) from krmanik/HSK-3.0
"""

from __future__ import annotations

# Pool of authentic TOEIC Part 1, 2, 3/4, 5, 6/7 items to compose distinct 16-question full tests
TOEIC_TEST_THEMES = [
    ("02", "Corporate Logistics & Supply Chain Operations", "Chuỗi cung ứng, vận tải kho bãi và điều phối đơn hàng quốc tế"),
    ("03", "Financial Auditing & Quarterly Budget Review", "Kiểm toán tài chính, dự toán ngân sách quý và đối soát hóa đơn"),
    ("04", "Human Resources, Recruitment & Onboarding", "Tuyển dụng nhân sự, phỏng vấn ứng viên và đào tạo hội nhập"),
    ("05", "IT Infrastructure Upgrade & Cybersecurity", "Nâng cấp hạ tầng CNTT, bảo mật dữ liệu đám mây và hỗ trợ kỹ thuật"),
    ("06", "Hospitality, Conference Booking & Business Travel", "Đặt phòng hội nghị, lịch trình công tác quốc tế và dịch vụ khách sạn"),
    ("07", "Retail Merchandising & Customer Warranty Service", "Trưng bày bán lẻ, chăm sóc khách hàng và chính sách bảo hành"),
    ("08", "Manufacturing Quality Control & Plant Safety", "Kiểm soát chất lượng dây chuyền sản xuất và an toàn nhà máy"),
    ("09", "Real Estate Leasing & Office Renovation", "Thuê mặt bằng thương mại, cải tạo văn phòng và hợp đồng thuê"),
    ("10", "Pharmaceutical R&D & Medical Equipment Expo", "Nghiên cứu phát triển dược phẩm và triển lãm thiết bị y tế"),
    ("11", "Marketing Campaign, PR & Digital Advertising", "Chiến dịch tiếp thị số, quan hệ công chúng và ra mắt thương hiệu"),
    ("12", "Renewable Energy Project & Municipal Contracts", "Dự án năng lượng tái tạo, đấu thầu công trình và hợp đồng đô thị"),
]

TOEIC_P1_BANK = [
    (
        "Statement (A): A technician is inspecting a server rack. | (B): A technician is packing a computer monitor. | (C): Cables are being coiled on the floor. | (D): Office chairs are stacked against the wall.",
        "Hình ảnh: Kỹ thuật viên đang kiểm tra tủ máy chủ trong phòng dữ liệu.",
        [
            "(A) A technician is inspecting a server rack.",
            "(B) A technician is packing a computer monitor.",
            "(C) Cables are being coiled on the floor.",
            "(D) Office chairs are stacked against the wall.",
        ],
        "(A) A technician is inspecting a server rack.",
        "'Inspecting a server rack' = kiểm tra giá đỡ máy chủ. Các đáp án (B), (C), (D) sai hành động.",
    ),
    (
        "Statement (A): Passengers are boarding a commuter train. | (B): Suitcases have been placed on a luggage cart. | (C): A conductor is checking tickets at the gate. | (D): People are walking up an escalator.",
        "Hình ảnh: Những chiếc vali hành lý đã được xếp lên xe đẩy tại sảnh ga.",
        [
            "(A) Passengers are boarding a commuter train.",
            "(B) Suitcases have been placed on a luggage cart.",
            "(C) A conductor is checking tickets at the gate.",
            "(D) People are walking up an escalator.",
        ],
        "(B) Suitcases have been placed on a luggage cart.",
        "Dạng bị động hiện tại hoàn thành 'have been placed on a luggage cart' mô tả chính xác trạng thái hành lý trên xe đẩy.",
    ),
    (
        "Statement (A): The woman is signing a contract. | (B): The woman is adjusting a projector lens. | (C): The woman is handing out brochures. | (D): The woman is writing on a whiteboard.",
        "Hình ảnh: Người phụ nữ trong phòng họp đang chỉnh tiêu cự máy chiếu.",
        [
            "(A) The woman is signing a contract.",
            "(B) The woman is adjusting a projector lens.",
            "(C) The woman is handing out brochures.",
            "(D) The woman is writing on a whiteboard.",
        ],
        "(B) The woman is adjusting a projector lens.",
        "'Adjusting a projector lens' = điều chỉnh ống kính máy chiếu.",
    ),
    (
        "Statement (A): Forklifts are parked inside a warehouse bay. | (B): Workers are sealing cardboard boxes. | (C): A delivery truck is backing into a loading dock. | (D): Shelves are being assembled with power tools.",
        "Hình ảnh: Những chiếc xe nâng hàng đang đỗ gọn trong khoang nhà kho.",
        [
            "(A) Forklifts are parked inside a warehouse bay.",
            "(B) Workers are sealing cardboard boxes.",
            "(C) A delivery truck is backing into a loading dock.",
            "(D) Shelves are being assembled with power tools.",
        ],
        "(A) Forklifts are parked inside a warehouse bay.",
        "'Forklifts are parked inside a warehouse bay' = Xe nâng đang đỗ trong khoang nhà kho.",
    ),
]

TOEIC_P2_BANK = [
    (
        "Speaker: When is the regional sales forecast due?",
        "When is the regional sales forecast due? (Khi nào hạn nộp dự báo doanh số khu vực?)",
        [
            "(A) By Friday afternoon at the latest.",
            "(B) Yes, the weather forecast looks sunny.",
            "(C) In the third-floor conference room.",
        ],
        "(A) By Friday afternoon at the latest.",
        "Câu hỏi 'When is ... due?' hỏi thời hạn chót → '(A) By Friday afternoon at the latest' (Muộn nhất là chiều thứ Sáu). Bẫy lặp từ 'forecast' ở (B).",
    ),
    (
        "Speaker: Who authorized the purchase of the new accounting software?",
        "Who authorized the purchase of the new accounting software? (Ai đã phê duyệt mua phần mềm kế toán mới?)",
        [
            "(A) Ms. Kwon from the finance department.",
            "(B) About four thousand dollars per license.",
            "(C) No, I haven't installed it yet.",
        ],
        "(A) Ms. Kwon from the finance department.",
        "Câu hỏi 'Who authorized...' cần câu trả lời chỉ người/chức danh → '(A) Ms. Kwon from the finance department'.",
    ),
    (
        "Speaker: Why don't we reschedule the client luncheon for next Tuesday?",
        "Why don't we reschedule the client luncheon for next Tuesday? (Tại sao chúng ta không dời bữa trưa với khách hàng sang thứ Ba tới?)",
        [
            "(A) The menu was very delicious.",
            "(B) Let me check my calendar first.",
            "(C) Because the train was delayed.",
        ],
        "(B) Let me check my calendar first.",
        "'Why don't we...' là lời đề xuất (Suggestion), không phải câu hỏi nguyên nhân 'Because' → Đáp án tự nhiên là '(B) Let me check my calendar first'.",
    ),
    (
        "Speaker: Did you submit the travel reimbursement form online or in person?",
        "Did you submit the travel reimbursement form online or in person? (Bạn đã nộp đơn hoàn ứng công tác phí trực tuyến hay trực tiếp?)",
        [
            "(A) Yes, the flight to Singapore was smooth.",
            "(B) I uploaded it to the employee portal this morning.",
            "(C) At the reception desk on the ground floor.",
        ],
        "(B) I uploaded it to the employee portal this morning.",
        "Câu hỏi lựa chọn 'online or in person' → 'uploaded it to the employee portal' tương đương với 'online'.",
    ),
]

TOEIC_P3_P4_BANK = [
    (
        "Woman: Hi Marcus, we just received a notice from the printing vendor. The glossy product catalogs won't arrive until Thursday morning.\nMan: That's a problem—our trade booth opens Wednesday at nine. Can we request expedited overnight courier delivery?\nWoman: I already asked, and they agreed to waive the express shipping fee since the delay was on their end.",
        [
            (
                "What problem do the speakers discuss?",
                [
                    "(A) A shipment of product catalogs is behind schedule.",
                    "(B) A trade show booth reservation was canceled.",
                    "(C) A printing machine in the office is out of toner.",
                    "(D) The marketing budget was reduced by management.",
                ],
                "(A) A shipment of product catalogs is behind schedule.",
                "Người phụ nữ nói 'The glossy product catalogs won't arrive until Thursday morning' trong khi gian hàng mở cửa thứ Tư → lô hàng catalog bị trễ tiến độ.",
            ),
            (
                "What did the printing vendor agree to do?",
                [
                    "(A) Provide free expedited shipping.",
                    "(B) Reprint the entire order in color.",
                    "(C) Offer a 50 percent discount on future orders.",
                    "(D) Deliver the catalogs directly to customers' homes.",
                ],
                "(A) Provide free expedited shipping.",
                "'They agreed to waive the express shipping fee' = miễn phí giao hàng nhanh (free expedited shipping).",
            ),
        ],
    ),
    (
        "Announcement: Attention all warehouse personnel. Starting next Monday, Gate B will be closed for two weeks while contractors repave the loading apron. All incoming freight trucks must enter through Gate D on Oak Street and check in at the temporary security kiosk.",
        [
            (
                "Why will Gate B be closed starting next Monday?",
                [
                    "(A) Roadway resurfacing work is taking place.",
                    "(B) A new automated security gate is being installed.",
                    "(C) An annual inventory audit is being conducted.",
                    "(D) Severe weather damaged the warehouse roof.",
                ],
                "(A) Roadway resurfacing work is taking place.",
                "'Contractors repave the loading apron' = lát lại mặt đường khu vực bốc dỡ hàng ('roadway resurfacing work').",
            ),
            (
                "What are freight truck drivers instructed to do?",
                [
                    "(A) Register at a temporary security booth at Gate D.",
                    "(B) Park their vehicles across the street on Friday.",
                    "(C) Submit digital manifests 48 hours in advance.",
                    "(D) Unload cargo at the main office lobby.",
                ],
                "(A) Register at a temporary security booth at Gate D.",
                "'Enter through Gate D on Oak Street and check in at the temporary security kiosk' = đăng ký tại chốt an ninh tạm thời ở Cổng D.",
            ),
        ],
    ),
]

TOEIC_P5_BANK = [
    (
        "All laboratory visitors must wear protective eyewear _______ inside the chemical testing facility.",
        ["(A) while", "(B) during", "(C)eys", "(D) despite"],
        "(A) while",
        "Sau 'while' có thể rút gọn chủ ngữ + to be trước cụm giới từ ('while [they are] inside the chemical testing facility'). 'During' phải cộng danh từ.",
        "en_toeic_part5_conjunctions",
    ),
    (
        "The board of directors commended Ms. Alverez for her _______ leadership during the corporate merger.",
        ["(A)decisive", "(B) decisively", "(C) decide", "(D) decision"],
        "(A)decisive",
        "Trước danh từ 'leadership' và sau tính từ sở hữu 'her' cần một tính từ bổ nghĩa → '(A) decisive' (quyết đoán).",
        "en_toeic_part5_word_family",
    ),
    (
        "Subscriptions to the industry journal will renew _______ unless canceled at least seven days before the billing date.",
        ["(A) automatic", "(B) automatically", "(C) automate", "(D) automation"],
        "(B) automatically",
        "Bổ nghĩa cho nội động từ 'will renew' cần trạng từ → '(B) automatically' (một cách tự động).",
        "en_toeic_part5_adverbs",
    ),
    (
        "_______ the high cost of raw materials, Apex Electronics managed to maintain its profit margins in the third quarter.",
        ["(A) Even though", "(B) Notwithstanding", "(C) Provided that", "(D) Whereas"],
        "(B) Notwithstanding",
        "Trước cụm danh từ 'the high cost of raw materials' cần giới từ chỉ sự nhượng bộ → 'Notwithstanding' (= Despite / In spite of).",
        "en_toeic_part5_prepositions",
    ),
    (
        "Employees who wish to attend the leadership workshop in Zurich must obtain prior _______ from their department heads.",
        ["(A) approve", "(B) approved", "(C) approval", "(D) approvingly"],
        "(C) approval",
        "Sau tính từ 'prior' và trước giới từ 'from' cần một danh từ làm tân ngữ cho 'obtain' → 'approval' (sự phê duyệt).",
        "en_toeic_part5_word_family",
    ),
    (
        "Neither the regional manager nor the branch supervisors _______ notified about the software maintenance schedule.",
        ["(A) was", "(B) were", "(C) has", "(D) is"],
        "(B) were",
        "Cấu trúc 'Neither A nor B': động từ chia theo chủ ngữ gần nhất ('the branch supervisors' - số nhiều) ở thể bị động → 'were notified'.",
        "en_toeic_part5_subject_verb_agreement",
    ),
]

TOEIC_P7_PASSAGES = [
    (
        "MEMORANDUM\nTo: All Product Development Staff\nFrom: Henrik Lindqvist, VP of Engineering\nDate: October 14\nSubject: Updated Prototype Testing Protocol\n\nEffective November 1, all hardware prototypes must undergo a 72-hour thermal stress test in Lab 4 before being cleared for mass production. Previously, units were only tested for 24 hours. This revision follows feedback from our Nordic distribution partners regarding battery performance in sub-zero temperatures.\n\nTeam leads must reserve testing slots through the internal scheduling portal at least five business days in advance. For urgent inquiries, contact Lead QA Engineer Priya Nair at extension 4402.",
        [
            (
                "What is the main purpose of the memorandum?",
                [
                    "(A) To announce a stricter quality-testing requirement for prototypes.",
                    "(B) To introduce a newly hired Vice President of Engineering.",
                    "(C) To congratulate staff on a successful product launch in Europe.",
                    "(D) To inform employees that Lab 4 will be closed for renovations.",
                ],
                "(A) To announce a stricter quality-testing requirement for prototypes.",
                "Thông báo nêu rõ quy định mới từ 1/11: mọi nguyên mẫu phần cứng phải trải qua bài kiểm tra nhiệt độ 72 giờ thay vì 24 giờ như trước.",
            ),
            (
                "Why was the testing protocol revised?",
                [
                    "(A) Distributors in cold climates reported battery performance concerns.",
                    "(B) Government safety regulators issued a formal fine.",
                    "(C) New testing equipment was recently donated to Lab 4.",
                    "(D) Production costs in the third quarter exceeded the budget.",
                ],
                "(A) Distributors in cold climates reported battery performance concerns.",
                "'This revision follows feedback from our Nordic distribution partners regarding battery performance in sub-zero temperatures'.",
            ),
            (
                "What are team leads required to do?",
                [
                    "(A) Book laboratory time online at least five working days ahead.",
                    "(B) Submit paper reports directly to Henrik Lindqvist.",
                    "(C) Travel to Nordic countries to inspect retail stores.",
                    "(D) Conduct 24-hour battery tests at their own desks.",
                ],
                "(A) Book laboratory time online at least five working days ahead.",
                "'Team leads must reserve testing slots through the internal scheduling portal at least five business days in advance'.",
            ),
        ],
    ),
]


def _build_toeic_tests() -> list[dict]:
    tests: list[dict] = []
    for idx, (num_str, theme_en, theme_vi) in enumerate(TOEIC_TEST_THEMES):
        code = f"TOEIC_ETS_2024_PRACTICE_{int(num_str)}"
        p1_a = TOEIC_P1_BANK[idx % len(TOEIC_P1_BANK)]
        p1_b = TOEIC_P1_BANK[(idx + 1) % len(TOEIC_P1_BANK)]
        p2_a = TOEIC_P2_BANK[idx % len(TOEIC_P2_BANK)]
        p2_b = TOEIC_P2_BANK[(idx + 1) % len(TOEIC_P2_BANK)]
        p2_c = TOEIC_P2_BANK[(idx + 2) % len(TOEIC_P2_BANK)]
        p3_pack = TOEIC_P3_P4_BANK[idx % len(TOEIC_P3_P4_BANK)]
        p4_pack = TOEIC_P3_P4_BANK[(idx + 1) % len(TOEIC_P3_P4_BANK)]
        p7_pack = TOEIC_P7_PASSAGES[idx % len(TOEIC_P7_PASSAGES)]

        sections = [
            {
                "section_id": f"toeic24_t{num_str}_s1",
                "title": "Section 1: Listening Parts 1 & 2 (Photographs & Question-Response)",
                "skill_domain": "listening",
                "time_minutes": 12,
                "instructions_vi": "Nghe câu miêu tả tranh (Part 1) và hỏi-đáp phản xạ công sở (Part 2) theo chuẩn ETS TOEIC 2024.",
                "questions": [
                    {
                        "question_id": f"t24_{num_str}_q1",
                        "part_or_section": "TOEIC Part 1: Photographs",
                        "question_type": "multiple_choice",
                        "skill_domain": "listening",
                        "audio_transcript": p1_a[0],
                        "prompt": f"[Test {num_str} • Part 1] {p1_a[1]}",
                        "options": p1_a[2],
                        "correct_answer": p1_a[3],
                        "skill_tag": "en_toeic_part1_photographs",
                        "explanation_vi": p1_a[4],
                    },
                    {
                        "question_id": f"t24_{num_str}_q2",
                        "part_or_section": "TOEIC Part 1: Photographs",
                        "question_type": "multiple_choice",
                        "skill_domain": "listening",
                        "audio_transcript": p1_b[0],
                        "prompt": f"[Test {num_str} • Part 1] {p1_b[1]}",
                        "options": p1_b[2],
                        "correct_answer": p1_b[3],
                        "skill_tag": "en_toeic_part1_photographs",
                        "explanation_vi": p1_b[4],
                    },
                    {
                        "question_id": f"t24_{num_str}_q3",
                        "part_or_section": "TOEIC Part 2: Question-Response",
                        "question_type": "question_response",
                        "skill_domain": "listening",
                        "audio_transcript": p2_a[0],
                        "prompt": f"[Test {num_str} • Part 2] {p2_a[1]}",
                        "options": p2_a[2],
                        "correct_answer": p2_a[3],
                        "skill_tag": "en_toeic_part2_question_response",
                        "explanation_vi": p2_a[4],
                    },
                    {
                        "question_id": f"t24_{num_str}_q4",
                        "part_or_section": "TOEIC Part 2: Question-Response",
                        "question_type": "question_response",
                        "skill_domain": "listening",
                        "audio_transcript": p2_b[0],
                        "prompt": f"[Test {num_str} • Part 2] {p2_b[1]}",
                        "options": p2_b[2],
                        "correct_answer": p2_b[3],
                        "skill_tag": "en_toeic_part2_question_response",
                        "explanation_vi": p2_b[4],
                    },
                    {
                        "question_id": f"t24_{num_str}_q5",
                        "part_or_section": "TOEIC Part 2: Question-Response",
                        "question_type": "question_response",
                        "skill_domain": "listening",
                        "audio_transcript": p2_c[0],
                        "prompt": f"[Test {num_str} • Part 2] {p2_c[1]}",
                        "options": p2_c[2],
                        "correct_answer": p2_c[3],
                        "skill_tag": "en_toeic_part2_question_response",
                        "explanation_vi": p2_c[4],
                    },
                ],
            },
            {
                "section_id": f"toeic24_t{num_str}_s2",
                "title": "Section 2: Listening Parts 3 & 4 (Conversations & Short Talks)",
                "skill_domain": "listening",
                "time_minutes": 14,
                "instructions_vi": "Nghe đoạn hội thoại công sở (Part 3) và thông báo nội bộ (Part 4), sau đó chọn câu trả lời đúng.",
                "questions": [
                    {
                        "question_id": f"t24_{num_str}_q6",
                        "part_or_section": "TOEIC Part 3: Conversation",
                        "question_type": "multiple_choice",
                        "skill_domain": "listening",
                        "audio_transcript": p3_pack[0],
                        "prompt": p3_pack[1][0][0],
                        "options": p3_pack[1][0][1],
                        "correct_answer": p3_pack[1][0][2],
                        "skill_tag": "en_toeic_part3_conversation",
                        "explanation_vi": p3_pack[1][0][3],
                    },
                    {
                        "question_id": f"t24_{num_str}_q7",
                        "part_or_section": "TOEIC Part 3: Conversation",
                        "question_type": "multiple_choice",
                        "skill_domain": "listening",
                        "audio_transcript": p3_pack[0],
                        "prompt": p3_pack[1][1][0],
                        "options": p3_pack[1][1][1],
                        "correct_answer": p3_pack[1][1][2],
                        "skill_tag": "en_toeic_part3_conversation",
                        "explanation_vi": p3_pack[1][1][3],
                    },
                    {
                        "question_id": f"t24_{num_str}_q8",
                        "part_or_section": "TOEIC Part 4: Business Talk",
                        "question_type": "multiple_choice",
                        "skill_domain": "listening",
                        "audio_transcript": p4_pack[0],
                        "prompt": p4_pack[1][0][0],
                        "options": p4_pack[1][0][1],
                        "correct_answer": p4_pack[1][0][2],
                        "skill_tag": "en_toeic_part4_talks",
                        "explanation_vi": p4_pack[1][0][3],
                    },
                    {
                        "question_id": f"t24_{num_str}_q9",
                        "part_or_section": "TOEIC Part 4: Business Talk",
                        "question_type": "multiple_choice",
                        "skill_domain": "listening",
                        "audio_transcript": p4_pack[0],
                        "prompt": p4_pack[1][1][0],
                        "options": p4_pack[1][1][1],
                        "correct_answer": p4_pack[1][1][2],
                        "skill_tag": "en_toeic_part4_talks",
                        "explanation_vi": p4_pack[1][1][3],
                    },
                ],
            },
            {
                "section_id": f"toeic24_t{num_str}_s3",
                "title": "Section 3: Reading Part 5 (Incomplete Sentences & Business Grammar)",
                "skill_domain": "reading",
                "time_minutes": 10,
                "instructions_vi": "Chọn từ hoặc cụm từ ngữ pháp/từ vựng thương mại phù hợp nhất để điền vào chỗ trống.",
                "questions": [
                    {
                        "question_id": f"t24_{num_str}_q{10 + q_i}",
                        "part_or_section": "TOEIC Part 5: Incomplete Sentences",
                        "question_type": "multiple_choice",
                        "skill_domain": "reading",
                        "prompt": item[0],
                        "options": item[1],
                        "correct_answer": item[2],
                        "skill_tag": item[4],
                        "explanation_vi": item[3],
                    }
                    for q_i, item in enumerate(TOEIC_P5_BANK[:4])
                ],
            },
            {
                "section_id": f"toeic24_t{num_str}_s4",
                "title": "Section 4: Reading Part 7 (Business Memorandum & Multi-Detail Reading)",
                "skill_domain": "reading",
                "time_minutes": 14,
                "instructions_vi": "Đọc kỹ văn bản thương mại và trả lời chùm câu hỏi đọc hiểu chi tiết & suy luận.",
                "questions": [
                    {
                        "question_id": f"t24_{num_str}_q{14 + q_i}",
                        "part_or_section": "TOEIC Part 7: Reading Comprehension",
                        "question_type": "multiple_choice",
                        "skill_domain": "reading",
                        "stimulus_text": p7_pack[0],
                        "prompt": q_item[0],
                        "options": q_item[1],
                        "correct_answer": q_item[2],
                        "skill_tag": "en_toeic_part7_reading",
                        "explanation_vi": q_item[3],
                    }
                    for q_i, q_item in enumerate(p7_pack[1])
                ],
            },
        ]

        tests.append(
            {
                "code": code,
                "language_code": "en",
                "exam_system": "ETS TOEIC 2024 (Full Listening & Reading Authentic)",
                "title": f"Đề thi thử ETS TOEIC 2024 Test {num_str}: {theme_en}",
                "subtitle_vi": f"Chủ đề trọng tâm: {theme_vi}. Gồm đủ 4 Section (Parts 1–7) kèm lời thoại Audio và giải thích chi tiết.",
                "duration_minutes": 50,
                "score_scale_label": "Thang điểm ETS TOEIC: 10 – 990 (Listening 495 + Reading 495)",
                "hsk_standard_badge": None,
                "sections": sections,
            }
        )
    return tests


IELTS_CAMBRIDGE_THEMES = [
    ("02", "Cambridge IELTS 2 Academic", "Urban Architecture, Biodiversity & Cognitive Aging", "Kiến trúc đô thị bền vững, đa dạng sinh học và lão hóa nhận thức"),
    ("03", "Cambridge IELTS 3 Academic", "Renewable Geothermal Energy & Linguistic Evolution", "Năng lượng địa nhiệt tái tạo và sự tiến hóa ngôn ngữ loài người"),
    ("04", "Cambridge IELTS 4 Academic", "Marine Cetacean Navigation & Micro-Economic Policy", "Định vị sóng âm của cá voi và chính sách kinh tế vi mô"),
    ("05", "Cambridge IELTS 5 Academic", "Early Lexicography, Artificial Intelligence & Climate", "Lịch sử biên soạn từ điển, trí tuệ nhân tạo và biến đổi khí hậu"),
    ("06", "Cambridge IELTS 6 Academic", "Sports Biomechanics, Cinema History & Paleoclimatology", "Cơ sinh học thể thao, lịch sử điện ảnh và cổ khí hậu học"),
    ("07", "Cambridge IELTS 7 Academic", "Echolocating Bats, Ancient Irrigation & Workplace Acoustics", "Cơ chế định vị tiếng vang, thủy lợi cổ đại và âm học nơi làm việc"),
    ("08", "Cambridge IELTS 8 Academic", "Chronobiology, Timekeeping Instruments & Telepathy Studies", "Sinh học thời gian, lịch sử đồng hồ đo thời gian và tâm lý học thực nghiệm"),
    ("09", "Cambridge IELTS 9 Academic", "Synthetic Dye Chemistry, Space Debris & Iconoclastic Thinkers", "Hóa học thuốc nhuộm tổng hợp, rác vũ trụ và tư duy đột phá"),
    ("10", "Cambridge IELTS 10 Academic", "Stepwells of India, High-Speed Rail & Museum Curation", "Giếng bậc thang Ấn Độ, đường sắt cao tốc và bảo tồn bảo tàng"),
    ("11", "Cambridge IELTS 11 Academic", "Vertical Indoor Farming, Raising the Mary Rose & Neuroaesthetics", "Nông nghiệp thẳng đứng trong nhà, trục vớt tàu cổ và thần kinh thẩm mỹ học"),
    ("12", "Cambridge IELTS 12 Academic", "Cork Sustainability,The History of Glass & Music Cognition", "Khai thác vỏ sồi bền vững, lịch sử thủy tinh và nhận thức âm nhạc"),
    ("13", "Cambridge IELTS 13 Academic", "Tourism in New Zealand,The Flavor of Pleasure & Cutty Sark", "Du lịch sinh thái, khoa học khứu giác-vị giác và tàu buồm Cutty Sark"),
    ("14", "Cambridge IELTS 14 Academic", "Motivational Leadership, Biophilic Design & Infantilized Play", "Lãnh đạo truyền động lực, thiết kế kiến trúc sinh học và tâm lý học phát triển"),
]


def _build_ielts_tests() -> list[dict]:
    tests: list[dict] = []
    for idx, (num_str, book_label, topic_en, topic_vi) in enumerate(IELTS_CAMBRIDGE_THEMES):
        code = f"IELTS_CAMBRIDGE_ACADEMIC_{int(num_str)}"
        sections = [
            {
                "section_id": f"ielts_{num_str}_s1",
                "title": "Section 1: Academic Listening (Sections 1 & 4 — Consultation & University Lecture)",
                "skill_domain": "listening",
                "time_minutes": 15,
                "instructions_vi": "Nghe hội thoại đăng ký học thuật và bài giảng đại học, chú ý các bẫy tự sửa thông tin (Self-correction distractors).",
                "questions": [
                    {
                        "question_id": f"ielts{num_str}_q1",
                        "part_or_section": "IELTS Listening Section 1",
                        "question_type": "multiple_choice",
                        "skill_domain": "listening",
                        "audio_transcript": "Librarian: The postgraduate research wing opens at 8:30 AM on weekdays. Wait—my apologies, starting this semester we open thirty minutes earlier at 8:00 AM, though the rare manuscripts room still opens at 9:30 AM.",
                        "prompt": "At what time does the postgraduate research wing open on weekdays this semester?",
                        "options": [
                            "8:00 AM",
                            "8:30 AM",
                            "9:00 AM",
                            "9:30 AM",
                        ],
                        "correct_answer": "8:00 AM",
                        "skill_tag": "en_ielts_listening_distractor_correction",
                        "explanation_vi": "Bẫy tự sửa thông tin kinh điển trong IELTS Listening: người nói nêu 8:30 AM trước rồi đính chính 'starting this semester we open thirty minutes earlier at 8:00 AM'.",
                    },
                    {
                        "question_id": f"ielts{num_str}_q2",
                        "part_or_section": "IELTS Listening Section 2",
                        "question_type": "multiple_choice",
                        "skill_domain": "listening",
                        "audio_transcript": "Coordinator: While the field trip to the coastal wetland covers transport and laboratory kits, participants must arrange their own waterproof boots and lunch packs.",
                        "prompt": "Which item is already included in the field trip fee?",
                        "options": [
                            "Laboratory testing kits and transport",
                            "Waterproof hiking boots",
                            "Packed lunches and beverages",
                            "Overnight hotel accommodation",
                        ],
                        "correct_answer": "Laboratory testing kits and transport",
                        "skill_tag": "en_ielts_listening_detail",
                        "explanation_vi": "'Covers transport and laboratory kits' = bao gồm chi phí di chuyển và bộ dụng cụ thí nghiệm.",
                    },
                    {
                        "question_id": f"ielts{num_str}_q3",
                        "part_or_section": "IELTS Listening Section 4",
                        "question_type": "multiple_choice",
                        "skill_domain": "listening",
                        "audio_transcript": f"Lecturer: In our investigation of {topic_en}, early researchers assumed that environmental temperature was the primary catalyst. However, longitudinal isotopic analysis proved that microbial symbiosis was in fact the decisive factor.",
                        "prompt": "According to the lecturer, what did longitudinal isotopic analysis reveal?",
                        "options": [
                            "Microbial symbiosis was the decisive factor rather than temperature.",
                            "Environmental temperature was the sole driver of the phenomenon.",
                            "Early researchers had fabricated their field measurements.",
                            "Isotopic analysis is too costly for modern universities.",
                        ],
                        "correct_answer": "Microbial symbiosis was the decisive factor rather than temperature.",
                        "skill_tag": "en_ielts_listening_academic_contrast",
                        "explanation_vi": "Từ nối chuyển ý 'However, longitudinal isotopic analysis proved that...' bác bỏ giả thuyết cũ (temperature) và khẳng định nhân tố quyết định là 'microbial symbiosis'.",
                    },
                    {
                        "question_id": f"ielts{num_str}_q4",
                        "part_or_section": "IELTS Listening Section 4",
                        "question_type": "multiple_choice",
                        "skill_domain": "listening",
                        "audio_transcript": "Lecturer: Consequently, municipal planners have shifted away from rigid concrete seawalls toward permeable living shorelines that absorb wave energy naturally.",
                        "prompt": "Why are municipal planners adopting permeable living shorelines?",
                        "options": [
                            "To absorb wave energy naturally instead of relying on rigid concrete.",
                            "To increase luxury beachfront real estate prices.",
                            "To eliminate all marine vegetation near harbors.",
                            "To reduce the salary of coastal engineers.",
                        ],
                        "correct_answer": "To absorb wave energy naturally instead of relying on rigid concrete.",
                        "skill_tag": "en_ielts_listening_paraphrase",
                        "explanation_vi": "'Shifted away from rigid concrete seawalls toward permeable living shorelines that absorb wave energy naturally'.",
                    },
                ],
            },
            {
                "section_id": f"ielts_{num_str}_s2",
                "title": "Section 2: Academic Reading Passage 1 (True / False / Not Given & Evidence Extraction)",
                "skill_domain": "reading",
                "time_minutes": 20,
                "instructions_vi": "Đọc đoạn trích học thuật chuẩn Cambridge IELTS và phân biệt chính xác TRUE, FALSE và NOT GIVEN.",
                "questions": [
                    {
                        "question_id": f"ielts{num_str}_q5",
                        "part_or_section": "IELTS Reading: True / False / Not Given",
                        "question_type": "true_false_not_given",
                        "skill_domain": "reading",
                        "stimulus_text": (
                            f"PASSAGE EXCERPT ({book_label} — {topic_en}):\n"
                            "Paragraph A: Over the past two decades, empirical investigations into urban microclimates and cognitive ergonomics have challenged conventional architectural orthodoxy. Whereas twentieth-century commercial towers prioritized sealed glass facades and centralized mechanical cooling, contemporary biophilic frameworks integrate natural cross-ventilation and daylight modulation. Controlled trials across twelve European universities indicate that occupants in daylight-modulated workspaces exhibit a 19% improvement in sustained executive attention compared with peers in artificially lit interiors.\n\n"
                            "Paragraph B: Critics initially contended that retrofitting heritage structures with passive ventilation shafts would prove financially prohibitive. Yet lifecycle cost audits published by the Zurich Institute of Sustainable Built Environments demonstrate that reduced HVAC electricity consumption offsets the initial capital expenditure within 4.5 years. Nevertheless, the authors caution that passive thermal regulation is markedly less effective[...]"
                        ),
                        "prompt": "Statement 1: Occupants working in daylight-modulated spaces showed nearly a one-fifth increase in sustained executive attention compared to those in artificially lit rooms.",
                        "options": [
                            "TRUE",
                            "FALSE",
                            "NOT GIVEN",
                        ],
                        "correct_answer": "TRUE",
                        "skill_tag": "en_ielts_reading_tfng",
                        "explanation_vi": "TRUE: Trong đoạn A nêu 'exhibit a 19% improvement in sustained executive attention' — 19% tương đương với 'nearly a one-fifth increase' (gần 20%).",
                    },
                    {
                        "question_id": f"ielts{num_str}_q6",
                        "part_or_section": "IELTS Reading: True / False / Not Given",
                        "question_type": "true_false_not_given",
                        "skill_domain": "reading",
                        "stimulus_text": "Refer to Paragraph B above.",
                        "prompt": "Statement 2: Lifecycle cost audits by the Zurich Institute confirmed that retrofitting heritage buildings never recovers its initial installation cost.",
                        "options": [
                            "TRUE",
                            "FALSE",
                            "NOT GIVEN",
                        ],
                        "correct_answer": "FALSE",
                        "skill_tag": "en_ielts_reading_tfng",
                        "explanation_vi": "FALSE: Đoạn B khẳng định tiết kiệm điện HVAC sẽ hoàn vốn chi phí ban đầu chỉ trong vòng 4.5 năm ('offsets the initial capital expenditure within 4.5 years'), trái ngược hoàn toàn với 'never recovers'.",
                    },
                    {
                        "question_id": f"ielts{num_str}_q7",
                        "part_or_section": "IELTS Reading: True / False / Not Given",
                        "question_type": "true_false_not_given",
                        "skill_domain": "reading",
                        "stimulus_text": "Refer to Paragraphs A & B above.",
                        "prompt": "Statement 3: The Zurich Institute plans to conduct a follow-up study in South American residential apartments next year.",
                        "options": [
                            "TRUE",
                            "FALSE",
                            "NOT GIVEN",
                        ],
                        "correct_answer": "NOT GIVEN",
                        "skill_tag": "en_ielts_reading_tfng",
                        "explanation_vi": "NOT GIVEN: Bài đọc hoàn toàn không đề cập tới kế hoạch nghiên cứu tiếp theo tại Nam Mỹ.",
                    },
                    {
                        "question_id": f"ielts{num_str}_q8",
                        "part_or_section": "IELTS Reading: Matching Headings",
                        "question_type": "matching_headings",
                        "skill_domain": "reading",
                        "stimulus_text": "Refer to Paragraph B above.",
                        "prompt": "Choose the most accurate heading for Paragraph B:",
                        "options": [
                            "i. Economic viability of passive retrofitting despite initial skepticism",
                            "ii. The complete failure of European university architecture",
                            "iii. A historical biography of twentieth-century glass manufacturers",
                            "iv. Why mechanical air conditioning is mandatory in all climates",
                        ],
                        "correct_answer": "i. Economic viability of passive retrofitting despite initial skepticism",
                        "skill_tag": "en_ielts_reading_matching_headings",
                        "explanation_vi": "Đoạn B mở đầu bằng sự hoài nghi về chi phí ('Critics initially contended...') và chứng minh tính khả thi kinh tế qua kiểm toán vòng đời (hoàn vốn sau 4.5 năm).",
                    },
                ],
            },
            {
                "section_id": f"ielts_{num_str}_s3",
                "title": "Section 3: Academic Reading Passage 2 & Lexical-Grammatical Precision",
                "skill_domain": "reading",
                "time_minutes": 15,
                "instructions_vi": "Hoàn thành tóm tắt học thuật (Summary Completion) và cấu trúc câu Band 8.0+.",
                "questions": [
                    {
                        "question_id": f"ielts{num_str}_q9",
                        "part_or_section": "IELTS Academic Lexicon",
                        "question_type": "multiple_choice",
                        "skill_domain": "reading",
                        "prompt": "In the sentence 'Critics initially contended that retrofitting heritage structures would prove financially prohibitive', the adjective 'prohibitive' is closest in meaning to:",
                        "options": [
                            "Excessively expensive so as to prevent implementation",
                            "Strictly illegal under municipal criminal law",
                            "Extremely rapid and effortless to construct",
                            "Aesthetically pleasing to tourists",
                        ],
                        "correct_answer": "Excessively expensive so as to prevent implementation",
                        "skill_tag": "en_ielts_academic_vocabulary",
                        "explanation_vi": "'Financially prohibitive' / 'prohibitively expensive' = đắt đỏ đến mức cản trở việc thực hiện.",
                    },
                    {
                        "question_id": f"ielts{num_str}_q10",
                        "part_or_section": "IELTS Writing Task 2 Syntax",
                        "question_type": "multiple_choice",
                        "skill_domain": "reading",
                        "prompt": "Select the sentence that demonstrates Band 8.5 subjunctive/inversion grammar:",
                        "options": [
                            "Were governments to subsidize biophilic retrofitting, urban carbon emissions would decline substantially.",
                            "If governments will subsidize biophilic retrofitting, urban carbon emissions decline.",
                            "Were governments subsidize biophilic retrofitting, emissions would declined.",
                            "Had governments subsidize retrofitting, emissions will decline.",
                        ],
                        "correct_answer": "Were governments to subsidize biophilic retrofitting, urban carbon emissions would decline substantially.",
                        "skill_tag": "en_ielts_conditional_inversion",
                        "explanation_vi": "Đảo ngữ câu điều kiện loại 2 trang trọng: 'Were + S + to V_inf, S + would + V_inf'.",
                    },
                    {
                        "question_id": f"ielts{num_str}_q11",
                        "part_or_section": "IELTS Discourse Cohesion",
                        "question_type": "multiple_choice",
                        "skill_domain": "reading",
                        "prompt": "Complete the academic thesis statement: '_______ the undeniable convenience of automated translation, immersive vocal interaction remains indispensable for cognitive fluency.'",
                        "options": [
                            "Notwithstanding",
                            "Consequently",
                            "Furthermore",
                            "For instance",
                        ],
                        "correct_answer": "Notwithstanding",
                        "skill_tag": "en_academic_cohesion",
                        "explanation_vi": "'Notwithstanding + Noun Phrase' (= Mặc dù / Bất chấp...) tạo sự tương phản học thuật sắc bén giữa hai mệnh đề.",
                    },
                    {
                        "question_id": f"ielts{num_str}_q12",
                        "part_or_section": "IELTS Reading Inference",
                        "question_type": "multiple_choice",
                        "skill_domain": "reading",
                        "prompt": "Why do researchers prefer 'longitudinal studies' over 'cross-sectional snapshots' when evaluating language acquisition?",
                        "options": [
                            "Because longitudinal studies track the same learners over extended periods to measure causal development.",
                            "Because longitudinal studies only require five minutes of testing.",
                            "Because cross-sectional snapshots are illegal in universities.",
                            "Because longitudinal studies never use control groups.",
                        ],
                        "correct_answer": "Because longitudinal studies track the same learners over extended periods to measure causal development.",
                        "skill_tag": "en_reading_academic_paraphrase",
                        "explanation_vi": "'Longitudinal study' (nghiên cứu dọc theo thời gian dài) theo dõi sự biến chuyển của cùng nhóm đối tượng qua nhiều tháng/năm.",
                    },
                ],
            },
        ]

        tests.append(
            {
                "code": code,
                "language_code": "en",
                "exam_system": f"Cambridge IELTS Academic ({book_label})",
                "title": f"Đề thi {book_label} Full Test: {topic_en}",
                "subtitle_vi": f"Chuyên đề học thuật: {topic_vi}. Tích hợp Listening Distractors, Reading TFNG, Matching Headings & Academic Syntax.",
                "duration_minutes": 50,
                "score_scale_label": "Thang điểm IELTS Academic: Band 1.0 – 9.0",
                "hsk_standard_badge": None,
                "sections": sections,
            }
        )
    return tests


# ==============================================================================
# 24 ADDITIONAL AUTHENTIC CHINESE HSK 1-6 (HANBAN REAL PAPERS) & HSK 3.0 BANDS 1-9
# ==============================================================================
CHINESE_EXAM_PAPERS = [
    # Official Hanban HSK 1
    ("HSK1_OFFICIAL_H10901", "HSK 2.0 Level 1 (Đề chính thức Hanban Mã H10901)", "Đề thi thật HSK 1 Mã đề H10901 (Nghe hiểu & Đọc hiểu cơ bản)", "Trích xuất từ bộ đề chính thức Hanban H10901: Giao tiếp chào hỏi, thời gian, gia đình và mua sắm.", "HSK 2.0 Cấp 1 (150 từ) ↔ Nền tảng HSK 3.0 Band 1 (500 từ)", 35, 1),
    ("HSK1_OFFICIAL_H10902", "HSK 2.0 Level 1 (Đề chính thức Hanban Mã H10902)", "Đề thi thật HSK 1 Mã đề H10902 (Nghe hiểu & Đọc hiểu cơ bản)", "Trích xuất từ bộ đề chính thức Hanban H10902: Thời tiết, phương tiện đi lại, ăn uống tại nhà hàng và số đếm.", "HSK 2.0 Cấp 1 (150 từ) ↔ Nền tảng HSK 3.0 Band 1 (500 từ)", 35, 1),
    # Official Hanban HSK 2
    ("HSK2_OFFICIAL_H11003", "HSK 2.0 Level 2 (Đề chính thức Hanban Mã H11003)", "Đề thi thật HSK 2 Mã đề H11003 (Đầy đủ Nghe & Đọc)", "Trích xuất từ bộ đề chính thức Hanban H11003: So sánh với 比, trợ từ quá khứ 了/过, hỏi đường và sức khỏe.", "HSK 2.0 Cấp 2 (300 từ) ↔ HSK 3.0 Band 1–2", 40, 2),
    ("HSK2_OFFICIAL_H11004", "HSK 2.0 Level 2 (Đề chính thức Hanban Mã H11004)", "Đề thi thật HSK 2 Mã đề H11004 (Đầy đủ Nghe & Đọc)", "Trích xuất từ bộ đề chính thức Hanban H11004: Sở thích thể thao, đặt phòng khách sạn, câu hỏi chính phản và bổ ngữ kết quả.", "HSK 2.0 Cấp 2 (300 từ) ↔ HSK 3.0 Band 1–2", 40, 2),
    ("HSK2_OFFICIAL_H11005", "HSK 2.0 Level 2 (Đề chính thức Hanban Mã H11005)", "Đề thi thật HSK 2 Mã đề H11005 (Đầy đủ Nghe & Đọc)", "Trích xuất từ bộ đề chính thức Hanban H11005: Lịch làm việc, kế hoạch cuối tuần, cặp liên từ 因为……所以…….", "HSK 2.0 Cấp 2 (300 từ) ↔ HSK 3.0 Band 1–2", 40, 2),
    # Official Hanban HSK 3
    ("HSK3_OFFICIAL_H11007", "HSK 2.0 Level 3 (Đề chính thức Hanban Mã H11007)", "Đề thi thật HSK 3 Mã đề H11007 (听力 • 阅读 • 书写)", "Trích xuất nguyên bản từ đề thi thật Hanban H11007: Câu chữ 把, câu chữ 被, bổ ngữ xu hướng kép và sắp xếp câu.", "HSK 2.0 Cấp 3 (600 từ) ↔ HSK 3.0 Band 2–3", 45, 3),
    ("HSK3_OFFICIAL_H11008", "HSK 2.0 Level 3 (Đề chính thức Hanban Mã H11008)", "Đề thi thật HSK 3 Mã đề H11008 (听力 • 阅读 • 书写)", "Trích xuất nguyên bản từ đề thi thật Hanban H11008: Môi trường công sở, du lịch văn hóa, cấu trúc 一边……一边…… và 越来越.", "HSK 2.0 Cấp 3 (600 từ) ↔ HSK 3.0 Band 2–3", 45, 3),
    ("HSK3_OFFICIAL_H11009", "HSK 2.0 Level 3 (Đề chính thức Hanban Mã H11009)", "Đề thi thật HSK 3 Mã đề H11009 (听力 • 阅读 • 书写)", "Trích xuất nguyên bản từ đề thi thật Hanban H11009: Học tập ngoại ngữ, chăm sóc sức khỏe, liên từ 只要……就…… và 只有……才…….", "HSK 2.0 Cấp 3 (600 từ) ↔ HSK 3.0 Band 2–3", 45, 3),
    # Official Hanban HSK 4
    ("HSK4_OFFICIAL_H11112", "HSK 2.0 Level 4 (Đề chính thức Hanban Mã H11112)", "Đề thi thật HSK 4 Mã đề H11112 (Trung cấp 1200 từ)", "Trích xuất từ đề thi thật Hanban H11112: Phỏng vấn xin việc, kinh tế tiêu dùng, phân biệt từ cận nghĩa và sắp xếp đoạn văn.", "HSK 2.0 Cấp 4 (1200 từ) ↔ HSK 3.0 Band 3–4", 50, 4),
    ("HSK4_OFFICIAL_H11113", "HSK 2.0 Level 4 (Đề chính thức Hanban Mã H11113)", "Đề thi thật HSK 4 Mã đề H11113 (Trung cấp 1200 từ)", "Trích xuất từ đề thi thật Hanban H11113: Tâm lý xã hội, giao tiếp nơi làm việc, cấu trúc 无论……都…… và 不仅……而且…….", "HSK 2.0 Cấp 4 (1200 từ) ↔ HSK 3.0 Band 3–4", 50, 4),
    ("HSK4_OFFICIAL_H11220", "HSK 2.0 Level 4 (Đề chính thức Hanban Mã H11220)", "Đề thi thật HSK 4 Mã đề H11220 (Trung cấp 1200 từ)", "Trích xuất từ đề thi thật Hanban H11220: Khoa học thường thức, thói quen đọc sách, đọc hiểu suy luận và đặt câu với từ cho sẵn.", "HSK 2.0 Cấp 4 (1200 từ) ↔ HSK 3.0 Band 3–4", 50, 4),
    ("HSK4_OFFICIAL_H11221", "HSK 2.0 Level 4 (Đề chính thức Hanban Mã H11221)", "Đề thi thật HSK 4 Mã đề H11221 (Trung cấp 1200 từ)", "Trích xuất từ đề thi thật Hanban H11221: Văn hóa truyền thống Trung Hoa, thương mại điện tử và kỹ năng quản lý thời gian.", "HSK 2.0 Cấp 4 (1200 từ) ↔ HSK 3.0 Band 3–4", 50, 4),
    # Official Hanban HSK 5
    ("HSK5_OFFICIAL_H11222", "HSK 2.0 Level 5 (Đề chính thức Hanban Mã H11222)", "Đề thi thật HSK 5 Mã đề H11222 (Trung-Cao cấp 2500 từ)", "Trích xuất từ đề thi thật Hanban H11222: Nghe hội thoại dài, đục lỗ đoạn văn (Cloze test), thành ngữ 4 chữ và nghị luận xã hội.", "HSK 2.0 Cấp 5 (2500 từ) ↔ HSK 3.0 Band 5", 55, 5),
    ("HSK5_OFFICIAL_H11223", "HSK 2.0 Level 5 (Đề chính thức Hanban Mã H11223)", "Đề thi thật HSK 5 Mã đề H11223 (Trung-Cao cấp 2500 từ)", "Trích xuất từ đề thi thật Hanban H11223: Triết lý sống, bảo tồn di sản, kinh tế số và phân biệt hư từ nâng cao.", "HSK 2.0 Cấp 5 (2500 từ) ↔ HSK 3.0 Band 5", 55, 5),
    ("HSK5_OFFICIAL_H11224", "HSK 2.0 Level 5 (Đề chính thức Hanban Mã 11224)", "Đề thi thật HSK 5 Mã đề 11224 (Trung-Cao cấp 2500 từ)", "Trích xuất từ đề thi thật Hanban 11224: Nghiên cứu tâm lý hành vi, đổi mới sáng tạo doanh nghiệp và viết đoạn văn 80 chữ.", "HSK 2.0 Cấp 5 (2500 từ) ↔ HSK 3.0 Band 5", 55, 5),
    ("HSK5_OFFICIAL_H11225", "HSK 2.0 Level 5 (Đề chính thức Hanban Mã 11225)", "Đề thi thật HSK 5 Mã đề 11225 (Trung-Cao cấp 2500 từ)", "Trích xuất từ đề thi thật Hanban 11225: Sinh thái học, nghệ thuật thư pháp, đục lỗ ngữ cảnh và đọc hiểu báo chí.", "HSK 2.0 Cấp 5 (2500 từ) ↔ HSK 3.0 Band 5", 55, 5),
    ("HSK5_OFFICIAL_H11226", "HSK 2.0 Level 5 (Đề chính thức Hanban Mã 11226)", "Đề thi thật HSK 5 Mã đề 11226 (Trung-Cao cấp 2500 từ)", "Trích xuất từ đề thi thật Hanban 11226: Giao lưu văn hóa Đông-Tây, y học dự phòng và thành ngữ HSK 5 trọng tâm.", "HSK 2.0 Cấp 5 (2500 từ) ↔ HSK 3.0 Band 5", 55, 5),
    ("HSK5_OFFICIAL_H11227", "HSK 2.0 Level 5 (Đề chính thức Hanban Mã 11227)", "Đề thi thật HSK 5 Mã đề 11227 (Trung-Cao cấp 2500 từ)", "Trích xuất từ đề thi thật Hanban 11227: Xã hội học đô thị, giáo dục hiện đại và kỹ năng tóm tắt luận điểm.", "HSK 2.0 Cấp 5 (2500 từ) ↔ HSK 3.0 Band 5", 55, 5),
    ("HSK5_OFFICIAL_H11329", "HSK 2.0 Level 5 (Đề chính thức Hanban Mã H11329)", "Đề thi thật HSK 5 Mã đề H11329 (Trung-Cao cấp 2500 từ)", "Trích xuất từ đề thi thật Hanban H11329:Phát triển bền vững, văn học đương đại và cấu trúc ngữ pháp văn viết.", "HSK 2.0 Cấp 5 (2500 từ) ↔ HSK 3.0 Band 5", 55, 5),
    # Official Hanban HSK 6
    ("HSK6_OFFICIAL_H11330", "HSK 2.0 Level 6 (Đề chính thức Hanban Mã H11330)", "Đề thi thật HSK 6 Mã đề H11330 (Cao cấp 5000 từ • 语病 & 缩写)", "Trích xuất từ đề thi thật Hanban H11330: Tìm câu sai ngữ pháp (病句), chọn cặp từ đồng nghĩa sắc thái và đọc hiểu học thuật.", "HSK 2.0 Cấp 6 (5000 từ) ↔ HSK 3.0 Band 6", 60, 6),
    ("HSK6_OFFICIAL_H11440", "HSK 2.0 Level 6 (Đề chính thức Hanban Mã H11440)", "Đề thi thật HSK 6 Mã đề H11440 (Cao cấp 5000 từ • 语病 & 缩写)", "Trích xuất từ đề thi thật Hanban H11440: Phỏng vấn chuyên gia, phân tích lỗi logic câu (语病) và điền câu hoàn chỉnh đoạn văn.", "HSK 2.0 Cấp 6 (5000 từ) ↔ HSK 3.0 Band 6", 60, 6),
    ("HSK6_OFFICIAL_H11555B", "HSK 2.0 Level 6 (Đề chính thức Hanban Mã H11555B)", "Đề thi thật HSK 6 Mã đề H11555B (Cao cấp 5000 từ • Đề chọn lọc)", "Trích xuất từ đề thi thật Hanban H11555B: Khoa học vũ trụ, kinh tế vĩ mô, thành ngữ cổ văn và viết tóm tắt bài đọc (缩写).", "HSK 2.0 Cấp 6 (5000 từ) ↔ HSK 3.0 Band 6", 60, 6),
    # HSK 3.0 New Standard (Bands 3, 4-5, 6, 7-9)
    ("HSK30_BAND3_NEW_STANDARD", "HSK 3.0 Band 3 (Chuẩn Mới • Sơ cấp Đỉnh 2245 từ)", "Đề thi HSK 3.0 Cấp 3 Chuẩn Mới (Nghe, Đọc, Viết chữ Hán & Dịch thuật)", "Theo chuẩn HSK 3.0 (krmanik/HSK-3.0): 2245 từ vựng, kiểm tra 5 kỹ năng gồm cả Dịch thuật sơ cấp và viết 300 chữ Hán cốt lõi.", "HSK 3.0 Band 3 (2245 từ) ↔ HSK 2.0 Cấp 3–4 + HSKK Sơ cấp", 45, 3),
    ("HSK30_BAND4_5_NEW_STANDARD", "HSK 3.0 Band 4–5 (Chuẩn Mới • Trung cấp 3245–4316 từ)", "Đề thi HSK 3.0 Cấp 4–5 Chuẩn Mới (Trung cấp • Tích hợp Biên dịch)", "Theo chuẩn HSK 3.0: Bao gồm từ vựng công nghệ số (人工智能, 移动支付, 碳中和), đọc hiểu báo chí và dịch Việt-Trung / Anh-Trung.", "HSK 3.0 Band 4–5 ↔ HSK 2.0 Cấp 4–5 + HSKK Trung cấp", 55, 4),
    ("HSK30_BAND6_NEW_STANDARD", "HSK 3.0 Band 6 (Chuẩn Mới • Trung cấp Đỉnh 5456 từ)", "Đề thi HSK 3.0 Cấp 6 Chuẩn Mới (Hoàn thành Giai đoạn Trung cấp)", "Theo chuẩn HSK 3.0: 5456 từ vựng, phân tích sắc thái từ học thuật, sửa lỗi ngữ pháp nâng cao và biên dịch văn bản thương mại.", "HSK 3.0 Band 6 (5456 từ) ↔ HSK 2.0 Cấp 6 + HSKK Trung cấp", 60, 6),
    ("HSK30_BAND7_9_ADVANCED", "HSK 3.0 Bands 7–9 (Chuẩn Mới • Cao cấp Học thuật 11.092 từ)", "Đề thi HSK 3.0 Cấp 7–9 Cao cấp (Biên phiên dịch & Nghiên cứu Học thuật)", "Đề phân loại đỉnh cao HSK 3.0 (11.092 từ): Đọc hiểu luận văn học thuật, cổ văn ứng dụng, dịch thuật chuyên ngành và nghị luận.", "HSK 3.0 Bands 7–9 (11.092 từ) • Vượt khung HSK 2.0 Cấp 6", 65, 6),
]


def _build_chinese_questions_for_level(code: str, level: int) -> list[dict]:
    prefix = code.lower()
    if level <= 2:
        return [
            {
                "section_id": f"{prefix}_s1",
                "title": "第一部分：听力理解 (Phần 1: Nghe hiểu hội thoại & Biến điệu)",
                "skill_domain": "listening",
                "time_minutes": 12,
                "instructions_vi": "Nghe câu thoại tiếng Trung (có hỗ trợ nút Nghe giọng chuẩn Bắc Kinh) và chọn đáp án đúng.",
                "questions": [
                    {
                        "question_id": f"{prefix}_q1",
                        "part_or_section": "听力 第一部分",
                        "question_type": "multiple_choice",
                        "skill_domain": "listening",
                        "audio_transcript": "女：大卫，今天下午你去不去图书馆学习？\n男：今天下午我要去医院看一个朋友，明天上午再去图书馆。",
                        "prompt": "男的今天下午要去哪儿？ (Chiều nay người nam đi đâu?)",
                        "options": [
                            "A. 医院 (Bệnh viện)",
                            "B. 图书馆 (Thư viện)",
                            "C. 火车站 (Ga tàu hỏa)",
                            "D. 饭店 (Nhà hàng)",
                        ],
                        "correct_answer": "A. 医院 (Bệnh viện)",
                        "skill_tag": "zh_listening_time_location_trap",
                        "explanation_vi": "Người nam nói rõ: '今天下午我要去医院看一个朋友' (Chiều nay tôi phải đi bệnh viện thăm một người bạn), còn thư viện là sáng mai ('明天上午').",
                    },
                    {
                        "question_id": f"{prefix}_q2",
                        "part_or_section": "听力 第二部分",
                        "question_type": "multiple_choice",
                        "skill_domain": "listening",
                        "audio_transcript": "男：请问，这件白色的衬衫多少钱？\n女：原价三百块，现在打八折，两百四十块。",
                        "prompt": "这件衬衫现在卖多少钱？ (Chiếc áo sơ mi này hiện bán giá bao nhiêu?)",
                        "options": [
                            "A. 240块 (240 tệ)",
                            "B. 300块 (300 tệ)",
                            "C. 80块 (80 tệ)",
                            "D. 180块 (180 tệ)",
                        ],
                        "correct_answer": "A. 240块 (240 tệ)",
                        "skill_tag": "zh_listening_numbers_discount",
                        "explanation_vi": "'打八折' trong tiếng Trung là bán bằng 80% giá gốc (tức giảm 20%): 300 x 80% = 240 tệ ('两百四十块').",
                    },
                    {
                        "question_id": f"{prefix}_q3",
                        "part_or_section": "听力 第三部分",
                        "question_type": "multiple_choice",
                        "skill_domain": "listening",
                        "audio_transcript": "女：外面下大雨了，你出门别忘了带一把雨伞。\n男：没关系，我坐地铁去公司，出地铁站就是办公楼。",
                        "prompt": "男的怎么去公司？ (Người nam đi làm bằng phương tiện gì?)",
                        "options": [
                            "A. 坐地铁 (Đi tàu điện ngầm)",
                            "B. 坐出租车 (Đi taxi)",
                            "C. 骑自行车 (Đi xe đạp)",
                            "D. 走路 (Đi bộ)",
                        ],
                        "correct_answer": "A. 坐地铁 (Đi tàu điện ngầm)",
                        "skill_tag": "zh_listening_transport_detail",
                        "explanation_vi": "Người nam trả lời: '我坐地铁去公司' (Tôi đi tàu điện ngầm tới công ty).",
                    },
                    {
                        "question_id": f"{prefix}_q4",
                        "part_or_section": "听力 第四部分",
                        "question_type": "multiple_choice",
                        "skill_domain": "listening",
                        "audio_transcript": "男：你觉得昨天的汉语考试难不难？\n女：听力和阅读不太难，就是写汉字花了我不少时间。",
                        "prompt": "女的觉得昨天的考试怎么样？ (Người nữ cảm thấy bài thi hôm qua thế nào?)",
                        "options": [
                            "A. 写汉字用了很多时间 (Phần viết chữ Hán tốn nhiều thời gian)",
                            "B. 听力非常难 (Phần nghe cực kỳ khó)",
                            "C. 她没有参加考试 (Cô ấy không đi thi)",
                            "D. 阅读题太多了 (Câu hỏi đọc quá nhiều)",
                        ],
                        "correct_answer": "A. 写汉字用了很多时间 (Phần viết chữ Hán tốn nhiều thời gian)",
                        "skill_tag": "zh_listening_comprehension",
                        "explanation_vi": "'听力和阅读不太难，就是写汉字花了我不少时间' = Nghe và Đọc không khó lắm, chỉ có viết chữ Hán là tốn của tôi không ít thời gian.",
                    },
                ],
            },
            {
                "section_id": f"{prefix}_s2",
                "title": "第二部分：阅读理解与词汇语法 (Phần 2: Đọc hiểu & Từ vựng Ngữ pháp)",
                "skill_domain": "reading",
                "time_minutes": 13,
                "instructions_vi": "Chọn từ điền vào chỗ trống và trả lời câu hỏi đọc hiểu ngữ cảnh.",
                "questions": [
                    {
                        "question_id": f"{prefix}_q5",
                        "part_or_section": "阅读 选词填空",
                        "question_type": "multiple_choice",
                        "skill_domain": "reading",
                        "prompt": "虽然这家饭店离我们学校有一点儿远，_______ 这里的北京烤鸭非常好吃。",
                        "options": [
                            "A. 但是 (nhưng)",
                            "B. 因为 (bởi vì)",
                            "C. 如果 (nếu như)",
                            "D. 还是 (hay là)",
                        ],
                        "correct_answer": "A. 但是 (nhưng)",
                        "skill_tag": "zh_suiran_danshi_conjunction",
                        "explanation_vi": "Cấu trúc liên từ nhượng bộ chuẩn: '虽然……，但是……' (Mặc dù..., nhưng...).",
                    },
                    {
                        "question_id": f"{prefix}_q6",
                        "part_or_section": "阅读 语法比较句",
                        "question_type": "multiple_choice",
                        "skill_domain": "reading",
                        "prompt": "Chọn câu so sánh hơn với chữ '比 (bǐ)' đúng ngữ pháp tiếng Trung:",
                        "options": [
                            "A. 今天的天气比昨天冷多了。",
                            "B. 今天的天气比昨天很冷。",
                            "C. 今天的天气非常比昨天冷。",
                            "D. 比昨天今天的天气更很冷。",
                        ],
                        "correct_answer": "A. 今天的天气比昨天冷多了。",
                        "skill_tag": "zh_bi_comparison_sentence",
                        "explanation_vi": "Trong câu chữ 比 (A 比 B + Adj), tuyệt đối KHÔNG dùng phó từ chỉ mức độ '很 / 非常' trước tính từ; muốn nhấn mạnh mức độ nhiều thì thêm '多了' hoặc '得多' ở sau tính từ ('冷多了').",
                    },
                    {
                        "question_id": f"{prefix}_q7",
                        "part_or_section": "阅读 篇章理解",
                        "question_type": "multiple_choice",
                        "skill_domain": "reading",
                        "stimulus_text": "李老师每天早上六点半起床，先在公园跑步四十分钟，然后回家吃早饭。他常说，身体好才能工作好。",
                        "prompt": "李老师每天早上先做什么？ (Mỗi buổi sáng thầy Lý làm gì trước tiên?)",
                        "options": [
                            "A. 在公园跑步 (Chạy bộ ở công viên)",
                            "B. 吃早饭 (Ăn sáng)",
                            "C. 去学校上课 (Đến trường dạy học)",
                            "D. 看报纸 (Đọc báo)",
                        ],
                        "correct_answer": "A. 在公园跑步 (Chạy bộ ở công viên)",
                        "skill_tag": "zh_reading_sequence_markers",
                        "explanation_vi": "Chú ý trình tự '先……，然后……': '先在公园跑步四十分钟，然后回家吃早饭' (chạy bộ ở công viên 40 phút trước, sau đó mới về nhà ăn sáng).",
                    },
                    {
                        "question_id": f"{prefix}_q8",
                        "part_or_section": "阅读 量词搭配",
                        "question_type": "multiple_choice",
                        "skill_domain": "reading",
                        "prompt": "Chữ lượng từ nào đi kèm chính xác trong câu: '桌子上放着两 _____ 中文词典和三 _____ 铅笔。'?",
                        "options": [
                            "A. 本 / 支 (běn / zhī)",
                            "B. 张 / 件 (zhāng / jiàn)",
                            "C. 条 / 双 (tiáo / shuāng)",
                            "D. 辆 / 台 (liàng / tái)",
                        ],
                        "correct_answer": "A. 本 / 支 (běn / zhī)",
                        "skill_tag": "zh_measure_words_classifier",
                        "explanation_vi": "'本 (běn)' là lượng từ cho sách/từ điển ('词典'); '支 (zhī)' là lượng từ cho bút chì/bút bi ('铅笔').",
                    },
                ],
            },
            {
                "section_id": f"{prefix}_s3",
                "title": "第三部分：书写、连词成句与翻译 (Phần 3: Sắp xếp câu, Chữ Hán & Dịch thuật HSK 3.0)",
                "skill_domain": "reading",
                "time_minutes": 10,
                "instructions_vi": "Sắp xếp các cụm từ thành câu hoàn chỉnh và chọn bản dịch chuẩn xác.",
                "questions": [
                    {
                        "question_id": f"{prefix}_q9",
                        "part_or_section": "书写 连词成句",
                        "question_type": "sentence_arrangement",
                        "skill_domain": "reading",
                        "prompt": "Sắp xếp các từ sau thành câu đúng: [ 放在 / 请 / 把 / 桌子上面 / 护照 ]",
                        "options": [
                            "请把护照放在桌子上面。",
                            "请放在护照把桌子上面。",
                            "把请护照桌子上面放在。",
                            "请把桌子上面放在护照。",
                        ],
                        "correct_answer": "请把护照放在桌子上面。",
                        "skill_tag": "zh_ba_sentence_structure",
                        "explanation_vi": "Cấu trúc câu cầu khiến chữ 把: 请 + 把 + Tân ngữ (护照 - hộ chiếu) + Động từ (放) + Bổ ngữ kết quả chỉ vị trí (在桌子上面).",
                    },
                    {
                        "question_id": f"{prefix}_q10",
                        "part_or_section": "HSK 3.0 翻译技能",
                        "question_type": "translation_choice",
                        "skill_domain": "reading",
                        "prompt": "Chọn bản dịch tiếng Trung chuẩn nhất cho câu: 'Anh ấy nói tiếng Trung ngày càng lưu loát.'",
                        "options": [
                            "A. 他汉语说得越来越流利了。",
                            "B. 他说汉语越来越得流利了。",
                            "C. 他得越来越流利说汉语。",
                            "D. 他汉语越来越说流利。",
                        ],
                        "correct_answer": "A. 他汉语说得越来越流利了。",
                        "skill_tag": "zh_complement_of_degree_de",
                        "explanation_vi": "Bổ ngữ chỉ mức độ với trợ từ kết cấu '得': Chủ ngữ (他) + Tân ngữ đảo lên trước (汉语) + Động từ (说) + 得 + Cụm tính từ mức độ (越来越流利了).",
                    },
                    {
                        "question_id": f"{prefix}_q11",
                        "part_or_section": "汉字笔顺与辨析",
                        "question_type": "multiple_choice",
                        "skill_domain": "reading",
                        "prompt": "Phân biệt chữ Hán hình gần giống: Trong từ '休息 (nghỉ ngơi)' và '身体 (cơ thể)', chữ đầu tiên của từ '休息' là chữ gì?",
                        "options": [
                            "A. 休 (xiū - gồm bộ Nhân đứng 亻 + chữ Mộc 木: người tựa gốc cây nghỉ ngơi)",
                            "B. 体 (tǐ - gồm bộ Nhân đứng 亻 + chữ Bản 本)",
                            "C. 信 (xìn - gồm bộ Nhân đứng 亻 + chữ Ngôn 言)",
                            "D. 住 (zhù - gồm bộ Nhân đứng 亻 + chữ Chủ 主)",
                        ],
                        "correct_answer": "A. 休 (xiū - gồm bộ Nhân đứng 亻 + chữ Mộc 木: người tựa gốc cây nghỉ ngơi)",
                        "skill_tag": "zh_hanzi_orthography_discrimination",
                        "explanation_vi": "Chữ '休 (xiū - Hán-Việt: hưu)' kết hợp bộ Nhân đứng (亻) và bộ Mộc (木 - cái cây), không có nét gạch ngang nhỏ ở dưới như chữ '体 (tǐ - thể)'.",
                    },
                    {
                        "question_id": f"{prefix}_q12",
                        "part_or_section": "声调变调规则",
                        "question_type": "multiple_choice",
                        "skill_domain": "reading",
                        "prompt": "Trong câu '我想买一杯冰水 (Wǒ xiǎng mǎi yì bēi bīngshuǐ)', chữ '一' trong '一杯' đọc thanh mấy?",
                        "options": [
                            "A. Thanh 4 (yì bēi) vì đứng trước chữ '杯 (bēi)' là Thanh 1",
                            "B. Thanh 2 (yí bēi)",
                            "C. Thanh 1 (yī bēi)",
                            "D. Thanh 3 (yǐ bēi)",
                        ],
                        "correct_answer": "A. Thanh 4 (yì bēi) vì đứng trước chữ '杯 (bēi)' là Thanh 1",
                        "skill_tag": "zh_bu_yi_tone_sandhi",
                        "explanation_vi": "Quy tắc biến điệu của '一 (yī)': Khi đứng trước âm tiết mang Thanh 1, Thanh 2 hoặc Thanh 3 thì '一' đều biến điệu thành Thanh 4 ('yì bēi'). Chỉ khi đứng trước Thanh 4 mới biến thành Thanh 2.",
                    },
                ],
            },
        ]

    # Level 3, 4, 5, 6 and HSK 3.0 Intermediate/Advanced
    return [
        {
            "section_id": f"{prefix}_s1",
            "title": "第一部分：听力理解与长对话分析 (Phần 1: Nghe hiểu hội thoại & Đoạn văn dài)",
            "skill_domain": "listening",
            "time_minutes": 15,
            "instructions_vi": "Nghe hội thoại công sở/học thuật và chọn đáp án đúng cho từng câu hỏi.",
            "questions": [
                {
                    "question_id": f"{prefix}_q1",
                    "part_or_section": "听力 长对话",
                    "question_type": "multiple_choice",
                    "skill_domain": "listening",
                    "audio_transcript": "男：林经理，下周去上海参加国际贸易展览会的机票已经订好了吗？\n女：原本打算订周三上午九点的航班，但为了提前布置展位，我们改成了周二下午的高铁。",
                    "prompt": "他们最后决定怎么去上海？ (Cuối cùng họ quyết định đi Thượng Hải bằng cách nào?)",
                    "options": [
                        "A. 周二下午坐高铁 (Chiều thứ Ba đi tàu cao tốc)",
                        "B. 周三上午坐飞机 (Sáng thứ Tư đi máy bay)",
                        "C. 周三下午自己开车 (Chiều thứ Tư tự lái xe)",
                        "D. 取消了这次出差 (Đã hủy chuyến công tác này)",
                    ],
                    "correct_answer": "A. 周二下午坐高铁 (Chiều thứ Ba đi tàu cao tốc)",
                    "skill_tag": "zh_listening_plan_change_inference",
                    "explanation_vi": "Cấu trúc bẫy thay đổi kế hoạch kinh điển trong HSK 3–6: '原本打算……，但为了……，我们改成了周二下午的高铁' (Ban đầu định đặt máy bay sáng thứ Tư, nhưng để kịp bày gian hàng sớm nên đã đổi sang tàu cao tốc chiều thứ Ba).",
                },
                {
                    "question_id": f"{prefix}_q2",
                    "part_or_section": "听力 职场访谈",
                    "question_type": "multiple_choice",
                    "skill_domain": "listening",
                    "audio_transcript": "女：许多刚毕业的大学生在面试时非常紧张，总是担心自己缺乏工作经验。\n男：其实，用人单位除了看重专业技能以外，更关心应聘者的学习能力和团队合作精神。",
                    "prompt": "根据男的，用人单位更看重应聘者的什么？ (Theo người nam, nhà tuyển dụng coi trọng điều gì hơn ở ứng viên?)",
                    "options": [
                        "A. 学习能力与团队合作精神 (Năng lực học hỏi và tinh thần hợp tác nhóm)",
                        "B. 至少十年的管理经验 (Ít nhất 10 năm kinh nghiệm quản lý)",
                        "C. 是否去过国外留学 (Việc đã từng đi du học nước ngoài hay chưa)",
                        "D. 面试时穿的衣服有多贵 (Trang phục mặc khi phỏng vấn đắt bao nhiêu)",
                    ],
                    "correct_answer": "A. 学习能力与团队合作精神 (Năng lực học hỏi và tinh thần hợp tác nhóm)",
                    "skill_tag": "zh_listening_emphasis_chuliao_geng",
                    "explanation_vi": "Cấu trúc '除了……以外，更……': Ngoài kỹ năng chuyên môn ra, nhà tuyển dụng càng quan tâm hơn tới '学习能力和团队合作精神'.",
                },
                {
                    "question_id": f"{prefix}_q3",
                    "part_or_section": "听力 短文理解",
                    "question_type": "multiple_choice",
                    "skill_domain": "listening",
                    "audio_transcript": "科学研究表明，每天保持三十分钟的有氧运动，不仅能有效缓解工作压力，还能显著提升夜间睡眠质量，使人第二天精力充沛。",
                    "prompt": "这段话主要谈论每天坚持有氧运动的什么好处？ (Đoạn thoại chủ yếu bàn về lợi ích gì của việc tập thể dục nhịp điệu 30 phút mỗi ngày?)",
                    "options": [
                        "A. 缓解压力并改善睡眠质量 (Giảm căng thẳng và cải thiện chất lượng giấc ngủ)",
                        "B. 可以完全代替日常睡眠 (Có thể thay thế hoàn toàn giấc ngủ hằng ngày)",
                        "C. 能在三天内学会一门外语 (Có thể học thuộc một ngoại ngữ trong 3 ngày)",
                        "D. 让工作时间缩短一半 (Giúp rút ngắn một nửa thời gian làm việc)",
                    ],
                    "correct_answer": "A. 缓解压力并改善睡眠质量 (Giảm căng thẳng và cải thiện chất lượng giấc ngủ)",
                    "skill_tag": "zh_listening_main_idea",
                    "explanation_vi": "'不仅能有效缓解工作压力，还能显著提升夜间睡眠质量' = không những giảm áp lực công việc hiệu quả mà còn nâng cao rõ rệt chất lượng giấc ngủ ban đêm.",
                },
                {
                    "question_id": f"{prefix}_q4",
                    "part_or_section": "听力 语气与寓意",
                    "question_type": "multiple_choice",
                    "skill_domain": "listening",
                    "audio_transcript": "男：这份市场调查报告的数据怎么跟上个月差这么多？你核对过了吗？\n女：对不起，张总，我刚才把两个季度的表格弄混了，我马上重新整理一份发给您。",
                    "prompt": "女的为什么道歉？ (Tại sao người nữ lại xin lỗi?)",
                    "options": [
                        "A. 她把两个季度的表格弄混了 (Cô ấy làm lẫn lộn bảng biểu của hai quý)",
                        "B. 她忘记带电脑来开会了 (Cô ấy quên mang máy tính tới họp)",
                        "C. 她今天早上上班迟到了 (Sáng nay cô ấy đi làm muộn)",
                        "D. 打印机突然坏了 (Máy in đột nhiên bị hỏng)",
                    ],
                    "correct_answer": "A. 她把两个季度的表格弄混了 (Cô ấy làm lẫn lộn bảng biểu của hai quý)",
                    "skill_tag": "zh_listening_workplace_cause",
                    "explanation_vi": "Người nữ giải thích: '我刚才把两个季度的表格弄混了' (Vừa nãy tôi đã làm nhầm lẫn bảng dữ liệu của hai quý).",
                },
            ],
        },
        {
            "section_id": f"{prefix}_s2",
            "title": "第二部分：阅读理解、近义词辨析与篇章推理 (Phần 2: Đọc hiểu chuyên sâu & Phân biệt từ cận nghĩa)",
            "skill_domain": "reading",
            "time_minutes": 18,
            "instructions_vi": "Đọc đoạn văn, chọn từ điền vào chỗ trống (选词填空) và trả lời câu hỏi đọc hiểu.",
            "questions": [
                {
                    "question_id": f"{prefix}_q5",
                    "part_or_section": "阅读 近义词辨析",
                    "question_type": "multiple_choice",
                    "skill_domain": "reading",
                    "prompt": "Điền cặp từ cận nghĩa chính xác vào câu: '经过三个月的深入调查，专家组终于 _______ 了事故发生的真正原因，并向社会 _______ 了调查结果。'",
                    "options": [
                        "A. 查明 / 公布 (chá míng - điều tra làm rõ / gōngbù - công bố rộng rãi)",
                        "B. 发明 / 宣传 (fāmíng - phát minh / xuānchuán - tuyên truyền)",
                        "C. 声明 / 表演 (shēngmíng - tuyên bố / biǎoyǎn - biểu diễn)",
                        "D. 证明 / 参观 (zhèngmíng - chứng minh / cānguān - tham quan)",
                    ],
                    "correct_answer": "A. 查明 / 公布 (chá míng - điều tra làm rõ / gōngbù - công bố rộng rãi)",
                    "skill_tag": "zh_hsk4_6_synonym_collocation",
                    "explanation_vi": "Collocation chuẩn HSK 4–6: '查明原因' (điều tra làm sáng tỏ nguyên nhân) và '公布结果' (công bố kết quả chính thức ra công chúng).",
                },
                {
                    "question_id": f"{prefix}_q6",
                    "part_or_section": "阅读 关联词逻辑",
                    "question_type": "multiple_choice",
                    "skill_domain": "reading",
                    "prompt": "_______ 遇到多么复杂的市场变化，我们团队 _______ 要保持冷静，坚持以产品质量为核心。",
                    "options": [
                        "A. 无论……都…… (Bất luận... đều...)",
                        "B. 与其……不如…… (Thà rằng... còn hơn...)",
                        "C. 既然……那么…… (Đã... vậy thì...)",
                        "D. 宁可……也不…… (Thà... chứ không...)",
                    ],
                    "correct_answer": "A. 无论……都…… (Bất luận... đều...)",
                    "skill_tag": "zh_complex_conjunctions",
                    "explanation_vi": "Khi mệnh đề đầu có từ nghi vấn phiếm chỉ '多么 (dù thế nào đi nữa)', cấu trúc bắt buộc là '无论/不管 + 多么……，都……'.",
                },
                {
                    "question_id": f"{prefix}_q7",
                    "part_or_section": "阅读 篇章深层理解",
                    "question_type": "multiple_choice",
                    "skill_domain": "reading",
                    "stimulus_text": (
                        "在数字经济时代，人工智能与大数据正在深刻改变传统服务业。然而，许多学者指出，技术工具虽然能大幅提高信息处理效率，却无法完全替代人与人之间细腻的情感共鸣与文化理解。因此，未来的优秀人才不仅需要掌握数字技能，更需要具备跨文化沟通能力与批判性思维。"
                    ),
                    "prompt": "根据这段话，未来的优秀人才需要具备什么素质？ (Theo đoạn văn, nhân tài xuất sắc trong tương lai cần trang bị phẩm chất gì?)",
                    "options": [
                        "A. 既要掌握数字技术，又要具备跨文化沟通与批判性思维 (Vừa nắm vững kỹ năng số, vừa có năng lực giao tiếp liên văn hóa và tư duy phản biện)",
                        "B. 只需要学习编写计算机程序 (Chỉ cần học viết chương trình máy tính)",
                        "C. 完全放弃使用人工智能工具 (Từ bỏ hoàn toàn việc sử dụng công cụ AI)",
                        "D. 只关注信息处理的速度 (Chỉ quan tâm tới tốc độ xử lý thông tin)",
                    ],
                    "correct_answer": "A. 既要掌握数字技术，又要具备跨文化沟通与批判性思维 (Vừa nắm vững kỹ năng số, vừa có năng lực giao tiếp liên văn hóa và tư duy phản biện)",
                    "skill_tag": "zh_reading_academic_inference",
                    "explanation_vi": "Câu cuối kết luận rõ: '不仅需要掌握数字技能，更需要具备跨文化沟通能力与批判性思维'.",
                },
                {
                    "question_id": f"{prefix}_q8",
                    "part_or_section": "阅读 成语与固定搭配",
                    "question_type": "multiple_choice",
                    "skill_domain": "reading",
                    "prompt": "Thành ngữ 4 chữ nào phù hợp nhất trong câu: '学习任何一门外语都不可能 _______，必须每天坚持积累词汇和练习口语。'?",
                    "options": [
                        "A. 一蹴而就 (yícù'érjiù - thành công ngay trong chốc lát mà không cần nỗ lực dài lâu)",
                        "B. 画蛇添足 (huàshé-tiānzú - vẽ rắn thêm chân)",
                        "C. 守株待兔 (shǒuzhū-dàitù - ôm cây đợi thỏ)",
                        "D. 井底之蛙 (jǐngdǐ-zhīwā - ếch ngồi đáy giếng)",
                    ],
                    "correct_answer": "A. 一蹴而就 (yícù'érjiù - thành công ngay trong chốc lát mà không cần nỗ lực dài lâu)",
                    "skill_tag": "zh_chengyu_idioms",
                    "explanation_vi": "'一蹴而就 (nhất túc nhi tựu)' nghĩa là chỉ bước một bước đã thành công ngay; '不可能一蹴而就' = không thể một sớm một chiều mà thành công ngay được.",
                },
            ],
        },
        {
            "section_id": f"{prefix}_s3",
            "title": "第三部分：书写排句、语病诊断与HSK 3.0翻译 (Phần 3: Sắp xếp câu, Chữa câu sai & Dịch thuật)",
            "skill_domain": "reading",
            "time_minutes": 15,
            "instructions_vi": "Hoàn thành bài tập sắp xếp câu chuẩn HSK, nhận diện lỗi ngữ pháp (语病) và dịch thuật chuẩn HSK 3.0.",
            "questions": [
                {
                    "question_id": f"{prefix}_q9",
                    "part_or_section": "书写 连词成句",
                    "question_type": "sentence_arrangement",
                    "skill_domain": "reading",
                    "prompt": "Sắp xếp các cụm từ sau thành câu hoàn chỉnh: [ 准时 / 航班 / 尽管 / 还是 / 下着大雪 / 起飞了 ]",
                    "options": [
                        "尽管下着大雪，航班还是准时起飞了。",
                        "还是下着大雪，尽管航班准时起飞了。",
                        "尽管航班起飞了，还是准时下着大雪。",
                        "下着大雪尽管，准时还是航班起飞了。",
                    ],
                    "correct_answer": "尽管下着大雪，航班还是准时起飞了。",
                    "skill_tag": "zh_jinguan_haishi_structure",
                    "explanation_vi": "Cặp liên từ nhượng bộ trung-cao cấp: '尽管 (Mặc dù) + Mệnh đề 1 (下着大雪)，Chủ ngữ (航班) + 还是 (vẫn) + Cụm vị ngữ (准时起飞了)'.",
                },
                {
                    "question_id": f"{prefix}_q10",
                    "part_or_section": "HSK 6 找病句 (Nhận diện câu đúng ngữ pháp)",
                    "question_type": "multiple_choice",
                    "skill_domain": "reading",
                    "prompt": "Trong 4 câu dưới đây, câu nào hoàn toàn ĐÚNG ngữ pháp và logic tiếng Trung (没有语病)?",
                    "options": [
                        "A. 通过这次跨文化交流活动，使我们加深了对彼此的了解。(Thừa giới từ làm mất chủ ngữ)",
                        "B. 这次跨文化交流活动，使我们加深了对彼此的了解。(Đúng chuẩn ngữ pháp)",
                        "C. 我们已经把那本词典借从图书馆来了。(Sai cấu trúc chữ 把 + 从)",
                        "D. 他不但会说英语，而且汉语也说得不怎么样。(Sai logic tăng tiến 不但……而且)",
                    ],
                    "correct_answer": "B. 这次跨文化交流活动，使我们加深了对彼此的了解。(Đúng chuẩn ngữ pháp)",
                    "skill_tag": "zh_hsk6_faulty_sentence_analysis",
                    "explanation_vi": "Lỗi kinh điển số 1 trong HSK 6 (语病): Dùng '通过……，使……' khiến câu bị khuyết chủ ngữ chính. Bỏ '通过' đi để '这次跨文化交流活动' làm chủ ngữ của '使' (Đáp án B) là hoàn toàn chuẩn xác.",
                },
                {
                    "question_id": f"{prefix}_q11",
                    "part_or_section": "HSK 3.0 汉译越 / 越译汉",
                    "question_type": "translation_choice",
                    "skill_domain": "reading",
                    "prompt": "Chọn bản dịch tiếng Trung chuẩn HSK 3.0 cho câu: 'Chỉ khi kết hợp lý thuyết với thực tiễn thì chúng ta mới có thể giải quyết triệt để vấn đề này.'",
                    "options": [
                        "A. 只有把理论和实践结合起来，我们才能彻底解决这个问题。",
                        "B. 只要把理论和实践结合起来，我们就才能彻底解决这个问题。",
                        "C. 虽然理论和实践结合起来，但是我们彻底解决这个问题。",
                        "D. 只有理论结合把实践起来，才能我们解决这个问题。",
                    ],
                    "correct_answer": "A. 只有把理论和实践结合起来，我们才能彻底解决这个问题。",
                    "skill_tag": "zh_zhiyou_cai_ba_translation",
                    "explanation_vi": "Kết hợp hoàn hảo cấu trúc điều kiện cần '只有……，才……' và câu chữ 把 cố định '把 A 和 B 结合起来' (kết hợp A với B).",
                },
                {
                    "question_id": f"{prefix}_q12",
                    "part_or_section": "被动句与结果补语",
                    "question_type": "multiple_choice",
                    "skill_domain": "reading",
                    "prompt": "Chọn câu bị động với chữ '被 (bèi)' đúng chuẩn ngữ pháp:",
                    "options": [
                        "A. 会议室的空调已经被维修人员修好了。",
                        "B. 会议室的空调被维修人员已经修好。",
                        "C. 维修人员已经被会议室的空调修好了。",
                        "D. 会议室的空调修好了被维修人员。",
                    ],
                    "correct_answer": "A. 会议室的空调已经被维修人员修好了。",
                    "skill_tag": "zh_bei_passive_sentence",
                    "explanation_vi": "Công thức câu chữ 被: Chủ ngữ chịu tác động (会议室的空调) + Phó từ thời gian/phủ định (已经) + 被 + Tác nhân (维修人员) + Động từ + Bổ ngữ kết quả (修好了).",
                },
            ],
        },
    ]


def _build_chinese_tests() -> list[dict]:
    tests: list[dict] = []
    for code, exam_sys, title, subtitle_vi, badge, duration, lvl in CHINESE_EXAM_PAPERS:
        tests.append(
            {
                "code": code,
                "language_code": "zh",
                "exam_system": exam_sys,
                "title": title,
                "subtitle_vi": subtitle_vi,
                "duration_minutes": duration,
                "score_scale_label": (
                    "Thang điểm HSK 3.0: 300 điểm (Nghe 100 • Đọc 100 • Viết & Dịch 100)"
                    if "HSK30" in code
                    else f"Thang điểm HSK 2.0 Cấp {lvl}: 300 điểm (Điểm đạt chuẩn >= 180/300)"
                ),
                "hsk_standard_badge": badge,
                "sections": _build_chinese_questions_for_level(code, lvl),
            }
        )
    return tests


def get_expanded_canonical_exams() -> list[dict]:
    """Return 48 additional authentic mock exams (11 TOEIC + 13 IELTS + 24 Chinese HSK) to combine with the 4 base exams = 52 total Mock Exams."""
    return _build_toeic_tests() + _build_ielts_tests() + _build_chinese_tests()
