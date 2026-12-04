
from flask import Flask, render_template, request, jsonify
import sqlite3
import time
from prometheus_client import (
    Counter,
    Gauge,
    Histogram,
    generate_latest,
    CONTENT_TYPE_LATEST
)

app = Flask(__name__)

DATABASE = "database.db"

# Prometheus metrics
REQUEST_COUNT = Counter(
    "lms_http_requests_total",
    "Total HTTP requests",
    ["method", "endpoint", "status"]
)

REQUEST_LATENCY = Histogram(
    "lms_http_request_duration_seconds",
    "HTTP request duration"
)

ACTIVE_ENROLLMENTS = Gauge(
    "lms_active_enrollments",
    "Total number of course enrollments"
)


# Database connection
def get_db():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn


# Initialize database and sample courses
def initialize_database():
    conn = get_db()

    conn.execute("""
        CREATE TABLE IF NOT EXISTS courses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            description TEXT NOT NULL,
            instructor TEXT NOT NULL,
            duration TEXT NOT NULL
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS enrollments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_name TEXT NOT NULL,
            course_id INTEGER NOT NULL,
            enrolled_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(course_id) REFERENCES courses(id)
        )
    """)

    course_count = conn.execute(
        "SELECT COUNT(*) FROM courses"
    ).fetchone()[0]

    if course_count == 0:
        courses = [
            (
                "Python Programming",
                "Learn Python from fundamentals to advanced concepts.",
                "John Smith",
                "8 Weeks"
            ),
            (
                "Web Development",
                "Learn HTML, CSS, JavaScript and Flask.",
                "Sarah Johnson",
                "10 Weeks"
            ),
            (
                "Data Science",
                "Explore data analysis, visualization and machine learning.",
                "David Wilson",
                "12 Weeks"
            ),
            (
                "Cloud Computing",
                "Understand cloud infrastructure and deployment.",
                "Michael Brown",
                "6 Weeks"
            )
        ]

        conn.executemany("""
            INSERT INTO courses
            (title, description, instructor, duration)
            VALUES (?, ?, ?, ?)
        """, courses)

    conn.commit()
    conn.close()


# Update Prometheus metrics for every request
@app.before_request
def start_timer():
    request.start_time = time.time()


@app.after_request
def record_metrics(response):
    duration = time.time() - request.start_time

    REQUEST_COUNT.labels(
        method=request.method,
        endpoint=request.endpoint or "unknown",
        status=str(response.status_code)
    ).inc()

    REQUEST_LATENCY.observe(duration)

    return response


# Main dashboard
@app.route("/")
def home():
    return render_template("index.html")


# Get all courses
@app.route("/api/courses", methods=["GET"])
def get_courses():
    conn = get_db()

    courses = conn.execute(
        "SELECT * FROM courses"
    ).fetchall()

    conn.close()

    return jsonify([dict(course) for course in courses])


# Enroll a student
@app.route("/api/enroll", methods=["POST"])
def enroll_student():
    data = request.get_json(silent=True) or {}

    student_name = data.get("student_name", "").strip()
    course_id = data.get("course_id")

    if not student_name or not course_id:
        return jsonify({
            "error": "Student name and course ID are required"
        }), 400

    try:
        course_id = int(course_id)
    except (ValueError, TypeError):
        return jsonify({"error": "Invalid course ID"}), 400

    conn = get_db()

    course = conn.execute(
        "SELECT id FROM courses WHERE id = ?",
        (course_id,)
    ).fetchone()

    if course is None:
        conn.close()
        return jsonify({"error": "Course not found"}), 404

    conn.execute("""
        INSERT INTO enrollments (student_name, course_id)
        VALUES (?, ?)
    """, (student_name, course_id))

    conn.commit()
    conn.close()

    return jsonify({
        "message": "Enrollment successful!"
    }), 201


# Get all enrollments
@app.route("/api/enrollments", methods=["GET"])
def get_enrollments():
    conn = get_db()

    enrollments = conn.execute("""
        SELECT
            enrollments.id,
            enrollments.student_name,
            courses.title AS course_title,
            enrollments.enrolled_at
        FROM enrollments
        JOIN courses
        ON enrollments.course_id = courses.id
        ORDER BY enrollments.id DESC
    """).fetchall()

    conn.close()

    return jsonify([dict(item) for item in enrollments])


# Dashboard statistics
@app.route("/api/stats", methods=["GET"])
def get_stats():
    conn = get_db()

    total_courses = conn.execute(
        "SELECT COUNT(*) FROM courses"
    ).fetchone()[0]

    total_enrollments = conn.execute(
        "SELECT COUNT(*) FROM enrollments"
    ).fetchone()[0]

    total_students = conn.execute(
        "SELECT COUNT(DISTINCT student_name) FROM enrollments"
    ).fetchone()[0]

    conn.close()

    ACTIVE_ENROLLMENTS.set(total_enrollments)

    return jsonify({
        "total_courses": total_courses,
        "total_enrollments": total_enrollments,
        "total_students": total_students
    })


# Kubernetes health check
@app.route("/health", methods=["GET"])
def health():
    try:
        conn = get_db()
        conn.execute("SELECT 1")
        conn.close()

        return jsonify({
            "status": "healthy",
            "database": "connected"
        }), 200

    except Exception:
        return jsonify({
            "status": "unhealthy",
            "database": "disconnected"
        }), 503


# Prometheus metrics endpoint
@app.route("/metrics")
def metrics():
    return generate_latest(), 200, {
        "Content-Type": CONTENT_TYPE_LATEST
    }


if __name__ == "__main__":
    initialize_database()

    app.run(
        host="0.0.0.0",
        port=5000,
        debug=False
    )
