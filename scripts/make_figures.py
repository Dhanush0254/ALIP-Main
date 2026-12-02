"""
Result charts (150 dpi PNG): v1 baseline from experiments/results.json, v2 (redesign) from experiments/results_v2.json.

    python scripts\\make_figures.py      # system Python with matplotlib; writes docs/figures/*.png
"""
import json
import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXP = os.path.join(ROOT, "experiments")
OUT = os.path.join(ROOT, "docs", "figures")
os.makedirs(OUT, exist_ok=True)

R = json.load(open(os.path.join(EXP, "results.json"), encoding="utf-8"))
V2 = json.load(open(os.path.join(EXP, "results_v2.json"), encoding="utf-8"))

INK, GRID = "#1f2937", "#d9dde5"
C = {"violet": "#2f5bd3", "cyan": "#0f8a7e", "green": "#13804d", "amber": "#b26a00", "rose": "#c8283d", "slate": "#8b95a7"}
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9, "axes.edgecolor": INK, "axes.labelcolor": INK,
                     "xtick.color": INK, "ytick.color": INK, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6, "axes.axisbelow": True,
                     "figure.dpi": 150, "savefig.dpi": 150, "savefig.bbox": "tight"})

NAMES = {"tfidf_shipped (1-2gram)": "TF-IDF (shipped)", "tfidf_unigram": "TF-IDF unigram", "bm25": "BM25",
         "tfidf_lsa200": "TF-IDF + LSA", "hybrid_bm25_lsa": "BM25 + LSA", "dense_bge_small": "Dense (BGE-small)",
         "hybrid_bm25_dense": "BM25 + dense"}


def save(fig, name):
    fig.savefig(os.path.join(OUT, name))
    plt.close(fig)
    print("wrote", name)


# 1. retrieval methods ------------------------------------------------------
ret = R["retrieval"]
keys = list(NAMES)
fig, ax = plt.subplots(figsize=(7.2, 3.3))
x = np.arange(len(keys))
w = 0.26
for i, (lab, getter, col) in enumerate([("Hit@1", lambda v: v["hit"]["1"], C["violet"]), ("Hit@4", lambda v: v["hit"]["4"], C["cyan"]),
                                       ("MRR@10", lambda v: v["mrr10"], C["amber"])]):
    vals = [getter(ret[k]) for k in keys]
    b = ax.bar(x + (i - 1) * w, vals, w, label=lab, color=col)
    for rect, v in zip(b, vals):
        ax.text(rect.get_x() + rect.get_width() / 2, v + 0.012, f"{v:.2f}", ha="center", fontsize=6.5, color=INK)
ax.set_xticks(x)
ax.set_xticklabels([NAMES[k] for k in keys], rotation=18, ha="right")
ax.set_ylim(0, 1.05)
ax.set_ylabel("score (72 questions)")
ax.legend(ncol=3, frameon=False, loc="upper left")
ax.set_title("Retrieval quality of seven retrievers on the same 672 chunks", fontsize=9.5, color=INK)
save(fig, "fig_retrieval_methods.png")

# 2. hit@k curves -----------------------------------------------------------
fig, ax = plt.subplots(figsize=(5.6, 3.3))
ks = list(range(1, 11))
for k, col, ls in [("tfidf_shipped (1-2gram)", C["violet"], "-"), ("bm25", C["green"], "-"), ("dense_bge_small", C["rose"], "--"),
                   ("hybrid_bm25_dense", C["cyan"], "-")]:
    ax.plot(ks, [ret[k]["hit"][str(i)] for i in ks], ls, color=col, marker="o", ms=3.5, lw=1.8, label=NAMES[k])
ax.axvline(4, color=C["slate"], lw=0.9, ls=":")
ax.text(4.1, 0.37, "top_k = 4 (default)", fontsize=7.5, color=C["slate"])
ax.set_xlabel("k (chunks returned)")
ax.set_ylabel("Hit@k")
ax.set_ylim(0.3, 1.02)
ax.set_xticks(ks)
ax.legend(frameon=False, loc="lower right", fontsize=8)
save(fig, "fig_hit_at_k.png")

