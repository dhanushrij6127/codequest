from flask import Flask, render_template, jsonify, request
import google.generativeai as genai
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import csv
import os


app = Flask(__name__)

# ==============================
# GEMINI AI SETUP
# Paste your free key from: https://aistudio.google.com/app/apikey
# ==============================
GEMINI_API_KEY = "AIzaSyDgeLGly8c1Ocvveod7Xluv54hePuRW-d8"
genai.configure(api_key=GEMINI_API_KEY)
gemini_model = genai.GenerativeModel("gemini-1.5-flash")

# ==============================
# GLOBAL STATE
# ==============================
coins = 0
score = 0
current_index = 0
current_topic = ""
current_level = 1
results = []

# ==============================
# QUESTION BANK
# Every question now has "h" = a specific hint for that exact question.
# Claude will rephrase this hint — so it's always unique and specific.
# ==============================
questions_db = {
    "variables": {
        1: [
            {"q": "Store the number 10 in a variable called x.\n___ = 10\nprint(x)",
             "a": "x", "h": "The blank is the variable name on the left side of the = sign. The print statement tells you what name to use."},
            {"q": "Print the value of variable name.\nname = \"Alice\"\nprint(___)",
             "a": "name", "h": "The blank goes inside print(). You already declared a variable above — use that same variable name here."},
            {"q": "What keyword checks the type of a variable?\ny = 5\nprint(___(y))",
             "a": "type", "h": "The blank is a built-in Python function that tells you whether something is an int, str, list, etc."},
            {"q": "Add two variables.\na = 3\nb = 4\nprint(a ___ b)",
             "a": "+", "h": "The blank is an arithmetic operator between two variables. The result should be the sum of a and b."},
            {"q": "Assign the string 'Python' to variable lang.\nlang = ___\nprint(lang)",
             "a": "\"Python\"", "h": "The blank is a string value. In Python, strings must be wrapped in quotes."},
        ],
        2: [
            {"q": "Swap two variables using a third variable.\na = 5\nb = 10\ntemp = a\na = b\nb = ___\nprint(a, b)",
             "a": "temp", "h": "You stored the original value of a in a temporary variable before changing a. Now assign that temporary variable to b."},
            {"q": "Convert integer to string.\nnum = 42\nresult = ___(num)\nprint(result)",
             "a": "str", "h": "The blank is a built-in Python function that converts a number into its string representation."},
            {"q": "Multiple assignment: assign 1, 2, 3 to a, b, c.\na, ___, c = 1, 2, 3",
             "a": "b", "h": "Python unpacks values left to right. The blank is the second variable name in the sequence a, ?, c."},
            {"q": "What is the value of z?\nx = 10\ny = 3\nz = x // y\nprint(___)",
             "a": "z", "h": "The blank inside print() should be the variable that was assigned the result of the floor division above."},
            {"q": "Delete a variable.\nx = 100\n___ x\n# x no longer exists",
             "a": "del", "h": "The blank is a Python keyword used to remove a variable from memory entirely."},
        ],
        3: [
            {"q": "Use walrus operator to assign and check.\nif n := len(\"hello\"):\n    print(___)",
             "a": "n", "h": "The walrus operator := assigns the result to a variable inline. Print the variable that was assigned in the if condition."},
            {"q": "Unpack a list into variables.\ndata = [1, 2, 3]\na, b, ___ = data\nprint(c)",
             "a": "c", "h": "The list has 3 values. You're unpacking into 3 variable names. The blank is the third variable name — which the print statement reveals."},
            {"q": "Global variable inside function.\nx = 10\ndef change():\n    ___ x\n    x = 20\nchange()\nprint(x)",
             "a": "global", "h": "Without this keyword, assigning x inside a function creates a local variable instead of modifying the one outside. The blank is that keyword."},
            {"q": "Use __name__ to check module.\nif ___ == '__main__':\n    print('Running')",
             "a": "__name__", "h": "Python sets a special built-in variable to '__main__' when a file is run directly. The blank is that variable name — it starts and ends with double underscores."},
            {"q": "Annotate variable type.\nage: ___ = 25\nprint(age)",
             "a": "int", "h": "The blank is a Python type annotation. The value 25 is a whole number — what built-in type represents whole numbers in Python?"},
        ]
    },

    "operators": {
        1: [
            {"q": "Add two numbers.\nprint(5 ___ 3)",
             "a": "+", "h": "The blank is the basic arithmetic operator used for addition."},
            {"q": "Find the remainder.\nprint(10 ___ 3)",
             "a": "%", "h": "The blank is the modulus operator — it gives what is left over after dividing 10 by 3."},
            {"q": "Multiply two numbers.\nprint(4 ___ 3)",
             "a": "*", "h": "The blank is the arithmetic operator used for multiplication in Python."},
            {"q": "Check if two values are equal.\nprint(5 ___ 5)",
             "a": "==", "h": "The blank is a comparison operator — not the assignment = but the double version used to compare two values."},
            {"q": "Raise 2 to the power of 3.\nprint(2 ___ 3)",
             "a": "**", "h": "The blank is Python's exponentiation operator. It uses two of the same symbol together."},
        ],
        2: [
            {"q": "Floor division of 7 by 2.\nprint(7 ___ 2)",
             "a": "//", "h": "The blank gives the whole number result of dividing 7 by 2, discarding any decimal. It uses two of the same division symbol."},
            {"q": "Check if x is NOT equal to y.\nx = 5\ny = 3\nprint(x ___ y)",
             "a": "!=", "h": "The blank is the 'not equal' comparison operator in Python — an exclamation mark followed by equals."},
            {"q": "Combine two conditions with AND.\nif x > 0 ___ x < 10:\n    print('valid')",
             "a": "and", "h": "The blank connects two conditions so both must be True. It is a logical operator written as a plain English word."},
            {"q": "Bitwise AND of 6 and 3.\nprint(6 ___ 3)",
             "a": "&", "h": "The blank is the bitwise AND operator — a single symbol that operates on the binary representation of the numbers."},
            {"q": "Negate a boolean.\nflag = True\nprint(___ flag)",
             "a": "not", "h": "The blank is a logical operator that flips True to False and False to True. It comes before the value it negates."},
        ],
        3: [
            {"q": "Left shift 1 by 3 positions.\nprint(1 ___ 3)",
             "a": "<<", "h": "The blank is the bitwise left shift operator — it moves the bits of the left number to the left by the number of positions on the right."},
            {"q": "Check if item is in list.\nfruits = ['apple','mango']\nprint('apple' ___ fruits)",
             "a": "in", "h": "The blank is a membership operator that checks whether a value exists inside a list."},
            {"q": "Check if two variables point to same object.\na = [1,2]\nb = a\nprint(a ___ b)",
             "a": "is", "h": "The blank checks identity — not just equal values, but whether both variables point to the exact same object in memory."},
            {"q": "XOR of 5 and 3.\nprint(5 ___ 3)",
             "a": "^", "h": "The blank is the bitwise XOR operator — it returns 1 for each bit position where the two numbers differ."},
            {"q": "Augmented multiply assignment.\nx = 4\nx ___ 3\nprint(x)  # 12",
             "a": "*=", "h": "The blank is an augmented assignment that multiplies x by 3 and stores the result back in x in one step."},
        ]
    },

    "conditionals": {
        1: [
            {"q": "Complete the if statement.\nx = 10\n___ x > 5:\n    print('big')",
             "a": "if", "h": "The blank starts a conditional block in Python. It is the keyword that introduces a condition followed by a colon."},
            {"q": "Add an else branch.\nif x > 10:\n    print('big')\n___:\n    print('small')",
             "a": "else", "h": "The blank handles the case when the if condition is False. It is the keyword that catches everything the if missed."},
            {"q": "Check equality.\nif x ___ 10:\n    print('ten')",
             "a": "==", "h": "The blank is a comparison operator — not the single = for assignment, but the double version to compare two values."},
            {"q": "Check if x is less than 5.\nif x ___ 5:\n    print('small')",
             "a": "<", "h": "The blank is the less-than comparison operator that returns True when the left value is smaller than the right."},
            {"q": "Use elif for another condition.\nif x > 10:\n    print('big')\n___ x == 10:\n    print('equal')",
             "a": "elif", "h": "The blank introduces a second condition to check only when the first if was False. It combines else and if into one keyword."},
        ],
        2: [
            {"q": "Ternary expression.\nresult = 'even' ___ x % 2 == 0 else 'odd'",
             "a": "if", "h": "In a Python ternary (one-line) expression, the format is: value_if_true BLANK condition else value_if_false. The blank is a keyword."},
            {"q": "Check two conditions together.\nif age > 18 ___ has_id:\n    print('allowed')",
             "a": "and", "h": "The blank requires both conditions to be True simultaneously. It is a logical operator that is written as a plain English word."},
            {"q": "Nested if — check if positive and even.\nif x > 0:\n    if x ___ 2 == 0:\n        print('pos even')",
             "a": "%", "h": "The blank is the operator that gives the remainder when x is divided by 2. If that remainder equals 0, the number is even."},
            {"q": "Check membership in list.\nif color ___ ['red','blue','green']:\n    print('valid')",
             "a": "in", "h": "The blank is the membership operator that checks if color exists inside the list."},
            {"q": "Not equal check.\nif status ___ 'blocked':\n    print('proceed')",
             "a": "!=", "h": "The blank is the 'not equal' operator — it returns True when status is anything other than 'blocked'."},
        ],
        3: [
            {"q": "Match statement (Python 3.10+).\n___ command:\n    case 'quit': exit()",
             "a": "match", "h": "The blank is a keyword introduced in Python 3.10 for structural pattern matching — similar to switch-case in other languages."},
            {"q": "Short-circuit evaluation.\nx = None\nresult = x ___ 'default'\nprint(result)",
             "a": "or", "h": "The blank is a logical operator. When x is None (falsy), Python evaluates the right side and uses 'default' as the result."},
            {"q": "Assert a condition.\n___ age >= 0, 'Age cannot be negative'",
             "a": "assert", "h": "The blank is a Python keyword that tests a condition and raises an AssertionError with the given message if it is False."},
            {"q": "Chained comparison.\nif 0 ___ x < 100:\n    print('valid range')",
             "a": "<", "h": "Python allows chaining comparisons. The blank checks that 0 is less than x, and x is less than 100 — all in one expression."},
            {"q": "All items in list are truthy.\ndata = [1, 2, 3]\nif ___(data):\n    print('all good')",
             "a": "all", "h": "The blank is a built-in Python function that returns True only if every element in the iterable is truthy."},
        ]
    },

    "file": {
        1: [
            {"q": "Open a file for reading.\nf = open('data.txt', ___)\nprint(f)",
             "a": "\"r\"", "h": "The blank is a mode string passed to open(). The letter r stands for read — it opens the file without modifying it."},
            {"q": "Read all content from file.\nf = open('data.txt')\ndata = f.___()\nprint(data)",
             "a": "read", "h": "The blank is a file object method that loads the entire file content as a single string."},
            {"q": "Write text to file.\nf = open('out.txt', 'w')\nf.___('Hello')",
             "a": "write", "h": "The blank is the file method used to put text content into the file. You pass the string you want to write as the argument."},
            {"q": "Close the file.\nf = open('data.txt')\nf.___()",
             "a": "close", "h": "The blank is the method you call on a file object when you are done with it, to release the file from memory."},
            {"q": "Open file for appending.\nf = open('log.txt', ___)\nf.write('entry')",
             "a": "\"a\"", "h": "The blank is a mode string. The letter a stands for append — it adds to existing content without deleting anything."},
        ],
        2: [
            {"q": "Use context manager to open file.\n___ open('data.txt') as f:\n    print(f.read())",
             "a": "with", "h": "The blank is a Python keyword that creates a context manager block — it automatically closes the file when the block ends."},
            {"q": "Read file line by line.\nwith open('f.txt') as f:\n    for line in f.___():\n        print(line)",
             "a": "readlines", "h": "The blank is a file method that returns every line in the file as a separate element in a list."},
            {"q": "Write multiple lines.\nlines = ['a','b']\nf.writelines(___)",
             "a": "lines", "h": "writelines() takes a list as its argument. The blank is the name of the list variable already defined above."},
            {"q": "Check if file exists.\nimport os\nif os.path.___(filename):\n    print('exists')",
             "a": "exists", "h": "The blank is an os.path function that returns True if a file or directory at the given path actually exists."},
            {"q": "Get file name without extension.\nimport os\nname = os.path.___('file.txt')[0]",
             "a": "splitext", "h": "The blank is an os.path function that splits a filename into two parts: the name and the extension. Index [0] gives just the name."},
        ],
        3: [
            {"q": "Read CSV with csv module.\nimport csv\nwith open('data.csv') as f:\n    reader = csv.___(f)",
             "a": "reader", "h": "The blank is a function from the csv module that creates an object you can iterate over to read rows from a CSV file."},
            {"q": "Write JSON to file.\nimport json\nwith open('data.json','w') as f:\n    json.___(data, f)",
             "a": "dump", "h": "The blank is a json module function. It takes a Python object and a file, and writes the JSON representation into that file."},
            {"q": "Read JSON from file.\nimport json\nwith open('data.json') as f:\n    data = json.___(f)",
             "a": "load", "h": "The blank is a json module function that reads from a file object and converts the JSON content back into a Python object."},
            {"q": "Seek to beginning of file.\nf.seek(___)",
             "a": "0", "h": "seek() moves the file cursor to a byte position. The blank is the position number that represents the very beginning of the file."},
            {"q": "Open file in binary write mode.\nf = open('img.png', ___)",
             "a": "\"wb\"", "h": "The blank is a mode string. w means write, and b means binary — used for non-text files like images."},
        ]
    }
}

