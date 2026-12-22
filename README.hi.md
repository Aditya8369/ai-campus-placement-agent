# AI Campus Placement Agent

> 🌐 **भाषा / Language:** [English](README.md) | **हिन्दी (Hindi)** &nbsp;|&nbsp; **योगदान मार्गदर्शिका (Contributing):** [English](CONTRIBUTING.md) | [हिन्दी](CONTRIBUTING.hi.md)

# यह प्रोजेक्ट Nexus Spring of Code (NSoC) 2026 - Winter Edition का हिस्सा है
>
[![CI](https://github.com/deepikagandla74/ai-campus-placement-agent/actions/workflows/ci.yml/badge.svg)](https://github.com/deepikagandla74/ai-campus-placement-agent/actions/workflows/ci.yml)
[![Coverage](https://img.shields.io/badge/coverage-60%25%2B%20enforced-brightgreen.svg)](#test-coverage--ci-threshold)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python 3.11 | 3.12](https://img.shields.io/badge/python-3.11%20%7C%203.12-blue.svg)](pyproject.toml)
[![CI Workflow](https://github.com/deepikagandla74/ai-campus-placement-agent/actions/workflows/ci.yml/badge.svg)](https://github.com/deepikagandla74/ai-campus-placement-agent/actions/workflows/ci.yml)
[![Open Source](https://img.shields.io/badge/Open%20Source-Yes-success.svg)](https://github.com/deepikagandla74/ai-campus-placement-agent)
[![Contributors](https://img.shields.io/badge/contributors-welcome-orange.svg)](CONTRIBUTING.hi.md)
[![Coverage Threshold](https://img.shields.io/badge/coverage-65%25%2B-brightgreen.svg)](docs/COVERAGE_GUIDE.md)

एक AI-संचालित मल्टी-एजेंट (multi-agent) सहायक जो छात्रों को रेज़्यूमे विश्लेषण (resume analysis), जॉब मैचिंग, व्यक्तिगत लर्निंग रोडमैप, स्किल गैप विश्लेषण और इंटरैक्टिव मॉक इंटरव्यू के माध्यम से कैंपस प्लेसमेंट की तैयारी करने में मदद करता है।

यह एक स्वतंत्र रूप से विकसित ओपन-सोर्स (open-source) एप्लिकेशन है।

> **अनुवाद को सिंक में रखने का नोट (Keeping Translations in Sync):** यदि आप अंग्रेजी [README.md](README.md) या [CONTRIBUTING.md](CONTRIBUTING.md) में कोई बदलाव करते हैं, तो कृपया उसी Pull Request में (या छोटे फ़ॉलो-अप `docs:` PR में) [README.hi.md](README.hi.md) और [CONTRIBUTING.hi.md](CONTRIBUTING.hi.md) को भी अपडेट करें। सभी CLI कमांड, कोड ब्लॉक, फ़ाइल पथ, एनवायरनमेंट वेरिएबल और URL अंग्रेजी में और अपरिवर्तित (unchanged) रखें, और मर्ज करने से पहले हिन्दी भाषी समीक्षक (Hindi speaker) से समीक्षा करवाएँ।

## त्वरित शुरुआत (Quick Start)

`Makefile` शॉर्टकट का उपयोग करें या सीधे कमांड चलाएँ:

```bash
make setup   # Prepare .venv, install pinned dependencies, and copy .env.example -> .env
make run     # Start local Flask app on http://127.0.0.1:5000
make test    # Run pytest test suite (matches CI)
make test-js # Run client-side JS unit tests with Vitest + jsdom (`npm test`)
make lint    # Run flake8 and black checks (matches CI)
make clean   # Remove caches, SQLite sidecars, and coverage artifacts
```

| Target | उद्देश्य | अंतर्निहित कमांड (Underlying Command) |
| :--- | :--- | :--- |
| `make setup` | नए क्लोन का सेटअप | `.venv` बनाता है, `requirements-lock.txt` (`--require-hashes`) और `requirements.txt` इंस्टॉल करता है, `.env` तैयार करता है |
| `make run` | लोकल सर्वर चलाना | `python app.py` |
| `make test` | टेस्ट चलाना (CI के समतुल्य) | `FLASK_SECRET_KEY=... RATE_LIMIT_ENABLED=false python -m pytest -v` |
| `make test-js` | JS टेस्ट चलाना (CI के समतुल्य) | `npm test` (`vitest run` + jsdom) |
| `make lint` | लिंटर चलाना (CI के समतुल्य) | `flake8 . ...` और `black --check .` |
| `make clean` | वर्कस्पेस आर्टिफैक्ट्स साफ करना | `python scripts/clean_local_artifacts.py --apply` + बिल्ड/कवरेज फ़ाइलें |

या मैन्युअल रूप से करें:
1. **निर्भरताएँ (Dependencies) इंस्टॉल करें:** `pip install -r requirements.txt`
2. **एनवायरनमेंट कॉन्फ़िगर करें:** `.env.example` को `.env` में कॉपी करें और `SECRET_KEY` (तथा वैकल्पिक `GEMINI_API_KEY`) सेट करें।
3. **लोकल चलाएँ:** `python app.py` (`http://127.0.0.1:5000` पर खुलता है)।
4. **टेस्ट चलाएँ:** `python -m pytest`

आर्किटेक्चर विवरण के लिए [docs/architecture.md](docs/architecture.md) देखें; योगदान नियमों के लिए [CONTRIBUTING.hi.md](CONTRIBUTING.hi.md) (या अंग्रेजी में [CONTRIBUTING.md](CONTRIBUTING.md)) पढ़ें।

---

## यह एक AI Agent System क्यों है (और केवल Chatbot नहीं)?

एक सामान्य चैटबॉट सिंगल-टर्न या मल्टी-टर्न संवादात्मक लूप के रूप में काम करता है, जहाँ एक ही लार्ज लैंग्वेज मॉडल (LLM) उपयोगकर्ता के प्रश्नों का सीधा उत्तर देता है।

इसके विपरीत, **AI Campus Placement Agent** एक **कोऑर्डिनेटेड मल्टी-एजेंट आर्किटेक्चर (Coordinated Multi-Agent Architecture)** लागू करता है:
1. **ऑर्केस्ट्रेटेड वर्कफ़्लो (Orchestrated Workflow)**: एक केंद्रीय `CoordinatorAgent` प्रारंभिक वर्कस्पेस संदर्भ (रेज़्यूमे, टारगेट जॉब विवरण, टारगेट कंपनी प्रोफ़ाइल) प्राप्त करता है।
2. **कार्य विभाजन (Task Delegation)**: कोऑर्डिनेटर टोकन लागत बचाने और रेट-लिमिटिंग रोकने के लिए एकल संरचित LLM कॉल निष्पादित करता है, और फिर परिणामी डेटा सबसेट्स को विशेषज्ञ सब-एजेंट्स को सौंपता है।
3. **समर्पित डोमेन जिम्मेदारियाँ (Dedicated Domain Responsibilities)**: प्रत्येक विशेषज्ञ एजेंट को एकल कार्य पर केंद्रित स्वतंत्र Python क्लास के रूप में बनाया गया है:
   * **ResumeAgent**: ATS फ़ॉर्मेटिंग, अनुभव, मज़बूत पहलुओं का मूल्यांकन करता है और व्याकरण सुधार सुझाता है।
   * **JobMatchAgent**: कीवर्ड एक्सट्रैक्शन करता है और टारगेट रोल के विरुद्ध मैच प्रतिशत की गणना करता है।
   * **SkillGapAgent**: लापता कौशलों (missing skills) को सीखने के समय, महत्व और प्राथमिकता वाली तालिका में व्यवस्थित करता है।
   * **RoadmapAgent**: गहराई से अध्ययन और अनुमानित अध्ययन घंटों के साथ कस्टम 6-सप्ताह का पाठ्यक्रम तैयार करता है।
   * **InterviewAgent**: अनुकूलित इंटरव्यू प्रश्न तैयार करता है और तकनीकी सटीकता व संवाद कौशल का रीयल-टाइम मूल्यांकन करता है।

---

## सिस्टम आर्किटेक्चर और वर्कफ़्लो (System Architecture & Workflow)

रेज़्यूमे विश्लेषण के सीक्वेंस डायग्राम, मल्टी-एजेंट निष्पादन पाइपलाइन, इंटरव्यू स्टेट मशीन और रिलेशनल डेटाबेस स्कीमा सहित विस्तृत आर्किटेक्चर के लिए [System Architecture Guide](docs/architecture.md) देखें। CI में सीक्रेट डिटेक्शन और स्टैटिक AST वल्नरेबिलिटी स्कैन के लिए [Static Security Analysis Guide](docs/STATIC_SECURITY_ANALYSIS.md), तथा रिवर्स-प्रॉक्सी और `Host` वैलिडेशन सेटिंग्स के लिए [Reverse Proxy & Host Security Guide](docs/REVERSE_PROXY_AND_HOST_SECURITY.md) देखें।

```mermaid
graph TD
    User([Student User]) -->|Uploads PDF Resume / Pastes Job Desc / Selects Company| FlaskApp[Flask Web Server]
    FlaskApp -->|Launches Analysis| Coord[CoordinatorAgent]
    Coord -->|Infects static profiles| StaticData[(data/companies.json)]
    Coord -->|Single Structured JSON Request| GeminiAPI[Gemini 3.5 / 2.5 API]
    GeminiAPI -->|Structured JSON Response| Coord

    %% Coordinator delegation
    Coord -->|Resume Block| ResumeAgent[ResumeAgent]
    Coord -->|Job Match Block| JobMatchAgent[JobMatchAgent]
    Coord -->|Skill Gap Block| SkillGapAgent[SkillGapAgent]
    Coord -->|Roadmap Block| RoadmapAgent[RoadmapAgent]
    Coord -->|Interview Questions Block| InterviewAgent[InterviewAgent]

    %% Outputs
    ResumeAgent -->|Validated ATS Feedback| CombinedResult[Coordinated Payloads]
    JobMatchAgent -->|Match Percentage & Top 5 Changes| CombinedResult
    SkillGapAgent -->|Structured Missing Skills Table| CombinedResult
    RoadmapAgent -->|6-Week Syllabus Accordion| CombinedResult
    InterviewAgent -->|15 Dynamic Practice Questions| CombinedResult

    CombinedResult -->|Store Results| Database[(SQLite DB)]
    Database -->|Render UI Views| DashUI[Dashboard View]

    %% Dynamic Interview Flow
    User -->|Submits Answer| LiveInterview[Live Interview Simulator]
    LiveInterview -->|Evaluates Answer & Next Q| InterviewAgent
    InterviewAgent -->|API Evaluation Call| GeminiAPI

    %% Report Download
    User -->|Request PDF Download| PDFReport[ReportLab PDF Compiler]
    PDFReport -->|Generates Report| User
```

### आर्किटेक्चर की मुख्य विशेषताएँ

यह सिस्टम दक्षता, विश्वसनीयता और गोपनीयता के लिए एक मॉड्यूलर, डिकपल्ड पाइपलाइन के रूप में डिज़ाइन किया गया है:

1. **कोऑर्डिनेटर मल्टी-एजेंट पैटर्न (Coordinator Multi-Agent Pattern)**:
   प्रत्येक क्षमता के लिए बार-बार अलग-अलग LLM कॉल भेजने के बजाय, `CoordinatorAgent` उम्मीदवार के रेज़्यूमे टेक्स्ट, टारगेट रोल की आवश्यकताओं और रिक्रूटर प्रोफ़ाइल को एकल संरचित प्रॉम्प्ट में संकलित करता है। यह Gemini मॉडल को एक अनुकूलित कॉल करता है, पेलोड स्कीमा को मान्य करता है, और संरचित प्रतिक्रिया को विशेषज्ञ सब-एजेंट्स में विभाजित करता है:
   - **ResumeAgent**: ATS फ़ॉर्मेटिंग, अनुभव, मज़बूत पक्ष, व्याकरण संबंधी त्रुटियों का मूल्यांकन करता है और वस्तुनिष्ठ प्लेसमेंट स्कोर निकालता है।
   - **JobMatchAgent**: तकनीकी और डोमेन कौशल निकालता है, तथा जॉब विवरण से कीवर्ड मिलाकर मैच और आवश्यक सुधार पहचानता है।
   - **SkillGapAgent**: आवश्यक अध्ययन घंटों का अनुमान लगाकर और लर्निंग संसाधन जोड़कर कमियों को प्राथमिकता देता है।
   - **RoadmapAgent**: ठोस मील के पत्थरों (milestones) के साथ सप्ताह-दर-सप्ताह 6-सप्ताह का प्लेसमेंट सिलेबस बनाता है।
   - **InterviewAgent**: तकनीकी और व्यवहारिक प्रश्न बैंक तैयार करता है और रीयल-टाइम डायनामिक इंटरव्यू मूल्यांकन चलाता है।

2. **विश्वसनीय AI गेटवे (`utils/gemini.py`)**:
   - HTTP 429 कोटा समाप्ति और अस्थायी 5xx सर्वर त्रुटियों से बचने के लिए आउटबाउंड API कॉल को एक्सपोनेन्शियल बैकऑफ़ और रैंडमाइज़्ड जिटर वाले स्वचालित रीट्राई हैंडलर से सुरक्षित किया गया है।
   - सख्त स्कीमा वैलिडेशन और डिफेंसिव JSON पार्सिंग खराब मॉडल प्रतिक्रियाओं से सिस्टम को क्रैश होने से बचाती है।

3. **गोपनीयता-प्रथम डेटा प्रवाह (Privacy-First Data Flow)**:
   - **स्वचालित PII रिडैक्शन**: बाहरी AI मॉडल को रेज़्यूमे भेजने से पहले संवेदनशील व्यक्तिगत पहचान (फ़ोन नंबर, ईमेल पते, घर का पता) हटाता है।
   - **केवल लोकल स्टोरेज**: विश्लेषण और अभ्यास सत्र स्थानीय रूप से SQLite (`data/campus_agent.db`) में सहेजे जाते हैं; अपलोड किए गए रेज़्यूमे अस्थायी रूप से `uploads/` में रहते हैं और माँग पर हटाए जा सकते हैं।

4. **दस्तावेज़ सत्यापन और सुरक्षा नियंत्रण**:
   - वास्तविक बाइट-स्तरीय मैजिक सिग्नेचर जाँच (PDF के लिए `%PDF-`, Word `.docx` के लिए `PK\x03\x04`) नकली बाइनरी और दूषित अपलोड को अस्वीकार करती है।
   - इन-मेमोरी स्लाइडिंग-विंडो रेट लिमिटिंग API कोटा को समाप्त होने से रोकती है।
   - क्रिप्टोग्राफ़िक CSRF टोकन और सुरक्षित सेशन कुकीज़ (`HttpOnly`, `SameSite=Lax`) छात्र सत्रों की रक्षा करते हैं।

---

## मुख्य विशेषताएँ (Features)

1. **रेज़्यूमे विश्लेषण और ATS स्कोरिंग**: PDF रेज़्यूमे से टेक्स्ट निकालें, व्याकरण व शैली जाँचें, कमज़ोरियाँ पहचानें और वस्तुनिष्ठ ATS स्कोर की गणना करें।
2. **जॉब विवरण मिलान और इन-कॉन्टेक्स्ट कीवर्ड हाइलाइटर**: जॉब विवरण पेस्ट करके कंपनी की आवश्यकताओं से तुलना करें और शुरुआती स्क्रीनिंग पास करने के लिए सटीक बदलाव देखें।
3. **स्किल गैप सुधार तालिका**: अनुमानित सीखने के समय, संसाधन लिंक और कस्टम प्रोजेक्ट सुझावों के साथ प्राथमिकता वाली सूची प्राप्त करें।
4. **6-सप्ताह का अध्ययन रोडमैप**: सैद्धांतिक विषयों, कोडिंग चुनौतियों और रिवीजन आइटम का साप्ताहिक कैलेंडर देखें।
5. **इंटरैक्टिव मॉक इंटरव्यू सिम्युलेटर और टाइम्ड उत्तर मोड**: तकनीकी सटीकता, संवाद शैली, स्पष्टता और STAR संरचना पर लाइव मूल्यांकन प्राप्त करें, वैकल्पिक टाइमर और 15-सेकंड चेतावनी (`aria-live`) के साथ।
6. **स्टैटिक कंपनी प्रोफ़ाइल**: 15 प्रमुख कैंपस रिक्रूटर्स (Google, Microsoft, Amazon, Adobe, Flipkart, Zoho, TCS, Infosys, Accenture, Capgemini, Wipro, Cognizant, Deloitte, HCLTech, Tech Mahindra) के इंटरव्यू पैटर्न और तैयारी सलाह।
7. **बहु-प्रारूप रिपोर्ट निर्यात**: प्रिंट-रेडी PDF, GitHub Flavored Markdown (`.md`), या मशीन-पठनीय JSON (`.json`) के रूप में रिपोर्ट डाउनलोड करें।
8. **डार्क / लाइट थीम टॉगल**: बिना पेज रीलोड किए एक-क्लिक थीम परिवर्तन, `localStorage` सहेजने और `prefers-color-scheme` पहचान के साथ।
9. **प्लेसमेंट विश्लेषण इतिहास और डेटा प्रबंधन**: पिछले विश्लेषण ब्राउज़ करें, बिना नए AI कॉल के डैशबोर्ड दोबारा खोलें, या पुष्टि के साथ स्थायी रूप से हटाएँ।
10. **गोपनीयता सूचना और सहमति सुरक्षा**: `/privacy` पर सरल भाषा में गोपनीयता सूचना, AI प्रोसेसिंग से पहले अनिवार्य सहमति और खाता/डेटा हटाने के विकल्प।
11. **'Try with a Sample Resume' डेमो मोड**: बिना लॉगिन या Gemini API कुंजी के तुरंत सैंपल प्रोफ़ाइल (Alex Chen — Google SDE 1) के साथ पूरा प्लेटफ़ॉर्म आज़माएँ।
12. **'Tell Me About Yourself' परिचय बिल्डर और अभ्यास कोच**: सत्यापित प्रोजेक्ट्स के आधार पर 30, 60 और 90 सेकंड के परिचय स्क्रिप्ट बनाएँ और बोलने की गति व स्पष्टता जाँचें।
13. **कैंपस ग्रुप डिस्कशन (GD) अभ्यास और AI फ़ीडबैक कोच**: `/group-discussion` पर Current Affairs, Technology और Abstract विषयों पर 150–250 शब्दों में अभ्यास करें और बहु-मानदंड स्कोरिंग पाएँ।
14. **CTC से इन-हैंड वेतन और ऑफ़र तुलना कैलकुलेटर**: `data/salary_calculator_assumptions.json` के आधार पर EPF, प्रोफेशनल टैक्स और New Tax Regime की कटौती समझें और 3 ऑफ़र तक तुलना करें।
15. **कंपनी-विशिष्ट इंटरव्यू तैयारी टिप्स (#541)**: `data/company_interview_prep.json` से योगदानकर्ता-आधारित कंपनी राउंड और तैयारी गाइड।
16. **तुरंत स्किल गैप विश्लेषण के लिए रोल टेम्पलेट्स (#646)**: बिना किसी जॉब विवरण के भी `data/role_templates.json` से मानक टेक भूमिकाओं के विरुद्ध रेज़्यूमे जाँचें।

---

## फ़ीचर वॉकथ्रू और स्क्रीनशॉट्स

### 1. AI रेज़्यूमे डैशबोर्ड और ATS स्कोरिंग
![AI Resume Dashboard & ATS Scoring](docs/screenshots/dashboard-ats-analysis.svg)

#### ATS रेज़्यूमे स्कोरिंग नियम और अनुभाग-वार विभाजन (#494)

प्लेटफ़ॉर्म एक **100% निर्धारक (deterministic) 100-अंक मॉडल** का उपयोग करता है—समान रेज़्यूमे को हमेशा समान स्कोर मिलता है, जबकि AI का उपयोग केवल लक्षित बुलेट सुधारों के लिए किया जाता है।

| अनुभाग (Section) | अधिकतम अंक | मूल्यांकन मानदंड |
| :--- | :---: | :--- |
| **Contact Information** | 15 pts | मान्य ईमेल (+4), फ़ोन नंबर (+4), LinkedIn लिंक (+4), और GitHub/पोर्टफोलियो (+3)। |
| **Professional Summary** | 10 pts | अनुभाग उपस्थिति (+3), 20–120 शब्दों की लंबाई (+3), रोल फ़ोकस (+2), मुख्य तकनीक (+2)। |
| **Technical Skills** | 20 pts | उपस्थिति (+4), तकनीकी विस्तार (&ge;10: +8; &ge;6: +6; &ge;3: +4), श्रेणीकरण (+4), विविधता (+4)। |
| **Work Experience & Internships** | 20 pts | उपस्थिति (+4), पद नाम (+4), सक्रिय क्रियाएँ/action verbs (+5), संख्यात्मक उपलब्धियाँ (+4), अवधि (+3)। |
| **Projects & Portfolio** | 20 pts | उपस्थिति (+4), एकाधिक प्रोजेक्ट्स (&ge;2: +5), टेक स्टैक (+4), एक्शन वर्ब (+4), लाइव लिंक/परिणाम (+3)। |
| **Education & Qualifications** | 15 pts | उपस्थिति (+4), डिग्री (+4), विश्वविद्यालय (+4), स्नातक वर्ष / CGPA (+3)। |

##### मुख्य रेज़्यूमे स्वच्छता जाँच (Hygiene Checks)
- **Action Verbs**: कम से कम 4 विशिष्ट प्रभावी क्रिया शब्द (*Architected*, *Engineered*, *Optimized*, *Spearheaded*)।
- **Quantified Achievements**: कम से कम 2 संख्यात्मक परिणाम या प्रतिशत सुधार।
- **Consistent Dates**: पूरी शिक्षा और अनुभव में एकरूप दिनांक प्रारूप।
- **Resume Length**: 1-पृष्ठ के कैंपस रेज़्यूमे के लिए आदर्श लंबाई **250 से 850 शब्द** (150 से कम या 1,200 से अधिक पर चेतावनी)।

---

### 2. इंटरैक्टिव मॉक इंटरव्यू सिम्युलेटर
![Interactive Mock Interview Simulator](docs/screenshots/mock-interview-simulator.svg)

---

### 3. व्यक्तिगत 6-सप्ताह अध्ययन रोडमैप
![Personalized 6-Week Study Roadmap](docs/screenshots/study-roadmap.svg)

---

### 4. स्किल गैप सुधार मैट्रिक्स
![Skill Gap Remediation Matrix](docs/screenshots/skill-gap-analysis.svg)

---

### 5. CTC से इन-हैंड वेतन और ऑफ़र तुलना कैलकुलेटर
![CTC to In-Hand Salary Calculator](docs/screenshots/ctc-salary-calculator.svg)

---

### 6. ATS-अनुकूल रेज़्यूमे टेम्पलेट गैलरी और एक्सपोर्टर (#561)
`python-docx` और `ReportLab` के माध्यम से 3 सिंगल-कॉलम टेम्पलेट्स (**Classic**, **Compact**, **Project-Focused**) बिना सर्वर पर फ़ाइल सहेजे मेमोरी में तैयार किए जाते हैं।

---

## टेक स्टैक (Tech Stack)

* **Frontend**: HTML5, CSS3, JavaScript, Bootstrap 5 (Material/Glassmorphism थीम)
* **Backend**: Python, Flask, SQLite (विश्लेषण और इंटरव्यू सत्रों की स्टोरेज के लिए)
* **AI Core**: Google Gen AI Python SDK (`google-genai`), Gemini API (डिफ़ॉल्ट मॉडल: `gemini-2.5-flash`)
* **Utilities**: PyPDF2 (PDF पार्सिंग), ReportLab (PDF निर्माण), python-dotenv (एनवायरनमेंट वेरिएबल्स)

---

## फ़ोल्डर संरचना (Folder Structure)

```
AI-Campus-Placement-Agent/
│   app.py                  # Flask Application Server
│   config.py               # Path configurations & Model settings
│   prompts.py              # Central prompt registry
│   requirements.txt        # Project dependencies
│   .env                    # Environment key file (GitIgnored)
│   README.md               # Project documentation
│
├───agents/                 # Independent AI Agent classes
│       coordinator.py
│       resume_agent.py
│       job_match_agent.py
│       skill_gap_agent.py
│       roadmap_agent.py
│       interview_agent.py
│
├───data/                   # Pre-cached static profile files
│       companies.json
│
├───static/                 # Styles and JS scripts
│   ├───css/
│   │       style.css
│   └───js/
│           script.js
│
├───templates/              # HTML layout templates
│       index.html
│       dashboard.html
│       interview.html
│
├───utils/                  # Backend support utilities
│       database.py
│       gemini.py
│       pdf_reader.py
│       report_generator.py
│
├───uploads/                # Uploaded resumes (Created on runtime)
└───reports/                # Generated report PDFs (Created on runtime)
```

---

## पूर्वापेक्षाएँ और चरण-दर-चरण इंस्टॉलेशन गाइड

> **सबसे तेज़ विकल्प — वन-क्लिक क्लाउड सेटअप:** [GitHub Codespaces या VS Code Dev Container](docs/CODESPACES_SETUP.md) में यह रिपॉज़िटरी खोलें।

### पूर्वापेक्षाएँ (Prerequisites)

| पूर्वापेक्षा | न्यूनतम संस्करण | सत्यापन कमांड | उद्देश्य |
|--------------|:---------------:|:--------------------:|---------|
| **Python** | `3.11+` (`3.11` व `3.12` CI में परीक्षित) | `python --version` or `python3 --version` | मुख्य एप्लिकेशन रनटाइम |
| **pip** | `21.0+` | `pip --version` or `python -m pip --version` | Python पैकेज इंस्टॉलर |
| **Git** | `2.20+` | `git --version` | सोर्स कोड वर्ज़न कंट्रोल |
| **Google Gemini API Key** | Free / Paid Tier | *N/A* | LLM एजेंट्स चलाने के लिए ([Google AI Studio](https://aistudio.google.com/)) *(डेमो मोड के लिए वैकल्पिक)* |
| **Web Browser** | आधुनिक ब्राउज़र | *N/A* | Chrome, Firefox, Edge, Safari |

#### समर्थित Python संस्करण
- **Python 3.11** और **Python 3.12**: समर्थित एवं CI-परीक्षित (`.python-version` और `runtime.txt` में `3.12`)।
- **Python 3.9 / 3.10**: समर्थित नहीं (`requires-python = ">=3.11"`)।
- **Python 3.13+**: अभी CI मैट्रिक्स में शामिल नहीं।

---

### चरण-दर-चरण इंस्टॉलेशन (Step-by-Step Installation)

#### 1. रिपॉज़िटरी क्लोन करें
```bash
git clone https://github.com/deepikagandla74/ai-campus-placement-agent.git
cd ai-campus-placement-agent
```

#### 2. वर्चुअल एनवायरनमेंट बनाएँ
- **macOS / Linux**:
  ```bash
  python3 -m venv venv
  ```
- **Windows (PowerShell / Command Prompt)**:
  ```powershell
  python -m venv venv
  ```

#### 3. वर्चुअल एनवायरनमेंट सक्रिय (Activate) करें
- **macOS / Linux**:
  ```bash
  source venv/bin/activate
  ```
- **Windows (PowerShell)**:
  ```powershell
  .\venv\Scripts\Activate.ps1
  ```
  *(यदि PowerShell में नीति त्रुटि आए तो पहले `Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned` चलाएँ)*
- **Windows (Command Prompt)**:
  ```cmd
  venv\Scripts\activate.bat
  ```

#### 4. pip अपडेट करें और निर्भरताएँ इंस्टॉल करें
```bash
python -m pip install --upgrade pip
pip install --require-hashes --no-deps -r requirements-lock.txt
pip install -r requirements.txt
```

##### निर्भरताएँ अपडेट करना
1. `requirements.txt` में पैकेज अपडेट करें।
2. हैश्ड लॉक फ़ाइल दोबारा बनाएँ:
   ```bash
   pip install pip-tools
   pip-compile --generate-hashes --output-file=requirements-lock.txt requirements.txt
   ```
3. लॉक फ़ाइल सत्यापित करें:
   ```bash
   python utils/lockfile_validator.py
   ```

#### 5. एनवायरनमेंट वेरिएबल्स सेट करें
- **macOS / Linux**:
  ```bash
  cp .env.example .env
  ```
- **Windows (Command Prompt / PowerShell)**:
  ```cmd
  copy .env.example .env
  ```

`.env` में कम से कम `FLASK_SECRET_KEY` (या `SECRET_KEY`) और वैकल्पिक `GEMINI_API_KEY` दर्ज करें:
```env
FLASK_SECRET_KEY=<generated-64-char-hex-secret>
GEMINI_API_KEY=AIzaSy...your-gemini-api-key-here
```

मज़बूत 32+ बाइट कुंजी जनरेट करने के लिए:
```bash
# Python
python -c "import secrets; print(secrets.token_hex(32))"

# OpenSSL
openssl rand -hex 32
```

> **सुरक्षा नोट:** कभी भी वास्तविक `.env` फ़ाइल को Git में कमिट न करें। सभी वैकल्पिक और अनिवार्य कीज़ `tests/test_env_example_coverage_2309.py` द्वारा `.env.example` से सत्यापित होती हैं।

#### 6. एप्लिकेशन चलाएँ

##### डेवलपमेंट स्टार्टअप (सुरक्षित डिफ़ॉल्ट)
```bash
python app.py
```

##### डिबग मोड के साथ डेवलपमेंट स्टार्टअप
```bash
# Using CLI flag
python app.py --debug

# Or using environment variable
FLASK_DEBUG=1 python app.py
```

##### प्रोडक्शन स्टार्टअप (WSGI सर्वर)
प्रोडक्शन में सीधे `app.py` न चलाएँ; हमेशा `wsgi.py` (Gunicorn / Docker) का उपयोग करें:
```bash
# Using Gunicorn with production configuration
gunicorn --config gunicorn.conf.py wsgi:app

# Or using Docker / Docker Compose
docker compose up --build
```

#### 7. ब्राउज़र में खोलें
```
http://127.0.0.1:5000/
```
या
```
http://localhost:5000/
```

---

### डेमो मोड में चलाना (API कुंजी के बिना)
1. `python app.py` से ऐप शुरू करें।
2. `http://127.0.0.1:5000/` पर जाएँ और **"Try with a Sample Resume"** दबाएँ या सीधे `http://127.0.0.1:5000/demo` खोलें।

---

### स्वचालित टेस्ट और लिंटिंग चलाना
```bash
# Run all unit and integration tests
pytest

# Run tests with verbose output
pytest -v

# Run linting checks
flake8 .
black --check .
```

रेज़्यूमे पार्सर टेस्ट चलाने के लिए:
```bash
pytest tests/test_resume_parser.py
```

---

## वैकल्पिक एरर मॉनिटरिंग (Sentry), CAPTCHA, रेट लिमिटिंग और अपलोड सुरक्षा

### Sentry कॉन्फ़िगरेशन (#562)
```env
# Optional Sentry Error Monitoring (#562)
SENTRY_DSN=https://your-public-key@sentry.io/your-project-id
SENTRY_ENVIRONMENT=production
SENTRY_RELEASE=ai-campus-placement-agent@1.0.0
SENTRY_TRACES_SAMPLE_RATE=0.0
```
- जब `SENTRY_DSN` सेट न हो, तो यह पूरी तरह निष्क्रिय रहता है। भेजने से पहले सभी अनुरोध बॉडी, कुकीज़, पासवर्ड, टोकन और ईमेल/फ़ोन स्क्रब (`[REDACTED_EMAIL]`, `[REDACTED_PHONE]`, `[SCRUBBED]`) कर दिए जाते हैं।

### CAPTCHA बॉट सुरक्षा (#653)
```env
# Supported providers: 'turnstile' (Cloudflare Turnstile) or 'hcaptcha' (hCaptcha)
CAPTCHA_PROVIDER=turnstile
CAPTCHA_SITE_KEY=0x4AAAAAA...
CAPTCHA_SECRET_KEY=0x4AAAAAA...

# Fail-Open or Fail-Closed on provider outage (default: false = fail closed)
CAPTCHA_FAIL_OPEN=false

# Require CAPTCHA always (default: true) or only after N failed attempts (0 = always)
CAPTCHA_ALWAYS_ENFORCE=true
CAPTCHA_REQUIRE_AFTER_FAILURES=0
```

### रेट लिमिटिंग कॉन्फ़िगरेशन
```env
# Enable or disable rate limiting globally (true / false)
RATE_LIMIT_ENABLED=true

# Custom quotas
RATE_LIMIT_ANALYZE=5/hour
RATE_LIMIT_INTERVIEW=30/hour
RATE_LIMIT_BATCH=10/hour
RATE_LIMIT_OUTREACH=20/hour
RATE_LIMIT_STAR=30/hour
RATE_LIMIT_DEFAULT=100/minute
```
कोटा पार होने पर HTTP `429` JSON प्रतिक्रिया या कूलडाउन पेज दिखता है:
```json
{
  "success": false,
  "error": "Too Many Requests",
  "message": "You have temporarily exceeded the request rate limit for this action. Please try again in 59 minutes.",
  "retry_after_seconds": 3540,
  "retry_after_hint": "try again in 59 minutes"
}
```

### रेज़्यूमे अपलोड वैलिडेशन और फ़ाइल रिटेंशन (#493)
केवल मान्य PDF (`.pdf`) और Word (`.docx`) स्वीकार किए जाते हैं (`utils/docx_archive_guard.py` ZIP बम सुरक्षा सहित):
```env
# Maximum allowed resume upload file size in megabytes (default: 5 MB)
MAX_UPLOAD_SIZE_MB=5

# DOCX ZIP archive bomb protection limits checked before parsing (#2071)
MAX_DOCX_ENTRIES=500
MAX_DOCX_UNCOMPRESSED_BYTES=26214400
MAX_DOCX_COMPRESSION_RATIO=100.0

# Number of days to keep files in uploads/ and reports/ unless tied to recent sessions (#1503)
FILE_RETENTION_DAYS=7
UPLOAD_RETENTION_DAYS=7
REPORT_RETENTION_DAYS=7
```

स्कैन किए गए PDF थ्रेशोल्ड के लिए:
```env
# Minimum extractable text characters required from a PDF resume (default: 100)
MIN_PDF_TEXT_CHARS=100

# Optional local OCR fallback (pytesseract). Disabled by default to avoid external dependencies.
ENABLE_OCR_FALLBACK=false
```

### Gemini API रीट्राई और टाइमआउट (#1988, #2076)
```env
# Maximum retry attempts before giving up (default: 3)
GEMINI_RETRY_ATTEMPTS=3

# Initial delay in seconds before the first retry (default: 1.0)
GEMINI_RETRY_INITIAL_DELAY=1.0

# Multiplier for subsequent backoff intervals (default: 2.0 -> 1s, 2s, 4s)
GEMINI_RETRY_BACKOFF_FACTOR=2.0

# Maximum upper bound delay cap in seconds (default: 10.0)
GEMINI_RETRY_MAX_DELAY=10.0

# Enable randomized jitter to avoid synchronized bursts (default: true)
GEMINI_RETRY_JITTER=true

# Request timeout in seconds enforced on every Gemini/AI call to prevent stalled workers (default: 30.0)
GEMINI_REQUEST_TIMEOUT=30.0

# Ordered model list with automatic lighter fallback after retry exhaustion (#2076)
GEMINI_MODELS=gemini-2.5-flash,gemini-2.5-flash-lite
```

### CSRF सुरक्षा और सेशन कुकीज़ (#300)
```env
# Enable or disable CSRF protection (default: true)
WTF_CSRF_ENABLED=true

# CSRF token expiration in seconds (default: 3600 = 1 hour)
WTF_CSRF_TIME_LIMIT=3600

# Session cookie SameSite policy (default: Lax)
SESSION_COOKIE_SAMESITE=Lax

# Force secure cookies regardless of environment (default: auto-detected from FLASK_ENV)
SESSION_COOKIE_SECURE=false
```

---

## परिनियोजन (Deployment), API दस्तावेज़ और प्रदर्शन मॉनिटरिंग

- **Vercel / Serverless**: [docs/SERVERLESS.md](docs/SERVERLESS.md), [docs/DEPLOYMENT_GUIDE.md](docs/DEPLOYMENT_GUIDE.md), [docs/RUNBOOK.md](docs/RUNBOOK.md) देखें और प्री-फ़्लाइट जाँच के लिए `python utils/deployment_check.py` चलाएँ।
- **OpenAPI / Swagger UI (#410, #445)**: `/api/v1/docs`, `/api/v1/redoc`, `/api/v1/openapi.json`, `/api/v1/version` और [docs/API_VERSIONING.md](docs/API_VERSIONING.md)।
- **प्रदर्शन मॉनिटरिंग**: W3C `Server-Timing` हेडर (`total`, `db`, `ai`, `file`, `render`) और `/admin/performance` डैशबोर्ड।

---

## मल्टी-फ़ॉर्मेट रिपोर्ट निर्यात और कीबोर्ड शॉर्टकट्स

### रिपोर्ट डाउनलोड एंडपॉइंट्स (#534)

| रिसोर्स एंडपॉइंट | विवरण |
| :--- | :--- |
| `GET /download/<analysis_id>/markdown` | Markdown (`.md`) के रूप में प्लेसमेंट रिपोर्ट डाउनलोड करें |
| `GET /download/<analysis_id>/json` | संरचित JSON (`.json`) के रूप में प्लेसमेंट रिपोर्ट डाउनलोड करें |
| `GET /download/<analysis_id>?format=markdown` | Markdown डाउनलोड के लिए क्वेरी पैरामीटर शॉर्टकट |
| `GET /download/<analysis_id>?format=json` | JSON डाउनलोड के लिए क्वेरी पैरामीटर शॉर्टकट |
| `GET /api/analysis/<analysis_id>/export?format=json` | सीधे संरचित JSON पेलोड लौटाने वाला REST API एंडपॉइंट |
| `GET /api/analysis/<analysis_id>/export?format=markdown` | Markdown स्ट्रिंग लौटाने वाला REST API एंडपॉइंट |
| `GET /api/analysis/<analysis_id>/export?format=json&download=true` | फ़ाइल डाउनलोड अटैचमेंट शुरू करने वाला REST API एंडपॉइंट |

### कीबोर्ड शॉर्टकट्स (#691)
- <kbd>g</kbd> फिर <kbd>d</kbd>: **Dashboard** (`/`)
- <kbd>g</kbd> फिर <kbd>i</kbd>: **Mock Interview Practice** (`/interview`)
- <kbd>g</kbd> फिर <kbd>t</kbd>: **Applications Tracker** (`/applications`)
- <kbd>g</kbd> फिर <kbd>c</kbd>: **Coding Practice** (`/coding-practice`)
- <kbd>/</kbd>: सर्च इनपुट फ़ोकस करें | <kbd>?</kbd>: शॉर्टकट सहायता डायलॉग | <kbd>Esc</kbd>: मॉडल बंद करें | <kbd>Ctrl</kbd> + <kbd>Enter</kbd>: उत्तर सबमिट करें

---

## समस्या निवारण और अक्सर पूछे जाने वाले प्रश्न (Troubleshooting & FAQ)

### 1. पोर्ट 5000 पहले से उपयोग में है (`Address already in use`)
दूसरे पोर्ट पर चलाने के लिए:
```bash
# Run on port 5001
python app.py --port 5001
```
या एनवायरनमेंट वेरिएबल से:
```bash
# Linux / macOS
PORT=5001 python app.py

# Windows (PowerShell)
$env:PORT="5001"; python app.py
```

### 2. Gemini API कुंजी नहीं मिली (`GEMINI_API_KEY is not set`)
1. सुनिश्चित करें कि `.env` फ़ाइल `app.py` के साथ रूट फ़ोल्डर में मौजूद है।
2. बिना किसी उद्धरण चिह्न या खाली स्थान के कुंजी सेट करें:
   ```env
   GEMINI_API_KEY=AIzaSy...your-actual-key-here
   ```
3. यदि API कुंजी नहीं है, तो `/demo` पर **Demo Mode** का उपयोग करें।

### 3. रेट लिमिट पार हो गई (`HTTP 429 Too Many Requests`)
लोकल डेवलपमेंट/टेस्टिंग के लिए `.env` में कोटा बढ़ाएँ या बंद करें:
```env
RATE_LIMIT_ANALYZE=100/hour
RATE_LIMIT_INTERVIEW=100/hour
```
```env
RATE_LIMIT_ENABLED=false
```

### 4. स्कैन किया गया PDF अस्वीकृत ("Unable to extract sufficient text")
Google Docs, Microsoft Word या LaTeX से टेक्स्ट-आधारित PDF एक्सपोर्ट करें या **Direct Text Input** टैब में सीधे टेक्स्ट पेस्ट करें।

### 5. `ModuleNotFoundError`
जाँचें कि आपका वर्चुअल एनवायरनमेंट सक्रिय (`(venv)`) है और दोबारा इंस्टॉल करें:
```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 6. SQLite डेटाबेस रीसेट करना (यदि स्थानीय डेटाबेस दूषित हो जाए)
Flask सर्वर बंद करें (`Ctrl+C`), फिर `.db` फ़ाइलें हटाकर `python app.py` दोबारा चलाएँ:
```bash
# Linux / macOS
rm -f placement_agent.db* data/campus_agent.db*

# Windows
del placement_agent.db* data\campus_agent.db*
```

---

## योगदान देना और अनुवाद अपडेट करना (Contributing & Translation Maintenance)

हम समुदाय के योगदान का स्वागत करते हैं! सेटअप, ब्रांच नामकरण, कमिट शैली और कोड मानकों के लिए [CONTRIBUTING.hi.md](CONTRIBUTING.hi.md) (या अंग्रेजी में [CONTRIBUTING.md](CONTRIBUTING.md)) पढ़ें।

### अनुवाद सिंक रखने के नियम (Translation Sync Policy)
- जब भी [README.md](README.md) या [CONTRIBUTING.md](CONTRIBUTING.md) में कोई बदलाव हो, कृपया संबंधित [README.hi.md](README.hi.md) या [CONTRIBUTING.hi.md](CONTRIBUTING.hi.md) में भी वह अद्यतन जोड़ें।
- कोड ब्लॉक, CLI कमांड, फ़ाइल पथ, एनवायरनमेंट वेरिएबल्स और API रूट्स को **अंग्रेजी में और ज्यों का त्यों** रखें।
- प्रत्येक हिन्दी अनुवाद PR को मर्ज करने से पहले कम से कम एक हिन्दी भाषी योगदानकर्ता/समीक्षक द्वारा रिव्यू किया जाना चाहिए।

### योगदानकर्ताओं के लिए त्वरित कदम
1. रिपॉज़िटरी फ़ोर्क (Fork) करें
2. फ़ीचर ब्रांच बनाएँ (`git checkout -b feat/<issue>-short-description`)
3. Conventional Commits में कमिट करें (`git commit -m 'feat: add amazing feature'`)
4. अपने फ़ोर्क पर पुश करें (`git push origin feat/<issue>-short-description`)
5. [PR टेम्पलेट](.github/PULL_REQUEST_TEMPLATE.md) का उपयोग करके Pull Request खोलें

### समुदाय और सहायता
- 🆘 [Support Guide](SUPPORT.md)
- 📊 [Anonymous Usage Counters](docs/ANONYMOUS_USAGE_COUNTERS.md) (`python scripts/view_usage_counters.py`)
- 📘 [Production Incident Runbook](docs/RUNBOOK.md)
- 🔒 [Security Policy](SECURITY.md) & [OWASP ZAP Guide](docs/ZAP_SECURITY_SCAN.md)
- 🐛 [Issue Tracker](https://github.com/deepikagandla74/ai-campus-placement-agent/issues)

---

## लाइसेंस (License)

यह प्रोजेक्ट MIT लाइसेंस के अंतर्गत लाइसेंस प्राप्त है — विवरण के लिए [LICENSE](LICENSE) फ़ाइल देखें।

---
<div align='center'>

### यदि यह रिपॉज़िटरी आपके लिए उपयोगी रही, तो कृपया GitHub पर ⭐ स्टार देने पर विचार करें!

</div>
