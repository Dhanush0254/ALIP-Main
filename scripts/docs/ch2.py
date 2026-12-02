"""Chapter 2: Literature survey."""

from . import facts as F
from . import lit as L
from .blocks import B, H1, H2, H3, N, P, TAB

LIT_TABLE = L.LIT_TABLE


def blocks():
    sr = F.SRET
    tu = F.TUTOR
    syl = F.SYL
    return [
        H1("CHAPTER 2: LITERATURE SURVEY"),

        H2("2.1 Overview"),
        P("This chapter reviews the work on which the Adaptive Learning Intelligence Platform builds and against which it is judged. It analyses the batch "
          "base paper, SAC-RAG [1], in detail, then the two supporting papers kept in the batch folder: TutorLLM [2], which joins knowledge tracing with RAG, and "
          "an LLM-powered RAG assessment system for higher education [3]. Related work is grouped by theme - retrieval and RAG, adaptive retrieval and "
          "compression, RAG in education, learner modelling, spaced repetition, and document understanding - because the redesigned platform draws on each "
          "of them. The datasets and algorithms of this project are then described, and the chapter ends with the research gap."),
        P("A number is quoted from a paper only when it was read in the paper itself. Statements about works that [1] cites (Adaptive-RAG, LLMLingua, RECOMP, "
          "Self-RAG) repeat the description given in [1] and are marked as such. For the classic works on memory and tutoring [31]-[37] only their central "
          "idea is used, and for the batch-survey item [22] only its title and venue are known."),

        H2("2.2 Analysis of the Base Paper: SAC-RAG"),
        P("The batch documents name as base paper \"SAC-RAG: Semantic Adaptive Context Compression for Retrieval-Augmented Generation\" by Zhang, Yu, Huo and "
          "Su of Shenyang Ligong University, published in IEEE Access, volume 14, 2026 [1]. It studies how to make RAG both more accurate and cheaper for "
          "multi-hop question answering."),
        H3("Problem addressed"),
        P("Standard RAG applies one retrieval strategy to every question and passes all retrieved passages to the generator. The authors identify two "
          "weaknesses: different question types need different retrieval, and redundant retrieved text raises token consumption and can lower answer "
          "quality, a \"lost-in-retrieval\" effect related to the observation that models use information in the middle of long contexts poorly [12]. "
          "Earlier work optimises either retrieval (Adaptive-RAG [11], Self-RAG [14]) or compression (LLMLingua [10], RECOMP [15]), but not both in one framework [1]."),
        H3("Method"),
        P("SAC-RAG has five stages: question classification, type-specific retrieval, context compression, answer generation and evaluation. An LLM with a "
          "few-shot prompt classifies each question as Fact, Definition or Reasoning. The retrieval strategy then depends on the type:"),
        B("**Fact** questions use hybrid retrieval. The score of a candidate document is S = lambda x BM25(q, d) + (1 - lambda) x cos(e_q, e_d), where BM25 uses "
          "k1 = 1.5 and b = 0.75 and the dense vectors come from the text-embedding-3-small model (1,536 dimensions, stored in Milvus). Candidates are merged, "
          "de-duplicated and re-ranked with the bge-reranker-base cross-encoder, keeping the top 10.",
          "**Definition** questions use dense retrieval only, taking the top 8 documents.",
          "**Reasoning** questions are decomposed by an LLM into sub-questions, each retrieved in parallel (top 10 each), then merged and re-ranked."),
        P("All retrieved sets then pass through one LLM compression module that extracts evidence snippets, and the generator answers from the compressed "
          "context. Compression uses one prompt for every type; the type-specific retrieval changes what the compressor receives, so its effect differs by type [1]."),
        H3("Evaluation and reported results"),
        P("Four settings are compared on HotpotQA, 2WikiMultiHopQA and MuSiQue, with 1,000 questions per dataset, gpt-5-mini at temperature 0 and four metrics "
          "(Exact Match, F1, Recall@10 and average tokens): Naive RAG, Compress RAG, Adaptive RAG and SAC-RAG (both). Compression against Naive raises EM by "
          "1.2, 2.4 and 2.9 points and lowers tokens by 9-36%. Adaptive retrieval against Naive raises EM by 5.1, 3.3 and 4.2 points and Recall@10 by 2.5-9.3 "
          "points; on HotpotQA EM rises from 0.560 to 0.611 and Recall@10 from 0.787 to 0.880. SAC-RAG against Compress adds 2.3, 0.4 and 0.0 points of EM. "
          "Against Adaptive RAG, SAC-RAG cuts token consumption by 38-58% at a cost of one to two points of EM; its average of 1,087-1,918 tokens compares "
          "with 2,407-3,111 [1]."),
        P("The classifier agrees with manual labels on 92.0% of 300 sampled questions; 21 of its 24 errors label a reasoning question as factual. On reasoning "
          "questions of HotpotQA compression raises EM from 0.455 to 0.577, while on MuSiQue, where retrieval recall is low (0.42-0.48), it slightly lowers it. "
          "The reported F1 is 74.0 on HotpotQA, 66.4 on 2WikiMultiHopQA and 40.3 on MuSiQue. The system-level comparison with other RAG systems uses different "
          "backbone models, which the authors acknowledge [1]."),
        H3("What the paper leaves open"),
        B("**Cost in latency.** The extra LLM calls raise the time per question from about 9.6 s (Naive RAG) to 27.8 s on HotpotQA [1].",
          "**Benchmarks, not learners.** The paper does not consider a student's own documents, an academic structure, tutoring, progress or revision.",
          "**Dependence on LLMs and paid services.** Classification, decomposition and compression need an LLM, and retrieval needs a vector database and a "
          "reranker, none of which a student laptop offers by default."),
        TAB("SAC-RAG components and their counterpart in ALIP version 2", ["SAC-RAG component [1]", "In ALIP (version 2)", "Status"],
            [["LLM question classifier (Fact / Definition / Reasoning)", "None. Retrieval adapts to the academic scope of the question (topic, unit, subject) "
              "instead of its type; type is used only to analyse results (Chapter 8).", "Replaced by scope adaptation"],
             ["Hybrid BM25 + dense retrieval with reranking; dense-only retrieval; sub-question decomposition",
              "TF-IDF (1-2 grams, sublinear tf) within the current subject, boosted for the current topic and unit; widening to other subjects only with a "
              "stronger match. BM25 and dense retrieval were measured in version 1 only.", "Not implemented"],
             ["LLM context compression", "Scope narrows the candidate passages; extractive selection of sentences for lessons and answers. An optional LLM "
              "mode exists (not measured).", "Partly (extractive)"],
             ["Evaluation with EM, F1, Recall@10 and tokens", "Hit@k and MRR by scope, answer-key recall, abstention, lesson grounding, parser accuracy and "
              "planner invariants on the project's own data.", "Own protocol"]],
            widths=[2.2, 3.3, 1.2], align=["l", "l", "l"], size=9.5),
        P(L.BASE_PAPER_RELATION + " The project therefore inherits the paper's central argument - that the context given to the answer step should be "
          "chosen deliberately rather than uniformly - and applies it to learning, where the strongest signal about a question is the topic the student is studying."),

        H2("2.3 Analysis of the Supporting Papers"),
        H3("TutorLLM: knowledge tracing and RAG for personalised learning"),
        P("Li et al. [2] observe that LLMs hallucinate and lack personalisation, while educational recommenders based on knowledge tracing (KT) personalise but "
          "cannot answer free-form questions. TutorLLM combines a KT model (MLFBK) that tracks the student's learning state, a scraper that collects the text of "
          "the online course page being studied, and a GPT-4 RAG module that uses both to answer and to recommend study material. It was implemented as a "
          "browser plug-in and evaluated in a two-week crossover study with 30 undergraduates in an online linear-algebra course; the paper reports a 10% "
          "improvement in user satisfaction (System Usability Scale) and a 5% increase in quiz scores compared with a general LLM alone [2]."),
        P("TutorLLM is the closest work in aim. It differs in two ways that matter for this project. Its knowledge base is the course web page, not the "
          "student's own syllabus and notes; and its personalisation needs a trained KT network and interaction logs that a single student's semester does not "
          "supply. ALIP instead keeps an explicit, inspectable learning state per topic (five states and their signals) that the student can correct, and "
          "uses it with exam dates and revision due dates to plan."),
        H3("LLM-powered assessment RAG for higher education"),
        P("Vatankhah Barenji, Salimi and Khoshgoftar [3] build an agentic assessment system on RAG for large university courses. A language model retrieves "
          "rubric criteria, exemplar essays and instructor feedback from a vector store to produce grades and formative comments. On 701 student essays the "
          "authors report 94-99% agreement with human evaluators, a Pearson correlation of 0.89 with instructor scores and a mean absolute error of 2.94 "
          "percentage points [3]. The work shows that grounding model output in curated course material is accepted practice; it grades against a rubric and "
          "does not organise or tutor from a student's own notes."),

        H2("2.4 Related Work"),
        H3("2.4.1 Retrieval-augmented generation and retrieval functions"),
        P("Retrieval-augmented generation was introduced by Lewis et al. to give a generator access to an external knowledge store and so reduce hallucination "
          "[4]; surveys describe the many variants since [27], including retrieval interleaved with generation [23], retrieval for black-box models [24] and "
          "few-shot retrieval-augmented models [30]. Karpukhin et al. train a dual-encoder for passage retrieval and report 9-19 points higher top-20 accuracy "
          "than a strong BM25 baseline on open-domain QA [5]. Lexical functions remain competitive and cheap: TF-IDF weights terms by their frequency in a "
          "text and rarity across the collection [7], and BM25 adds term-frequency saturation and length normalisation [6]. Latent semantic analysis projects "
          "TF-IDF vectors into a low-dimensional space [8], and embedding models such as the BGE family give dense vectors without task-specific training [9]."),
        H3("2.4.2 Adaptive retrieval and context compression"),
        P("As described in [1], Adaptive-RAG [11] chooses between no retrieval, single-step and multi-step retrieval according to question complexity, and "
          "Self-RAG [14] lets the model decide when to retrieve by self-reflection. LLMLingua [10] and its successors [25], [26] compress the retrieved text with "
          "a small language model, and RECOMP [15] treats compression as summarisation. Long inputs are not free: models use relevant information less well "
          "when it sits in the middle of a long context [12]. SAC-RAG [1] combines adaptation and compression. ALIP adapts by academic scope and keeps "
          "compression extractive: it keeps whole sentences of the student's notes and adds no words."),
        H3("2.4.3 RAG in education"),
        P("Beyond [2] and [3], the batch survey lists four applications of RAG in education. Kaczmarek et al. [19] optimise a RAG pipeline (query rephraser, "
          "improved retrieval and reranker) for medical explanations used in spaced-repetition learning and report that the number of relevant documents in "
          "the top 10 rose from 4.59 to 6.83 on average. Gokhman et al. [20] build a vision-language RAG teaching platform for machine-learning courses; the "
          "abstract gives no numeric result. Eleuterio et al. [21] scrape a national financial-education portal into a knowledge base behind a RAG chatbot "
          "API. The fifth item [22], on student-designed resources for the Lean theorem prover with ChatGPT and RAG, could be verified only by title, year and "
          "venue; nothing is quoted from it. Each of these grounds answers in a curated, fixed source; none starts from the individual student's syllabus "
          "and notes or organises a semester."),
        H3("2.4.4 Learner modelling and intelligent tutoring"),
        P("Intelligent tutoring systems adapt instruction to the learner's state; VanLehn's review finds step-based tutoring systems nearly as effective as human "
          "tutors [36]. Knowledge tracing estimates the probability that a learner has mastered each skill from the sequence of answers, with Bayesian models "
          "[17] and recurrent networks [37]. These models need many logged attempts per skill and a skill map built by experts. A B.Tech student's semester "
          "yields a handful of practice attempts per topic, so ALIP records explicit states and signals (opens, visible study time, explanations read, doubts, "
          "revisions, practice scores) and lets the student set the state, rather than inferring mastery statistically."),
        H3("2.4.5 Spaced repetition and revision scheduling"),
        P("Ebbinghaus's experiments showed that retention decays quickly after learning [31]. Pimsleur proposed a memory schedule of graduated intervals [32], "
          "Leitner a card-box system in which correctly recalled cards move to boxes reviewed less often [33], and Wozniak the SM-2 algorithm that adapts each "
          "item's interval with an ease factor and a recall grade [34]. A meta-analysis of distributed practice confirms that spacing reviews improves "
          "long-term recall [35]. These schedules act on flashcards. ALIP applies the idea to syllabus topics: a topic marked understood is scheduled for "
          "revision after the first interval of a configurable ladder (default 1, 3, 7, 14 and 30 days), and the student's again / hard / good / easy rating "
          "moves it along the ladder, in the spirit of SM-2 but with a fixed, explainable ladder instead of a per-item ease factor."),
        H3("2.4.6 Document understanding and OCR"),
        P("Turning a timetable or syllabus into structure is a document-understanding task. Printed PDFs carry a text layer and often table geometry; scans "
          "and photos need optical character recognition. ALIP uses PyMuPDF for text and table detection and RapidOCR, an ONNX packaging of the PP-OCR models "
          "[38], for images, then applies layout rules that are specific to Indian B.Tech documents (roman unit numbers, merged lab periods, legend tables). "
          "No published dataset of college timetables or syllabi was found, so the parsers were evaluated on the team's own fixtures (Section 2.5)."),
        TAB("Comparison of the surveyed work", ["Work", "Approach", "Data", "Reported result", "Limitation"], [list(r) for r in LIT_TABLE],
            widths=[1.0, 1.6, 1.15, 1.35, 1.2], align=["l", "l", "l", "l", "l"], size=8),
        P("The numbers in the table are those stated by each paper; they come from different data and are not a league table."),

        H2("2.5 Datasets and Algorithms Used in This Project"),
        P("A student's own notes are personal and no real syllabus or timetable was released for this work, so three evaluation sets were built."),
        B(f"**Notes corpus.** Six subjects (Data Structures, Operating Systems, Database Systems, Computer Networks, Machine Learning, Algorithms) of six "
          f"English Wikipedia articles each [18], {F.CORPUS['words']:,} words. In version 2 each article is uploaded as the notes of its own topic (36 topics), "
          f"giving {F.INGEST['chunks']} passages of {F.INGEST['mean_chunk_words']:.0f} words on average. {F.CORPUS['questions']} questions were written by hand, "
          f"24 each of fact, definition and reasoning type (the taxonomy of [1]), each with a gold evidence sentence copied from the notes; "
          f"{F.CORPUS['off_topic_questions']} off-topic questions test abstention.",
          f"**Syllabus fixtures.** {syl['fixtures']} syllabi written by the team in common B.Tech layouts, with {syl['units_gold']} units, "
          f"{syl['items_micro']['gold']} topic and subtopic items and {syl['hierarchy_micro']['gold_pairs']} topic-subtopic pairs labelled by hand.",
          f"**Timetable fixtures.** {F.TT['cases']} timetables generated with known answers ({F.TT['gold_entries']} class slots) as DOCX, text, ruled PDF and "
          "PNG image, including a 12-hour layout, days as columns, a legend table and a lab spanning merged periods."),
        TAB("Algorithms used in the delivered system", ["Algorithm", "Role in ALIP version 2", "Source"], [
            ["TF-IDF (1-2 grams, sublinear tf, English stop words); cosine similarity", "Retriever over the current subject's notes; ranks lesson and answer sentences; key terms", "[7], [16]"],
            ["Scope boost (topic 0.6, subtopic 0.5, unit 0.25, subject 0.08) and relevance thresholds (0.10 / 0.05 / 0.15)", "Prefers the current topic's notes; refuses off-topic questions", "this work"],
            ["Sentence- and line-aware chunking (~170 words, whole-sentence overlap up to 35 words)", "Splits notes into retrievable passages without crossing pages", "this work"],
            ["Rule-based timetable and syllabus parsers; PyMuPDF table detection; RapidOCR (PP-OCR)", "Draft structure for the review screens", "[38]"],
            ["Pattern-based extractive lesson builder (definition, steps, examples, applications)", "Offline lessons at six levels and learning resources", "-"],
            ["Spaced-revision ladder with again / hard / good / easy", "Revision schedule per topic", "[32]-[35]"],
            ["Weighted priority score with exam urgency and a minutes budget", "Daily plan with reasons", "-"],
        ], widths=[2.6, 3.1, 1.0], align=["l", "l", "c"], size=9.5),

        H2("2.6 Strengths and Limitations of the Surveyed Approaches"),
        TAB("Approach families compared", ["Family", "Strengths", "Limitations for this project's goals"], [
            ["Adaptive retrieval and LLM compression [1], [10], [11], [15]", "Large token savings for a small loss of accuracy; modular", "Several LLM calls, vector database and reranker; evaluated on benchmarks, not notes"],
            ["Dense retrieval [5], [9]", "Matches meaning beyond shared words", "Needs an embedding model and storage"],
            ["Lexical retrieval [6], [7]", "Cheap, offline, transparent, strong on exact terms", "Misses paraphrases; chance word overlap with off-topic questions"],
            ["RAG with learner modelling [2]; knowledge tracing [17], [37]", "Personalised recommendations; validated models", "Need interaction logs and trained models; one course"],
            ["RAG for assessment [3]", "High agreement with human graders at scale", "Grades against a rubric; needs an instructor-built knowledge base"],
            ["Spaced repetition [32]-[35]", "Strong evidence for long-term recall; simple schedules", "Designed for flashcards; not linked to a syllabus, notes or exams"],
        ], widths=[1.9, 2.1, 2.7], align=["l", "l", "l"], size=9.5),
        P("Grounding generation in retrieved text reduces hallucination and allows citation [4]. Across the field, evaluation relies on benchmarks or one "
          "course, with LLM judges or small samples, and the pieces a student needs - structure from the syllabus, grounding in personal notes, progress, "
          "revision and planning - are studied apart."),

        H2("2.7 Research Gap"),
        P("The base paper [1] improves the retrieve-and-compress step of RAG but is evaluated only on question-answering benchmarks. TutorLLM [2] personalises "
          "but needs interaction logs and a trained knowledge-tracing model. The assessment system [3] works from instructor-supplied rubrics. Spaced-repetition "
          "systems [33], [34] schedule flashcards, not syllabus topics. " + L.GAP_BATCH + " The points still open are:"),
        N("Building the student's academic structure (semester, subjects, units, topics) from the timetable and syllabus they already have, with a review step.",
          "Attaching personal notes to that structure and teaching each topic from them, with the source shown and a refusal when the notes are silent.",
          "Tracking progress per topic honestly and scheduling revision with a spaced schedule tied to exams.",
          "Deciding what to study each day from that state, with reasons the student can read.",
          "A measured account of what cheap, offline components achieve on these tasks."),
        P("Version 1 of this project addressed only the second point, and its evaluation showed it doing so imperfectly (Chapter 1). Version 2 addresses all "
          f"five. It does not close the retrieval-quality gap to the base paper: subject-scoped TF-IDF reaches Hit@4 {sr['subject']['hit4']:.3f} on the notes "
          f"corpus, the tutor still answers {tu['off_topic_questions'] - tu['off_topic_refused']} of {tu['off_topic_questions']} off-topic questions, and no "
          "learned embedding or LLM compression is shipped. Chapter 8 reports these results and Chapter 9 states them again as limitations."),
    ]
