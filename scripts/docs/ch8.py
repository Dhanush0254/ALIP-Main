"""Chapter 8: Results and Output Screens (also document 14). Version 2 (semester-aware redesign)."""

from . import facts as F
from .blocks import B, FIG, H1, H2, H3, N, P, TAB

OBJECTIVES = [
    "Build a document ingestion module that parses syllabi, lecture notes and question banks and extracts subjects, units and topics.",
    "Store the extracted content as vector embeddings so the material can be searched semantically rather than by keyword.",
    "Implement a RAG question-answering engine that answers strictly from the uploaded material and cites the source.",
    "Apply semantic context compression so retrieval stays accurate without exceeding the model context window.",
    "Generate personalised study roadmaps and revision schedules from topic coverage and performance.",
    "Present curriculum coverage, study velocity and engagement metrics on an interactive dashboard.",
]

SHIPPED = F.SHIPPED
SCOPES = [("semester", "Whole semester (no context)"), ("subject", "Subject page"), ("topic", "Topic page")]
TYPES = ["fact", "definition", "reasoning"]
SCREEN_CAP = dict(F.SCREENS)


def r3(x):
    return f"{x:.3f}"


def screen(name, caption=None, base=5.4, max_h=3.4):
    p = F.shot(name)
    return FIG(p, caption or SCREEN_CAP[name], F.shot_w(p, base, max_h))


def pair(a, ca, b_, cb, w=3.1):
    return ("pair", [(F.shot(a), ca), (F.shot(b_), cb)], w)


def objective_rows():
    """No. / objective / v1 status / v2 status / basis (used here and by Chapter 9)."""
    s = F.SYL
    t = F.TUTOR
    status = [
        ("Partly met", "Met (syllabi, timetables, notes)",
         f"Syllabus parser on {s['fixtures']} hand-labelled syllabi: {s['units_gold']}/{s['units_gold']} units and titles, item F1 {r3(s['items_micro']['f1'])} "
         f"(v1 heading rules: {s['v1_unit_headings_recognised']}/{s['units_gold']}). Timetable parser: {F.TT['correct']}/{F.TT['gold_entries']} slots on {F.TT['cases']} generated timetables. "
         "DOCX tables, scans and photos now read (OCR). Question banks are uploaded as ordinary notes. Real university files not measured."),
        ("Not met", "Not met",
         "Retrieval is still sparse TF-IDF (now scope-aware). Dense embeddings remain future work; in v1 a dense + BM25 hybrid was the best retriever measured."),
        ("Met in extractive mode, weak abstention", "Met in extractive mode, abstention improved",
         f"Answers cite file and page; all {t['in_scope_questions']} in-scope questions answered; off-topic refused {t['off_topic_refused']}/{t['off_topic_questions']} on the subject page, "
         f"{t['off_topic_refused_topic_page']}/{t['off_topic_questions']} on the topic page (v1: {t['v1_off_topic_refused']}/{t['off_topic_questions']}). LLM mode not measured."),
        ("Partly met", "Partly met",
         "Extractive sentence selection only; no learned or LLM compression. Scoped retrieval narrows the context to the current subject or topic."),
        ("Partly met", "Met (rule-based)",
         f"Daily planner with a reason for every task and a configurable spaced-revision ladder; all {F.PLAN['checks']['plans']} random learning states respected the rules. "
         "No knowledge-tracing model and no evidence of learning gains."),
        ("Partly met", "Met",
         "Coverage per semester, subject and unit, five topic states, minutes studied per day for 30 days, doubts, revisions, practice accuracy and a learning-history timeline."),
    ]
    return [[str(i), o, v1, v2, why] for i, (o, (v1, v2, why)) in enumerate(zip(OBJECTIVES, status), 1)]