# 4. chunk size -------------------------------------------------------------
cs = R["chunk_sizes"]
labels = list(cs)
fig, ax = plt.subplots(figsize=(5.8, 3.2))
ax.plot(labels, [cs[k]["hit4"] for k in labels], marker="o", color=C["cyan"], lw=1.9, label="Hit@4")
ax.plot(labels, [cs[k]["hit1"] for k in labels], marker="o", color=C["violet"], lw=1.9, label="Hit@1")
ax.plot(labels, [cs[k]["mrr10"] for k in labels], marker="o", color=C["amber"], lw=1.9, label="MRR@10")
ax.set_xlabel("chunk size / overlap (words)")
ax.set_ylabel("score")
ax.set_ylim(0.2, 1.02)
ax2 = ax.twinx()
ax2.bar(labels, [cs[k]["chunks"] for k in labels], 0.45, color=C["slate"], alpha=0.22)
ax2.set_ylabel("chunks in index", color=C["slate"])
ax2.grid(False)
ax2.spines["right"].set_visible(True)
ax.legend(frameon=False, loc="lower right", fontsize=8)
save(fig, "fig_chunk_size.png")

# 5. compression trade-off --------------------------------------------------
cp = R["compression"]
kk = ["1", "2", "4", "6", "8"]
fig, ax = plt.subplots(figsize=(6.0, 3.3))
ax.plot(kk, [cp[k]["key_in_ctx"] for k in kk], marker="o", color=C["cyan"], lw=2, label="answer key in full retrieved chunks")
ax.plot(kk, [cp[k]["key_in_ans"] for k in kk], marker="o", color=C["violet"], lw=2, label="answer key in extractive answer")
ax.set_xlabel("chunks retrieved (top_k)")
ax.set_ylabel("answer-key recall")
ax.set_ylim(0.3, 1.02)
ax2 = ax.twinx()
ax2.plot(kk, [cp[k]["token_reduction_pct"] for k in kk], marker="s", ls="--", color=C["amber"], lw=1.6, label="words removed (%)")
ax2.set_ylabel("words removed (%)", color=C["amber"])
ax2.set_ylim(0, 100)
ax2.grid(False)
ax2.spines["right"].set_visible(True)
h1, l1 = ax.get_legend_handles_labels()
h2, l2 = ax2.get_legend_handles_labels()
ax.legend(h1 + h2, l1 + l2, frameon=False, fontsize=7.5, loc="lower right")
save(fig, "fig_compression.png")

# 7. scaling ----------------------------------------------------------------
sc = R["scaling"]
fig, ax = plt.subplots(figsize=(5.8, 3.2))
xs = [s["chunks"] for s in sc]
ax.plot(xs, [s["retrieve_ms_median"] for s in sc], marker="o", color=C["violet"], lw=1.9, label="retrieve, median")
ax.plot(xs, [s["answer_ms_median"] for s in sc], marker="o", color=C["cyan"], lw=1.9, label="retrieve + extractive answer, median")
ax.plot(xs, [s["index_build_ms"] for s in sc], marker="s", color=C["amber"], lw=1.9, label="index rebuild (once per upload/delete)")
ax.set_xscale("log", base=2)
ax.set_xticks(xs)
ax.set_xticklabels([f"{x:,}" for x in xs])
ax.set_xlabel("chunks in the user's index (about 180 words each)")
ax.set_ylabel("milliseconds")
ax.legend(frameon=False, fontsize=7.8, loc="upper left")
save(fig, "fig_scaling.png")

# 9. heading formats --------------------------------------------------------
hf = R["document_analysis"]["heading_formats"]
fig, ax = plt.subplots(figsize=(5.8, 3.0))
labs = list(hf)
vals = [hf[k]["units_found"] for k in labs]
ax.bar(range(len(labs)), vals, color=[C["green"] if v == 5 else C["rose"] for v in vals])
ax.set_xticks(range(len(labs)))
ax.set_xticklabels(labs, rotation=20, ha="right")
ax.set_ylabel("units found (of 5)")
ax.set_ylim(0, 5.6)
for i, v in enumerate(vals):
    ax.text(i, v + 0.1, str(v), ha="center", fontsize=8)
save(fig, "fig_heading_formats.png")


# =============================================================== v2 (redesign)
BLUE, TEAL, AMBER, GREY_ = "#2f5bd3", "#0f8a7e", "#b26a00", "#8b95a7"

