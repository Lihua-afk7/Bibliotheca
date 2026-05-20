from flask import Flask, request, jsonify, render_template, g
import sqlite3, os
from datetime import date

app = Flask(__name__)
DATABASE = os.path.join(os.path.dirname(__file__), 'library.db')

# ── DB helpers ──────────────────────────────────────────────
def get_db():
    db = getattr(g, '_database', None)
    if db is None:
        db = g._database = sqlite3.connect(DATABASE)
        db.row_factory = sqlite3.Row
    return db

@app.teardown_appcontext
def close_connection(exception):
    db = getattr(g, '_database', None)
    if db is not None:
        db.close()

def query(sql, args=(), one=False, commit=False):
    db = get_db()
    cur = db.execute(sql, args)
    if commit:
        db.commit()
        return cur.lastrowid
    rv = cur.fetchone() if one else cur.fetchall()
    return rv

def init_db():
    with app.app_context():
        db = get_db()
        db.executescript('''
            CREATE TABLE IF NOT EXISTS books (
                id      INTEGER PRIMARY KEY AUTOINCREMENT,
                title   TEXT NOT NULL,
                author  TEXT NOT NULL,
                genre   TEXT DEFAULT 'General',
                year    INTEGER,
                isbn    TEXT DEFAULT 'N/A',
                status  TEXT DEFAULT 'available'
            );

            CREATE TABLE IF NOT EXISTS members (
                id       INTEGER PRIMARY KEY AUTOINCREMENT,
                name     TEXT NOT NULL,
                email    TEXT NOT NULL UNIQUE,
                phone    TEXT DEFAULT '—',
                type     TEXT DEFAULT 'Standard',
                status   TEXT DEFAULT 'active',
                joined   TEXT,
                books_out INTEGER DEFAULT 0
            );

            CREATE TABLE IF NOT EXISTS transactions (
                id        TEXT PRIMARY KEY,
                member_id INTEGER,
                book_id   INTEGER,
                issued    TEXT,
                due       TEXT,
                returned  TEXT DEFAULT NULL,
                FOREIGN KEY(member_id) REFERENCES members(id),
                FOREIGN KEY(book_id)   REFERENCES books(id)
            );
        ''')
        db.commit()

        # Seed data if empty
        if not db.execute('SELECT 1 FROM books LIMIT 1').fetchone():
            db.executescript('''
                INSERT INTO books (title, author, genre, year, isbn, status) VALUES
                  ('The Name of the Wind',     'Patrick Rothfuss',    'Fiction',    2007, '978-0-7564-0407-9', 'available'),
                  ('Sapiens',                  'Yuval Noah Harari',   'History',    2011, '978-0-062-31610-4', 'borrowed'),
                  ('The Pragmatic Programmer', 'Andrew Hunt',         'Technology', 1999, '978-0-201-61622-4', 'available'),
                  ('Meditations',              'Marcus Aurelius',     'Philosophy',  180, '978-0-140-44140-6', 'available'),
                  ('The Great Gatsby',         'F. Scott Fitzgerald', 'Fiction',    1925, '978-0-743-27356-5', 'borrowed'),
                  ('A Brief History of Time',  'Stephen Hawking',     'Science',    1988, '978-0-553-38016-3', 'available'),
                  ('Leonardo da Vinci',        'Walter Isaacson',     'Biography',  2017, '978-1-501-13994-0', 'available');

                INSERT INTO members (name, email, phone, type, status, joined, books_out) VALUES
                  ('Arjun Mehta',  'arjun@email.com',  '+91 98765 43210', 'Student',  'active',   '2024-01-15', 1),
                  ('Priya Sharma', 'priya@email.com',  '+91 87654 32109', 'Premium',  'active',   '2023-11-08', 1),
                  ('Vikram Nair',  'vikram@email.com', '+91 76543 21098', 'Standard', 'active',   '2024-03-22', 0),
                  ('Ananya Iyer',  'ananya@email.com', '+91 65432 10987', 'Student',  'inactive', '2023-07-10', 0),
                  ('Rohan Gupta',  'rohan@email.com',  '+91 54321 09876', 'Premium',  'active',   '2024-02-01', 0);

                INSERT INTO transactions (id, member_id, book_id, issued, due, returned) VALUES
                  ('TXN001', 1, 2, '2025-12-01', '2025-12-15', NULL),
                  ('TXN002', 2, 5, '2025-12-10', '2025-12-24', NULL);
            ''')
            db.commit()

