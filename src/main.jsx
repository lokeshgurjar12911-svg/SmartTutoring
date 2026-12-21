import React, { useState, useEffect } from "react";
import { createRoot } from "react-dom/client";
import {
  BrowserRouter,
  Routes,
  Route,
  Link,
  useNavigate,
  Navigate
} from "react-router-dom";
import "./styles.css";

const API = "http://127.0.0.1:5000/api";

const getToken = () => localStorage.getItem("smarttutoring_token");

async function apiRequest(endpoint, options = {}) {
  const headers = {
    "Content-Type": "application/json",
    ...(getToken()
      ? { Authorization: `Bearer ${getToken()}` }
      : {}),
    ...(options.headers || {})
  };

  const response = await fetch(`${API}${endpoint}`, {
    ...options,
    headers
  });

  const data = await response.json().catch(() => ({}));

  if (!response.ok) {
    throw new Error(data.error || data.message || "Request failed");
  }

  return data;
}

function App() {
  const [user, setUser] = useState(null);
  const [checking, setChecking] = useState(true);

  useEffect(() => {
    async function checkSession() {
      if (!getToken()) {
        setChecking(false);
        return;
      }

      try {
        const result = await apiRequest("/me");
        setUser(result.user);
      } catch {
        localStorage.removeItem("smarttutoring_token");
        localStorage.removeItem("smarttutoring_user");
      }

      setChecking(false);
    }

    checkSession();
  }, []);

  function handleLogin(result) {
    localStorage.setItem("smarttutoring_token", result.token);
    localStorage.setItem(
      "smarttutoring_user",
      JSON.stringify(result.user)
    );
    setUser(result.user);
  }

  function handleLogout() {
    localStorage.removeItem("smarttutoring_token");
    localStorage.removeItem("smarttutoring_user");
    setUser(null);
  }

  if (checking) {
    return <div className="loading">Loading SmartTutoring...</div>;
  }

  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<Home user={user} />} />

        <Route
          path="/login"
          element={
            user
              ? <Navigate to="/dashboard" replace />
              : <Login onLogin={handleLogin} />
          }
        />

        <Route path="/forgot-password" element={<ForgotPassword />} />
        <Route path="/admin/login" element={<AdminLogin />} />
        <Route path="/admin" element={<AdminPanel />} />

        <Route
          path="/signup"
          element={
            user
              ? <Navigate to="/dashboard" replace />
              : <Signup />
          }
        />

        <Route
          path="/student-signup"
          element={
            user
              ? <Navigate to="/dashboard" replace />
              : <Signup initialRole="student" />
          }
        />

        <Route
          path="/tutor-signup"
          element={
            user
              ? <Navigate to="/dashboard" replace />
              : <Signup initialRole="tutor" />
          }
        />

        <Route
          path="/dashboard"
          element={
            user
              ? <Dashboard user={user} onLogout={handleLogout} />
              : <Navigate to="/login" replace />
          }
        />

        <Route
          path="/tutors"
          element={
            user
              ? <Tutors />
              : <Navigate to="/login" replace />
          }
        />

        <Route
          path="/bookings"
          element={
            user
              ? <Bookings />
              : <Navigate to="/login" replace />
          }
        />

        <Route
          path="/ai"
          element={
            user
              ? <StudyAssistant />
              : <Navigate to="/login" replace />
          }
        />

        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </BrowserRouter>
  );
}

function Home({ user }) {
  return (
    <>
      <Navbar />
      <main className="hero">
        <div className="hero-content">
          <span className="tag">SMART LEARNING. BETTER FUTURE.</span>
          <h1>Learn Anything.<br /><span>Grow Everywhere.</span></h1>
          <p>
            Connect with skilled tutors, learn new subjects
            and achieve your academic goals with SmartTutoring.
          </p>
          <div className="hero-actions">
            <Link className="primary-btn" to={user ? "/dashboard" : "/signup"}>
              Get Started
            </Link>
            <Link className="secondary-btn" to="/login">
              Login
            </Link>
          </div>
        </div>
        <div className="hero-art">
          <div className="art-circle">🎓</div>
          <h2>SmartTutoring</h2>
          <p>Affordable Education For Everyone</p>
        </div>
      </main>
      <section className="features">
        <h2>Why Choose SmartTutoring?</h2>
        <div className="feature-grid">
          <Feature icon="👨‍🏫" title="Expert Tutors" text="Learn from tutors with real subject knowledge." />
          <Feature icon="📚" title="Multiple Subjects" text="Explore programming, academics and more." />
          <Feature icon="🤖" title="AI Study Assistant" text="Get help understanding your study questions." />
        </div>
      </section>
    </>
  );
}

