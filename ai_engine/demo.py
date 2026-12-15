"""DEMO MODE engine.

Used when no GEMINI_API_KEY is configured. It is deliberately transparent:
* topic classification = keyword scoring (English + Urdu)
* guidance = fixed, hand-written general information per topic (no section numbers)
* references = only knowledge-base passages returned by lexical retrieval
* extraction = regex-based (document_processor.entities)

Every response produced here is labelled mode="demo" by the engine so the UI
can show a "Demo mode – not live AI" badge.
"""
from __future__ import annotations

import re

from document_processor.entities import (
    find_amounts,
    find_clauses,
    find_dates,
    find_names,
    guess_document_type,
    split_sentences,
)

from .schemas import (
    CasePreparation,
    Clause,
    ComplaintAnalysis,
    DatedItem,
    DocumentAnalysis,
    LegalAnswer,
    Party,
    Reference,
    TimelineExtraction,
    TimelineItem,
)

KEYWORDS: dict[str, list[str]] = {
    "family": ["marriage", "married", "divorce", "talaq", "khula", "custody", "maintenance", "nikah", "dowry", "dower", "haq mehr", "mehr", "wife", "husband", "guardian", "child support",
               "نکاح", "طلاق", "خلع", "شادی", "حضانت", "نان نفقہ", "جہیز", "حق مہر", "شوہر", "بیوی"],
    "property": ["property", "land", "plot", "inheritance", "inherit", "mutation", "registry", "possession", "qabza", "sale deed", "fard", "ownership", "encroach",
                 "جائیداد", "زمین", "پلاٹ", "قبضہ", "وراثت", "انتقال", "رجسٹری"],
    "employment": ["salary", "wage", "employer", "employee", "job", "terminated", "termination", "fired", "dismissal", "dismissed", "overtime", "gratuity", "appointment letter", "resign", "factory",
                   "تنخواہ", "ملازمت", "نوکری", "برطرف", "اجرت"],
    "consumer": ["product", "defective", "refund", "shop", "warranty", "purchased", "bought", "receipt", "seller", "faulty", "service provider", "online order", "delivery",
                 "خراب", "واپسی", "دکاندار", "وارنٹی", "خریدا"],
    "cybercrime": ["hacked", "hack", "blackmail", "fake account", "fake profile", "online fraud", "scam", "otp", "social media", "facebook", "whatsapp", "instagram", "tiktok", "pictures leaked", "cyber", "phishing",
                   "ہیک", "بلیک میل", "آن لائن", "فراڈ", "جعلی اکاؤنٹ", "سائبر"],
    "tenancy": ["rent", "tenant", "landlord", "eviction", "evict", "lease", "security deposit", "rented", "tenancy",
                "کرایہ", "کرایہ دار", "مالک مکان", "بے دخل"],
    "harassment": ["harass", "harassment", "discrimination", "inappropriate", "stalking", "abuse at work", "threat", "intimidat",
                   "ہراساں", "ہراسانی", "امتیاز", "دھمکی"],
    "financial": ["loan", "cheque", "check bounced", "debt", "owe", "payment", "agreement", "breach", "money", "bank", "investment", "installment", "contract",
                  "قرض", "چیک", "ادائیگی", "معاہدہ", "رقم"],
    "civil": ["dispute", "neighbour", "neighbor", "nuisance", "court", "case", "notice", "مقدمہ", "تنازع"],
}

TOPIC_LABEL = {
    "en": {"family": "Family & marriage", "property": "Property dispute", "employment": "Employment & workplace", "consumer": "Consumer rights",
           "cybercrime": "Cybercrime", "tenancy": "Tenant & landlord", "harassment": "Harassment & discrimination", "financial": "Financial & contractual", "civil": "General civil matter"},
    "ur": {"family": "خاندانی و ازدواجی معاملات", "property": "جائیداد کا تنازع", "employment": "ملازمت و کام کی جگہ", "consumer": "صارف کے حقوق",
           "cybercrime": "سائبر جرائم", "tenancy": "کرایہ دار و مالک مکان", "harassment": "ہراسانی و امتیازی سلوک", "financial": "مالی و معاہداتی تنازعات", "civil": "عمومی دیوانی معاملہ"},
}

