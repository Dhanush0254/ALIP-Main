"""
Hand-labelled syllabus fixtures for measuring the syllabus parser (backend/services/syllabus_parser.py).

Eight syllabi written in the layouts found in Indian B.Tech university syllabi (JNTU/autonomous college style):
"UNIT - I" with heading:comma lists, titles on the next line, Module/Chapter numbering, bullet lists, hours in
brackets, a multi-course file, a file without unit headings, and a DOCX version. Each fixture has the expected
outline (unit titles and topics -> subtopics), written by hand from the text. They are test fixtures written for
this measurement, not syllabi copied from a university.
"""

FIXTURES = [
    {
        "name": "jntu_unit_roman_colon_lists",
        "subject": "Operating Systems",
        "format": "txt",
        "text": """III B.Tech I Semester
Course Title: Operating Systems          Course Code: CS3102      L T P C 3 0 0 3

UNIT - I
Introduction: Operating system functions, Operating system structures, System calls, Types of operating systems.

UNIT - II
Process Management: Process concept, Process scheduling, Operations on processes, Inter-process communication. CPU Scheduling: Scheduling criteria, FCFS, SJF, Round robin, Priority scheduling.

UNIT - III
Synchronization: Critical section problem, Peterson's solution, Semaphores, Monitors. Deadlocks: Deadlock characterization, Deadlock prevention, Deadlock avoidance, Banker's algorithm.

UNIT - IV
Memory Management: Swapping, Contiguous allocation, Paging, Segmentation. Virtual Memory: Demand paging, Page replacement, Thrashing.

UNIT - V
File Systems: File concept, Access methods, Directory structure, Allocation methods.

Text Books:
1. Operating System Concepts, Silberschatz, Galvin, Gagne, Wiley.
""",
        "expected": [
            ("Introduction", [("Introduction", ["Operating system functions", "Operating system structures", "System calls", "Types of operating systems"])]),
            ("Process Management, CPU Scheduling", [("Process Management", ["Process concept", "Process scheduling", "Operations on processes", "Inter-process communication"]),
                                                    ("CPU Scheduling", ["Scheduling criteria", "FCFS", "SJF", "Round robin", "Priority scheduling"])]),
            ("Synchronization, Deadlocks", [("Synchronization", ["Critical section problem", "Peterson's solution", "Semaphores", "Monitors"]),
                                            ("Deadlocks", ["Deadlock characterization", "Deadlock prevention", "Deadlock avoidance", "Banker's algorithm"])]),
            ("Memory Management, Virtual Memory", [("Memory Management", ["Swapping", "Contiguous allocation", "Paging", "Segmentation"]),
                                                   ("Virtual Memory", ["Demand paging", "Page replacement", "Thrashing"])]),
            ("File Systems", [("File Systems", ["File concept", "Access methods", "Directory structure", "Allocation methods"])]),
        ],
    },
    {
        "name": "unit_title_next_line_hours",
        "subject": "Computer Networks",
        "format": "txt",
        "text": """Subject: Computer Networks
Credits: 3

UNIT I
Introduction to Networks (9 Hours)
Network topologies, OSI reference model, TCP/IP model, Transmission media.

UNIT II
Data Link Layer (10 Hours)
Framing, Error detection, CRC, Flow control, Sliding window protocols.

UNIT III
Network Layer (10 Hours)
IPv4 addressing, Subnetting, Routing algorithms, Distance vector routing, Link state routing.

UNIT IV
Transport Layer (8 Hours)
UDP, TCP connection management, Congestion control.

UNIT V
Application Layer (8 Hours)
DNS, HTTP, SMTP, FTP.

Reference Books:
1. Computer Networks, Andrew S. Tanenbaum.
""",
        "expected": [
            ("Introduction to Networks", [("Network topologies", []), ("OSI reference model", []), ("TCP/IP model", []), ("Transmission media", [])]),
            ("Data Link Layer", [("Framing", []), ("Error detection", []), ("CRC", []), ("Flow control", []), ("Sliding window protocols", [])]),
            ("Network Layer", [("IPv4 addressing", []), ("Subnetting", []), ("Routing algorithms", []), ("Distance vector routing", []), ("Link state routing", [])]),
            ("Transport Layer", [("UDP", []), ("TCP connection management", []), ("Congestion control", [])]),
            ("Application Layer", [("DNS", []), ("HTTP", []), ("SMTP", []), ("FTP", [])]),
        ],
    },
    {
        "name": "module_numbering_semicolons",
        "subject": "Compiler Design",
        "format": "txt",
        "text": """COMPILER DESIGN (Course Code: CS3204)

Module 1: Introduction to Compilers
Phases of a compiler; Lexical analysis; Tokens and lexemes; Input buffering

Module 2: Syntax Analysis
Context free grammars; Top-down parsing; LL(1) grammars; Bottom-up parsing; LR parsers

Module 3: Semantic Analysis
Syntax directed definitions; Type checking; Symbol tables

Module 4: Code Generation and Optimization
Intermediate code; Three address code; Basic blocks; Peephole optimization

Course Outcomes:
CO1: Explain the phases of a compiler.
""",
        "expected": [
            ("Introduction to Compilers", [("Phases of a compiler", []), ("Lexical analysis", []), ("Tokens and lexemes", []), ("Input buffering", [])]),
            ("Syntax Analysis", [("Context free grammars", []), ("Top-down parsing", []), ("LL(1) grammars", []), ("Bottom-up parsing", []), ("LR parsers", [])]),
            ("Semantic Analysis", [("Syntax directed definitions", []), ("Type checking", []), ("Symbol tables", [])]),
            ("Code Generation and Optimization", [("Intermediate code", []), ("Three address code", []), ("Basic blocks", []), ("Peephole optimization", [])]),
        ],
    },
    {
        "name": "chapter_bullets",
        "subject": "Software Engineering",
        "format": "txt",
        "text": """Software Engineering - Syllabus

Chapter 1 - Software Process Models
- Waterfall model
- Incremental model
- Spiral model
- Agile development

Chapter 2 - Requirements Engineering
- Requirements elicitation
- Software requirements specification
- Use case modelling

Chapter 3 - Software Testing
- Unit testing
- Integration testing
- Black box testing
- White box testing

References
1. Roger S. Pressman, Software Engineering.
""",
        "expected": [
            ("Software Process Models", [("Waterfall model", []), ("Incremental model", []), ("Spiral model", []), ("Agile development", [])]),
            ("Requirements Engineering", [("Requirements elicitation", []), ("Software requirements specification", []), ("Use case modelling", [])]),
            ("Software Testing", [("Unit testing", []), ("Integration testing", []), ("Black box testing", []), ("White box testing", [])]),
        ],
    },
    {
        "name": "unit_arabic_dash_inline",
        "subject": "Design and Analysis of Algorithms",
        "format": "txt",
        "text": """DESIGN AND ANALYSIS OF ALGORITHMS
Unit 1 - Introduction: Algorithm specification, Asymptotic notations, Recurrence relations.
Unit 2 - Divide and Conquer: Binary search, Merge sort, Quick sort, Strassen's matrix multiplication.
Unit 3 - Greedy Method: Knapsack problem, Job sequencing, Minimum spanning trees, Single source shortest paths.
Unit 4 - Dynamic Programming: Matrix chain multiplication, Optimal binary search trees, 0/1 knapsack, Travelling salesperson problem.
Unit 5 - Backtracking: N-queens problem, Sum of subsets, Graph colouring.
""",
        "expected": [
            ("Introduction", [("Algorithm specification", []), ("Asymptotic notations", []), ("Recurrence relations", [])]),
            ("Divide and Conquer", [("Binary search", []), ("Merge sort", []), ("Quick sort", []), ("Strassen's matrix multiplication", [])]),
            ("Greedy Method", [("Knapsack problem", []), ("Job sequencing", []), ("Minimum spanning trees", []), ("Single source shortest paths", [])]),
            ("Dynamic Programming", [("Matrix chain multiplication", []), ("Optimal binary search trees", []), ("0/1 knapsack", []), ("Travelling salesperson problem", [])]),
            ("Backtracking", [("N-queens problem", []), ("Sum of subsets", []), ("Graph colouring", [])]),
        ],
    },
    {
        "name": "multi_course_file",
        "subject": "Machine Learning",
        "format": "txt",
        "text": """Course: Data Mining
UNIT I
Introduction: Data mining tasks, Data preprocessing
UNIT II
Association Rules: Apriori algorithm, FP growth

Course: Machine Learning
UNIT I
Introduction: Types of learning, Hypothesis space, Inductive bias
UNIT II
Supervised Learning: Linear regression, Logistic regression, Decision trees
UNIT III
Unsupervised Learning: K-means clustering, Hierarchical clustering, Principal component analysis
""",
        "expected": [
            ("Introduction", [("Introduction", ["Types of learning", "Hypothesis space", "Inductive bias"])]),
            ("Supervised Learning", [("Supervised Learning", ["Linear regression", "Logistic regression", "Decision trees"])]),
            ("Unsupervised Learning", [("Unsupervised Learning", ["K-means clustering", "Hierarchical clustering", "Principal component analysis"])]),
        ],
    },
    {
        "name": "no_unit_headings",
        "subject": "Python Programming",
        "format": "txt",
        "text": """Python Programming
Data types, Operators, Control statements, Functions, Lists, Tuples, Dictionaries, File handling, Exception handling.
""",
        "expected": [
            ("Syllabus", [("Data types", []), ("Operators", []), ("Control statements", []), ("Functions", []), ("Lists", []),
                          ("Tuples", []), ("Dictionaries", []), ("File handling", []), ("Exception handling", [])]),
        ],
    },
    {
        "name": "docx_unit_roman",
        "subject": "Database Management Systems",
        "format": "docx",
        "text": """Course Title: Database Management Systems
UNIT - I
Introduction: Database system applications, View of data, Data models.
UNIT - II
Relational Model: Relational algebra, Tuple relational calculus.
UNIT - III
SQL: Basic queries, Aggregate functions, Nested subqueries, Triggers.
UNIT - IV
Normalization: Functional dependencies, 1NF, 2NF, 3NF, BCNF.
UNIT - V
Transactions: ACID properties, Concurrency control, Recovery.
""",
        "expected": [
            ("Introduction", [("Introduction", ["Database system applications", "View of data", "Data models"])]),
            ("Relational Model", [("Relational Model", ["Relational algebra", "Tuple relational calculus"])]),
            ("SQL", [("SQL", ["Basic queries", "Aggregate functions", "Nested subqueries", "Triggers"])]),
            ("Normalization", [("Normalization", ["Functional dependencies", "1NF", "2NF", "3NF", "BCNF"])]),
            ("Transactions", [("Transactions", ["ACID properties", "Concurrency control", "Recovery"])]),
        ],
    },
]