# ==============================
# ROUTES
# ==============================

@app.route('/')
def home():
    return render_template('index.html')


@app.route('/start_topic/<topic>/<int:level>')
def start_topic(topic, level):
    global current_index, current_topic, current_level, results
    if topic not in questions_db:
        return jsonify({"error": "Invalid topic"})
    if level not in [1, 2, 3]:
        return jsonify({"error": "Invalid level"})
    current_index = 0
    current_topic = topic
    current_level = level
    results = []
    return jsonify({"status": "started"})


@app.route('/get_question')
def get_question():
    global current_index, current_topic, current_level
    if not current_topic:
        return jsonify({"error": "No topic selected"})
    qs = questions_db[current_topic][current_level]
    if current_index >= len(qs):
        return jsonify({"finished": True})
    q = qs[current_index]
    return jsonify({
        "question": q["q"],
        "number": current_index + 1,
        "total": len(qs)
    })


@app.route('/check_answer', methods=['POST'])
def check_answer():
    global current_index, coins, score, results, current_topic, current_level
    try:
        data = request.get_json()
        if not data:
            return jsonify({"error": "No data received"})
        user_ans = data.get('user', '').strip()
        if not current_topic:
            return jsonify({"error": "Topic not selected"})
        qs = questions_db[current_topic][current_level]
        if current_index >= len(qs):
            return jsonify({"error": "No more questions"})
        correct_ans = qs[current_index]["a"]
        if user_ans.lower() == correct_ans.strip('"').strip("'").lower() or \
           user_ans.lower() == correct_ans.lower():
            coins += 5
            score += 10
            results.append(1)
            result = "correct"
        else:
            results.append(0)
            result = "wrong"
        current_index += 1
        return jsonify({
            "result": result,
            "correct_ans": correct_ans,
            "coins": coins,
            "score": score
        })
    except Exception as e:
        print("ERROR:", e)
        return jsonify({"error": "Server error"})


