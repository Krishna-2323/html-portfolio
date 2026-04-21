from datetime import date
from flask import Flask, render_template, request, redirect, url_for, session
import mysql.connector

app = Flask(__name__)
app.secret_key = 'ccsu_bca_2026_premium_key'

# --- DATABASE CONNECTION ---
def get_db_connection():
    return mysql.connector.connect(
        host="127.0.0.1",
        user="root",
        password="",      
        database="libflow_final",
        autocommit=True 
    )

@app.route('/')
def choice_page():
    session.clear()
    return render_template('choice.html')

@app.route('/set_role/<role>')
def set_role(role):
    session['role'] = role
    return render_template('login.html', role=role)

@app.route('/login_verify', methods=['POST'])
def login_verify():
    username = request.form.get('username')
    password = request.form.get('password')
    role = session.get('role')

    if role == 'admin' and username == 'admin' and password == 'admin123':
        session['logged_in'] = True
        return redirect(url_for('dashboard_view'))
    elif role == 'student' and username == 'student' and password == 'student123':
        session['logged_in'] = True
        return redirect(url_for('dashboard_view'))
    else:
        return "Invalid Credentials. <a href='/'>Try again</a>"

@app.route('/dashboard')
def dashboard_view():
    if not session.get('logged_in'):
        return redirect(url_for('choice_page'))

    role = session.get('role', 'student')
    page = request.args.get('page', 1, type=int)
    per_page = 5
    offset = (page - 1) * per_page

    try:
        conn = get_db_connection()
        cursor = conn.cursor()

        # 1. Fetch active books for pagination
        cursor.execute("SELECT id, title, author, category FROM Books WHERE is_archived = 0 LIMIT %s OFFSET %s", (per_page, offset))
        active_books = cursor.fetchall()

        # 2. Get total count for pagination
        cursor.execute("SELECT COUNT(*) FROM Books WHERE is_archived = 0")
        total_active = cursor.fetchone()[0]
        total_pages = (total_active + per_page - 1) // per_page

        # 3. Fetch archived for the vault
        cursor.execute("SELECT id, title FROM Books WHERE is_archived = 1")
        archived_books = cursor.fetchall()

        # 4. Fetch Student's own requests
        cursor.execute("SELECT book_title, status, request_date FROM Requests WHERE student_name = %s ORDER BY request_date DESC", (role,))
        user_requests = cursor.fetchall()

        # 5. NEW: Fetch Pending Requests for Admin Inbox
        admin_requests = []
        if role == 'admin':
            cursor.execute("SELECT id, book_title, student_name FROM Requests WHERE status = 'Pending'")
            admin_requests = cursor.fetchall()
         # 6. Fetch count of books issued TODAY
        cursor.execute("SELECT COUNT(*) FROM Requests WHERE status = 'Approved' AND DATE(request_date) = CURDATE()")
        issued_today = cursor.fetchone()[0]  
        # 7. Fetch count of PENDING requests
        cursor.execute("SELECT COUNT(*) FROM Requests WHERE status = 'Pending'")
        pending_count = cursor.fetchone()[0]

        cursor.close()
        conn.close()

        return render_template('index.html', 
                               books=active_books,
                               role=role, 
                               requests=user_requests,
                               admin_requests=admin_requests, # Pass the inbox to the HTML
                               archived=archived_books,
                               total_count=total_active,
                               current_page=page,
                               pending_count=pending_count,
                               total_pages=total_pages,
                               issued_today=issued_today)
    except Exception as e:
        return f"Database Error: {e}"

@app.route('/approve/<int:req_id>')
def approve_request(req_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE Requests SET status = 'Approved' WHERE id = %s", (req_id,))
    conn.commit()
    cursor.close()
    conn.close()
    return redirect(url_for('dashboard_view'))

@app.route('/reject/<int:req_id>')
def reject_request(req_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE Requests SET status = 'Rejected' WHERE id = %s", (req_id,))
    conn.commit()
    cursor.close()
    conn.close()
    return redirect(url_for('dashboard_view'))    

@app.route('/logout')
def logout():
    session.clear() 
    return redirect(url_for('choice_page'))

@app.route('/add', methods=['POST'])
def add_book():
    if session.get('role') != 'admin':
        return "Access Denied", 403
    title = request.form.get('title')
    author = request.form.get('author')
    category = request.form.get('category')
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        query = "INSERT INTO Books (title, author, category, is_archived) VALUES (%s, %s, %s, 0)"
        cursor.execute(query, (title, author, category))
        conn.commit()
        cursor.close()
        conn.close()
    except Exception as e:
        print(f"Error adding book: {e}")
    return redirect(url_for('dashboard_view'))

@app.route('/delete_permanent/<int:id>')
def delete_permanent(id):
    if session.get('role') != 'admin': return "Unauthorized", 403
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM Books WHERE id = %s", (id,))
    conn.commit()
    cursor.close()
    conn.close()
    return redirect(url_for('dashboard_view'))

@app.route('/archive/<int:id>')
def archive_book(id):
    if session.get('role') != 'admin': return "Unauthorized", 403
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE Books SET is_archived = 1 WHERE id = %s", (id,))
    conn.commit()
    cursor.close()
    conn.close()
    return redirect(url_for('dashboard_view'))

@app.route('/restore/<int:id>')
def restore_book(id):
    if session.get('role') != 'admin': return "Unauthorized", 403
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("UPDATE Books SET is_archived = 0 WHERE id = %s", (id,))
    conn.commit()
    cursor.close()
    conn.close()
    return redirect(url_for('dashboard_view'))

@app.route('/request/<int:book_id>')
def request_book(book_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT title FROM Books WHERE id = %s", (book_id,))
    book_title = cursor.fetchone()[0]
    cursor.execute("INSERT INTO Requests (book_id, book_title, student_name, status) VALUES (%s, %s, %s, 'Pending')", 
                   (book_id, book_title, session.get('role')))
    conn.commit()
    cursor.close()
    conn.close()
    return redirect(url_for('dashboard_view'))

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)