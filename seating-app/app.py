from flask import Flask, render_template, request, send_file
import pandas as pd
import os

app = Flask(__name__)

UPLOAD_FOLDER = 'uploads'
OUTPUT_FILE = 'seating_plan.xlsx'
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER


# ================= HOME =================
@app.route('/')
def home():
    return render_template('upload.html')


# ================= UPLOAD, CHECK, PREVIEW =================
@app.route('/upload', methods=['POST'])
def upload_files():

    # ---------- Save uploaded files ----------
    students_file = request.files['students']
    rooms_file = request.files['rooms']

    students_path = os.path.join(UPLOAD_FOLDER, 'students.xlsx')
    rooms_path = os.path.join(UPLOAD_FOLDER, 'rooms.xlsx')

    students_file.save(students_path)
    rooms_file.save(rooms_path)

    # ---------- Read Excel ----------
    students = pd.read_excel(students_path)
    rooms = pd.read_excel(rooms_path)

    # ---------- VALIDATION ----------
    if not {'roll_no', 'name', 'branch', 'subject'}.issubset(students.columns):
        return "❌ Students Excel format invalid"

    if not {'room_no', 'no_of_seats', 'no_of_columns'}.issubset(rooms.columns):
        return "❌ Rooms Excel format invalid"

    # ---------- SEAT SUFFICIENCY CHECK ----------
    total_students = len(students)
    total_seats_available = rooms['no_of_seats'].sum()

    if total_students > total_seats_available:
        return render_template(
            'error.html',
            total_students=total_students,
            total_seats=total_seats_available
        )

    # ---------- Shuffle students ----------
    students = students.sample(frac=1).reset_index(drop=True)

    seating = []
    student_index = 0

    # seat_map[room_no][(row, col)] = {'branch':..., 'subject':...}
    seat_map = {}

    # ================= STRONG ANTI-CHEATING SEATING =================
    for _, room in rooms.iterrows():
        room_no = room['room_no']
        seats = int(room['no_of_seats'])
        columns = int(room['no_of_columns'])

        full_rows = seats // columns
        remaining_seats = seats % columns

        seat_map[room_no] = {}

        # ---------- FULL ROWS ----------
        for r in range(1, full_rows + 1):
            for c in range(1, columns + 1):

                if student_index >= len(students):
                    break

                assigned = False

                # Try next students to satisfy constraints
                for i in range(student_index, min(student_index + 10, len(students))):
                    s = students.iloc[i]
                    branch = s['branch']
                    subject = s['subject']

                    left = seat_map[room_no].get((r, c - 1))
                    front = seat_map[room_no].get((r - 1, c))

                    # ❌ Same branch OR subject not allowed
                    if left and (branch == left['branch'] or subject == left['subject']):
                        continue
                    if front and (branch == front['branch'] or subject == front['subject']):
                        continue

                    # Swap for randomness
                    students.iloc[[student_index, i]] = students.iloc[[i, student_index]]
                    s = students.iloc[student_index]

                    seating.append({
                        'Room No': room_no,
                        'Seat ID': f"{room_no}-R{r}-C{c}",
                        'Row': r,
                        'Column': c,
                        'Roll No': s['roll_no'],
                        'Name': s['name'],
                        'Branch': s['branch'],
                        'Subject': s['subject']
                    })

                    seat_map[room_no][(r, c)] = {
                        'branch': s['branch'],
                        'subject': s['subject']
                    }

                    student_index += 1
                    assigned = True
                    break

                # Fallback if perfect match not found
                if not assigned and student_index < len(students):
                    s = students.iloc[student_index]

                    seating.append({
                        'Room No': room_no,
                        'Seat ID': f"{room_no}-R{r}-C{c}",
                        'Row': r,
                        'Column': c,
                        'Roll No': s['roll_no'],
                        'Name': s['name'],
                        'Branch': s['branch'],
                        'Subject': s['subject']
                    })

                    seat_map[room_no][(r, c)] = {
                        'branch': s['branch'],
                        'subject': s['subject']
                    }

                    student_index += 1

        # ---------- PARTIAL LAST ROW ----------
        if remaining_seats > 0:
            r = full_rows + 1

            for c in range(1, remaining_seats + 1):
                if student_index >= len(students):
                    break

                assigned = False

                for i in range(student_index, min(student_index + 10, len(students))):
                    s = students.iloc[i]
                    branch = s['branch']
                    subject = s['subject']

                    left = seat_map[room_no].get((r, c - 1))
                    front = seat_map[room_no].get((r - 1, c))

                    if left and (branch == left['branch'] or subject == left['subject']):
                        continue
                    if front and (branch == front['branch'] or subject == front['subject']):
                        continue

                    students.iloc[[student_index, i]] = students.iloc[[i, student_index]]
                    s = students.iloc[student_index]

                    seating.append({
                        'Room No': room_no,
                        'Seat ID': f"{room_no}-R{r}-C{c}",
                        'Row': r,
                        'Column': c,
                        'Roll No': s['roll_no'],
                        'Name': s['name'],
                        'Branch': s['branch'],
                        'Subject': s['subject']
                    })

                    seat_map[room_no][(r, c)] = {
                        'branch': s['branch'],
                        'subject': s['subject']
                    }

                    student_index += 1
                    assigned = True
                    break

                if not assigned and student_index < len(students):
                    s = students.iloc[student_index]

                    seating.append({
                        'Room No': room_no,
                        'Seat ID': f"{room_no}-R{r}-C{c}",
                        'Row': r,
                        'Column': c,
                        'Roll No': s['roll_no'],
                        'Name': s['name'],
                        'Branch': s['branch'],
                        'Subject': s['subject']
                    })

                    seat_map[room_no][(r, c)] = {
                        'branch': s['branch'],
                        'subject': s['subject']
                    }

                    student_index += 1

    # ---------- DataFrame ----------
    seating_df = pd.DataFrame(seating)

    # ---------- Save Excel ----------
    seating_df.to_excel(OUTPUT_FILE, index=False)

    # ---------- Preview ----------
    return render_template(
        'preview.html',
        tables=seating_df.to_dict(orient='records')
    )


# ================= DOWNLOAD =================
@app.route('/download')
def download():
    return send_file(OUTPUT_FILE, as_attachment=True)


# ================= RUN =================
if __name__ == '__main__':
    if not os.path.exists(UPLOAD_FOLDER):
        os.makedirs(UPLOAD_FOLDER)

    app.run(debug=True)
