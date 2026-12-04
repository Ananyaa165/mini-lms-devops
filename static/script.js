
const API = "";

async function loadCourses() {
    const response = await fetch(`${API}/api/courses`);
    const courses = await response.json();

    const courseList = document.getElementById("courseList");

    courseList.innerHTML = courses.map(course => `
        <div class="course-card">
            <h3>${escapeHTML(course.title)}</h3>
            <p>${escapeHTML(course.description)}</p>

            <div class="course-info">
                Instructor: ${escapeHTML(course.instructor)}
                <br>
                Duration: ${escapeHTML(course.duration)}
            </div>

            <form class="enroll-form"
                  onsubmit="enrollStudent(event, ${course.id})">
                <input
                    type="text"
                    placeholder="Enter student name"
                    maxlength="100"
                    required
                >
                <button type="submit">Enroll</button>
            </form>
        </div>
    `).join("");
}

function escapeHTML(value) {
    const element = document.createElement("div");
    element.textContent = value ?? "";
    return element.innerHTML;
}

async function enrollStudent(event, courseId) {
    event.preventDefault();

    const input = event.target.querySelector("input");
    const studentName = input.value.trim();

    if (!studentName) return;

    const response = await fetch(`${API}/api/enroll`, {
        method: "POST",
        headers: {
            "Content-Type": "application/json"
        },
        body: JSON.stringify({
            student_name: studentName,
            course_id: courseId
        })
    });

    const result = await response.json();

    if (response.ok) {
        alert(result.message);
        event.target.reset();
        await loadDashboard();
    } else {
        alert(result.error || "Enrollment failed");
    }
}

async function loadStats() {
    const response = await fetch(`${API}/api/stats`);
    const stats = await response.json();

    document.getElementById("totalCourses").textContent =
        stats.total_courses;

    document.getElementById("totalStudents").textContent =
        stats.total_students;

    document.getElementById("totalEnrollments").textContent =
        stats.total_enrollments;
}

async function loadEnrollments() {
    const response = await fetch(`${API}/api/enrollments`);
    const enrollments = await response.json();

    const list = document.getElementById("enrollmentList");

    if (enrollments.length === 0) {
        list.innerHTML = `
            <tr><td colspan="3">No enrollments yet.</td></tr>
        `;
        return;
    }

    list.innerHTML = enrollments.map(item => `
        <tr>
            <td>${escapeHTML(item.student_name)}</td>
            <td>${escapeHTML(item.course_title)}</td>
            <td>${escapeHTML(item.enrolled_at)}</td>
        </tr>
    `).join("");
}

async function loadDashboard() {
    try {
        await Promise.all([
            loadCourses(),
            loadStats(),
            loadEnrollments()
        ]);
    } catch (error) {
        console.error("Dashboard loading failed:", error);
    }
}

loadDashboard();