# ---------------------------------------------------------------- tables
def syllabus_rows():
    rows = []
    for r in F.SYL_ROWS:
        hp = r["hierarchy_pairs"]
        rows.append([r["fixture"].replace("_", " "), r["format"].upper(), f"{r['units_found']}/{r['units_gold']}", str(r["unit_titles_correct"]),
                     r3(r["item_precision"]), r3(r["item_recall"]), r3(r["item_f1"]), "-" if not hp["gold"] else r3(hp["f1"]),
                     str(r["v1_unit_headings_recognised"])])
    s = F.SYL
    rows.append(["**All (micro)**", "", f"{s['units_gold']}/{s['units_gold']}", str(s["unit_titles_correct"]), r3(s["items_micro"]["precision"]),
                  r3(s["items_micro"]["recall"]), r3(s["items_micro"]["f1"]), r3(s["hierarchy_micro"]["f1"]), str(s["v1_unit_headings_recognised"])])
    return rows


def timetable_rows():
    rows = [[c["case"].replace("_", " "), c["format"].upper(), c["method"], str(c["gold_entries"]), f"{c['precision']:.2f}", f"{c['recall']:.2f}",
             str(c["subjects_found"]), f"{c['parse_ms']:,.1f}"] for c in F.TT_ROWS]
    t = F.TT
    rows.append(["**Total**", "", "", str(t["gold_entries"]), f"{t['precision']:.2f}", f"{t['recall']:.2f}", "", ""])
    return rows


def retrieval_rows():
    v1 = F.RET[SHIPPED]
    rows = [["v1 shipped TF-IDF, 180-word windows, whole corpus", r3(v1["hit"]["1"]), r3(v1["hit"]["3"]), r3(v1["hit"]["4"]), r3(v1["hit"]["10"]), r3(v1["mrr10"])]]
    for k, label in SCOPES:
        x = F.SRET[k]
        rows.append([f"v2 - {label}", r3(x["hit1"]), r3(x["hit3"]), r3(x["hit4"]), r3(x["hit10"]), r3(x["mrr10"])])
    return rows


def by_type_rows():
    rows = []
    for t in TYPES:
        row = [t.capitalize()]
        for k, _ in SCOPES:
            bt = F.SRET[k]["by_type"][t]
            row.append(f"{bt['hit1']:.3f} / {bt['hit4']:.3f}")
        rows.append(row)
    return rows


def latency_rows():
    return [[name, f"{v['median']:.1f}", f"{v['p95']:.1f}"] for name, v in F.LAT2.items()]


def resource_rows():
    names = {"summary": "Summary (key points)", "key_concepts": "Key concepts", "flashcards": "Flashcards", "mcq": "Multiple-choice questions",
             "short_answer": "Short-answer questions", "revision_notes": "Revision notes (document)"}
    return [[names[k], f"{v['mean_items']:.2f}", str(v["topics_with_none"]), f"{v['build_ms']['median']:.1f}", f"{v['build_ms']['p95']:.1f}"]
            for k, v in F.LESSON["resources"].items()]