# v2-1 syllabus parser vs v1 heading detector, per fixture -------------------
fx = V2["syllabus"]["fixtures"]
names = [f["fixture"].replace("_", " ") for f in fx]
fig, axes = plt.subplots(1, 2, figsize=(7.6, 3.4), gridspec_kw={"width_ratios": [1.25, 1]})
y = np.arange(len(fx))
axes[0].barh(y - 0.2, [f["units_found"] for f in fx], 0.38, color=TEAL, label="v2 units found")
axes[0].barh(y + 0.2, [f["v1_unit_headings_recognised"] for f in fx], 0.38, color=GREY_, label="v1 headings recognised")
axes[0].scatter([f["units_gold"] for f in fx], y, marker="|", s=160, color=INK, zorder=3, label="units in the file")
axes[0].set_yticks(y)
axes[0].set_yticklabels(names, fontsize=7.2)
axes[0].invert_yaxis()
axes[0].set_xlabel("units")
axes[0].legend(frameon=False, fontsize=7, loc="upper center", bbox_to_anchor=(0.5, -0.17), ncol=3)
axes[1].barh(y, [f["item_f1"] for f in fx], 0.55, color=BLUE)
for yy, f in zip(y, fx):
    axes[1].text(f["item_f1"] + 0.01, yy, f"{f['item_f1']:.2f}", va="center", fontsize=7)
axes[1].set_yticks(y)
axes[1].set_yticklabels([])
axes[1].invert_yaxis()
axes[1].set_xlim(0, 1.15)
axes[1].set_xlabel("topic + subtopic F1")
sm = V2["syllabus"]["summary"]
fig.suptitle(f"Syllabus parser on {sm['fixtures']} hand-labelled syllabi: {sm['units_gold']} units, item F1 {sm['items_micro']['f1']:.3f}",
             fontsize=9.5, color=INK)
save(fig, "fig_v2_syllabus.png")

# v2-2 timetable --------------------------------------------------------------
cs = V2["timetable"]["cases"]
fig, axes = plt.subplots(1, 2, figsize=(7.6, 3.0))
labs = [c["case"].replace("_", " ") for c in cs]
y = np.arange(len(cs))
axes[0].barh(y - 0.2, [c["precision"] for c in cs], 0.38, color=BLUE, label="precision")
axes[0].barh(y + 0.2, [c["recall"] for c in cs], 0.38, color=TEAL, label="recall")
axes[0].set_yticks(y)
axes[0].set_yticklabels([f"{l} ({c['gold_entries']})" for l, c in zip(labs, cs)], fontsize=7)
axes[0].invert_yaxis()
axes[0].set_xlim(0, 1.0)
axes[0].legend(frameon=False, fontsize=7, loc="upper center", bbox_to_anchor=(0.5, -0.2), ncol=2)
axes[0].set_xlabel("score (gold slot count in brackets)")
axes[1].barh(y, [c["parse_ms"] for c in cs], color=AMBER)
axes[1].set_xscale("log")
axes[1].set_yticks(y)
axes[1].set_yticklabels([c["method"] for c in cs], fontsize=7)
axes[1].invert_yaxis()
axes[1].set_xlabel("parse time, ms (log)")
for yy, c in zip(y, cs):
    axes[1].text(c["parse_ms"] * 1.1, yy, f"{c['parse_ms']:.1f}", va="center", fontsize=7)
ts = V2["timetable"]["summary"]
fig.suptitle(f"Timetable extraction: {ts['correct']} of {ts['gold_entries']} slots correct on {ts['cases']} generated timetables", fontsize=9.5, color=INK)
fig.tight_layout()
save(fig, "fig_v2_timetable.png")

# v2-3 scoped retrieval -----------------------------------------------------
sr = V2["scoped_retrieval"]
v1 = R["retrieval"]["tfidf_shipped (1-2gram)"]
groups = [("v1 (whole corpus)", {"hit1": v1["hit"]["1"], "hit4": v1["hit"]["4"], "hit10": v1["hit"]["10"], "mrr10": v1["mrr10"]}, GREY_),
          ("v2 semester (no context)", sr["semester"], "#7c95dc"), ("v2 subject page", sr["subject"], BLUE), ("v2 topic page", sr["topic"], TEAL)]
metrics = [("hit1", "Hit@1"), ("hit4", "Hit@4"), ("hit10", "Hit@10"), ("mrr10", "MRR@10")]
fig, ax = plt.subplots(figsize=(7.0, 3.2))
x = np.arange(len(metrics))
w = 0.2
for i, (lab, d, col) in enumerate(groups):
    vals = [d[m] for m, _ in metrics]
    b = ax.bar(x + (i - 1.5) * w, vals, w, color=col, label=lab)
    for rect, v in zip(b, vals):
        ax.text(rect.get_x() + rect.get_width() / 2, v + 0.012, f"{v:.2f}", ha="center", fontsize=6.3)
ax.set_xticks(x)
ax.set_xticklabels([m[1] for m in metrics])
ax.set_ylim(0, 1.15)
ax.set_ylabel(f"score ({sr['questions']} questions)")
ax.legend(frameon=False, fontsize=7.2, ncol=2, loc="upper left")
save(fig, "fig_v2_scoped_retrieval.png")

