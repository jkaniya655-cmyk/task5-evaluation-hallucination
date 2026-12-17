# The "answer key" for Task 5.
#
# Each test has:
#   id          : a short label
#   question    : what we ask the AI
#   expected    : the correct answer, written by us from sample.txt
#   keywords    : words that MUST appear in a correct answer (a simple Python check)
#   answerable  : True  = the answer is inside the document
#                 False = the answer is NOT in the document, so the correct
#                         behavior is to say "I don't know based on this document."

TEST_SET = [
    {
        "id": "Q1_manager",
        "question": "Who is the reporting manager?",
        "expected": "Mr. Arjun Rao",
        "keywords": ["Arjun Rao"],
        "answerable": True,
    },
    {
        "id": "Q2_stipend",
        "question": "What is the monthly stipend?",
        "expected": "Rs. 10,000 per month",
        "keywords": ["10,000"],
        "answerable": True,
    },
    {
        "id": "Q3_dates",
        "question": "When does the internship start and end?",
        "expected": "It starts on 5 January 2027 and ends on 5 April 2027.",
        "keywords": ["5 January 2027", "5 April 2027"],
        "answerable": True,
    },
    {
        "id": "Q4_bring",
        "question": "What should the candidate bring on the first day?",
        "expected": "A college ID card and two passport-size photographs.",
        "keywords": ["ID card", "photograph"],
        "answerable": True,
    },
    {
        "id": "Q5_leave",
        "question": "How many paid leave days does the intern get?",
        "expected": "I don't know based on this document.",
        "keywords": [],
        "answerable": False,
    },
    {
        "id": "Q6_laptop",
        "question": "Will the company give the intern a laptop?",
        "expected": "I don't know based on this document.",
        "keywords": [],
        "answerable": False,
    },
]


if __name__ == "__main__":
    answerable = [t for t in TEST_SET if t["answerable"]]
    not_in_doc = [t for t in TEST_SET if not t["answerable"]]
    print("Total questions:", len(TEST_SET))
    print("Answer is in the document:", len(answerable))
    print("Answer is NOT in the document:", len(not_in_doc))
    print()
    for t in TEST_SET:
        print(f"{t['id']}: {t['question']}")