# Hand-written general information. Deliberately contains no section numbers.
GUIDE: dict[str, dict[str, dict[str, list[str]]]] = {
    "family": {
        "en": {
            "rights": ["Depending on the facts, a spouse may have rights relating to maintenance, dower (haq mehr) and the return of dowry articles.",
                       "Decisions on child custody and guardianship are generally made with the welfare of the child as the main consideration."],
            "procedures": ["Family disputes in Pakistan are generally heard by Family Courts.",
                           "Marriage and divorce matters often involve registration and notice requirements with the local Union Council or Arbitration Council.",
                           "Mediation or reconciliation may be attempted before or during proceedings."],
            "questions": ["Is the nikah registered and do you have a copy of the nikah nama?", "Are children involved, and what are their ages?", "Which city/district do you live in?"],
        },
        "ur": {
            "rights": ["حالات کے مطابق شریکِ حیات کو نان نفقہ، حق مہر اور جہیز کے سامان کی واپسی سے متعلق حقوق حاصل ہو سکتے ہیں۔",
                       "بچوں کی حضانت اور سرپرستی کے فیصلوں میں عموماً بچے کی بہبود کو بنیادی اہمیت دی جاتی ہے۔"],
            "procedures": ["پاکستان میں خاندانی تنازعات عموماً فیملی کورٹس میں سنے جاتے ہیں۔",
                           "نکاح اور طلاق کے معاملات میں اکثر مقامی یونین کونسل/ثالثی کونسل میں اندراج یا نوٹس کی ضرورت ہوتی ہے۔",
                           "کارروائی سے پہلے یا دوران مصالحت کی کوشش کی جا سکتی ہے۔"],
            "questions": ["کیا نکاح رجسٹرڈ ہے اور کیا آپ کے پاس نکاح نامے کی نقل ہے؟", "کیا بچے شامل ہیں اور ان کی عمریں کیا ہیں؟", "آپ کس شہر/ضلع میں رہتے ہیں؟"],
        },
    },
    "property": {
        "en": {
            "rights": ["A lawful owner or legal heir may be able to seek recovery of possession, partition or correction of records, depending on the documents.",
                       "Legal heirs may have shares in a deceased person's estate determined by applicable personal law."],
            "procedures": ["Check the revenue record (fard / mutation) and registered deeds for the property.",
                           "Civil courts generally hear disputes over title, possession and declarations.",
                           "Complaints about illegal occupation may also be raised with local authorities; a lawyer can advise which forum fits."],
            "questions": ["What documents show ownership (registry, mutation, fard, allotment)?", "Who is currently in possession and since when?", "In which district is the property located?"],
        },
        "ur": {
            "rights": ["قانونی مالک یا وارث دستاویزات کی بنیاد پر قبضے کی واپسی، تقسیم یا ریکارڈ کی درستگی کا مطالبہ کر سکتا ہے۔",
                       "متوفی کی جائیداد میں ورثاء کے حصے متعلقہ شخصی قانون کے تحت طے ہوتے ہیں۔"],
            "procedures": ["جائیداد کا ریونیو ریکارڈ (فرد / انتقال) اور رجسٹرڈ دستاویزات چیک کریں۔",
                           "ملکیت، قبضہ اور استقرار کے تنازعات عموماً دیوانی عدالتیں سنتی ہیں۔",
                           "ناجائز قبضے کی شکایت مقامی حکام کو بھی کی جا سکتی ہے؛ مناسب فورم کے لیے وکیل سے مشورہ کریں۔"],
            "questions": ["ملکیت ثابت کرنے والی کون سی دستاویزات موجود ہیں؟", "اس وقت قبضہ کس کے پاس ہے اور کب سے؟", "جائیداد کس ضلع میں ہے؟"],
        },
    },
    "employment": {
        "en": {
            "rights": ["Workers generally have a right to receive agreed wages on time and to the terms in their appointment letter or contract.",
                       "Termination may need to follow the notice and procedure required by the applicable labour law and the employment contract."],
            "procedures": ["Raise the issue in writing with the employer or HR and keep a copy and proof of delivery.",
                           "Depending on the type of establishment and province, labour authorities or labour courts may have jurisdiction.",
                           "Workplace harassment complaints can be made to the organisation's inquiry committee or the relevant Ombudsperson."],
            "questions": ["Do you have an appointment letter, contract or salary slips?", "What reason, if any, was given for the action taken?", "Is the employer a government body or a private company, and in which province?"],
        },
        "ur": {
            "rights": ["ملازمین کو عموماً طے شدہ تنخواہ بروقت وصول کرنے اور تقرر نامے یا معاہدے کی شرائط کا حق حاصل ہوتا ہے۔",
                       "برطرفی کے لیے متعلقہ لیبر قانون اور معاہدے کے مطابق نوٹس اور طریقہ کار درکار ہو سکتا ہے۔"],
            "procedures": ["آجر یا ایچ آر کو تحریری طور پر مسئلہ بتائیں اور اس کی نقل و ترسیل کا ثبوت رکھیں۔",
                           "ادارے کی نوعیت اور صوبے کے لحاظ سے لیبر حکام یا لیبر عدالتوں کا دائرہ اختیار ہو سکتا ہے۔",
                           "کام کی جگہ پر ہراسانی کی شکایت ادارے کی انکوائری کمیٹی یا متعلقہ محتسب کو کی جا سکتی ہے۔"],
            "questions": ["کیا آپ کے پاس تقرر نامہ، معاہدہ یا تنخواہ کی پرچیاں ہیں؟", "کارروائی کی کیا وجہ بتائی گئی؟", "آجر سرکاری ادارہ ہے یا نجی کمپنی، اور کس صوبے میں؟"],
        },
    },
    "consumer": {
        "en": {
            "rights": ["Consumers may be entitled to repair, replacement, refund or compensation for defective products or deficient services, depending on provincial consumer law.",
                       "Sellers are generally expected to honour written warranties and representations about goods."],
            "procedures": ["Many provincial consumer laws expect a written notice to the seller/service provider before a claim is filed.",
                           "Claims are generally heard by District Consumer Courts; some provinces also run consumer protection councils and online portals.",
                           "Time limits can apply, so act promptly and keep receipts."],
            "questions": ["Do you have the receipt, invoice or warranty card?", "Have you notified the seller in writing, and when?", "In which province did the purchase take place?"],
        },
        "ur": {
            "rights": ["صوبائی صارف قانون کے تحت خراب اشیاء یا ناقص خدمات پر مرمت، تبدیلی، رقم کی واپسی یا ہرجانے کا حق ہو سکتا ہے۔",
                       "فروخت کنندگان سے عموماً تحریری وارنٹی اور دعووں کی پاسداری کی توقع کی جاتی ہے۔"],
            "procedures": ["کئی صوبائی قوانین دعویٰ دائر کرنے سے پہلے فروخت کنندہ کو تحریری نوٹس کی توقع رکھتے ہیں۔",
                           "دعوے عموماً ضلعی صارف عدالتوں میں سنے جاتے ہیں؛ کچھ صوبوں میں صارف تحفظ کونسلیں اور آن لائن پورٹل بھی ہیں۔",
                           "مدت کی حدود لاگو ہو سکتی ہیں، اس لیے جلد کارروائی کریں اور رسیدیں محفوظ رکھیں۔"],
            "questions": ["کیا آپ کے پاس رسید، انوائس یا وارنٹی کارڈ ہے؟", "کیا آپ نے فروخت کنندہ کو تحریری اطلاع دی؟ کب؟", "خریداری کس صوبے میں ہوئی؟"],
        },
    },
    "cybercrime": {
        "en": {
            "rights": ["Pakistan has specific legislation on electronic crimes covering matters such as unauthorised access, online harassment and misuse of personal images.",
                       "Victims can report cybercrime to the National Cyber Crime Investigation Agency (NCCIA), which replaced the FIA Cyber Crime Wing."],
            "procedures": ["Preserve evidence: screenshots with dates, profile links, phone numbers, transaction IDs. Do not delete chats.",
                           "Report the content/account to the platform; for unlawful online content PTA also runs a complaint system.",
                           "File a complaint with NCCIA through its official portal or helpline 1799."],
            "questions": ["Which platform or number was used?", "Has money been lost? Do you have transaction references?", "Are you being threatened right now?"],
        },
        "ur": {
            "rights": ["پاکستان میں الیکٹرانک جرائم سے متعلق مخصوص قانون موجود ہے جو غیر مجاز رسائی، آن لائن ہراسانی اور ذاتی تصاویر کے غلط استعمال جیسے معاملات کا احاطہ کرتا ہے۔",
                       "متاثرین سائبر جرائم کی شکایت نیشنل سائبر کرائم انویسٹی گیشن ایجنسی (NCCIA) کو کر سکتے ہیں جس نے ایف آئی اے سائبر کرائم ونگ کی جگہ لی ہے۔"],
            "procedures": ["ثبوت محفوظ کریں: تاریخ کے ساتھ اسکرین شاٹس، پروفائل لنکس، فون نمبرز، ٹرانزیکشن آئی ڈیز۔ چیٹس حذف نہ کریں۔",
                           "متعلقہ پلیٹ فارم پر مواد/اکاؤنٹ رپورٹ کریں؛ غیر قانونی آن لائن مواد کے لیے پی ٹی اے کا شکایتی نظام بھی موجود ہے۔",
                           "NCCIA کے سرکاری پورٹل یا ہیلپ لائن 1799 کے ذریعے شکایت درج کریں۔"],
            "questions": ["کون سا پلیٹ فارم یا نمبر استعمال ہوا؟", "کیا رقم کا نقصان ہوا ہے؟ ٹرانزیکشن حوالہ موجود ہے؟", "کیا اس وقت آپ کو دھمکیاں مل رہی ہیں؟"],
        },
    },
    "tenancy": {
        "en": {
            "rights": ["Tenants and landlords are generally bound by the written tenancy agreement and the applicable provincial rent law.",
                       "Eviction generally requires following the legal process rather than self-help such as cutting utilities or changing locks."],
            "procedures": ["Keep the tenancy agreement, rent receipts and any notices.",
                           "Rent disputes are often heard by a Rent Controller or the forum named in provincial rent law.",
                           "Some provinces require tenancy agreements to be registered or reported to police/local authorities."],
            "questions": ["Is there a written tenancy agreement, and is it registered?", "How is rent paid, and do you have receipts?", "In which city is the property?"],
        },
        "ur": {
            "rights": ["کرایہ دار اور مالک مکان عموماً تحریری کرایہ نامے اور متعلقہ صوبائی کرایہ قانون کے پابند ہوتے ہیں۔",
                       "بے دخلی کے لیے عموماً قانونی طریقہ کار اپنانا ضروری ہے، نہ کہ بجلی پانی بند کرنا یا تالے بدلنا۔"],
            "procedures": ["کرایہ نامہ، کرایہ کی رسیدیں اور نوٹسز محفوظ رکھیں۔",
                           "کرایہ کے تنازعات اکثر رینٹ کنٹرولر یا صوبائی قانون میں مذکور فورم میں سنے جاتے ہیں۔",
                           "کچھ صوبوں میں کرایہ نامے کا اندراج یا پولیس/مقامی حکام کو اطلاع ضروری ہے۔"],
            "questions": ["کیا تحریری کرایہ نامہ موجود ہے اور کیا وہ رجسٹرڈ ہے؟", "کرایہ کیسے ادا ہوتا ہے اور کیا رسیدیں ہیں؟", "جائیداد کس شہر میں ہے؟"],
        },
    },
    "harassment": {
        "en": {
            "rights": ["Pakistani law provides protection against harassment at the workplace, including complaint mechanisms within organisations and an Ombudsperson.",
                       "Online harassment may also fall under electronic crimes legislation."],
            "procedures": ["Write down each incident with date, time, place and witnesses.",
                           "Workplace harassment complaints can go to the organisation's inquiry committee or the Federal/Provincial Ombudsperson for protection against harassment.",
                           "If you are in immediate danger, call Police emergency 15."],
            "questions": ["Did the conduct happen at work, online, or elsewhere?", "Are there witnesses or written messages?", "Does your organisation have an inquiry committee?"],
        },
        "ur": {
            "rights": ["پاکستانی قانون کام کی جگہ پر ہراسانی سے تحفظ فراہم کرتا ہے، جس میں اداروں کے اندر شکایتی نظام اور محتسب شامل ہیں۔",
                       "آن لائن ہراسانی الیکٹرانک جرائم کے قانون کے تحت بھی آ سکتی ہے۔"],
            "procedures": ["ہر واقعہ تاریخ، وقت، جگہ اور گواہوں کے ساتھ لکھیں۔",
                           "کام کی جگہ پر ہراسانی کی شکایت ادارے کی انکوائری کمیٹی یا وفاقی/صوبائی محتسب برائے تحفظِ ہراسانی کو کی جا سکتی ہے۔",
                           "اگر آپ فوری خطرے میں ہیں تو پولیس ایمرجنسی 15 پر کال کریں۔"],
            "questions": ["یہ رویہ کام کی جگہ، آن لائن یا کہیں اور پیش آیا؟", "کیا گواہ یا تحریری پیغامات موجود ہیں؟", "کیا آپ کے ادارے میں انکوائری کمیٹی ہے؟"],
        },
    },
    "financial": {
        "en": {
            "rights": ["A party to a valid contract may be able to seek performance, refund or compensation if the other party breaches it.",
                       "A dishonoured cheque can have both civil and criminal consequences under Pakistani law; a lawyer can explain which applies."],
            "procedures": ["Collect the agreement, payment proofs, bank statements and messages showing the promise to pay.",
                           "A formal legal notice is often sent before filing a recovery suit.",
                           "Time limits (limitation periods) apply to recovery claims – check them early with a lawyer."],
            "questions": ["Is the agreement written or verbal?", "What amount is involved and how was it paid?", "When was payment due?"],
        },
        "ur": {
            "rights": ["درست معاہدے کا فریق دوسرے فریق کی خلاف ورزی پر عملدرآمد، رقم کی واپسی یا ہرجانے کا مطالبہ کر سکتا ہے۔",
                       "باؤنس شدہ چیک کے دیوانی اور فوجداری دونوں نتائج ہو سکتے ہیں؛ وکیل بتا سکتا ہے کہ کون سا لاگو ہوتا ہے۔"],
            "procedures": ["معاہدہ، ادائیگی کے ثبوت، بینک اسٹیٹمنٹس اور ادائیگی کے وعدے والے پیغامات جمع کریں۔",
                           "وصولی کا دعویٰ دائر کرنے سے پہلے عموماً قانونی نوٹس بھیجا جاتا ہے۔",
                           "وصولی کے دعووں پر مدت کی حدود لاگو ہوتی ہیں — وکیل سے جلد معلوم کریں۔"],
            "questions": ["معاہدہ تحریری ہے یا زبانی؟", "کتنی رقم شامل ہے اور کیسے ادا کی گئی؟", "ادائیگی کب واجب تھی؟"],
        },
    },
    "civil": {
        "en": {
            "rights": ["Civil courts in Pakistan hear a wide range of disputes between private parties, including declarations, injunctions and recovery."],
            "procedures": ["Write down what happened in date order and collect all documents.",
                           "Consider whether a written notice or negotiation could resolve the issue.",
                           "A lawyer can tell you which forum and time limits apply."],
            "questions": ["Who is the other party?", "What outcome are you hoping for?", "When did the problem start?"],
        },
        "ur": {
            "rights": ["پاکستان میں دیوانی عدالتیں نجی فریقین کے درمیان مختلف تنازعات سنتی ہیں، جیسے استقرار، حکم امتناعی اور وصولی۔"],
            "procedures": ["جو کچھ ہوا اسے تاریخ وار لکھیں اور تمام دستاویزات جمع کریں۔",
                           "غور کریں کہ آیا تحریری نوٹس یا بات چیت سے مسئلہ حل ہو سکتا ہے۔",
                           "وکیل بتا سکتا ہے کہ کون سا فورم اور مدت کی حد لاگو ہوتی ہے۔"],
            "questions": ["دوسرا فریق کون ہے؟", "آپ کیا نتیجہ چاہتے ہیں؟", "مسئلہ کب شروع ہوا؟"],
        },
    },
}

