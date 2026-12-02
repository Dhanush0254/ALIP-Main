"""Chapter 7: System Testing (version 2)."""

from . import facts as F
from .blocks import B, FIG, H1, H2, H3, N, P, TAB


def blocks():
    T = F.TESTS
    tf = F.TEST_FILES
    passed = T["tests"] - T["failures"] - T["errors"] - T["skipped"]
    v1_unit = tf["test_text_extraction.py"] + tf["test_rag_engine.py"] + tf["test_quiz_generator.py"]
    b = [H1("CHAPTER 7: SYSTEM TESTING")]

    # 7.1
    b += [H2("7.1 Testing strategy"),
          P(f"Testing has six layers: functions tested directly with `pytest`; every API endpoint called through FastAPI's `TestClient` against a temporary SQLite database and upload folder (the suite never touches "
            "`instance/app.db`, and the language model is switched off so the offline engines are tested deterministically); a security group; a cross-user isolation test; an end-to-end smoke test against a running server; "
            f"and a browser walk-through of every screen. The whole pytest run takes {T['seconds']:.1f} seconds on the development machine ({F.ENV['cpu']}, {F.ENV['ram']} RAM)."),
          TAB("Test layers and results", ["Layer", "What it covers", "How", "Result"],
              [["Unit", "Parsers (timetable, syllabus), chunking, file signatures, migration; version-1 utilities kept for the Flask app", "`pytest`, direct import",
                f"{tf['test_parsers.py'] + v1_unit} tests pass"],
               ["Integration and functional", "Semesters, exams, timetable, subjects, syllabus, units, topics, materials, lessons, resources, practice, tutor, sessions, planner, revision, dashboard, progress",
                "`pytest`, `TestClient`, temporary database", f"{tf['test_academic.py'] + tf['test_materials.py'] + tf['test_learning.py'] + tf['test_planning.py']} tests pass"],
               ["Security", "Authentication, password policy, throttling, hashing, protected routes, cookies, headers, CORS, upload validation, path traversal", "`pytest`", f"{tf['test_auth_security.py']} tests pass"],
               ["Data isolation", "21 requests by a second user against every kind of id-addressed resource of the first", "`pytest`, two clients", f"{tf['test_isolation.py']} test passes"],
               ["End to end", "Register to logout through 31 API calls on a running server: setup, timetable, syllabus, notes, lesson, resources, practice, tutor, plan, revision, dashboard, progress", "`scripts/smoke_test.py`",
                f"{F.SMOKE_TOTAL} of {F.SMOKE_TOTAL} calls succeed"],
               ["User interface", "Type check and production build; 30 screens visited with real data; console errors, failed requests, horizontal overflow at 390 and 820 px", "`npm run build`, Playwright",
                "Build succeeds; 0 errors, 0 failed requests, no overflow"]],
              widths=[1.2, 2.9, 1.4, 1.1], align=["l", "l", "l", "c"], size=8.5),
          P(f"In total **{T['tests']} pytest tests ran: {passed} passed, {T['failures']} failed, {T['errors']} errored, {T['skipped']} skipped** (`experiments/pytest_report.xml`). "
            "Line coverage was not measured, so no coverage figure is claimed. During development the suite found real defects that were fixed before the final run; they are listed in Section 7.7."),
          TAB("Test files", ["File", "Tests", "Area"],
              [["test_auth_security.py", str(tf["test_auth_security.py"]), "Authentication, password rules, throttling, cookies, headers, CORS, upload validation"],
               ["test_academic.py", str(tf["test_academic.py"]), "Setup status, semesters, exams, timetable import and editing, subjects, syllabus, units and topics"],
               ["test_learning.py", str(tf["test_learning.py"]), "Topic page, progress signals, lessons, resources, practice, saved notes, tutor, sessions, activity log"],
               ["test_planning.py", str(tf["test_planning.py"]), "Preferences, daily plan, priorities, exam urgency, task actions, spaced revision, dashboard and progress"],
               ["test_parsers.py", str(tf["test_parsers.py"]), "Timetable and syllabus parsers, chunking, file signatures, database migration"],
               ["test_materials.py", str(tf["test_materials.py"]), "Uploads at three levels, processing status, rename/move/replace/reprocess/delete, scoped retrieval"],
               ["test_isolation.py", str(tf["test_isolation.py"]), "Cross-user isolation on every id-addressed route"],
               ["test_text_extraction.py, test_rag_engine.py, test_quiz_generator.py", str(v1_unit), "Version-1 utilities kept for the original Flask app"]],
              widths=[2.4, 0.6, 3.6], align=["l", "c", "l"], size=8.5)]

    # 7.2 unit
    b += [H2("7.2 Unit testing"),
          P("The parser tests build their inputs in code - a Word document with a merged laboratory cell and a legend table, a text timetable with days as columns, a PNG image drawn with Pillow for the OCR path, "
            "minimal PDFs with and without a text layer - so no binary fixture is stored in the repository."),
          TAB("Unit test cases (tests/test_parsers.py)", ["ID", "Test", "Checks", "Result"],
              [["U1", "test_timetable_docx_with_merged_lab_and_legend", "Monday slots 09:00-10:00, 10:00-11:00 and one lab 11:00-13:00 from two merged cells; codes resolved to subject names and faculty from the legend; lunch recognised", "Pass"],
               ["U2", "test_timetable_days_as_columns", "A table with days as columns is transposed: four slots, Physics and Chemistry at 09:00", "Pass"],
               ["U3", "test_timetable_image_ocr", "A timetable image read by RapidOCR: Monday 09:00 Physics and Tuesday 11:00 English found", "Pass"],
               ["U4", "test_semester_detection", "\"III B.Tech II Semester, Academic Year 2026-2027\" gives semester 2 and year 2026-27", "Pass"],
               ["U5", "test_syllabus_module_titles_on_next_line_and_hours", "\"MODULE I\" with the title on the next line and \"(8 Hrs)\"; semicolon topic lists; references excluded", "Pass"],
               ["U6", "test_syllabus_multiple_courses_picks_matching_subject", "A file with two courses: the block of the requested subject is used, with a warning", "Pass"],
               ["U7", "test_syllabus_without_unit_headings_falls_back_to_one_unit", "No headings: one unit and a warning to split it on the review screen", "Pass"],
               ["U8", "test_chunking_is_sentence_aware_and_keeps_pages", "Chunks end at sentence boundaries and never cross a page", "Pass"],
               ["U9", "test_file_signature_checks", "PDF, PNG and text signatures accepted; a fake PDF and binary text rejected", "Pass"],
               ["U10", "test_migration_upgrades_a_legacy_database", "A version-1 database is upgraded twice (idempotent); old uploads become unassigned ready materials; no foreign-key violations", "Pass"]],
              widths=[0.4, 2.3, 3.1, 0.6], align=["c", "l", "l", "c"], size=8.5),
          P(f"The {v1_unit} unit tests of the version-1 utilities (text extraction, the original RAG engine and quiz generator) were kept because the original Flask application still uses those modules; "
            "two of them deliberately record version-1 limitations (Word tables ignored, Roman-numeral unit headings not recognised) that the version-2 parsers remove.")]

    # 7.3 integration
    b += [H2("7.3 Integration testing"),
          P("Integration tests run the real FastAPI application, the real schema with its migration and the real background processing in one process. Each test creates its own user (fixtures `user` and `academic`, the latter "
            "with a semester, a DBMS subject and the sample syllabus applied), so tests do not depend on one another. They check that the layers agree: a material uploaded to a topic is processed in the background and its "
            "chunks are found by the topic's retrieval; a lesson built from those chunks is cached and rebuilt when another note is added; a status change written by the topic page appears in the plan, the revision list, "
            "the dashboard and the progress screen."),
          TAB("Integration test cases (selection)", ["ID", "Test", "Path through the system", "Result"],
              [["I1", "test_upload_to_topic_processes_and_links_context", "Upload -> background extraction and chunking -> status ready, job log, subject/unit/topic links", "Pass"],
               ["I2", "test_lesson_levels_are_grounded_and_cached", "Notes -> lesson at two levels -> every body sentence found in the notes -> cached -> new note invalidates the cache", "Pass"],
               ["I3", "test_status_changes_and_revision_schedule", "Mark understood on 1 Dec -> revision due 2 Dec -> on 2 Dec the topic shows needs revision with the reason", "Pass"],
               ["I4", "test_resources_generated_cached_and_mcq_answers_hidden", "Six resources -> MCQ answer key not sent -> correct submission scores 100 % -> wrong one moves the topic to needs revision", "Pass"],
               ["I5", "test_retrieval_prioritises_current_topic, test_retrieval_widens_only_when_subject_has_nothing", "Same text in two topics: the current topic's copy ranks first; another subject is searched only when the subject has nothing", "Pass"],
               ["I6", "test_timetable_parse_review_and_import", "Parse -> student renames a subject -> import -> subject code kept, 3 slots linked to it, re-import replaces instead of duplicating", "Pass"],
               ["I7", "test_dashboard_and_progress_reflect_real_activity", "13 topics, 0 % -> one understood -> 8 % on the dashboard and in the progress tree; 30 days of activity, 0 minutes", "Pass"],
               ["I8", "test_complete_skip_reschedule_and_regenerate_adapts", "Done, skipped and moved tasks; re-plan keeps history and does not plan the moved topic twice; week view counts", "Pass"]],
              widths=[0.4, 2.3, 3.2, 0.5], align=["c", "l", "l", "c"], size=8.5)]

    # 7.4 functional
    b += [H2("7.4 Functional testing"),
          P("Functional tests follow the student workflow screen by screen and check each requirement of the change request against the API."),
          TAB("Functional test cases", ["ID", "Requirement", "Test", "Result"],
              [["F1", "Timetable upload with review and manual edits", "test_timetable_parse_review_and_import, test_timetable_manual_entries", "Pass"],
               ["F2", "Semesters: create, set current, archive, delete; exam dates", "test_semester_crud_current_and_archive, test_exams_belong_to_semester_subjects", "Pass"],
               ["F3", "Subjects with code, credits, faculty, exam date; unique names", "test_subject_crud_and_duplicate_names", "Pass"],
               ["F4", "Syllabus -> editable units, topics, subtopics; paste text; append or replace", "test_syllabus_generates_editable_structure, test_syllabus_text_paste_and_append_mode", "Pass"],
               ["F5", "Add, rename, delete, reorder and move units and topics; subtopics", "test_unit_and_topic_editing_and_reordering, test_unit_detail_has_navigation", "Pass"],
               ["F6", "Materials at subject, unit and topic level; several files; DOCX/PDF; rename, move, replace, reprocess, delete", "test_multiple_files_and_listing_by_scope, test_docx_and_pdf_materials, test_rename_move_replace_reprocess_delete", "Pass"],
               ["F7", "Topic page with context, objectives, navigation; lessons at six levels", "test_topic_detail_context_and_navigation, test_lesson_levels_are_grounded_and_cached", "Pass"],
               ["F8", "Mark understood / confusing; save explanations", "test_status_changes_and_revision_schedule, test_saved_explanations", "Pass"],
               ["F9", "Context-aware tutor without restating the topic; separate threads per context", "test_tutor_uses_topic_context_without_restating_it", "Pass"],
               ["F10", "Progress states without false mastery", "test_opening_never_marks_understood", "Pass"],
               ["F11", "Daily plan within availability, prioritised, with reasons", "test_plan_needs_setup_then_fits_budget_with_reasons, test_plan_priorities_follow_signals, test_exam_urgency_boosts_subject", "Pass"],
               ["F12", "Revision schedule with configurable intervals", "test_spaced_revision_ladder, test_custom_revision_intervals", "Pass"],
               ["F13", "Study preferences validated", "test_preferences_validation", "Pass"],
               ["F14", "First-run setup guidance", "test_setup_status_progresses, test_dashboard_without_semester", "Pass"]],
              widths=[0.4, 2.4, 3.2, 0.5], align=["c", "l", "l", "c"], size=8.5)]

    # 7.5 security
    b += [H2("7.5 Security testing"),
          TAB("Security test cases", ["ID", "Threat", "Expected behaviour", "Result"],
              [["S1", "Weak passwords, bad usernames", "Rejected with 400: under 8 characters, no digit, no letter; username not 3-32 of letters, digits, _ . -", "Pass"],
               ["S2", "Password guessing", "After 8 failures for a username and address in 10 minutes, login returns 429 even with the right password", "Pass"],
               ["S3", "Password storage", "Stored as a scrypt or pbkdf2 hash; the plain password never appears", "Pass"],
               ["S4", "SQL injection in login", "\"' OR '1'='1' --\" fails with 401; all queries are parameterised", "Pass"],
               ["S5", "Unauthenticated access", "11 protected routes return 401", "Pass"],
               ["S6", "Session theft and tampering", "Cookie HttpOnly and SameSite=Lax; a forged cookie is ignored", "Pass"],
               ["S7", "Cross-origin and clickjacking", "CORS answers only the front-end origin; X-Content-Type-Options nosniff and X-Frame-Options DENY on every response", "Pass"],
               ["S8", "Malicious uploads", "Rejected: .exe, double extension .txt.exe, old .doc, a \"PDF\" without the PDF signature, binary data named .txt, empty file, file over 20 MB, upload without academic context", "Pass"],
               ["S9", "Path traversal", "\"../../evil.txt\" is stored inside the user's folder under a random prefix", "Pass"],
               ["S10", "Name collision", "Two uploads with the same name are two files; deleting one leaves the other (a v1 defect, fixed)", "Pass"],
               ["S11", "Reading other students' data", "21 requests by user B on user A's semester, subject, unit, topic, lesson, resources, status, material, file, exam, timetable entry, saved note, task, tutor and revision all return 404; B's tutor never retrieves A's notes", "Pass"]],
              widths=[0.4, 1.6, 4.0, 0.5], align=["c", "l", "l", "c"], size=8.5),
          P("Answering 404 rather than 403 for another user's resource is deliberate: it does not reveal that the resource exists. The downloaded file is served with a sandboxing Content-Security-Policy so that an uploaded "
            "document cannot run script in the application's origin. Not covered: HTTPS (the cookie is marked Secure only when `COOKIE_SECURE=1`), CSRF tokens (SameSite=Lax mitigates the common cases), and the "
            "login throttle and index cache are kept per process, so a multi-process deployment would need a shared store.")]

    # 7.6 validation / edge cases
    b += [H2("7.6 Validation and edge cases"),
          B("**Dates and times.** A semester ending before it starts, a class ending before it starts, a date written as 20-12-2026 and an impossible date are rejected with a readable message (e.g. \"The semester end date must be after its start date.\").",
            "**Structure.** A subtopic of a subtopic, a reorder list containing another unit's topics, and moving a topic to another subject's unit are refused with 422.",
            "**Empty states.** A topic without notes gets an honest lesson (\"No study material is linked to this topic yet ...\") and resources with a notice instead of invented content; a day with 0 study minutes gets no tasks and says why.",
            "**Scans.** A PDF page without a text layer that OCR cannot read ends in status needs_ocr with advice, never in an endless spinner; documents left processing by a restart are marked failed with a Reprocess hint.",
            "**Sessions.** A client claiming 5,000 seconds of study for a session that lasted a moment is capped at the wall-clock time (<= 5 s in the test).",
            "**Duplicates.** A subject name differing only in case, the same topic planned twice on one day and a re-imported timetable are handled without duplicates.",
            "**Unknown values.** An unknown lesson level, status, rating or activity kind returns 422.")]

    # 7.7 defects
    b += [H2("7.7 Defects found by testing and fixed"),
          TAB("Defects found during testing", ["Found by", "Defect", "Fix"],
              [["Timetable test", "\"(R-204)\" was read as room \"204\": the optional \"R\" was consumed by the prefix pattern", "Room pattern rewritten to keep letter prefixes"],
               ["Lesson grounding measurement", "A heading line was glued onto the next sentence, and the chunk overlap cut sentences into fragments", "Chunker splits on line breaks, keeps them in the chunk text and overlaps by whole sentences"],
               ["Off-topic measurement", "Appending the topic title to every tutor question made any question look relevant on a topic page (0 of 12 refused)", "Relevance judged on the question alone; scope still ranks the topic's notes first"],
               ["Tutor test", "A strict threshold refused a genuine short follow-up (\"how many levels are there?\")", "Lower threshold (0.05) for the current topic's own notes"],
               ["Off-topic measurement", "Weak matches in other subjects were used when the subject had nothing", "Widened answers need cosine >= 0.15"],
               ["Screenshot review", "A plan reason repeated the practice score and showed raw ISO dates", "Reasons de-duplicated; dates shown as \"29 Nov\""]],
              widths=[1.4, 2.8, 2.4], align=["l", "l", "l"], size=8.5)]

    # 7.8 performance
    b += [H2("7.8 Performance testing"),
          P(f"On a populated account ({F.INGEST['chunks']} chunks, 30 calls per endpoint) the main screens answer in under 15 ms at the median and the tutor in "
            f"{F.LAT2['POST /api/tutor/ask (topic)']['median']:.1f} ms (Section 8.9); load was not tested.")]

    # 7.9 UAT
    b += [H2("7.9 User acceptance testing"),
          P("No user acceptance test with students was carried out, and none is claimed. A scripted walk-through of the whole workflow across all 30 screens confirms that every screen "
            "works end to end with real data (Chapter 8); whether students find the lessons useful is future work.")]

    # 7.10 limits
    b += [H2("7.10 Limits of the testing"),
          N("The language-model mode was not tested against the real service (no API key).",
            "Parsers were tested on generated or team-written files, not on real college timetables, university syllabi or handwritten notes.",
            "Not done: concurrency and load (cache and throttle are per process), accessibility audit, browsers other than Chromium, line coverage, user study.")]
    return b