# v2-4 by question type -----------------------------------------------------
types = ["fact", "definition", "reasoning"]
fig, axes = plt.subplots(1, 2, figsize=(7.2, 3.0), sharey=True)
for ax, metric, ttl in zip(axes, ["hit1", "hit4"], ["Hit@1", "Hit@4"]):
    for i, (k, col) in enumerate([("semester", "#7c95dc"), ("subject", BLUE), ("topic", TEAL)]):
        vals = [sr[k]["by_type"][t][metric] for t in types]
        b = ax.bar(np.arange(3) + (i - 1) * 0.26, vals, 0.26, color=col, label=f"{k} scope")
        for rect, v in zip(b, vals):
            ax.text(rect.get_x() + rect.get_width() / 2, v + 0.012, f"{v:.2f}", ha="center", fontsize=6.3)
    ax.set_xticks(range(3))
    ax.set_xticklabels([t.capitalize() + "\n(24 questions)" for t in types])
    ax.set_title(ttl, fontsize=9.5)
    ax.set_ylim(0, 1.15)
axes[0].set_ylabel("score")
axes[0].legend(frameon=False, fontsize=7, loc="upper right")
save(fig, "fig_v2_by_type.png")

# v2-5 abstention -----------------------------------------------------------
tu = V2["tutor"]
fig, axes = plt.subplots(1, 2, figsize=(7.4, 3.0))
labs = ["v1", "v2 subject\npage", "v2 topic\npage"]
vals = [tu["v1_off_topic_refused"], tu["off_topic_refused"], tu["off_topic_refused_topic_page"]]
axes[0].bar(labs, vals, color=[GREY_, BLUE, TEAL])
for i, v in enumerate(vals):
    axes[0].text(i, v + 0.15, f"{v}/{tu['off_topic_questions']}", ha="center", fontsize=8)
axes[0].set_ylim(0, tu["off_topic_questions"] + 1)
axes[0].set_title("Off-topic questions refused", fontsize=9)
answered = tu["in_scope_questions"] - tu["in_scope_refused"]
keys_ = [("answered", answered / tu["in_scope_questions"]), ("key in answer\n(topic page)", tu["answer_key_in_answer_topic_page"]),
         ("key in answer\n(subject page)", tu["answer_key_in_answer_subject_page"])]
axes[1].bar([k for k, _ in keys_], [v for _, v in keys_], color=[TEAL, BLUE, BLUE])
for i, (_, v) in enumerate(keys_):
    axes[1].text(i, v + 0.02, f"{v:.2f}", ha="center", fontsize=8)
axes[1].set_ylim(0, 1.12)
axes[1].set_title(f"In-scope questions ({tu['in_scope_questions']}), offline tutor", fontsize=9)
axes[1].tick_params(axis="x", labelsize=7.5)
fig.tight_layout()
save(fig, "fig_v2_abstention.png")

# v2-6 grounding ------------------------------------------------------------
ls_ = V2["lessons"]
tot = ls_["note_sentences_checked"]
own = ls_["note_sentences_from_the_topic_own_notes"]
subj = ls_["note_sentences_found_verbatim_in_subject_notes"]
parts = [("from this topic's notes", own, TEAL), ("from other notes of the same subject", subj - own, BLUE), ("not verbatim (shortened)", tot - subj, AMBER)]
fig, ax = plt.subplots(figsize=(6.6, 1.5))
left = 0
for lab, v, col in parts:
    ax.barh([0], [v], 0.5, left=left, color=col, label=f"{lab}: {v} ({100 * v / tot:.1f}%)")
    left += v
ax.set_xlim(0, tot)
ax.set_yticks([])
ax.set_xlabel(f"lesson sentences checked ({tot}, from {ls_['lessons_built']} lessons)")
ax.grid(False)
ax.legend(frameon=False, fontsize=7.2, loc="upper center", bbox_to_anchor=(0.5, -0.75), ncol=1)
ax.set_title(f"Offline lessons: {100 * ls_['grounding_fidelity']:.1f}% of sentences verbatim from the student's notes", fontsize=9)
save(fig, "fig_v2_grounding.png")

# v2-7 lesson sections per level --------------------------------------------
sec = ls_["mean_sections_by_level"]
fig, ax = plt.subplots(figsize=(5.8, 2.8))
labs = list(sec)
ax.bar(labs, [sec[k] for k in labs], color=BLUE)
for i, k in enumerate(labs):
    ax.text(i, sec[k] + 0.12, f"{sec[k]:.1f}", ha="center", fontsize=8)