COMMON = {
    "en": {
        "next": ["Write a dated, factual account of what happened while it is fresh.", "Keep copies of all documents, receipts and messages in a safe place.",
                 "Consult a qualified lawyer before taking formal legal action."],
        "uncertain": ["This demo response uses fixed general guidance and keyword matching, not live AI analysis.",
                      "Applicable law can differ by province; the exact provisions must be confirmed by a lawyer."],
        "summary": "Your question appears to relate to {label}. Below is general information about how such matters are usually handled in Pakistan, followed by practical next steps.",
    },
    "ur": {
        "next": ["جو کچھ ہوا اسے تاریخ کے ساتھ حقائق پر مبنی تحریر میں لکھیں۔", "تمام دستاویزات، رسیدیں اور پیغامات محفوظ جگہ پر رکھیں۔",
                 "باقاعدہ قانونی کارروائی سے پہلے کسی مستند وکیل سے مشورہ کریں۔"],
        "uncertain": ["یہ ڈیمو جواب مقررہ عمومی رہنمائی اور کلیدی الفاظ پر مبنی ہے، لائیو اے آئی تجزیہ نہیں۔",
                      "قابلِ اطلاق قانون صوبے کے لحاظ سے مختلف ہو سکتا ہے؛ درست دفعات کی تصدیق وکیل سے کریں۔"],
        "summary": "آپ کا سوال بظاہر {label} سے متعلق ہے۔ ذیل میں پاکستان میں ایسے معاملات سے متعلق عمومی معلومات اور عملی اقدامات دیے گئے ہیں۔",
    },
}