# ── Serve frontend ───────────────────────────────────────────
@app.route('/')
def index():
    return render_template('index.html')

# ── BOOKS ────────────────────────────────────────────────────
@app.route('/api/books', methods=['GET'])
def get_books():
    status = request.args.get('status', '')
    genre  = request.args.get('genre', '')
    sql = 'SELECT * FROM books WHERE 1=1'
    args = []
    if status: sql += ' AND status=?';  args.append(status)
    if genre:  sql += ' AND genre=?';   args.append(genre)
    books = [dict(r) for r in query(sql, args)]
    return jsonify(books)

@app.route('/api/books', methods=['POST'])
def add_book():
    d = request.json
    if not d.get('title') or not d.get('author'):
        return jsonify({'error': 'Title and Author required'}), 400
    lid = query(
        'INSERT INTO books (title,author,genre,year,isbn) VALUES (?,?,?,?,?)',
        (d['title'], d['author'], d.get('genre','General'),
         d.get('year', date.today().year), d.get('isbn','N/A')),
        commit=True
    )
    return jsonify({'id': lid, 'message': 'Book added'}), 201

@app.route('/api/books/<int:book_id>', methods=['DELETE'])
def delete_book(book_id):
    book = query('SELECT * FROM books WHERE id=?', (book_id,), one=True)
    if not book:
        return jsonify({'error': 'Not found'}), 404
    if book['status'] == 'borrowed':
        return jsonify({'error': 'Cannot remove a borrowed book'}), 400
    query('DELETE FROM books WHERE id=?', (book_id,), commit=True)
    return jsonify({'message': 'Book removed'})

# ── MEMBERS ──────────────────────────────────────────────────
@app.route('/api/members', methods=['GET'])
def get_members():
    status = request.args.get('status', '')
    sql  = 'SELECT * FROM members WHERE 1=1'
    args = []
    if status: sql += ' AND status=?'; args.append(status)
    members = [dict(r) for r in query(sql, args)]
    return jsonify(members)

@app.route('/api/members', methods=['POST'])
def add_member():
    d = request.json
    if not d.get('name') or not d.get('email'):
        return jsonify({'error': 'Name and Email required'}), 400
    try:
        lid = query(
            'INSERT INTO members (name,email,phone,type,joined) VALUES (?,?,?,?,?)',
            (d['name'], d['email'], d.get('phone','—'),
             d.get('type','Standard'), str(date.today())),
            commit=True
        )
        return jsonify({'id': lid, 'message': 'Member registered'}), 201
    except sqlite3.IntegrityError:
        return jsonify({'error': 'Email already exists'}), 400

@app.route('/api/members/<int:member_id>', methods=['DELETE'])
def delete_member(member_id):
    m = query('SELECT * FROM members WHERE id=?', (member_id,), one=True)
    if not m:
        return jsonify({'error': 'Not found'}), 404
    if m['books_out'] > 0:
        return jsonify({'error': 'Member has active loans'}), 400
    query('DELETE FROM members WHERE id=?', (member_id,), commit=True)
    return jsonify({'message': 'Member removed'})

@app.route('/api/members/<int:member_id>/toggle', methods=['POST'])
def toggle_member(member_id):
    m = query('SELECT * FROM members WHERE id=?', (member_id,), one=True)
    if not m:
        return jsonify({'error': 'Not found'}), 404
    new_status = 'inactive' if m['status'] == 'active' else 'active'
    query('UPDATE members SET status=? WHERE id=?', (new_status, member_id), commit=True)
    return jsonify({'status': new_status})