function Navbar() {
  return (
    <nav className="navbar">
      <Link to="/" className="brand">Smart<span>Tutoring</span></Link>
      <div className="nav-links">
        <Link to="/login">Login</Link>
        <Link className="nav-signup" to="/signup">Sign Up</Link>
      </div>
    </nav>
  );
}

function Feature({ icon, title, text }) {
  return (
    <div className="feature-card">
      <div className="feature-icon">{icon}</div>
      <h3>{title}</h3>
      <p>{text}</p>
    </div>
  );
}

function AuthLayout({ title, subtitle, children }) {
  return (
    <div className="auth-page">
      <Link to="/" className="auth-brand">SmartTutoring</Link>
      <div className="auth-card">
        <h1>{title}</h1>
        <p className="auth-subtitle">{subtitle}</p>
        {children}
      </div>
    </div>
  );
}
function Login({ onLogin }) {
  const navigate = useNavigate();

  const [form, setForm] = useState({
    email: "",
    password: "",
    role: "student"
  });

  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  function update(e) {
    setForm({ ...form, [e.target.name]: e.target.value });
  }

  async function submit(e) {
    e.preventDefault();
    setError("");
    setLoading(true);

    try {
      const result = await apiRequest("/login", {
        method: "POST",
        body: JSON.stringify({
          email: form.email.trim().toLowerCase(),
          password: form.password,
          role: form.role
        })
      });

      onLogin(result);
      navigate("/dashboard");
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <AuthLayout
      title="Welcome Back"
      subtitle="Login to your SmartTutoring account"
    >
      <form onSubmit={submit}>
        <label>Login As</label>
        <select name="role" value={form.role} onChange={update}>
          <option value="student">Student</option>
          <option value="tutor">Tutor</option>
        </select>

        <label>Email Address</label>
        <input
          type="email"
          name="email"
          value={form.email}
          onChange={update}
          placeholder="Enter your registered email"
          required
        />

        <label>Password</label>
        <input
          type="password"
          name="password"
          value={form.password}
          onChange={update}
          placeholder="Enter your password"
          required
        />

        {error && <div className="error">{error}</div>}

        <button className="primary-btn full-btn" disabled={loading}>
          {loading ? "Logging in..." : "Login"}
        </button>
      </form>

      <p className="auth-bottom">
        <Link to="/forgot-password">Forgot Password?</Link>
      </p>

      <p className="auth-bottom">
        Don't have an account? <Link to="/signup">Sign Up</Link>
      </p>

      <p className="auth-bottom">
        <Link to="/admin/login">Admin Login</Link>
      </p>
    </AuthLayout>
  );
}


function ForgotPassword() {
  const [form, setForm] = useState({
    email: "",
    role: "student",
    otp: "",
    new_password: ""
  });

  const [sent, setSent] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  function update(e) {
    setForm({ ...form, [e.target.name]: e.target.value });
  }

  async function requestOtp(e) {
    e.preventDefault();
    setError("");
    setMessage("");
    setLoading(true);

    try {
      const result = await apiRequest("/password/forgot", {
        method: "POST",
        body: JSON.stringify({
          email: form.email.trim().toLowerCase(),
          role: form.role
        })
      });

      setSent(true);
      setMessage(
        result.message || "If the account exists, an OTP has been sent."
      );
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  async function resetPassword(e) {
    e.preventDefault();
    setError("");
    setMessage("");
    setLoading(true);

    try {
      const result = await apiRequest("/password/reset", {
        method: "POST",
        body: JSON.stringify({
          email: form.email.trim().toLowerCase(),
          role: form.role,
          otp: form.otp,
          new_password: form.new_password
        })
      });

      setMessage(
        result.message || "Password reset successful. Please login."
      );

      setSent(false);
      setForm({
        email: "",
        role: "student",
        otp: "",
        new_password: ""
      });
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <AuthLayout
      title="Forgot Password"
      subtitle="Reset your SmartTutoring account password"
    >
      {!sent ? (
        <form onSubmit={requestOtp}>
          <label>Account Type</label>
          <select name="role" value={form.role} onChange={update}>
            <option value="student">Student</option>
            <option value="tutor">Tutor</option>
          </select>

          <label>Registered Email</label>
          <input
            type="email"
            name="email"
            value={form.email}
            onChange={update}
            placeholder="Enter registered email"
            required
          />

          {error && <div className="error">{error}</div>}
          {message && <div className="success">{message}</div>}

          <button className="primary-btn full-btn" disabled={loading}>
            {loading ? "Sending OTP..." : "Send OTP"}
          </button>
        </form>
      ) : (
        <form onSubmit={resetPassword}>
          <p className="success">{message}</p>

          <label>OTP</label>
          <input
            name="otp"
            value={form.otp}
            onChange={update}
            inputMode="numeric"
            maxLength="6"
            required
            placeholder="Enter 6-digit OTP"
          />

          <label>New Password</label>
          <input
            type="password"
            name="new_password"
            value={form.new_password}
            onChange={update}
            minLength="6"
            required
            placeholder="Minimum 6 characters"
          />

          {error && <div className="error">{error}</div>}

          <button className="primary-btn full-btn" disabled={loading}>
            {loading ? "Updating..." : "Reset Password"}
          </button>
        </form>
      )}

      <p className="auth-bottom">
        <Link to="/login">Back to Login</Link>
      </p>
    </AuthLayout>
  );
}


// ADMIN LOGIN

function AdminLogin() {
  const navigate = useNavigate();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  async function submit(e) {
    e.preventDefault();
    setError("");
    setLoading(true);

    try {
      const result = await apiRequest("/admin/login", {
        method: "POST",
        body: JSON.stringify({
          email: email.trim().toLowerCase(),
          password
        })
      });

      localStorage.setItem(
        "smarttutoring_admin_token",
        result.token
      );

      navigate("/admin");
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <AuthLayout
      title="Admin Login"
      subtitle="Sign in to manage SmartTutoring"
    >
      <form onSubmit={submit}>
        <label>Admin Email</label>
        <input
          type="email"
          value={email}
          onChange={e => setEmail(e.target.value)}
          placeholder="Enter admin email"
          required
        />

        <label>Password</label>
        <input
          type="password"
          value={password}
          onChange={e => setPassword(e.target.value)}
          placeholder="Enter admin password"
          required
        />

        {error && <div className="error">{error}</div>}

        <button className="primary-btn full-btn" disabled={loading}>
          {loading ? "Signing in..." : "Admin Login"}
        </button>
      </form>

      <p className="auth-bottom">
        <Link to="/login">Back to User Login</Link>
      </p>
    </AuthLayout>
  );
}


// ADMIN DASHBOARD

function AdminPanel() {
  const [token, setToken] = useState(
    () => localStorage.getItem("smarttutoring_admin_token")
  );

  const [pending, setPending] = useState([]);
  const [approved, setApproved] = useState([]);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [loading, setLoading] = useState(false);

  async function adminRequest(path, options = {}) {
    const response = await fetch(`${API}${path}`, {
      ...options,
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${token}`,
        ...(options.headers || {})
      }
    });

    const data = await response.json().catch(() => ({}));

    if (!response.ok) {
      throw new Error(data.error || data.message || "Admin request failed");
    }

    return data;
  }

  async function load() {
    if (!token) return;

    setLoading(true);
    setError("");

    try {
      const result = await adminRequest("/admin/tutors");
      setPending(result.pending || []);
      setApproved(result.approved || []);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    load();
  }, [token]);

  async function decide(id, approvedValue) {
    setError("");
    setNotice("");

    try {
      const result = await adminRequest(
        `/admin/tutors/${id}/decision`,
        {
          method: "PATCH",
          body: JSON.stringify({ approved: approvedValue })
        }
      );

      setNotice(result.message || "Tutor status updated.");
      await load();
    } catch (err) {
      setError(err.message);
    }
  }

  function logout() {
    localStorage.removeItem("smarttutoring_admin_token");
    setToken("");
    setPending([]);
    setApproved([]);
  }

  if (!token) {
    return (
      <AuthLayout
        title="Admin Login Required"
        subtitle="Please login as an authorized administrator"
      >
        <p className="error">
          Admin session not found. Please login again.
        </p>
        <Link className="primary-btn full-btn" to="/admin/login">
          Go to Admin Login
        </Link>
      </AuthLayout>
    );
  }

  return (
    <div className="simple-page">
      <div className="page-header">
        <Link to="/">← Home</Link>
        <h1>Admin Dashboard</h1>
        <button className="primary-btn" onClick={logout}>
          Logout
        </button>
      </div>

      {error && <div className="error">{error}</div>}
      {notice && <div className="success">{notice}</div>}

      <h2>Pending Tutor Requests ({pending.length})</h2>

      {loading && <p>Loading tutor requests...</p>}

      {!loading && pending.length === 0 && (
        <p>No pending tutor requests.</p>
      )}

      <div className="tutor-grid">
        {pending.map(t => (
          <div className="feature-card" key={t.id}>
            <h3>{t.name}</h3>
            <p>{t.email}</p>
            <p>Qualification: {t.qualification || "Not provided"}</p>
            <p>Experience: {t.experience || 0} years</p>
            <p>Subjects: {(t.subjects || []).join(", ")}</p>
            <p>Rate: ₹{t.hourly_rate || 0}/hour</p>

            <div className="hero-actions">
              <button
                className="primary-btn"
                onClick={() => decide(t.id, true)}
              >
                Approve
              </button>

              <button
                className="secondary-btn"
                onClick={() => decide(t.id, false)}
              >
                Reject
              </button>
            </div>
          </div>
        ))}
      </div>

      <h2>Approved Tutors ({approved.length})</h2>

      {approved.length === 0 && <p>No approved tutors yet.</p>}

      <div className="tutor-grid">
        {approved.map(t => (
          <div className="feature-card" key={t.id}>
            <h3>{t.name}</h3>
            <p>{t.email}</p>
            <p>{(t.subjects || []).join(", ")}</p>

            <button
              className="secondary-btn"
              onClick={() => decide(t.id, false)}
            >
              Revoke Approval
            </button>
          </div>
        ))}
      </div>
    </div>
  );
}
// --------------------------------------------------
// SIGNUP
// --------------------------------------------------

function Signup({ initialRole = "student" }) {
  const navigate = useNavigate();

  const [role, setRole] = useState(initialRole);

  const [form, setForm] = useState({
    name: "",
    email: "",
    password: "",
    confirmPassword: "",
    qualification: "",
    experience: "",
    hourly_rate: "",
    subjects: "",
    college: "",
    course: "",
    year: ""
  });

  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [loading, setLoading] = useState(false);

  function update(e) {
    setForm({
      ...form,
      [e.target.name]: e.target.value
    });
  }

  async function submit(e) {
    e.preventDefault();

    setError("");
    setSuccess("");

    if (form.password !== form.confirmPassword) {
      setError("Passwords do not match.");
      return;
    }

    if (form.password.length < 6) {
      setError("Password must contain at least 6 characters.");
      return;
    }

    setLoading(true);

    const payload = {
      name: form.name.trim(),
      email: form.email.trim().toLowerCase(),
      password: form.password
    };

    if (role === "tutor") {
      payload.qualification = form.qualification;
      payload.experience = Number(form.experience || 0);
      payload.hourly_rate = Number(form.hourly_rate || 0);

      payload.subjects = form.subjects
        .split(",")
        .map(item => item.trim())
        .filter(Boolean);
    } else {
      payload.college = form.college;
      payload.course = form.course;
      payload.year = form.year;
    }

    try {
      const endpoint =
        role === "student"
          ? "/students/register"
          : "/tutors/register";

      const result = await apiRequest(endpoint, {
        method: "POST",
        body: JSON.stringify(payload)
      });

      setSuccess(
        result.message || "Account created successfully."
      );

      setTimeout(() => {
        navigate("/login");
      }, 1500);

    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <AuthLayout
      title="Create Account"
      subtitle="Join the SmartTutoring community"
    >
      <div className="role-tabs">
        <button
          type="button"
          className={role === "student" ? "active" : ""}
          onClick={() => setRole("student")}
        >
          Student
        </button>

        <button
          type="button"
          className={role === "tutor" ? "active" : ""}
          onClick={() => setRole("tutor")}
        >
          Tutor
        </button>
      </div>

      <form onSubmit={submit}>
        <label>Full Name</label>

        <input
          name="name"
          value={form.name}
          onChange={update}
          required
          placeholder="Your full name"
        />

        <label>Email Address</label>

        <input
          type="email"
          name="email"
          value={form.email}
          onChange={update}
          required
          placeholder="Your email"
        />

        <label>Password</label>

        <input
          type="password"
          name="password"
          value={form.password}
          onChange={update}
          required
          placeholder="Minimum 6 characters"
        />

        <label>Confirm Password</label>

        <input
          type="password"
          name="confirmPassword"
          value={form.confirmPassword}
          onChange={update}
          required
          placeholder="Confirm password"
        />

        {role === "student" ? (
          <>
            <label>College</label>

            <input
              name="college"
              value={form.college}
              onChange={update}
              placeholder="College name"
            />

            <label>Course</label>

            <input
              name="course"
              value={form.course}
              onChange={update}
              placeholder="BCA, B.Tech etc."
            />

            <label>Year</label>

            <input
              name="year"
              value={form.year}
              onChange={update}
              placeholder="Your current year"
            />
          </>
        ) : (
          <>
            <label>Education / Qualification</label>

            <input
              name="qualification"
              value={form.qualification}
              onChange={update}
              required
              placeholder="Your qualification"
            />

            <label>Experience (Years)</label>

            <input
              type="number"
              min="0"
              name="experience"
              value={form.experience}
              onChange={update}
            />

            <label>Hourly Rate (₹)</label>

            <input
              type="number"
              min="0"
              name="hourly_rate"
              value={form.hourly_rate}
              onChange={update}
            />

            <label>Subjects You Teach</label>

            <input
              name="subjects"
              value={form.subjects}
              onChange={update}
              placeholder="Java, Python, HTML"
              required
            />
          </>
        )}

        {error && <div className="error">{error}</div>}

        {success && (
          <div className="success">{success}</div>
        )}

        <button
          className="primary-btn full-btn"
          disabled={loading}
        >
          {loading ? "Creating Account..." : "Create Account"}
        </button>
      </form>

      <p className="auth-bottom">
        Already have an account? <Link to="/login">Login</Link>
      </p>
    </AuthLayout>
  );
}


// --------------------------------------------------
// USER DASHBOARD
// --------------------------------------------------

function Dashboard({ user, onLogout }) {
  return (
    <div className="app-layout">
      <aside className="sidebar">
        <Link to="/" className="brand">
          Smart<span>Tutoring</span>
        </Link>

        <Link to="/dashboard">🏠 Dashboard</Link>
        <Link to="/tutors">👨‍🏫 Find Tutors</Link>
        <Link to="/bookings">📅 My Bookings</Link>
        <Link to="/ai">🤖 AI Study Assistant</Link>

        <button
          className="logout-btn"
          onClick={onLogout}
        >
          Logout
        </button>
      </aside>

      <main className="dashboard-main">
        <div className="dashboard-top">
          <div>
            <h1>Hello, {user.name} 👋</h1>
            <p>Welcome to your SmartTutoring dashboard.</p>
          </div>

          <span className="user-pill">{user.role}</span>
        </div>

        <div className="dashboard-grid">
          <Link to="/tutors" className="dashboard-card">
            <span>👨‍🏫</span>
            <h3>Find Tutors</h3>
            <p>Explore available tutors and subjects.</p>
          </Link>

          <Link to="/bookings" className="dashboard-card">
            <span>📅</span>
            <h3>My Bookings</h3>
            <p>View your tutoring sessions.</p>
          </Link>

          <Link to="/ai" className="dashboard-card">
            <span>🤖</span>
            <h3>AI Study Assistant</h3>
            <p>Ask questions and get study help.</p>
          </Link>
        </div>
      </main>
    </div>
  );
}


// --------------------------------------------------
// FIND TUTORS
// --------------------------------------------------

function Tutors() {
  const [items, setItems] = useState([]);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [subject, setSubject] = useState("");

  async function loadTutors() {
    setLoading(true);
    setError("");

    try {
      const query = subject.trim()
        ? `?subject=${encodeURIComponent(subject.trim())}`
        : "";

      const result = await apiRequest(`/tutors${query}`);

      setItems(result.tutors || []);

    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadTutors();
  }, []);

  return (
    <Page title="Find Tutors">
      <div className="search-row">
        <input
          value={subject}
          onChange={e => setSubject(e.target.value)}
          placeholder="Search by subject e.g. Java"
        />

        <button
          className="primary-btn"
          onClick={loadTutors}
        >
          Search
        </button>
      </div>

      {loading && <p>Loading tutors...</p>}

      {error && <div className="error">{error}</div>}

      {!loading && !error && items.length === 0 && (
        <p>No approved tutors found yet. Please check again later.</p>
      )}

      <div className="tutor-grid">
        {items.map(tutor => (
          <div className="feature-card" key={tutor.id}>
            <div className="feature-icon">👨‍🏫</div>

            <h3>{tutor.name}</h3>

            <p>{tutor.qualification}</p>

            <p>
              Experience: {tutor.experience || 0} years
            </p>

            <p>
              Subjects: {(tutor.subjects || []).join(", ")}
            </p>

            <strong>
              ₹{tutor.hourly_rate || 0}/hour
            </strong>
          </div>
        ))}
      </div>
    </Page>
  );
}


// --------------------------------------------------
// BOOKINGS
// --------------------------------------------------

function Bookings() {
  const [items, setItems] = useState([]);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    apiRequest("/bookings")
      .then(result => {
        setItems(result.bookings || []);
      })
      .catch(err => {
        setError(err.message);
      })
      .finally(() => {
        setLoading(false);
      });
  }, []);

  return (
    <Page title="My Bookings">
      {loading && <p>Loading bookings...</p>}

      {error && <div className="error">{error}</div>}

      {!loading && items.length === 0 && !error && (
        <p>No bookings found yet.</p>
      )}

      {items.map(item => (
        <div
          className="feature-card booking-card"
          key={item._id}
        >
          <h3>{item.subject || "Tutoring session"}</h3>

          <p>Tutor: {item.tutor_name || "Not assigned"}</p>

          <p>Student: {item.student_name || "Not available"}</p>

          <p>
            Date: {item.booking_date || "Not selected"}
            {" | "}
            Time: {item.booking_time || "Not selected"}
          </p>

          <strong>Status: {item.status}</strong>
        </div>
      ))}
    </Page>
  );
}


// --------------------------------------------------
// AI STUDY ASSISTANT
// --------------------------------------------------

function StudyAssistant() {
  const [question, setQuestion] = useState("");
  const [messages, setMessages] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  async function ask(e) {
    e.preventDefault();

    if (!question.trim() || loading) return;

    const text = question.trim();

    setMessages(prev => [
      ...prev,
      {
        role: "user",
        content: text
      }
    ]);

    setQuestion("");
    setLoading(true);
    setError("");

    try {
      const result = await apiRequest("/ai-chat", {
        method: "POST",
        body: JSON.stringify({
          message: text
        })
      });

      setMessages(prev => [
        ...prev,
        {
          role: "assistant",
          content: result.answer || result.reply || "No response received."
        }
      ]);

    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <Page title="AI Study Assistant">
      <div className="chat-box">
        <div className="chat-messages">
          {messages.length === 0 && (
            <p>Ask a study question to get started.</p>
          )}

          {messages.map((message, index) => (
            <div
              key={index}
              className={`chat-message ${message.role}`}
            >
              <strong>
                {message.role === "user"
                  ? "You"
                  : "AI Assistant"}
              </strong>

              <p>{message.content}</p>
            </div>
          ))}

          {loading && <p>AI is thinking...</p>}
        </div>

        {error && <div className="error">{error}</div>}

        <form onSubmit={ask} className="chat-form">
          <input
            value={question}
            onChange={e => setQuestion(e.target.value)}
            placeholder="Ask your study question..."
          />

          <button
            className="primary-btn"
            disabled={loading}
          >
            Send
          </button>
        </form>
      </div>
    </Page>
  );
}


// --------------------------------------------------
// COMMON PAGE LAYOUT
// --------------------------------------------------

function Page({ title, children }) {
  return (
    <div className="simple-page">
      <div className="page-header">
        <Link to="/dashboard">← Dashboard</Link>
        <h1>{title}</h1>
      </div>

      {children}
    </div>
  );
}


// --------------------------------------------------
// RENDER APPLICATION
// --------------------------------------------------

const rootElement = document.getElementById("root");

if (rootElement) {
  createRoot(rootElement).render(
    <React.StrictMode>
      <App />
    </React.StrictMode>
  );
}