# ---------------------------------------------------------------- blocks
def blocks():
    s, t, tu, L, P_ = F.SYL, F.TT, F.TUTOR, F.LESSON, F.PLAN["checks"]
    sub, top, sem = F.SRET["subject"], F.SRET["topic"], F.SRET["semester"]
    v1 = F.RET[SHIPPED]
    cm4 = F.CMP["4"]
    b = [H1("CHAPTER 8: RESULTS AND OUTPUT SCREENS")]

    # ---- 8.1 setup
    b += [H2("8.1 Experimental setup and protocol"),
          P("ALIP has no trained model, so there is no single accuracy figure. Instead every stage of the redesigned workflow was run with the product's own code on data whose correct answer is known, "
            "and the numbers below are read from `experiments/results_v2.json`, written by `scripts/run_experiments_v2.py` (version 2) and `experiments/results.json` (the version-1 baseline). "
            f"The measurements were made on one PC ({F.ENV['cpu']}, {F.ENV['ram']} RAM, {F.ENV['os']}, no GPU) with the language model switched off: every result is the offline engine. "
            "The machine was shared with other work, so timings are medians of repeated calls."),
          P("The data of each experiment are described in Section 6.2 (Table \"Evaluation data\")."),
          P("Two caveats apply throughout. The syllabus and timetable fixtures were written or generated by the same team that wrote the parsers, so their near-perfect scores are an upper bound; real college files "
            "(scanned photographs, merged headers, handwriting) were not measured. And the notes corpus is encyclopaedic text, not student notes. The base paper [1] used HotpotQA [13], 2WikiMultiHopQA [28] and MuSiQue [29] with gpt-5-mini; "
            "its numbers are not comparable with these (Section 8.10).")]

    # ---- 8.2 screens
    b += [H2("8.2 Output screens"),
          P(f"All {len(F.SCREENS)} screens are real captures of the application (React front end against the FastAPI backend) taken by `scripts/capture_screens.py` on a scratch database at 1440 x 900 pixels, "
            "plus three at phone and tablet widths. The account \"Demo Student\" was built through the application itself: semester III B.Tech I, a timetable imported from a DOCX file and parsed by the app, "
            "four subjects whose syllabi were imported through the syllabus parser, the matching article of the notes corpus uploaded as each topic's notes, four exams, status changes, two practice quizzes and three tutor questions. "
            "Only the 14-day study history was simulated: 13 past study sessions and their activity events were inserted into the scratch database so that the progress chart is not empty. "
            "The walk-through reported no console errors, no failed requests and no horizontal scrolling at 390 and 820 pixels."),
          P("The main screens of each workflow step follow; first run, setup, timetable grid, exams, unit workspace, settings, "
            "dark theme and the phone and tablet layouts are in Appendix C; the landing, sign-in, registration and Ask Tutor pages are in `docs/screenshots`."),
          H3("8.2.1 Academic setup"),
          screen("06_timetable_review.png", "Timetable review after uploading a DOCX timetable: seven subjects with codes and faculty resolved from the legend, 30 class slots with breaks and labs, all editable before saving.", 4.6, 4.3),
          P("The review screen is the point of the timetable feature: the parser proposes, the student confirms. Every row can be edited, deleted or added, and the subjects become the semester's subjects when the timetable is saved."),
          screen("26_syllabus_review.png", "Syllabus import review: five units with their hours and topics detected from the Computer Networks fixture, editable before they are applied.", 4.6, 4.0),
          H3("8.2.2 Subjects, units and materials"),
          screen("10_subjects.png", "My Subjects: one card per subject with the status mix of its topics, units, materials and the next exam."),
          pair("11_subject_workspace.png", "Subject workspace (DBMS): units and topics with their states, reorder, rename and add.",
               "12_subject_materials.png", "Materials tab: notes stored at topic, unit or subject level with processing status.", 3.15),
          H3("8.2.3 Learning a topic"),
          screen("14_topic_learning.png", "Topic page (Database normalization): context, objectives from the syllabus subtopics, real learning signals, the lesson with an origin label on each section and the tutor beside it.", 5.6, 3.6),
          P("The lesson is labelled \"Taken directly from your notes\" with the note \"Offline mode: sentences are arranged from your notes, nothing is invented\". The status reason (\"You marked this topic as confusing\") and "
            "the estimate are shown with it; nothing on the page is a decorative number."),
          pair("15_topic_exam_level.png", "Exam-oriented level of the same topic: definition, key points, concepts and likely questions built from the syllabus subtopics.",
               "16_topic_tutor_answer.png", "Tutor answering \"What is the difference between 2NF and 3NF?\" from the topic's notes, with file and page.", 3.15),
          P("The tutor answer shows both the strength and the limit of the offline engine: every quoted sentence is from the notes and is cited, but the sentences are the closest matches, not a written comparison of 2NF and 3NF. "
            "A language model would write the comparison; that mode was not measured."),
          pair("17_practice_flashcards.png", "Practice: flashcards generated from definition sentences of the notes.", "18_practice_quiz.png", "Practice: multiple-choice questions; answers stay on the server until submitted.", 3.15),
          H3("8.2.4 Planning, revision and progress"),
          screen("07_dashboard.png", "Dashboard: \"what to study today\", each task with its reason (revision due, practice score, confusion, exam in n days), upcoming exams, today's classes, revisions due and minutes studied."),
          pair("19_planner.png", "Study planner: week strip, the day's plan within the available minutes and the rules used.",
               "20_revision.png", "Revision: topics due, why they are due and the upcoming schedule.", 3.15),
          screen("21_revision_session.png", "Revision session: notes and flashcards, then self-review (again / hard / good / easy) with the next interval shown.", 4.6, 3.2),
          screen("22_progress.png", "My Progress: syllabus coverage with the status breakdown, study time, practice accuracy, doubts and revisions, and the 30-day study chart (history simulated, see 8.2).", 4.6, 4.0),
          screen("23_progress_subject_detail.png", "Progress by subject, unit and topic, with editable status and learning signals.", 4.6, 4.2)]

    # ---- 8.3 syllabus
    b += [H2("8.3 Syllabus to structure"),
          P(f"The syllabus parser turned all {s['fixtures']} fixtures into the expected number of units ({s['units_gold']} of {s['units_gold']}) with every unit title correct. Over all files it predicted "
            f"{s['items_micro']['predicted']} topic and subtopic items against {s['items_micro']['gold']} expected, with precision and recall {r3(s['items_micro']['precision'])} (F1 {r3(s['items_micro']['f1'])}), "
            f"and every one of the {s['hierarchy_micro']['gold_pairs']} topic-subtopic pairs was placed under the right topic. A syllabus is parsed in {s['median_parse_ms']} ms (median)."),
          TAB("Syllabus parser per fixture (items = topics and subtopics; pairs = topic -> subtopic)",
              ["Fixture", "Fmt", "Units", "Titles ok", "Item P", "Item R", "Item F1", "Pairs F1", "v1 units"], syllabus_rows(),
              widths=[1.9, 0.45, 0.5, 0.5, 0.55, 0.55, 0.55, 0.6, 0.55], align=["l", "c", "c", "c", "c", "c", "c", "c", "c"], size=8),
          P(f"The last column shows why the parser had to be rewritten: the version-1 heading rules recognised only {s['v1_unit_headings_recognised']} of the {s['units_gold']} unit headings, all of them in the two files that use "
            "\"Unit n -\" or \"Chapter n -\"; \"UNIT - I\", \"UNIT I\" with the title on the next line and \"Module n:\" gave nothing. The only error of version 2 is in the file without unit headings, where the course-title line "
            "\"Python Programming\" was merged into the first topic. In the two-course file the parser used the Machine Learning block and warned that the file holds two courses."),
          FIG(F.fig("fig_v2_syllabus.png"), "Syllabus parser on eight hand-labelled syllabi: units, unit titles and items found (version 2 against the version-1 heading rules)", 4.59)]

    # ---- 8.4 timetable
    b += [H2("8.4 Timetable extraction"),
          P(f"All {t['gold_entries']} class slots of the {t['cases']} generated timetables were extracted with the right day, start time, end time and subject (precision and recall {t['precision']:.2f}). "
            "This includes afternoon times written without am/pm (1.30-4.00 read as 13:30-16:00), a laboratory spanning two merged columns read as one slot, lunch and break columns, days written as column headers, "
            "a ruled table inside a PDF and a timetable that exists only as an image and was read by OCR."),
          TAB("Timetable extraction by format", ["Case", "Fmt", "Method", "Slots", "P", "R", "Subjects", "Time (ms)"], timetable_rows(),
              widths=[2.2, 0.45, 0.6, 0.5, 0.45, 0.45, 0.65, 0.75], align=["l", "c", "c", "c", "c", "c", "c", "r"], size=8.5),
          P("The cost differs by format: text and DOCX tables take milliseconds, the PDF table about 0.8 s (table detection) and the image about 2.7 s (OCR on the CPU). The fixtures are generated and tidy; "
            "a photograph of a printed timetable taken at an angle, handwritten corrections or deeply merged headers were not tested, which is why the result is always shown on the review screen."),
          FIG(F.fig("fig_v2_timetable.png"), "Timetable extraction: slots found per format and parse time", 4.42)]

    # ---- 8.5 retrieval
    b += [H2("8.5 Context-aware retrieval"),
          P(f"The same 72 questions were asked in three places: with no context (the whole semester, as in version 1), from the subject page and from the topic page. The table compares them with the version-1 retriever. "
            f"Knowing the subject raised Hit@1 from {r3(sem['hit1'])} to {r3(sub['hit1'])} and Hit@4 from {r3(sem['hit4'])} to {r3(sub['hit4'])}; against version 1 the subject page is better by "
            f"{(sub['hit1'] - v1['hit']['1']):.3f} at rank one and {(sub['hit4'] - v1['hit']['4']):.3f} in the top four. Part of the gain comes from the v2 chunker (whole sentences, line breaks kept), visible in the no-context row."),
          TAB("Retrieval of the gold evidence (72 questions)", ["Setting", "Hit@1", "Hit@3", "Hit@4", "Hit@10", "MRR@10"], retrieval_rows(),
              widths=[3.0, 0.65, 0.65, 0.65, 0.65, 0.7], align=["l", "c", "c", "c", "c", "c"], size=9),
          P(f"The topic page did not improve rank one ({r3(top['hit1'])}) although it found the evidence most often within ten chunks ({r3(top['hit10'])}). The boost for the topic's own notes lifts all of that topic's passages, "
            "and for several questions a different passage of the right topic outranked the gold one. Definition questions remain the hardest for a lexical retriever, as in version 1."),
          TAB("Hit@1 / Hit@4 by question type (24 questions each)", ["Type"] + [l for _, l in SCOPES], by_type_rows(),
              widths=[1.2, 1.8, 1.8, 1.8], align=["l", "c", "c", "c"], size=9),
          FIG(F.fig("fig_v2_scoped_retrieval.png"), "Hit@k of the gold evidence by where the question is asked, against the version-1 retriever", 4.59)]

    # ---- 8.6 tutor
    th = tu["thresholds"]
    b += [H2("8.6 The tutor: grounded answers and refusals"),
          P(f"All {tu['in_scope_questions']} in-scope questions were answered (none refused), and the answer contained the answer key for {F.pct(tu['answer_key_in_answer_subject_page'])} of them on the subject page "
            f"and {F.pct(tu['answer_key_in_answer_topic_page'])} on the topic page. Every answer cites the file and page it came from."),
          P(f"Version 1 refused only {tu['v1_off_topic_refused']} of 12 off-topic questions. Version 2 adds relevance thresholds (cosine {th['default']}, {th['own_topic_notes']} for the current topic's own notes, "
            f"{th['other_subjects']} when the search widens to other subjects) and refuses **{tu['off_topic_refused']} of 12** on the subject page and **{tu['off_topic_refused_topic_page']} of 12** on the topic page, "
            "with no in-scope question lost. The thresholds were chosen with a sweep on these same questions, so the result is optimistic."),
          TAB("Off-topic questions (subject page / topic page)", ["Question", "Subject page", "Topic page"],
              [[d["question"], "refused" if d["refused_subject_page"] else "answered", "refused" if d["refused_topic_page"] else "answered"] for d in tu["off_topic_detail"]],
              widths=[3.6, 1.2, 1.2], align=["l", "c", "c"], size=8.5),
          P("The answered off-topic questions are lexical coincidences: \"capital\" in the question about Australia matched \"capital in period t\" in the machine-learning notes (cosine 0.198), and the questions about the "
            "French Revolution and the football World Cup matched note sentences at a cosine of about 0.10-0.11, just above the threshold. A TF-IDF retriever cannot tell these from real matches; dense embeddings or a "
            "language-model relevance check are needed (Chapter 10)."),
          FIG(F.fig("fig_v2_abstention.png"), "Off-topic questions refused (v1 against v2 on the subject and topic pages) and in-scope questions answered", 4.25)]

    # ---- 8.7 lessons
    b += [H2("8.7 Lessons and learning resources"),
          P(f"All {L['lessons_built']} lessons (36 topics x 6 levels) had content. To test the promise that the offline engine invents nothing, every sentence of every section labelled \"from your notes\" was looked up in the student's notes: "
            f"**{L['note_sentences_found_verbatim_in_subject_notes']:,} of {L['note_sentences_checked']:,} ({F.pct(L['grounding_fidelity'])})** were found verbatim in the notes of that subject, "
            f"{L['note_sentences_from_the_topic_own_notes']:,} of them in the topic's own notes. The remaining {L['note_sentences_checked'] - L['note_sentences_found_verbatim_in_subject_notes']} are key points shortened with an ellipsis "
            "and simplified sentences of the simple level, not new text."),
          TAB("Sections per lesson by level (mean of 36 topics)", ["Level"] + [lv.capitalize() for lv in L["levels"]],
              [["Sections"] + [f"{L['mean_sections_by_level'][lv]:.2f}" for lv in L["levels"]]], size=9),
          P(f"A lesson is built in {L['lesson_ms_cold']['median']:.1f} ms (median, through the API) and served from the cache in {L['lesson_ms_cached']['median']:.1f} ms; it is rebuilt only when the topic's notes change. "
            f"Of the six resources, short-answer questions are weak offline: on average {F.LESSON['resources']['short_answer']['mean_items']:.2f} per topic and none for "
            f"{F.LESSON['resources']['short_answer']['topics_with_none']} of 36 topics, because they need the subtopic names to occur in the notes. All {L['mcq_structurally_valid']} multiple-choice questions were structurally valid. "
            "The teaching quality of the lessons was not rated by students."),
          TAB("Learning resources generated per topic (36 topics)", ["Resource", "Mean items", "Topics with none", "Median ms", "p95 ms"], resource_rows(),
              widths=[2.4, 0.9, 1.1, 0.9, 0.8], align=["l", "c", "c", "r", "r"], size=9),
          FIG(F.fig("fig_v2_grounding.png"), "Grounding of offline lessons: sentences found verbatim in the student's notes", 4.08)]

    # ---- 8.8 planner
    pl = F.PLAN
    ladder = pl["revision_ladder_example"]
    b += [H2("8.8 Planner and spaced revision"),
          P(f"The planner was run on {P_['plans']} random learning states of the 36 topics, with daily budgets between 0 and 240 minutes, limits of 3, 5 or 8 tasks and, in about half the cases, an exam in 1 to 10 days. "
            "Every plan respected the rules it is meant to follow; a plan is generated in "
            f"{pl['generate_ms']['median']} ms (median)."),
          TAB("Planner rules checked on random learning states", ["Rule", "Holds"],
              [["Planned minutes within the day's budget (+10 min)", f"{P_['within_budget']} / {P_['plans']}"],
               ["Number of tasks within the limit", f"{P_['within_max_tasks']} / {P_['plans']}"],
               ["At most two tasks per subject", f"{P_['per_subject_cap']} / {P_['plans']}"],
               ["A day with 0 minutes gets no tasks", f"{P_['empty_when_budget_zero']} / {P_['zero_budget_cases']}"],
               ["A topic marked confusing comes first (no exam set)", f"{P_['confused_first']} / {P_['confused_cases']}"],
               ["With an exam in 1-10 days, the first task is from that subject", f"{P_['exam_subject_first']} / {P_['exam_cases']}"]],
              widths=[4.4, 1.2], align=["l", "c"], size=9),
          P("The revision ladder behaves as specified. Starting from \"understood\" and rating successive reviews:"),
          TAB("Example of the spaced-revision ladder (default intervals 1, 3, 7, 14, 30 days)", ["Rating", "Reviewed on", "Next due", "Interval (days)"],
              [[x["rating"], x["reviewed_on"], x["next_due"], str(x["interval_days"])] for x in ladder], widths=[1.0, 1.4, 1.4, 1.2], align=["c", "c", "c", "c"], size=9),
          P("These are checks of the rules, not evidence that the plans improve learning; that would need a study with students over a semester.")]

    # ---- 8.9 performance
    b += [H2("8.9 Performance"),
          P(f"All main screens answer in milliseconds on the CPU. Uploading and processing one text note of about 2,700 words takes {F.INGEST['upload_and_process_ms']['median']} ms (median over {F.INGEST['materials']} files); "
            "reading a timetable from a PDF takes about 0.8 s and from an image about 2.7 s because of OCR."),
          TAB("API response time, populated account, 30 calls each (ms)", ["Endpoint", "Median", "p95"], latency_rows(), widths=[3.8, 0.9, 0.9], align=["l", "r", "r"], size=9)]

    # ---- 8.10 base paper
    b += [H2("8.10 Comparison with the base paper"),
          P("SAC-RAG [1] classifies each question as fact, definition or reasoning with a language model, chooses a retrieval strategy per type and compresses the retrieved context with a language model before answering. "
            "ALIP keeps the idea of adapting retrieval to the question's context but adapts by **academic scope** (topic, unit, subject) instead of question type, and compresses **extractively** instead of with a model."),
          TAB("ALIP v2 against SAC-RAG", ["Aspect", "SAC-RAG [1]", "ALIP v2"],
              [["Goal", "General multi-hop question answering", "Learning a student's own semester topic by topic"],
               ["Adaptation", "By question type (LLM classifier, 92.0 % accuracy)", "By academic scope: topic, unit, subject, semester"],
               ["Retrieval", "BM25 + dense (1,536-d) + BGE re-ranker", "TF-IDF 1-2 grams with scope boosts; dense not used"],
               ["Compression", "LLM compression: 38-58 % fewer tokens, 1-2 EM points lost", f"Extractive sentence selection (v1: {cm4['token_reduction_pct']:.1f} % fewer words, key recall {cm4['key_in_ctx']:.3f} -> {cm4['key_in_ans']:.3f})"],
               ["Data", "HotpotQA, 2WikiMultiHopQA, MuSiQue; 1,000 questions each", "36 notes articles, 72 questions; 8 syllabi; 6 timetables"],
               ["Metrics", "EM, F1, Recall@10, tokens, latency", "Hit@k, MRR, answer-key recall, refusals, parser P/R/F1, rule checks"],
               ["Headline", "HotpotQA EM 0.560 -> 0.611, Recall@10 0.787 -> 0.880", f"Subject scope Hit@4 {r3(sem['hit4'])} -> {r3(sub['hit4'])}; refusals 3/12 -> {tu['off_topic_refused']}/12"],
               ["Cost", "about 27.8 s per question (extra LLM calls)", f"{F.LAT2['POST /api/tutor/ask (topic)']['median']:.1f} ms per tutor answer on the CPU"]],
              widths=[1.1, 2.7, 2.7], align=["l", "l", "l"], size=8.5),
          P("**The datasets, models and metrics differ, so the numbers cannot be compared directly.** What carries over is the pattern: narrowing what is retrieved to the right context helps (the base paper by question type, "
            "ALIP by subject), and compression without a language model loses part of the answer. ALIP's contribution is not a better RAG score but the academic structure around retrieval: timetable, syllabus, topics, "
            "progress, revision and planning.")]

    # ---- 8.11 success / failure
    b += [H2("8.11 Success and failure cases"),
          H3("8.11.1 Where the system works well"),
          B(f"**Structure from messy documents.** UNIT - I lists, titles on the next line, hours in brackets, two courses in one file and a DOCX syllabus all gave the expected outline ({s['units_gold']}/{s['units_gold']} units).",
            f"**Timetables in five formats**, including an image read by OCR, with merged lab periods and 12-hour afternoon times ({t['correct']}/{t['gold_entries']} slots).",
            f"**Honest lessons.** {F.pct(L['grounding_fidelity'])} of offline lesson sentences are verbatim from the notes; a topic without notes gets an explicit \"nothing to teach from\" message and an upload box, not invented text.",
            f"**Fact questions** on the subject page: Hit@1 {sub['by_type']['fact']['hit1']:.3f}, Hit@4 {sub['by_type']['fact']['hit4']:.3f}.",
            "**Planning rules** hold in every random state, and every task carries the reason it was chosen."),
          H3("8.11.2 Where it fails or is weak"),
          B(f"**Off-topic questions that share a word with the notes** are still answered ({12 - tu['off_topic_refused']} of 12 on the subject page), e.g. \"What is the capital city of Australia?\" answered from notes on economic models.",
            f"**Definition questions**: Hit@1 only {sub['by_type']['definition']['hit1']:.3f} on the subject page; the defining sentence often uses different words from the question.",
            "**The offline tutor quotes, it does not explain.** A comparison question (\"difference between 2NF and 3NF\") returns relevant sentences, not a comparison.",
            f"**Short-answer questions** are missing for {F.LESSON['resources']['short_answer']['topics_with_none']} of 36 topics.",
            "**A course-title line** in a syllabus without unit headings was merged into the first topic.",
            "**The topic boost** does not improve rank one; it only raises recall at ten."),
          H3("8.11.3 Sample inputs and outputs"),
          TAB("Sample inputs and outputs (from the screens and the measurements)", ["Input", "Output"],
              [["DOCX timetable row \"Monday | CN | PE | BREAK | OS | DS | DS LAB\" with times 9.00-9.50 ... 1.30-4.00", "Six slots: Computer Networks 09:00-09:50, Professional Ethics 09:50-10:40, break 10:40-11:00, Operating Systems, Data Structures, Data Structures Lab 13:30-16:00 (lab)"],
               ["Syllabus line \"Normalization: Functional dependencies, 1NF, 2NF, 3NF, BCNF\"", "Topic \"Normalization\" with five subtopics"],
               ["Topic page (test suite notes): \"How many levels are there?\"", "\"Data abstraction has three levels: physical level, logical level and view level.\" - cited to the topic's notes file"],
               ["Subject page: \"How do I bake a chocolate cake?\"", "\"I couldn't find anything about this in your uploaded notes ...\" (refused)"],
               ["Topic marked understood on 1 Dec; reviews rated good, good, easy", "Next revisions 4 Dec, 11 Dec, 10 Jan"]],
              widths=[3.0, 3.6], align=["l", "l"], size=8.5)]

    # ---- 8.12 objectives
    b += [H2("8.12 Objectives against outcomes"),
          P("The table sets each objective of the project against what version 1 achieved and what the redesign achieves, with the measured basis. Objectives 1, 5 and 6 move to met, objective 3 improves, objective 4 stays "
            "partly met and objective 2 (semantic embeddings) is still not met."),
          TAB("Objectives: version 1 and version 2", ["No.", "Objective", "v1", "v2", "Basis (v2)"], objective_rows(),
              widths=[0.35, 1.9, 0.85, 0.95, 2.65], align=["c", "l", "c", "c", "l"], size=8),
          FIG(F.fig("fig_v1_v2_objectives.png"), "Status of the six objectives in version 1 and version 2", 4.59),
          H2("8.13 Limitations of the results"),
          N("Parser accuracy was measured on fixtures written or generated by the team; real college timetables and university syllabi were not collected, so the scores are an upper bound.",
            "The tutor's relevance thresholds were tuned on the same 72 + 12 questions that measure them.",
            "Answers were scored by answer-key strings, not by people, and the lessons' teaching quality was not rated.",
            "The language-model mode (lessons, tutor, parser fallback) was not measured because no API key was available.",
            "The planner and revision results check rules; there is no evidence yet that students learn more with them.",
            "The study history in the progress screens was simulated for the screenshots; all measured numbers come from the experiments, not from that history.")]
    return b