# ── TRANSACTIONS ─────────────────────────────────────────────
@app.route('/api/transactions', methods=['GET'])
def get_transactions():
    txns = [dict(r) for r in query('SELECT * FROM transactions ORDER BY issued DESC')]
    return jsonify(txns)

@app.route('/api/issue', methods=['POST'])
def issue_book():
    d = request.json
    member_id = d.get('member_id')
    book_id   = d.get('book_id')
    due       = d.get('due')
    if not all([member_id, book_id, due]):
        return jsonify({'error': 'All fields required'}), 400

    book = query('SELECT * FROM books WHERE id=?', (book_id,), one=True)
    if not book or book['status'] != 'available':
        return jsonify({'error': 'Book not available'}), 400

    count   = query('SELECT COUNT(*) as c FROM transactions', one=True)['c']
    txn_id  = f"TXN{str(count + 1).zfill(3)}"
    issued  = str(date.today())

    query('INSERT INTO transactions (id,member_id,book_id,issued,due) VALUES (?,?,?,?,?)',
          (txn_id, member_id, book_id, issued, due), commit=True)
    query('UPDATE books   SET status="borrowed" WHERE id=?',    (book_id,),   commit=True)
    query('UPDATE members SET books_out=books_out+1 WHERE id=?',(member_id,), commit=True)

    return jsonify({'message': f'Book issued. Transaction: {txn_id}'}), 201

@app.route('/api/return', methods=['POST'])
def return_book():
    txn_id = request.json.get('txn_id')
    txn    = query('SELECT * FROM transactions WHERE id=?', (txn_id,), one=True)
    if not txn:
        return jsonify({'error': 'Transaction not found'}), 404
    if txn['returned']:
        return jsonify({'error': 'Already returned'}), 400

    today_str = str(date.today())
    query('UPDATE transactions SET returned=? WHERE id=?',          (today_str, txn_id),      commit=True)
    query('UPDATE books   SET status="available" WHERE id=?',       (txn['book_id'],),         commit=True)
    query('UPDATE members SET books_out=MAX(0,books_out-1) WHERE id=?', (txn['member_id'],),   commit=True)

    return jsonify({'message': 'Book returned successfully'})

# ── DASHBOARD STATS ──────────────────────────────────────────
@app.route('/api/stats', methods=['GET'])
def get_stats():
    today_str = str(date.today())
    return jsonify({
        'total_books':    query('SELECT COUNT(*) as c FROM books',                                    one=True)['c'],
        'borrowed':       query('SELECT COUNT(*) as c FROM transactions WHERE returned IS NULL',       one=True)['c'],
        'active_members': query('SELECT COUNT(*) as c FROM members WHERE status="active"',            one=True)['c'],
        'overdue':        query('SELECT COUNT(*) as c FROM transactions WHERE returned IS NULL AND due<?', (today_str,), one=True)['c'],
    })

@app.route('/api/overdues', methods=['GET'])
def get_overdues():
    today_str = str(date.today())
    rows = query('''
        SELECT t.id, t.issued, t.due,
               m.name as member_name,
               b.title as book_title
        FROM transactions t
        JOIN members m ON t.member_id = m.id
        JOIN books   b ON t.book_id   = b.id
        WHERE t.returned IS NULL AND t.due < ?
    ''', (today_str,))
    result = []
    for r in rows:
        d = dict(r)
        days = (date.today() - date.fromisoformat(d['due'])).days
        d['days_overdue'] = days
        d['fine'] = days * 5
        result.append(d)
    return jsonify(result)

# ── RUN ──────────────────────────────────────────────────────
if __name__ == '__main__':
    init_db()
    app.run(debug=True, port=5000)