@app.route('/get_result_graph')
def get_result_graph():
    global results, current_topic, current_level
    correct = sum(results)
    wrong = len(results) - correct
    fig, ax = plt.subplots(figsize=(6, 4))
    fig.patch.set_facecolor('#000d1a')
    ax.set_facecolor('#000d1a')
    bars = ax.bar(
        ["Correct ✓", "Wrong ✗"],
        [correct, wrong],
        color=['#00ffcc', '#ff4466'],
        width=0.4,
        edgecolor='none'
    )
    for bar in bars:
        h = bar.get_height()
        ax.text(bar.get_x() + bar.get_width() / 2, h + 0.1, str(int(h)),
                ha='center', va='bottom', color='white', fontsize=14, fontweight='bold')
    ax.set_title(
        f'{current_topic.title()} — Level {current_level} Results',
        color='#00ffcc', fontsize=14, pad=15
    )
    ax.tick_params(colors='#aaaaaa')
    ax.spines[:].set_color('#003333')
    ax.set_ylim(0, max(correct, wrong, 1) + 2)
    for spine in ax.spines.values():
        spine.set_edgecolor('#003333')
    plt.tight_layout()
    os.makedirs('static', exist_ok=True)
    plt.savefig('static/result.png', facecolor=fig.get_facecolor())
    plt.close()

    # Save to CSV
    try:
        write_header = not os.path.exists('progress.csv') or os.path.getsize('progress.csv') == 0
        with open('progress.csv', 'a', newline='') as f:
            writer = csv.writer(f)
            if write_header:
                writer.writerow(['Topic', 'Level', 'Score', 'Coins', 'Correct', 'Wrong'])
            writer.writerow([current_topic, current_level, score, coins, correct, wrong])
    except Exception as e:
        print("CSV error:", e)

    return jsonify({
        "image": "/static/result.png",
        "correct": correct,
        "wrong": wrong
    })


# ==============================
# AI HINT — Gemini rephrases the stored question-specific hint
# ==============================
@app.route('/get_hint', methods=['POST'])
def get_hint():
    qs = questions_db[current_topic][current_level]
    idx = current_index
    if idx >= len(qs):
        idx = len(qs) - 1

    stored_hint = qs[idx]["h"]
    question_text = qs[idx]["q"]

    try:
        prompt = (
            "A Python student is stuck on this fill-in-the-blank question:\n\n"
            + question_text
            + "\n\nRephrase the following hint in exactly one friendly, encouraging sentence. "
            "Do NOT reveal the actual answer word. Keep the same specific information.\n"
            "Hint to rephrase: " + stored_hint
        )

        response = gemini_model.generate_content(prompt)
        ai_hint = response.text.strip()
        return jsonify({"hint": ai_hint})

    except Exception as e:
        print("Gemini hint error:", e)
        # Fallback — stored hint is still specific and useful
        return jsonify({"hint": stored_hint})


if __name__ == '__main__':
    app.run(debug=True)