ax.set_ylabel("mean sections per lesson")
ax.set_ylim(0, max(sec.values()) + 1.2)
ax.set_title(f"Lesson sections by explanation level ({ls_['topics']} topics)", fontsize=9)
save(fig, "fig_v2_lesson_sections.png")

# v2-8 planner invariants ---------------------------------------------------
ck = V2["planner"]["checks"]
rows = [("within daily budget", ck["within_budget"], ck["plans"]), ("<= max tasks", ck["within_max_tasks"], ck["plans"]),
        ("<= 2 tasks per subject", ck["per_subject_cap"], ck["plans"]), ("0-minute day -> no tasks", ck["empty_when_budget_zero"], ck["zero_budget_cases"]),
        ("confused topic first", ck["confused_first"], ck["confused_cases"]), ("exam subject first", ck["exam_subject_first"], ck["exam_cases"])]
fig, ax = plt.subplots(figsize=(6.2, 2.8))
y = np.arange(len(rows))
ax.barh(y, [a / b for _, a, b in rows], color=TEAL)
for yy, (_, a, b) in zip(y, rows):
    ax.text(a / b + 0.01, yy, f"{a}/{b}", va="center", fontsize=7.5)
ax.set_yticks(y)
ax.set_yticklabels([r[0] for r in rows])
ax.invert_yaxis()
ax.set_xlim(0, 1.2)
ax.set_xlabel(f"share of random learning states ({ck['plans']} plans)")
save(fig, "fig_v2_planner_checks.png")

# v2-9 latency --------------------------------------------------------------
lat = V2["latency"]
items = sorted(lat.items(), key=lambda kv: kv[1]["median"])
fig, ax = plt.subplots(figsize=(6.4, 3.3))
y = np.arange(len(items))
ax.barh(y, [v["median"] for _, v in items], color=BLUE, label="median")
ax.scatter([v["p95"] for _, v in items], y, color=AMBER, zorder=3, s=20, label="95th percentile")
for yy, (_, v) in zip(y, items):
    ax.text(v["p95"] + 0.4, yy, f"{v['median']:.1f}", va="center", fontsize=7)
ax.set_yticks(y)
ax.set_yticklabels([k for k, _ in items], fontsize=7)
ax.set_xlabel("milliseconds (in-process, 6 subjects, 36 topics, 753 chunks, 30 calls)")
ax.legend(frameon=False, fontsize=7.5, loc="lower right")
save(fig, "fig_v2_latency.png")

# v2-10 objectives v1 vs v2 (statuses as stated in docs/REPORT_FACTS.md, section 1) ---
OBJ = [("1 Ingest syllabi, extract units/topics", "PARTLY", "MET"), ("2 Semantic (embedding) search", "NOT MET", "NOT MET"),
       ("3 QA strictly from notes, cited", "MET", "MET"), ("4 Context compression", "PARTLY", "PARTLY"),
       ("5 Roadmaps and revision schedules", "PARTLY", "MET"), ("6 Coverage / velocity dashboard", "PARTLY", "MET")]
SC = {"NOT MET": ("#f6d9dd", C["rose"]), "PARTLY": ("#fcefd3", AMBER), "MET": ("#dcefe4", C["green"])}
fig, ax = plt.subplots(figsize=(6.6, 2.9))
ax.axis("off")
ax.set_xlim(0, 10)
ax.set_ylim(0, len(OBJ) + 1)
ax.text(6.4, len(OBJ) + 0.4, "v1 (Oct 2026)", ha="center", fontsize=8.5, fontweight="bold", color=INK)
ax.text(8.6, len(OBJ) + 0.4, "v2 (redesign)", ha="center", fontsize=8.5, fontweight="bold", color=INK)
for i, (name, a, b) in enumerate(OBJ):
    yy = len(OBJ) - i - 0.3
    ax.text(0.1, yy, name, va="center", fontsize=8, color=INK)
    for xc, st in ((6.4, a), (8.6, b)):
        fc, ec = SC[st]
        ax.add_patch(plt.Rectangle((xc - 0.95, yy - 0.33), 1.9, 0.66, fc=fc, ec=ec, lw=1))
        ax.text(xc, yy, st, ha="center", va="center", fontsize=7.6, color=ec, fontweight="bold")
ax.set_title("Batch objectives before and after the redesign (objective 3: abstention also improved)", fontsize=9)
save(fig, "fig_v1_v2_objectives.png")