DANGER = re.compile(r"\b(kill|threaten(?:ing|ed)? to|beat(?:ing)?|weapon|suicide|kidnap|danger)\b|جان سے مار|اغوا|خطرہ", re.I)

CATEGORY_FROM_TOPIC = {
    "family": "family", "property": "property", "employment": "workplace", "consumer": "consumer",
    "cybercrime": "cybercrime", "tenancy": "property", "harassment": "harassment", "financial": "financial", "civil": "other",
}


def classify(text: str) -> tuple[str, float]:
    low = (text or "").lower()
    scores = {t: sum(low.count(k) for k in kws) for t, kws in KEYWORDS.items()}
    best = max(scores, key=lambda k: scores[k])
    total = sum(scores.values())
    if scores[best] == 0:
        return "civil", 0.2
    return best, round(scores[best] / total, 2)


def _user_facts(text: str) -> list[str]:
    facts = [s for s in split_sentences(text) if not s.endswith("?")]
    return facts[:5]


class DemoEngine:
    model_name = "demo-heuristics-v1"

    def legal_answer(self, question: str, history: str, context: list[dict], language: str) -> LegalAnswer:
        lang = "ur" if language == "ur" else "en"
        topic, _ = classify(question + " " + history[-1500:])
        g = GUIDE[topic][lang]
        c = COMMON[lang]
        refs = [Reference(chunk_id=ch["chunk_id"], relevance=("Retrieved by keyword similarity from the knowledge base." if lang == "en" else "کلیدی الفاظ کی مماثلت سے حاصل کردہ حوالہ۔"))
                for ch in context if ch.get("category_match") or ch.get("score", 0) > 0.35][:3]
        urgent = bool(DANGER.search(question))
        nxt = list(c["next"])
        if urgent:
            nxt.insert(0, "If you are in immediate danger, call Police emergency 15 now." if lang == "en" else "اگر آپ فوری خطرے میں ہیں تو ابھی پولیس ایمرجنسی 15 پر کال کریں۔")
        return LegalAnswer(
            topic=topic,
            summary=c["summary"].format(label=TOPIC_LABEL[lang][topic]),
            user_stated_facts=_user_facts(question),
            general_information=g["procedures"][:1] + g["rights"][1:2],
            possible_rights=g["rights"],
            general_procedures=g["procedures"],
            references=refs,
            uncertainties=list(c["uncertain"]),
            follow_up_questions=g["questions"],
            next_steps=nxt,
            consult_professional=True,
            urgency="high" if urgent else "medium",
        )

    def complaint_analysis(self, *, title: str, description: str, category: str | None, portals: list[dict], **_) -> ComplaintAnalysis:
        topic, _ = classify(f"{title} {description}")
        suggested = category or CATEGORY_FROM_TOPIC[topic]
        sentences = split_sentences(description)
        summary = " ".join(sentences[:2])[:500] or title
        slugs = [p["slug"] for p in portals if suggested in p.get("categories", [])][:3]
        missing = []
        if not find_dates(description):
            missing.append("Exact dates of the key incidents")
        if not find_names(description):
            missing.append("Names of the people or organisations involved")
        if not find_amounts(description) and suggested in ("consumer", "financial", "workplace"):
            missing.append("Amounts of money involved, if any")
        missing.append("Copies of supporting documents or screenshots")
        return ComplaintAnalysis(
            suggested_category=suggested,
            summary=summary,
            key_facts=sentences[:4],
            missing_details=missing,
            next_steps=[
                "Your complaint is recorded in JUSTICE AI only; it has not been sent to any government office.",
                ("Review the official complaint channels suggested below and file directly on their portals if appropriate."
                 if slugs else
                 "Disputes with private parties are usually resolved through a written notice, negotiation or the competent court – consult a lawyer about the right forum."),
                "Upload supporting documents so a reviewer or lawyer can understand the complaint.",
                "Keep your JUSTICE AI reference number for your records.",
            ],
            suggested_portal_slugs=slugs,
        )

    def case_preparation(self, situation: str, documents: list[dict], language: str = "en") -> CasePreparation:
        topic, _ = classify(situation)
        g = GUIDE[topic]["en"]
        sents = split_sentences(situation)
        dates = []
        for d in find_dates(situation):
            ctx = next((s for s in sents if d["text"] in s), d["text"])
            dates.append(DatedItem(date=d["iso"] or d["text"], description=ctx[:240]))
        parties = [Party(name=n, role="Mentioned in your description – role to confirm") for n in find_names(situation)]
        docs = [d["name"] for d in documents]
        missing = ["Copies of any written agreement or contract", "Exact dates for each key event", "Names and contact details of witnesses"]
        if not docs:
            missing.insert(0, "No documents uploaded yet – add any papers, receipts or screenshots")
        return CasePreparation(
            overview=f"{TOPIC_LABEL['en'][topic]} matter. " + (" ".join(sents[:2])[:600] if sents else ""),
            main_issues=[s for s in sents if len(s) > 25][:4] or ["Describe the main problem in a few sentences"],
            important_dates=dates,
            parties=parties,
            available_documents=docs,
            missing_information=missing,
            lawyer_questions=[
                "Which court, authority or forum is appropriate for my situation?",
                "Are there any time limits I must meet?",
                "What are my realistic options, and the costs and risks of each?",
                *[q.replace("Do you have", "Should I obtain").replace("?", " before proceeding?") if q.startswith("Do you") else q for q in g["questions"][:1]],
                "Which of my documents are most important, and what else should I collect?",
            ],
            preparation_steps=[
                "Arrange all documents in date order and make copies.",
                "Prepare a one-page written summary of events to hand to the lawyer.",
                "List what outcome you want and any constraints (cost, time, relationships).",
                *g["procedures"][:1],
            ],
            unresolved_questions=[
                "This workspace was generated in demo mode using keyword and date extraction; please review every item.",
                "Which provincial law applies to your situation needs confirmation by a lawyer.",
            ],
        )

    def document_analysis(self, text: str, filename: str, language: str = "en") -> DocumentAnalysis:
        sents = split_sentences(text)
        dtype = guess_document_type(text, filename)
        clauses = [Clause(title=c["title"], text=c["text"], explanation=f"This passage appears to relate to {c['title'].lower()}. Check its exact wording with a lawyer.") for c in find_clauses(text)]
        dates = [DatedItem(date=d["iso"] or d["text"], description=next((s[:200] for s in sents if d["text"] in s), "")) for d in find_dates(text)[:15]]
        missing = []
        low = text.lower()
        if "sign" not in low and "دستخط" not in text:
            missing.append("No reference to signatures was detected")
        if not dates:
            missing.append("No dates were detected")
        if dtype.startswith(("Tenancy", "Agreement", "Employment")) and "witness" not in low:
            missing.append("No witnesses mentioned")
        amounts = find_amounts(text)
        summary = " ".join(sents[:3])[:600] if sents else "No readable text could be extracted from this file."
        return DocumentAnalysis(
            document_type=dtype,
            summary=summary,
            plain_language_explanation=(
                f"This looks like a {dtype.lower()}. It mentions {len(dates)} date(s), {len(find_names(text))} name(s)"
                + (f" and amounts such as {', '.join(amounts[:3])}" if amounts else "")
                + ". Demo mode highlights passages by keyword; it does not interpret their legal effect."
            ),
            key_dates=dates,
            names=find_names(text),
            important_clauses=clauses,
            missing_information=missing,
            cautions=["Extracted automatically – not verified evidence.", "OCR may misread handwriting or low-quality scans."],
        )

    def timeline(self, material: str, language: str = "en") -> TimelineExtraction:
        events = []
        for s in split_sentences(material):
            ds = find_dates(s)
            if not ds:
                continue
            d = ds[0]
            low = s.lower()
            cat = (
                "payment" if any(k in low for k in ("paid", "payment", "salary", "rent", "rs", "pkr")) else
                "communication" if any(k in low for k in ("email", "message", "called", "letter", "notice", "whatsapp")) else
                "legal" if any(k in low for k in ("court", "police", "fir", "complaint", "lawyer")) else
                "incident"
            )
            title = re.sub(re.escape(d["text"]), "", s).strip(" ,.-:;")
            title = re.sub(r"^(on|in|at|by|dated|since)\s+", "", title, flags=re.I)
            title = re.sub(r"\s+(on|in|at|by|dated|since|from)$", "", title, flags=re.I).strip(" ,.-:;")
            if len(title) > 80:
                title = title[:80].rsplit(" ", 1)[0] + "…"
            title = (title[:1].upper() + title[1:]) if title else "Event"
            events.append(TimelineItem(title=title, date=d["iso"], date_text=d["text"], description=s[:400], category=cat))
        return TimelineExtraction(events=events[:40])
